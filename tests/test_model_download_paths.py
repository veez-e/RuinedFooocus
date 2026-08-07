import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from modules.path import PathManager


MODEL_BYTES = b"model"
MODEL_SHA256 = hashlib.sha256(MODEL_BYTES).hexdigest()


class TestModelDownloadPaths(unittest.TestCase):
    def make_manager(self, root):
        manager = PathManager.__new__(PathManager)
        manager.paths = {
            "path_checkpoints": [
                str(root / "approved" / "checkpoints"),
                str(root / "approved" / "diffusion_models"),
            ],
            "path_downloads": str(root / "staging" / "runtime-downloads"),
        }
        manager.DOWNLOADABLE_FILES = {
            "checkpoints/example.safetensors": {
                "path": "path_checkpoints",
                "download_subdir": "diffusion_models",
                "filename": "example.safetensors",
                "url": "https://example.invalid/example.safetensors",
            }
        }
        return manager

    def pin_record(self, manager, requires_promotion=False):
        record = manager.DOWNLOADABLE_FILES["checkpoints/example.safetensors"]
        record["bytes"] = len(MODEL_BYTES)
        record["sha256"] = MODEL_SHA256
        if requires_promotion:
            record["requires_promotion"] = True
        return record

    def test_existing_file_is_found_in_any_discovery_root(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manager = self.make_manager(root)
            existing = root / "approved" / "diffusion_models" / "example.safetensors"
            existing.parent.mkdir(parents=True)
            existing.write_bytes(b"model")

            with patch.object(manager, "download_file") as download:
                result = manager.get_file_path("checkpoints/example.safetensors")

            self.assertEqual(result, existing)
            download.assert_not_called()

    def test_existing_pinned_file_is_verified_before_use(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manager = self.make_manager(root)
            self.pin_record(manager)
            existing = root / "approved" / "diffusion_models" / "example.safetensors"
            existing.parent.mkdir(parents=True)
            existing.write_bytes(MODEL_BYTES)

            with patch.object(manager, "download_file") as download:
                result = manager.get_file_path("checkpoints/example.safetensors")

            self.assertEqual(result, existing)
            download.assert_not_called()

    def test_corrupt_existing_pinned_file_is_not_returned(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manager = self.make_manager(root)
            self.pin_record(manager)
            existing = root / "approved" / "diffusion_models" / "example.safetensors"
            existing.parent.mkdir(parents=True)
            existing.write_bytes(b"other")
            staged = root / "staging" / "replacement.safetensors"

            with patch.object(manager, "download_file", return_value=staged) as download:
                result = manager.get_file_path("checkpoints/example.safetensors")

            self.assertEqual(result, staged)
            download.assert_called_once_with("checkpoints/example.safetensors")

    def test_wrong_size_existing_pinned_file_is_not_returned(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manager = self.make_manager(root)
            self.pin_record(manager)
            existing = root / "approved" / "diffusion_models" / "example.safetensors"
            existing.parent.mkdir(parents=True)
            existing.write_bytes(MODEL_BYTES + b"-truncated-record")
            staged = root / "staging" / "replacement.safetensors"

            with patch.object(manager, "download_file", return_value=staged) as download:
                result = manager.get_file_path("checkpoints/example.safetensors")

            self.assertEqual(result, staged)
            download.assert_called_once_with("checkpoints/example.safetensors")

    def test_unpinned_legacy_file_keeps_existing_resolution_behavior(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manager = self.make_manager(root)
            existing = root / "approved" / "diffusion_models" / "example.safetensors"
            existing.parent.mkdir(parents=True)
            existing.write_bytes(b"legacy")

            with patch.object(
                manager,
                "_verify_file_integrity",
                side_effect=AssertionError("legacy record should not be hashed"),
            ):
                result = manager.get_file_path("checkpoints/example.safetensors")

            self.assertEqual(result, existing)

    def test_promotion_required_file_never_uses_runtime_download_candidate(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manager = self.make_manager(root)
            info = self.pin_record(manager, requires_promotion=True)
            runtime_download = manager._get_download_file_path(info)
            runtime_download.parent.mkdir(parents=True)
            runtime_download.write_bytes(MODEL_BYTES)

            with patch.object(manager, "download_file") as download:
                with self.assertRaisesRegex(FileNotFoundError, "promoted model"):
                    manager.get_file_path("checkpoints/example.safetensors")

            download.assert_not_called()

    def test_corrupt_promoted_file_fails_closed_without_downloading(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manager = self.make_manager(root)
            self.pin_record(manager, requires_promotion=True)
            existing = root / "approved" / "diffusion_models" / "example.safetensors"
            existing.parent.mkdir(parents=True)
            existing.write_bytes(b"other")

            with patch.object(manager, "download_file") as download:
                with self.assertRaisesRegex(ValueError, "No verified promoted copy"):
                    manager.get_file_path("checkpoints/example.safetensors")

            download.assert_not_called()

    def test_direct_download_is_blocked_for_promotion_required_file(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manager = self.make_manager(root)
            self.pin_record(manager, requires_promotion=True)

            with patch("modules.path.requests.get") as request:
                with self.assertRaisesRegex(RuntimeError, "verified promotion"):
                    manager.download_file("checkpoints/example.safetensors")

            request.assert_not_called()

    def test_promoted_file_hash_is_cached_only_for_unchanged_file_signature(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manager = self.make_manager(root)
            self.pin_record(manager, requires_promotion=True)
            existing = root / "approved" / "diffusion_models" / "example.safetensors"
            existing.parent.mkdir(parents=True)
            existing.write_bytes(MODEL_BYTES)

            with patch("modules.path.hashlib.sha256", wraps=hashlib.sha256) as sha256:
                self.assertEqual(
                    manager.get_file_path("checkpoints/example.safetensors"),
                    existing,
                )
                self.assertEqual(
                    manager.get_file_path("checkpoints/example.safetensors"),
                    existing,
                )

                previous = existing.stat()
                existing.write_bytes(b"other")
                os.utime(
                    existing,
                    ns=(previous.st_atime_ns, previous.st_mtime_ns + 1_000_000_000),
                )
                with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                    manager.get_file_path("checkpoints/example.safetensors")

            self.assertEqual(sha256.call_count, 2)

    def test_download_target_is_writable_root_with_model_category(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manager = self.make_manager(root)
            info = manager.DOWNLOADABLE_FILES["checkpoints/example.safetensors"]

            result = manager._get_download_file_path(info)

            self.assertEqual(
                result,
                root / "staging" / "runtime-downloads" / "diffusion_models" / "example.safetensors",
            )

    def test_download_root_cannot_be_inside_discovery_root(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manager = self.make_manager(root)
            manager.paths["path_downloads"] = str(root / "approved" / "checkpoints" / "downloads")
            info = manager.DOWNLOADABLE_FILES["checkpoints/example.safetensors"]

            with self.assertRaisesRegex(ValueError, "must be separate"):
                manager._get_download_file_path(info)

    def test_discovery_root_cannot_be_inside_download_root(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manager = self.make_manager(root)
            manager.paths["path_downloads"] = str(root / "approved")
            info = manager.DOWNLOADABLE_FILES["checkpoints/example.safetensors"]

            with self.assertRaisesRegex(ValueError, "must be separate"):
                manager._get_download_file_path(info)

    def test_automatic_download_writes_only_to_staging(self):
        class FakeResponse:
            headers = {"content-length": "5"}

            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def raise_for_status(self):
                return None

            def iter_content(self, chunk_size):
                self.chunk_size = chunk_size
                yield b"model"

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manager = self.make_manager(root)
            record = manager.DOWNLOADABLE_FILES["checkpoints/example.safetensors"]
            record["bytes"] = len(MODEL_BYTES)
            record["sha256"] = MODEL_SHA256

            with patch("modules.path.requests.get", return_value=FakeResponse()):
                result = manager.download_file("checkpoints/example.safetensors")

            self.assertEqual(
                result,
                root / "staging" / "runtime-downloads" / "diffusion_models" / "example.safetensors",
            )
            self.assertEqual(result.read_bytes(), MODEL_BYTES)
            self.assertFalse((root / "approved" / "checkpoints" / "example.safetensors").exists())

    def test_flux2_records_are_exact_and_immutable(self):
        expected = {
            "modules/pathdb/checkpoint.json": (
                "checkpoints/flux2-dev-nvfp4-mixed.safetensors",
                22772036568,
                "283bf658945ea067f179088771900ee315491a29fb8e1f2826f8e4ab5dc497bf",
                "e0fdee6183d66b6f9cf582849c6e7350aea43045",
            ),
            "modules/pathdb/clip.json": (
                "clip/mistral_3_small_flux2_fp4_mixed.safetensors",
                12275678071,
                "1ee1ff334d78228d73049ef0ee4fcd21c1700536b5a45c06547af057f92463a7",
                "03d6521e6f6a47396b3f951cbea50f7e6c2f482e",
            ),
            "modules/pathdb/vae.json": (
                "vae/flux2-vae.safetensors",
                336213556,
                "d64f3a68e1cc4f9f4e29b6e0da38a0204fe9a49f2d4053f0ec1fa1ca02f9c4b5",
                "03d6521e6f6a47396b3f951cbea50f7e6c2f482e",
            ),
        }

        for relative_path, (key, size, sha256, revision) in expected.items():
            with self.subTest(record=key):
                with (PROJECT_ROOT / relative_path).open(encoding="utf-8") as stream:
                    record = json.load(stream)[key]
                self.assertEqual(record["bytes"], size)
                self.assertEqual(record["sha256"], sha256)
                self.assertIs(record["requires_promotion"], True)
                self.assertEqual(record["revision"], revision)
                self.assertIn(f"/resolve/{revision}/", record["url"])
                self.assertNotIn("/resolve/main/", record["url"])


if __name__ == "__main__":
    unittest.main()

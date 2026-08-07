import hashlib
import sys
import tempfile
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from modules.dependency_integrity import verify_sha256_manifest


class TestDependencyIntegrity(unittest.TestCase):
    def test_bundled_insightface_wheel_matches_committed_manifest(self):
        wheel = PROJECT_ROOT / "pip" / "insightface-0.7.3-py3-none-any.whl"

        actual = verify_sha256_manifest(wheel, wheel.with_suffix(".whl.sha256"))

        self.assertEqual(
            actual,
            "91224a6038f41af36a1856393e729f8a7fc4d8af9fba32ac5b4241e172eb0d78",
        )

    def test_mismatched_artifact_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            artifact = Path(temp) / "dependency.whl"
            manifest = Path(temp) / "dependency.whl.sha256"
            artifact.write_bytes(b"tampered")
            expected = hashlib.sha256(b"approved").hexdigest()
            manifest.write_text(f"{expected}  {artifact.name}\n", encoding="utf-8")

            with self.assertRaisesRegex(RuntimeError, "SHA-256 mismatch"):
                verify_sha256_manifest(artifact, manifest)

    def test_manifest_for_another_filename_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            artifact = Path(temp) / "dependency.whl"
            manifest = Path(temp) / "dependency.whl.sha256"
            artifact.write_bytes(b"approved")
            expected = hashlib.sha256(b"approved").hexdigest()
            manifest.write_text(f"{expected}  other.whl\n", encoding="utf-8")

            with self.assertRaisesRegex(RuntimeError, "manifest names"):
                verify_sha256_manifest(artifact, manifest)


if __name__ == "__main__":
    unittest.main()

import hashlib
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import modules.character_identity as character_identity
from modules.character_identity import (
    identity_model_status,
    persist_or_defer_identity_candidate,
    select_best_identity_candidate,
    should_defer_identity_candidates,
)


class TestCharacterIdentitySelection(unittest.TestCase):
    def test_ordinary_candidate_is_persisted_immediately_without_buffering(self):
        candidate = {"image": object()}
        deferred = []
        persist = Mock(return_value=("saved.png", "metadata"))

        result = persist_or_defer_identity_candidate(
            candidate,
            deferred,
            defer=False,
            persist=persist,
        )

        self.assertEqual(result, ("saved.png", "metadata"))
        self.assertEqual(deferred, [])
        persist.assert_called_once_with(candidate)

    def test_keep_best_candidate_is_buffered_without_early_persistence(self):
        candidate = {"image": object()}
        deferred = []
        persist = Mock()

        result = persist_or_defer_identity_candidate(
            candidate,
            deferred,
            defer=True,
            persist=persist,
        )

        self.assertIsNone(result)
        self.assertEqual(deferred, [candidate])
        persist.assert_not_called()

    def test_only_keep_best_character_runs_defer_image_buffers(self):
        self.assertFalse(should_defer_identity_candidates({}))
        self.assertFalse(
            should_defer_identity_candidates(
                {"character_mode": False, "character_keep_best": True}
            )
        )
        self.assertFalse(
            should_defer_identity_candidates(
                {"character_mode": True, "character_keep_best": False}
            )
        )
        self.assertTrue(
            should_defer_identity_candidates(
                {"character_mode": True, "character_keep_best": True}
            )
        )

    def test_keep_best_returns_only_highest_scoring_candidate(self):
        candidates = [
            {"name": "weak", "identity": {"score": 0.21}},
            {"name": "best", "identity": {"score": 0.67}},
            {"name": "ok", "identity": {"score": 0.42}},
        ]

        self.assertEqual(
            select_best_identity_candidate(candidates, keep_best=True),
            [candidates[1]],
        )

    def test_disabled_or_unavailable_scoring_keeps_all_candidates(self):
        candidates = [
            {"name": "one", "identity": {}},
            {"name": "two", "identity": {"score": None}},
        ]

        self.assertEqual(
            select_best_identity_candidate(candidates, keep_best=False),
            candidates,
        )
        self.assertEqual(
            select_best_identity_candidate(candidates, keep_best=True),
            candidates,
        )


class TestCharacterIdentityProvisioning(unittest.TestCase):
    def tearDown(self):
        character_identity._get_face_app.cache_clear()

    def test_missing_pack_is_unavailable_without_creating_it(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "approved" / "insightface"

            ready, message = identity_model_status({"insightface_path": root})

            self.assertFalse(ready)
            self.assertIn("will not download it", message)
            self.assertFalse(root.exists())

    def test_exact_pack_hashes_are_accepted(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "approved" / "insightface"
            model_dir = root / "models" / "buffalo_l"
            model_dir.mkdir(parents=True)
            payloads = {
                "det_10g.onnx": b"detector",
                "w600k_r50.onnx": b"recognizer",
            }
            hashes = {
                name: hashlib.sha256(payload).hexdigest()
                for name, payload in payloads.items()
            }
            for name, payload in payloads.items():
                (model_dir / name).write_bytes(payload)

            with patch.object(character_identity, "BUFFALO_L_SHA256", hashes):
                ready, message = identity_model_status(
                    {"insightface_path": root},
                    verify_hashes=True,
                )

            self.assertTrue(ready)
            self.assertIn("locally provisioned", message)

    def test_hash_mismatch_is_unavailable(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "approved" / "insightface"
            model_dir = root / "models" / "buffalo_l"
            model_dir.mkdir(parents=True)
            (model_dir / "det_10g.onnx").write_bytes(b"tampered")
            expected = {"det_10g.onnx": hashlib.sha256(b"approved").hexdigest()}

            with patch.object(character_identity, "BUFFALO_L_SHA256", expected):
                ready, message = identity_model_status(
                    {"insightface_path": root},
                    verify_hashes=True,
                )

            self.assertFalse(ready)
            self.assertIn("SHA-256 mismatch", message)

    def test_missing_pack_never_constructs_face_analysis(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "approved" / "insightface"
            face_analysis = Mock(side_effect=AssertionError("constructor called"))
            insightface_package = types.ModuleType("insightface")
            insightface_package.__path__ = []
            insightface_app = types.ModuleType("insightface.app")
            insightface_app.FaceAnalysis = face_analysis
            fake_shared = types.SimpleNamespace(
                path_manager=types.SimpleNamespace(
                    model_paths={"insightface_path": root}
                )
            )
            character_identity._get_face_app.cache_clear()

            with patch.dict(
                sys.modules,
                {
                    "shared": fake_shared,
                    "insightface": insightface_package,
                    "insightface.app": insightface_app,
                },
            ):
                app, error = character_identity._get_face_app()

            self.assertIsNone(app)
            self.assertIn("will not download it", error)
            face_analysis.assert_not_called()


if __name__ == "__main__":
    unittest.main()

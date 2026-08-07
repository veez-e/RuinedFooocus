from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np
from PIL import Image

from modules.dependency_integrity import sha256_file


STRONG_THRESHOLD = 0.45
OK_THRESHOLD = 0.30
BUFFALO_L_MODEL = "buffalo_l"
BUFFALO_L_SHA256 = {
    "1k3d68.onnx": "df5c06b8a0c12e422b2ed8947b8869faa4105387f199c477af038aa01f9a45cc",
    "2d106det.onnx": "f001b856447c413801ef5c42091ed0cd516fcd21f2d6b79635b1e733a7109dbf",
    "det_10g.onnx": "5838f7fe053675b1c7a08b633df49e7af5495cee0493c7dcf6697200b85b5b91",
    "genderage.onnx": "4fde69b1c810857b88c64a335084f1c3fe8f01246c9a191b48c7bb756d6652fb",
    "w600k_r50.onnx": "4c06341c33c2ca1f86781dab0e829f88ad5b64be9fba56e56bc9ebdefc619e43",
}


def _pil_to_bgr(image: Any) -> np.ndarray:
    if isinstance(image, (str, Path)):
        image = Image.open(image)
    if not isinstance(image, Image.Image):
        image = Image.fromarray(image)
    rgb = np.asarray(image.convert("RGB"))
    return rgb[:, :, ::-1]


def _empty_result(label: str, message: str, score: Optional[float] = None) -> Dict[str, Any]:
    return {
        "score": score,
        "label": label,
        "message": message,
        "reference_faces": 0,
        "candidate_faces": 0,
    }


def _buffalo_l_model_dir(model_paths) -> Path:
    return Path(model_paths["insightface_path"]) / "models" / BUFFALO_L_MODEL


def identity_model_status(model_paths, verify_hashes: bool = False):
    """Return readiness without allowing InsightFace to download any model."""
    model_dir = _buffalo_l_model_dir(model_paths)
    if not model_dir.is_dir():
        return False, (
            "Identity scoring is disabled. Provision the licensed InsightFace "
            f"Buffalo_l pack at {model_dir}; RuinedFooocus will not download it."
        )

    onnx_files = {path.name: path for path in model_dir.glob("*.onnx") if path.is_file()}
    expected_names = set(BUFFALO_L_SHA256)
    missing = sorted(expected_names - set(onnx_files))
    unexpected = sorted(set(onnx_files) - expected_names)
    if missing or unexpected:
        details = []
        if missing:
            details.append(f"missing {', '.join(missing)}")
        if unexpected:
            details.append(f"unexpected {', '.join(unexpected)}")
        return False, (
            f"Identity scoring is disabled: invalid Buffalo_l pack at {model_dir} "
            f"({'; '.join(details)})."
        )

    if verify_hashes:
        for name, expected_hash in BUFFALO_L_SHA256.items():
            actual_hash = sha256_file(onnx_files[name])
            if actual_hash.casefold() != expected_hash:
                return False, (
                    "Identity scoring is disabled: SHA-256 mismatch for "
                    f"{onnx_files[name]}."
                )

    return True, f"Identity scoring uses the locally provisioned Buffalo_l pack at {model_dir}."


@lru_cache(maxsize=1)
def _get_face_app():
    try:
        import shared

        ready, message = identity_model_status(
            shared.path_manager.model_paths,
            verify_hashes=True,
        )
        if not ready:
            return None, message

        # FaceAnalysis downloads Buffalo_l when its model directory is absent.
        # The existence and exact hashes are checked above before importing and
        # constructing it, so no network fallback is reachable here.
        from insightface.app import FaceAnalysis

        root = Path(shared.path_manager.model_paths["insightface_path"])
        app = FaceAnalysis(
            name=BUFFALO_L_MODEL,
            root=str(root),
            providers=["CPUExecutionProvider"],
        )
        app.prepare(ctx_id=-1, det_size=(640, 640))
        return app, None
    except Exception as exc:
        return None, str(exc)


def _largest_face_embedding(image: Any):
    app, error = _get_face_app()
    if app is None:
        return None, 0, error

    faces = app.get(_pil_to_bgr(image))
    if not faces:
        return None, 0, None

    def face_area(face):
        x1, y1, x2, y2 = face.bbox
        return max(0, x2 - x1) * max(0, y2 - y1)

    face = max(faces, key=face_area)
    emb = np.asarray(face.normed_embedding, dtype=np.float32)
    return emb, len(faces), None


def label_for_score(score: Optional[float]) -> str:
    if score is None:
        return "No face detected"
    if score >= STRONG_THRESHOLD:
        return "Strong"
    if score >= OK_THRESHOLD:
        return "OK"
    return "Weak"


def select_best_identity_candidate(candidates, keep_best):
    """Return only the highest-scoring candidate when that behavior is enabled."""
    candidates = list(candidates)
    if not keep_best:
        return candidates

    scored = [
        candidate
        for candidate in candidates
        if candidate.get("identity", {}).get("score") is not None
    ]
    if not scored:
        return candidates
    return [
        max(
            scored,
            key=lambda candidate: candidate.get("identity", {}).get("score"),
        )
    ]


def should_defer_identity_candidates(gen_data):
    """Only identity-selection runs need to retain image buffers for ranking."""
    return bool(
        gen_data.get("character_mode", False)
        and gen_data.get("character_keep_best", False)
    )


def persist_or_defer_identity_candidate(
    candidate,
    deferred_candidates,
    defer,
    persist,
):
    """Persist ordinary results now; retain only candidates that need ranking."""
    if defer:
        deferred_candidates.append(candidate)
        return None
    return persist(candidate)


def score_face_match(reference_image: Any, candidate_image: Any) -> Dict[str, Any]:
    if reference_image is None:
        return _empty_result("No reference", "No reference image selected.")

    ref_emb, ref_faces, ref_error = _largest_face_embedding(reference_image)
    if ref_error:
        return _empty_result("Unavailable", ref_error)
    if ref_emb is None:
        result = _empty_result("No face detected", "No face detected in reference image.")
        result["reference_faces"] = ref_faces
        return result

    cand_emb, cand_faces, cand_error = _largest_face_embedding(candidate_image)
    if cand_error:
        return _empty_result("Unavailable", cand_error)
    if cand_emb is None:
        result = _empty_result("No face detected", "No face detected in generated image.")
        result["reference_faces"] = ref_faces
        result["candidate_faces"] = cand_faces
        return result

    score = float(np.dot(ref_emb, cand_emb))
    return {
        "score": round(score, 4),
        "label": label_for_score(score),
        "message": "InsightFace cosine similarity.",
        "reference_faces": ref_faces,
        "candidate_faces": cand_faces,
    }

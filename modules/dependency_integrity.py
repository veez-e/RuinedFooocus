from __future__ import annotations

import hashlib
import re
from pathlib import Path


SHA256_PATTERN = re.compile(r"^[0-9a-fA-F]{64}$")


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_sha256_manifest(artifact_path: Path, manifest_path: Path) -> str:
    """Verify one artifact against a standard ``SHA256  filename`` manifest."""
    artifact_path = Path(artifact_path)
    manifest_path = Path(manifest_path)
    try:
        fields = manifest_path.read_text(encoding="utf-8").strip().split()
    except OSError as exc:
        raise RuntimeError(
            f"Refusing to install {artifact_path.name}: cannot read SHA-256 manifest "
            f"{manifest_path}."
        ) from exc

    if len(fields) != 2 or not SHA256_PATTERN.fullmatch(fields[0]):
        raise RuntimeError(
            f"Refusing to install {artifact_path.name}: invalid SHA-256 manifest "
            f"{manifest_path}."
        )

    expected_hash, expected_name = fields
    expected_name = expected_name.lstrip("*")
    if expected_name != artifact_path.name:
        raise RuntimeError(
            f"Refusing to install {artifact_path.name}: manifest names "
            f"{expected_name!r}."
        )

    try:
        actual_hash = sha256_file(artifact_path)
    except OSError as exc:
        raise RuntimeError(
            f"Refusing to install {artifact_path.name}: cannot read the artifact."
        ) from exc

    if actual_hash.casefold() != expected_hash.casefold():
        raise RuntimeError(
            f"Refusing to install {artifact_path.name}: SHA-256 mismatch; expected "
            f"{expected_hash.casefold()}, got {actual_hash}."
        )
    return actual_hash

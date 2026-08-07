import json
import struct
from pathlib import Path


FLUX2_CAMPAIGN_PRESET = "Flux 2 Campaign"
FLUX2_QUALITY_PRESET = "Flux 2 Dev"
DEFAULT_PREVIEW_UPDATES = 8


_DIFFUSION_PREFIXES = (
    "diffusion_model.",
    "double_blocks.",
    "final_layer.",
    "guidance_in.",
    "img_in.",
    "model.diffusion_model.",
    "single_blocks.",
    "time_in.",
    "transformer_blocks.",
    "txt_in.",
    "vector_in.",
)
_AIO_AUXILIARY_PREFIXES = (
    "clip.",
    "conditioner.",
    "first_stage_model.",
    "text_encoder.",
    "text_encoders.",
    "vae.",
)


def is_flux2_model_name(model_name):
    """Recognize FLUX.2 names without confusing them with FLUX.1."""
    normalized = str(model_name or "").casefold().replace("_", "").replace("-", "")
    return "flux2" in normalized


def _read_safetensors_header(path, max_header_size=100 * 1024 * 1024):
    path = Path(path)
    if path.suffix.lower() not in {".safetensors", ".sft"}:
        return None

    try:
        with path.open("rb") as model_file:
            length_bytes = model_file.read(8)
            if len(length_bytes) != 8:
                return None
            header_size = struct.unpack("<Q", length_bytes)[0]
            if header_size <= 0 or header_size > max_header_size:
                return None
            header = model_file.read(header_size)
    except OSError:
        return None

    if len(header) != header_size:
        return None
    try:
        parsed = json.loads(header)
    except (TypeError, ValueError, UnicodeDecodeError):
        return None
    return parsed if isinstance(parsed, dict) else None


def safetensors_has_mixed_quantization(path, max_header_size=100 * 1024 * 1024):
    """Inspect only a safetensors header for ComfyUI mixed-quant metadata."""
    header = _read_safetensors_header(path, max_header_size=max_header_size)
    if not header:
        return False

    metadata = header.get("__metadata__")
    if isinstance(metadata, dict) and "_quantization_metadata" in metadata:
        return True
    return any(".comfy_quant" in str(name) for name in header if name != "__metadata__")


def safetensors_is_mixed_quant_diffusion_model(path, max_header_size=100 * 1024 * 1024):
    """Return True only for diffusion-only mixed-quant payloads.

    Mixed-quant all-in-one checkpoints must stay on the checkpoint loader path
    so embedded CLIP and VAE weights are not silently discarded.
    """
    header = _read_safetensors_header(path, max_header_size=max_header_size)
    if not header:
        return False
    names = [str(name) for name in header if name != "__metadata__"]
    metadata = header.get("__metadata__")
    mixed_quantized = any(".comfy_quant" in name for name in names) or (
        isinstance(metadata, dict) and "_quantization_metadata" in metadata
    )
    if not mixed_quantized:
        return False
    if any(name.startswith(_AIO_AUXILIARY_PREFIXES) for name in names):
        return False
    return any(name.startswith(_DIFFUSION_PREFIXES) for name in names)


def effective_scheduler_name(model_name, fallback_scheduler):
    """Describe the scheduler actually used while retaining a valid fallback."""
    if is_flux2_model_name(model_name):
        return "flux2_resolution_adaptive"
    return str(fallback_scheduler)


def flux2_image_sequence_length(width, height):
    """Return the FLUX.2 token sequence length used by ComfyUI's scheduler."""
    width = int(width)
    height = int(height)
    if width <= 0 or height <= 0:
        raise ValueError("FLUX.2 image dimensions must be positive")
    return round(width * height / (16 * 16))


def build_flux2_sigmas(schedule_function, steps, width, height, denoise=None):
    """Build resolution-aware FLUX.2 sigmas, preserving KSampler denoise semantics."""
    steps = int(steps)
    if steps < 1:
        raise ValueError("FLUX.2 sampling steps must be at least one")

    sequence_length = flux2_image_sequence_length(width, height)
    if denoise is None or float(denoise) > 0.9999:
        return schedule_function(steps, sequence_length)

    denoise = float(denoise)
    if denoise <= 0.0:
        return schedule_function(1, sequence_length)[:0]

    full_steps = max(int(steps / denoise), steps)
    sigmas = schedule_function(full_steps, sequence_length)
    return sigmas[-(steps + 1):]


def preview_step_indices(total_steps, max_updates=DEFAULT_PREVIEW_UPDATES):
    """Return evenly spaced zero-based steps that should render a preview.

    Sampling progress can still be reported every step. Limiting the expensive
    latent-to-image conversion and disk write does not alter the sampled latent
    or the final image.
    """
    total_steps = max(0, int(total_steps))
    max_updates = max(0, int(max_updates))
    if total_steps == 0 or max_updates == 0:
        return frozenset()
    if total_steps <= max_updates:
        return frozenset(range(total_steps))
    if max_updates == 1:
        return frozenset({total_steps - 1})

    last_step = total_steps - 1
    return frozenset(
        round(index * last_step / (max_updates - 1))
        for index in range(max_updates)
    )


def sampling_step_reduction(fast_steps, quality_steps):
    """Return the fractional denoising-work reduction for a fast preset."""
    fast_steps = int(fast_steps)
    quality_steps = int(quality_steps)
    if fast_steps < 1 or quality_steps < 1 or fast_steps > quality_steps:
        raise ValueError("sampling steps must satisfy 1 <= fast <= quality")
    return 1.0 - (fast_steps / quality_steps)

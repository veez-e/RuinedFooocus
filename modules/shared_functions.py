import re


_BLACKWELL_DEVICE_NAME = re.compile(
    r"\b(?:blackwell|gb\d+\w*|b(?:100|200|300)|rtx\s*50[5-9]0|5050|5060|5070|5080|5090)\b",
    re.IGNORECASE,
)


def prefer_blackwell_torch_platform(torch_platform, gpus=(), nvidia_device_names=()):
    """Prefer CUDA 13.0 wheels when an NVIDIA Blackwell GPU is present.

    ``torchruntime`` 2.8 detects Blackwell, but currently returns ``cu128`` for
    all recent NVIDIA cards. CUDA 13.0 enables ComfyUI's optimized NVFP4
    backend on RTX 50-series cards. Names reported by ``nvidia-smi`` are
    accepted as a fallback for systems whose PCI ID is newer than the bundled
    torchruntime device database.
    """
    names = list(nvidia_device_names)
    for gpu in gpus:
        vendor_id = str(getattr(gpu, "vendor_id", "")).lower().removeprefix("0x")
        vendor_name = str(getattr(gpu, "vendor_name", ""))
        if vendor_id == "10de" or "nvidia" in vendor_name.lower():
            names.append(str(getattr(gpu, "device_name", "")))

    if any(_BLACKWELL_DEVICE_NAME.search(name) for name in names):
        return "cu130"
    return torch_platform


def broken_torch_platforms(torch_platform, os_platform):

    if torch_platform == "xpu" and not os_platform == "Windows":
        torch_platform = "cpu"
    if torch_platform == "mps" and not os_platform == "Darwin":
        torch_platform = "cpu"
    if torch_platform == "rocm5.5": # 25.09.01 - the torch for romc5.5 is too old
        torch_platform = "cpu"

    return (torch_platform, os_platform)


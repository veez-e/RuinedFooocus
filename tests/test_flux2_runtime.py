import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from modules.flux2_utils import (
    build_flux2_sigmas,
    effective_scheduler_name,
    flux2_image_sequence_length,
    is_flux2_model_name,
    safetensors_has_mixed_quantization,
    safetensors_is_mixed_quant_diffusion_model,
)
from modules.shared_functions import prefer_blackwell_torch_platform


class TestBlackwellTorchPlatform(unittest.TestCase):
    def test_rtx_5090_prefers_cuda_13(self):
        gpu = SimpleNamespace(
            vendor_id="10de",
            vendor_name="NVIDIA Corporation",
            device_name="GeForce RTX 5090",
        )
        self.assertEqual(prefer_blackwell_torch_platform("cu128", [gpu]), "cu130")

    def test_nvidia_smi_name_is_a_fallback(self):
        self.assertEqual(
            prefer_blackwell_torch_platform("cpu", [], ["NVIDIA GB202"]),
            "cu130",
        )

    def test_other_gpus_keep_detected_platform(self):
        gpu = SimpleNamespace(
            vendor_id="10de",
            vendor_name="NVIDIA Corporation",
            device_name="GeForce RTX 4090",
        )
        self.assertEqual(prefer_blackwell_torch_platform("cu128", [gpu]), "cu128")
        self.assertEqual(prefer_blackwell_torch_platform("rocm6.4", []), "rocm6.4")

    def test_rtx_5000_ada_is_not_misidentified_as_blackwell(self):
        gpu = SimpleNamespace(
            vendor_id="10de",
            vendor_name="NVIDIA Corporation",
            device_name="NVIDIA RTX 5000 Ada Generation",
        )
        self.assertEqual(prefer_blackwell_torch_platform("cu128", [gpu]), "cu128")


class TestMixedQuantizationDetection(unittest.TestCase):
    def _write_header(self, path, header):
        encoded = json.dumps(header).encode("utf-8")
        with path.open("wb") as model_file:
            model_file.write(struct.pack("<Q", len(encoded)))
            model_file.write(encoded)

    def test_detects_comfy_quant_tensor(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "flux2.safetensors"
            self._write_header(path, {"transformer.block.comfy_quant": {}})
            self.assertTrue(safetensors_has_mixed_quantization(path))

    def test_plain_safetensors_is_not_mixed_quantized(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "model.safetensors"
            self._write_header(path, {"transformer.block.weight": {}})
            self.assertFalse(safetensors_has_mixed_quantization(path))

    def test_detects_legacy_quantization_metadata(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "flux2.safetensors"
            self._write_header(
                path,
                {"__metadata__": {"_quantization_metadata": '{"layers": {}}'}},
            )
            self.assertTrue(safetensors_has_mixed_quantization(path))

    def test_diffusion_only_mixed_quant_uses_direct_loader(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "flux2.safetensors"
            self._write_header(
                path,
                {
                    "double_blocks.0.img_mlp.0.comfy_quant": {},
                    "single_blocks.0.linear1.weight": {},
                },
            )
            self.assertTrue(safetensors_is_mixed_quant_diffusion_model(path))

    def test_mixed_quant_aio_keeps_checkpoint_loader(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "aio.safetensors"
            self._write_header(
                path,
                {
                    "model.diffusion_model.block.comfy_quant": {},
                    "conditioner.embedders.0.transformer.weight": {},
                    "first_stage_model.decoder.weight": {},
                },
            )
            self.assertTrue(safetensors_has_mixed_quantization(path))
            self.assertFalse(safetensors_is_mixed_quant_diffusion_model(path))


class TestFlux2Schedule(unittest.TestCase):
    @staticmethod
    def _schedule(steps, sequence_length):
        return [(sequence_length, step) for step in range(steps + 1)]

    def test_sequence_length_matches_flux2_patch_size(self):
        self.assertEqual(flux2_image_sequence_length(1024, 1024), 4096)
        self.assertEqual(flux2_image_sequence_length(1360, 768), 4080)

    def test_quality_schedule_has_one_sigma_per_step_plus_terminal(self):
        sigmas = build_flux2_sigmas(self._schedule, 50, 1024, 1024)
        self.assertEqual(len(sigmas), 51)
        self.assertEqual(sigmas[0], (4096, 0))
        self.assertEqual(sigmas[-1], (4096, 50))

    def test_img2img_denoise_uses_tail_of_longer_schedule(self):
        sigmas = build_flux2_sigmas(self._schedule, 50, 1024, 1024, 0.5)
        self.assertEqual(len(sigmas), 51)
        self.assertEqual(sigmas[0], (4096, 50))
        self.assertEqual(sigmas[-1], (4096, 100))


class TestFlux2PerformancePreset(unittest.TestCase):
    def test_quality_preset_matches_flux2_dev_defaults(self):
        preset_path = PROJECT_ROOT / "settings" / "performance.default"
        preset = json.loads(preset_path.read_text(encoding="utf-8"))["Flux 2 Dev"]
        self.assertEqual(preset["custom_steps"], 50)
        self.assertEqual(preset["cfg"], 4)
        self.assertEqual(preset["sampler_name"], "euler")

    def test_effective_scheduler_reports_flux2_adaptive_schedule(self):
        self.assertTrue(is_flux2_model_name("flux2-dev-nvfp4-mixed.safetensors"))
        self.assertFalse(is_flux2_model_name("flux1-dev-fp8.safetensors"))
        self.assertEqual(
            effective_scheduler_name("flux2-dev-nvfp4-mixed.safetensors", "normal"),
            "flux2_resolution_adaptive",
        )
        self.assertEqual(effective_scheduler_name("sdxl.safetensors", "karras"), "karras")


if __name__ == "__main__":
    unittest.main()

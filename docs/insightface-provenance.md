# InsightFace dependency and model provenance

RuinedFooocus treats the InsightFace Python package and the Buffalo_l model pack
as two separate artifacts with separate licenses and provisioning rules.

## Bundled Python wheel

The repository bundles `pip/insightface-0.7.3-py3-none-any.whl` so Windows does
not need to compile the Python package at application launch.

- Upstream project: <https://github.com/deepinsight/insightface>
- Upstream package version: `0.7.3`
- Code license declared by the package: MIT
- Local build tool recorded in the wheel: `setuptools 82.0.1`
- Wheel type: pure Python (`py3-none-any`); it contains no `.dll`, `.pyd`, `.so`,
  or `.exe` payloads
- Local build input recorded by the installed environment:
  `.tmp_wheels/insightface_sdist/extract/insightface-0.7.3`
- Built on: 2026-05-04
- Size: 799,281 bytes
- SHA-256:
  `91224a6038f41af36a1856393e729f8a7fc4d8af9fba32ac5b4241e172eb0d78`

The original source-archive URL and checksum were not retained by the local
build. The committed wheel hash is therefore the repository trust anchor, not
an assertion that this is an upstream-signed binary. `launch.py` verifies the
adjacent `.sha256` manifest before passing the wheel to pip and refuses to
install a mismatch. Replacing the wheel requires a fresh source review and an
intentional manifest/provenance update.

## Buffalo_l model pack

InsightFace states that its pretrained models are available for
**non-commercial research purposes only**. That model license is separate from
the MIT license on the Python code. Review the upstream terms before obtaining
or using Buffalo_l:
<https://github.com/deepinsight/insightface/tree/master/python-package#license>

RuinedFooocus never downloads Buffalo_l. Provision and malware-scan the upstream
`v0.7` Buffalo_l pack outside the application, then promote the five unpacked
ONNX files into the protected model vault at:

```text
G:\ai\models\approved\insightface\models\buffalo_l\
```

The configured `path_insightface` is the directory above `models`. The runtime
requires exactly these files and hashes before constructing `FaceAnalysis`:

| File | SHA-256 |
| --- | --- |
| `1k3d68.onnx` | `df5c06b8a0c12e422b2ed8947b8869faa4105387f199c477af038aa01f9a45cc` |
| `2d106det.onnx` | `f001b856447c413801ef5c42091ed0cd516fcd21f2d6b79635b1e733a7109dbf` |
| `det_10g.onnx` | `5838f7fe053675b1c7a08b633df49e7af5495cee0493c7dcf6697200b85b5b91` |
| `genderage.onnx` | `4fde69b1c810857b88c64a335084f1c3fe8f01246c9a191b48c7bb756d6652fb` |
| `w600k_r50.onnx` | `4c06341c33c2ca1f86781dab0e829f88ad5b64be9fba56e56bc9ebdefc619e43` |

If the directory is absent, incomplete, contains extra ONNX files, or has a
hash mismatch, identity scoring stays disabled and the Character tab reports
the provisioning problem. Normal image generation remains available.

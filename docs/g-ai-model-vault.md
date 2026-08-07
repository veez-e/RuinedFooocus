# G: model vault

RuinedFooocus keeps source and runtimes on F:, generated images and model payloads on G:, and only operating-system resources on C:. The model vault has two deliberately separate trust zones:

- `G:\ai\staging` is writable. Downloads, partial files, verification receipts, and the model inbox belong here.
- `G:\ai\models\approved\comfyui` is read-only to the normal runtime identity. Only hash-pinned, structurally valid, Defender-scanned files are promoted here from an elevated PowerShell session.

The approved and staged copies are independent files, not hard links. This prevents a writable staging file from mutating an approved payload.

## FLUX.2 Dev payload

The repository pins immutable Hugging Face revisions, exact byte counts, and SHA-256 values in `modules/pathdb`.

| Role | Approved folder | File | Bytes | SHA-256 |
| --- | --- | --- | ---: | --- |
| Mixed NVFP4/BF16 transformer | `diffusion_models` | `flux2-dev-nvfp4-mixed.safetensors` | 22,772,036,568 | `283bf658945ea067f179088771900ee315491a29fb8e1f2826f8e4ab5dc497bf` |
| Mixed FP4 text encoder | `text_encoders` | `mistral_3_small_flux2_fp4_mixed.safetensors` | 12,275,678,071 | `1ee1ff334d78228d73049ef0ee4fcd21c1700536b5a45c06547af057f92463a7` |
| VAE | `vae` | `flux2-vae.safetensors` | 336,213,556 | `d64f3a68e1cc4f9f4e29b6e0da38a0204fe9a49f2d4053f0ec1fa1ca02f9c4b5` |

FLUX.2 Dev uses the `flux-dev-non-commercial-license`. Review the [official model card and license notice](https://huggingface.co/black-forest-labs/FLUX.2-dev-NVFP4), sign in to Hugging Face, and accept gated access before staging it. `-AcceptFluxDevLicense` records an explicit local acknowledgement; it does not accept the license on your behalf.

## Stage, verify, and promote

Use a Hugging Face read token only in the current process. This avoids storing it in Git or a command-line argument:

```powershell
$secureToken = Read-Host 'Hugging Face read token' -AsSecureString
$env:HF_TOKEN = [System.Net.NetworkCredential]::new('', $secureToken).Password
```

Download pinned files into staging, resume partial transfers when possible, verify their exact sizes and hashes, validate the SafeTensors structure, and scan each exact file with Microsoft Defender:

```powershell
.\tools\setup-flux2-model-vault.ps1 -Action Stage -AcceptFluxDevLicense
```

To re-run structural, hash, and Defender verification without downloading:

```powershell
.\tools\setup-flux2-model-vault.ps1 -Action Verify -AcceptFluxDevLicense
```

Promotion requires the protected approved root already present on this machine and an elevated PowerShell window. It revalidates every staged file against the scan receipt, copies through a temporary destination, verifies the copy, marks it read-only, sets its owner to `SYSTEM`, and retains staging for recovery:

```powershell
.\tools\setup-flux2-model-vault.ps1 -Action Promote
```

`-Action Status` is read-only and reports whether each required file exists in staging and the approved tree. The script never removes older models or staging files.

## RuinedFooocus paths

Copy `settings\paths.g-ai.example.json` to the ignored local file `settings\paths.json` after the approved folders are ready. The template discovers checkpoints and diffusion-only transformers from the protected G: tree, while automatic downloads use `G:\ai\staging\runtime-downloads\ruinedfooocus`. Generated images go to `G:\outputs\personal\ruinedfooocus`; application caches stay under `F:\tools\ai-image\ruinedfooocus`.

The runtime download root must remain separate from every discovery root. `PathManager` enforces that boundary and checks all configured discovery locations before downloading anything.

The optional local prompt-enhancer GGUF belongs under
`G:\ai\models\personal\ruinedfooocus\llm`, not inside the source checkout. The
enhancer unloads image-generation weights before loading the GGUF and releases
the LLM before the next generation, preventing the two models from competing
for RTX 5090 memory.

The optional InsightFace Buffalo_l pack belongs under
`G:\ai\models\approved\insightface\models\buffalo_l`. RuinedFooocus does not
download it and disables identity scoring until all expected ONNX files pass
the pinned hashes. Its pretrained-model license is non-commercial-research-only
and is separate from the MIT-licensed Python package. See
[`insightface-provenance.md`](insightface-provenance.md) before provisioning or
using it.

## Desktop launcher

Install the dark RuinedFooocus Studio shortcut on the current Windows desktop:

```powershell
.\tools\install-ruinedfooocus-studio-shortcut.ps1
```

The shortcut opens the existing Studio when it is already running. Otherwise,
it requests Windows elevation, starts RuinedFooocus offline on port 7865 using
the project `.venv`, waits for the local UI, and then opens it in the default
browser. Startup logs are written under
`%LOCALAPPDATA%\RuinedFooocus\logs`. Use `-Force` only to replace an existing
RuinedFooocus shortcut intentionally.

## Retired LeThAiVN character workflow

The legacy `F:\dev\personal\flux_char_lora` training scripts target FLUX.1 and
hard-code the removed LeThAiVN split payload. They are intentionally retired;
do not point them at FLUX.2 Dev, whose architecture and character-conditioning
path are incompatible with those scripts. RuinedFooocus keeps the Character
workspace for reference-image scoring, but disables the old FLUX.1 trigger and
LoRA controls whenever FLUX.2 is selected.

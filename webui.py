import torchruntime
import platform
import os
from modules.shared_functions import broken_torch_platforms
gpus = torchruntime.device_db.get_gpus()
if "TORCH_PLATFORM" in os.environ:
    torch_platform = os.environ["TORCH_PLATFORM"]
else:
    torch_platform = torchruntime.platform_detection.get_torch_platform(gpus)
os_platform = platform.system()

# Some platform checks
torch_platform, os_platform = broken_torch_platforms(torch_platform, os_platform)

from argparser import args
import comfy.cli_args
comfy.cli_args.args.cpu = args.cpu
comfy.cli_args.args.highvram = args.highvram
comfy.cli_args.args.normalvram = args.normalvram
comfy.cli_args.args.lowvram = args.lowvram
comfy.cli_args.args.novram = args.novram
comfy.cli_args.args.reserve_vram = args.reserve_vram

comfy.cli_args.args.force_fp32 = args.force_fp32
comfy.cli_args.args.force_fp16 = args.force_fp16

comfy.cli_args.args.fp32_unet = args.fp32_unet
comfy.cli_args.args.fp64_unet = args.fp64_unet
comfy.cli_args.args.bf16_unet = args.bf16_unet
comfy.cli_args.args.fp16_unet = args.fp16_unet
comfy.cli_args.args.fp8_e4m3fn_unet = args.fp8_e4m3fn_unet
comfy.cli_args.args.fp8_e5m2_unet = args.fp8_e5m2_unet
comfy.cli_args.args.fp8_e8m0fnu_unet = args.fp8_e8m0fnu_unet

comfy.cli_args.args.fp16_vae = args.fp16_vae
comfy.cli_args.args.fp32_vae = args.fp32_vae
comfy.cli_args.args.bf16_vae = args.bf16_vae

comfy.cli_args.args.cpu_vae = args.cpu_vae

comfy.cli_args.args.fp8_e4m3fn_text_enc = args.fp8_e4m3fn_text_enc
comfy.cli_args.args.fp8_e5m2_text_enc = args.fp8_e5m2_text_enc
comfy.cli_args.args.fp16_text_enc = args.fp16_text_enc
comfy.cli_args.args.fp32_text_enc = args.fp32_text_enc
comfy.cli_args.args.bf16_text_enc = args.bf16_text_enc

if torch_platform == "cpu":
    comfy.cli_args.args.cpu = True
if args.directml is not None:
    comfy.cli_args.args.directml = args.directml
elif torch_platform == "directml":
    comfy.cli_args.args.directml = -1

from pathlib import Path
import shared
from shared import (
    state,
    add_ctrl,
    performance_settings,
    resolution_settings,
    path_manager,
    settings,
)
import time
import json
import gradio as gr
import re
import traceback

import version
import modules.async_worker as worker
import modules.html
import modules.hints
from modules.flux2_utils import (
    FLUX2_CAMPAIGN_PRESET,
    FLUX2_QUALITY_PRESET,
    is_flux2_model_name,
    sampling_step_reduction,
)
from modules.character_identity import identity_model_status
from modules.model_operation import model_operation_lock
import modules.ui.ui_onebutton as ui_onebutton
import modules.ui.ui_controlnet as ui_controlnet
from modules.api import add_api
from modules.interrogate import look

# Block the "Token indices sequence length is longer than the specified maximum sequence length for this model" warning
import transformers
transformers.utils.logging.set_verbosity_error()

from comfy.samplers import KSampler
from modules.sdxl_styles import load_styles, styles, allstyles, apply_style
from modules.prompt_processing import get_promptlist
from modules.util import (
    get_wildcard_files,
    load_keywords,
    get_checkpoint_thumbnail,
    get_lora_thumbnail,
    get_model_thumbnail,
    get_checkpoint_path,
    get_lora_path,
)
from modules.imagebrowser import ImageBrowser

import modules.ui.ui_image_gallery as ui_image_gallery
import modules.ui.ui_llama_chat as ui_llama_chat
import modules.ui.ui_settings as ui_settings

from PIL import Image

inpaint_toggle = None
shared.shared_cache["browser"] = ImageBrowser()
t = shared.translate

def find_unclosed_markers(s):
    markers = re.findall(r"__", s)
    for marker in markers:
        if s.count(marker) % 2 != 0:
            return s.split(marker)[-1]
    return None


def launch_app(args):
    inbrowser = not args.nobrowser
    favicon_path = "logo.ico"

    shared.gradio_root.queue(api_open=True)

    # Keep the studio ready offline.  The previous hub theme introduced a
    # network dependency and also collapsed large text to 8px.
    theme = gr.themes.Base(
        primary_hue=gr.themes.colors.orange,
        neutral_hue=gr.themes.colors.slate,
        radius_size=gr.themes.sizes.radius_sm,
        spacing_size=gr.themes.sizes.spacing_sm,
        font=("Inter", "Segoe UI", "ui-sans-serif", "system-ui", "sans-serif"),
        font_mono=("IBM Plex Mono", "Cascadia Code", "Consolas", "monospace"),
    )

    # Create the image gallery from the new module
    app_image_browser = ui_image_gallery.create_image_gallery()
    app_llama_chat = ui_llama_chat.create_chat()
    app_settings = ui_settings.create_settings()

    main_tabs = gr.TabbedInterface(
        [shared.gradio_root, app_image_browser, app_llama_chat, app_settings],
        [t("Create"), t("Browse"), t("Chat"), t("Settings")],
        title=None,
        analytics_enabled=False,
    )

    shared.server_app, shared.local_url, shared.share_url = main_tabs.launch(
        inbrowser=inbrowser,
        server_name=args.listen,
        server_port=args.port,
        share=args.share,
        auth=(
            args.auth.split("/", 1)
            if isinstance(args.auth, str) and "/" in args.auth
            else None
        ),
        theme=theme,
        favicon_path=favicon_path,
        css=modules.html.css,
        js=modules.html.scripts,
        allowed_paths=["html", "/", path_manager.model_paths["temp_outputs_path"]]
        + settings.get("archive_folders", []),
        enable_monitoring=False,
        pwa=True,
        mcp_server=args.mcp,
        prevent_thread_lock=True,
    )

def update_clicked():
    return {
        run_button: gr.update(interactive=False, visible='hidden'),
        enhance_button: gr.update(interactive=False),
        stop_button: gr.update(interactive=True, visible=True),
        progress_html: gr.update(
            visible=True,
            value=modules.html.make_progress_html(0, "Please wait ..."),
        ),
        gallery: gr.update(visible=True),
        main_view: gr.update(visible=True, value="html/studio_welcome.png"),
        inpaint_view: gr.update(
            visible='hidden',
            interactive=True,
        ),
        hint_text: gr.update(visible=True, value=modules.hints.get_hint()),
    }


def update_preview(product):
    percentage, title, image = product
    return {
        run_button: gr.update(interactive=False, visible='hidden'),
        enhance_button: gr.update(interactive=False),
        stop_button: gr.update(interactive=True, visible=True),
        progress_html: gr.update(
            visible=True, value=modules.html.make_progress_html(percentage, title)
        ),
        main_view: (
            gr.update(visible=True, value=image) if image is not None else gr.update()
        ),
    }


def update_results(product):
    metadata = {"Data": "Preview Grid"}
    if len(product) > 0:
        with Image.open(product[0]) as im:
            if im.info.get("parameters"):
                metadata = im.info["parameters"]

    return {
        run_button: gr.update(interactive=True, visible=True),
        enhance_button: gr.update(interactive=True),
        stop_button: gr.update(interactive=False, visible='hidden'),
        progress_html: gr.update(visible='hidden'),
        main_view: gr.update(value=product[0]) if len(product) > 0 else gr.update(),
        inpaint_toggle: gr.update(value=False),
        gallery: gr.update(
            visible=True,
            selected_index=0,
            allow_preview=True,
            preview=True,
            value=product,
        ),
        metadata_json: gr.update(value=metadata),
    }

def _gallery_lora_name(lora_data):
    try:
        caption = lora_data[1]
    except Exception:
        return ""
    if not isinstance(caption, str) or " - " not in caption:
        return ""
    return caption.split(" - ", 1)[1]


def _is_flux2_model_name(model_name):
    """Return True for FLUX.2 checkpoints without confusing them with FLUX.1."""
    return is_flux2_model_name(model_name)


def _character_compatibility_text(model_name):
    if _is_flux2_model_name(model_name):
        compatibility = t(
            "FLUX.2 identity mode uses reference scoring only; FLUX.1 character LoRAs are disabled."
        )
    else:
        compatibility = t(
            "Character LoRA and reference scoring are available for this model family."
        )

    ready, status = identity_model_status(
        path_manager.model_paths,
        verify_hashes=True,
    )
    marker = "Ready:" if ready else "Unavailable:"
    return f"{compatibility}\n\n**{marker}** {status}"


def _studio_hardware_label():
    try:
        import torch

        if torch.cuda.is_available():
            name = torch.cuda.get_device_name(0)
            total_gb = torch.cuda.get_device_properties(0).total_memory / (1024 ** 3)
            return name, f"{total_gb:.0f} GB"
    except Exception:
        pass
    return "Local GPU", "VRAM"


def _studio_topbar_html():
    device_name, total_vram = _studio_hardware_label()
    return f"""
    <header class="studio-topbar" aria-label="RuinedFooocus runtime status">
      <div class="studio-brand"><strong>RuinedFooocus</strong><span>{version.version}</span></div>
      <div class="studio-runtime"><span>Local</span><span>{device_name}</span></div>
      <div class="studio-health"><span class="studio-ready">Ready</span><span>{total_vram} VRAM</span></div>
    </header>
    """


def _studio_engine_html(model_name, performance_name=None):
    model_label = str(model_name or "No model selected")
    if _is_flux2_model_name(model_label):
        performance_name = performance_name or settings.get("performance")
        try:
            perf = performance_settings.get_perf_options(performance_name)
        except (KeyError, TypeError):
            perf = performance_settings.get_perf_options(FLUX2_QUALITY_PRESET)
        steps = int(perf["custom_steps"])
        mode = (
            "Campaign fast"
            if performance_name == FLUX2_CAMPAIGN_PRESET
            else "Quality final"
        )
        details = (
            f"{mode} · NVFP4 Mixed · {steps} steps · Guidance {float(perf['cfg']):.1f} "
            f"· {str(perf['sampler_name']).title()} · Flux2 schedule"
        )
    else:
        details = "Local generation · model-aware sampling"
    return f"""
    <footer class="studio-engine" aria-label="Generation engine status">
      <span><strong>Engine</strong> {model_label}</span>
      <span>{details}</span>
      <span>Smart offload enabled</span>
    </footer>
    """


def _append_character_lora(gen_data):
    model = gen_data.get("character_lora_model", "None")
    if model in [None, "", "None"]:
        return

    loras = list(gen_data.get("loras") or [])
    active_names = [_gallery_lora_name(lora_data) for lora_data in loras]
    if model not in active_names:
        weight = float(gen_data.get("character_lora_weight", 0.65))
        loras.append(("", f"{weight} - {model}"))
    gen_data["loras"] = loras


def _apply_character_mode(gen_data):
    if not gen_data.get("character_mode", False):
        return gen_data

    # Existing char_af1 LoRAs were trained for FLUX.1 and cannot be attached
    # to FLUX.2.  Identity candidate scoring remains useful, so only the LoRA
    # application and its otherwise meaningless trigger token are skipped.
    if _is_flux2_model_name(gen_data.get("base_model_name")):
        gen_data["character_lora_skipped"] = True
    else:
        trigger = str(gen_data.get("character_trigger", "")).strip()
        prompt_text = str(gen_data.get("prompt", "") or "").strip()
        if trigger and trigger.casefold() not in prompt_text.casefold():
            gen_data["prompt"] = f"{trigger}, {prompt_text}".strip(", ")
        _append_character_lora(gen_data)

    if not gen_data.get("generate_forever", False):
        try:
            candidate_count = max(1, int(gen_data.get("character_candidate_count", 1)))
            gen_data["image_number"] = max(int(gen_data["image_number"]), candidate_count)
        except Exception:
            pass

    return gen_data


def _default_character_lora():
    lora_names = shared.models.get_names("loras")
    configured = settings.get("character_lora_model", "None")
    if configured in lora_names:
        return configured
    preferred_tokens = ("char_af1", "v2", "openai")
    for name in lora_names:
        folded = name.casefold()
        if all(token in folded for token in preferred_tokens):
            return name
    for name in lora_names:
        if "char_af1" in name.casefold():
            return name
    return "None"


def append_work(gen_data):
    tmp_data = gen_data.copy()
    if tmp_data["obp_assume_direct_control"]:
        prompts = []
        prompts.append("")
    else:
        prompts = get_promptlist(tmp_data)
    idx = 0

    tmp_data["image_total"] = len(prompts) * tmp_data["image_number"]
    tmp_data["task_type"] = "process"
    if len(prompts) == 1:
        tmp_data["prompt"] = prompts[0]
    else:
        tmp_data["prompt"] = prompts

    task_id = worker.add_task(tmp_data.copy())
    return task_id


def generate_clicked(*args):
    global status

    yield update_clicked()
    gen_data = {}
    for key, val in zip(state["ctrls_name"], args):
        gen_data[key] = val

    gen_data["generate_forever"] = int(gen_data["image_number"]) == 0

    # Check for preset image
    if gen_data['preset_selection']:
        try:
            image = Image.open(gen_data['preset_selection'])
            info = image.info
            params = info.get("parameters", "")
            preset_data = json.loads(params)

            if preset_data["software"] == "RuinedFooocus":
                gen_data["steps"] = preset_data["steps"]
                gen_data["width"] = preset_data["width"]
                gen_data["height"] = preset_data["height"]
                gen_data["cfg"] = preset_data["cfg"]
                gen_data["sampler_name"] = preset_data["sampler_name"]
                gen_data["scheduler"] = preset_data["scheduler"]
                gen_data["clip_skip"] = preset_data["clip_skip"]
                gen_data["base_model_name"] = preset_data["base_model_name"]
                gen_data["base_model_hash"] = preset_data.get("base_model_hash", None)
                gen_data["loras"] = preset_data["loras"]
        except Exception as e:
            print(f"WARNING: Failed using preset: {e}")
            traceback.print_exc()
            pass

    gen_data = _apply_character_mode(gen_data)

    task_id = append_work(gen_data)

    shared.state["interrupted"] = False
    finished = False

    while not finished:
        flag, product = worker.task_result(task_id)

        if flag == "preview":
            yield update_preview(product)

        elif flag == "results":
            yield update_results(product)
            finished = True
        time.sleep(0.1)

    shared.state["interrupted"] = False


settings = settings.default_settings

metadata_json = gr.Json()

shared.wildcards = get_wildcard_files()

shared.gradio_root = gr.Blocks(
    title=f"RuinedFooocus {version.version}",
    fill_height=True,
    fill_width=True,
    elem_id="rf-app-shell",
)

with shared.gradio_root as block:
    block.load()
    gr.HTML(value=_studio_topbar_html(), elem_id="rf-topbar")
    engine_status = gr.HTML(
        value=_studio_engine_html(
            settings.get("base_model"),
            settings.get("performance"),
        ),
        elem_id="rf-statusbar",
    )
    run_event = gr.Number(visible='hidden', value=0)
    add_ctrl("run_event", run_event)

    def get_cfg_timestamp():
        return shared.state["last_config"]
    cfg_timestamp = gr.Textbox(visible='hidden', value=get_cfg_timestamp())
    cfg_timer = gr.Timer(value=5)
    cfg_timer.tick(fn=get_cfg_timestamp, api_visibility='undocumented', outputs=[cfg_timestamp])

    with gr.Row(elem_id="rf-workspace"):
        with gr.Column(scale=5, elem_id="rf-canvas-column"):
            main_view = gr.Image(
                elem_id="main_view",
                elem_classes=["rf-panel", "rf-preview-card"],
                value="html/studio_welcome.png",
                height=600,
                type="filepath",
                visible=True,
                buttons=['download', 'share', 'fullscreen'],
                show_label=False,
                container=False,
            )
            add_ctrl("main_view", main_view)
            inpaint_view = gr.ImageEditor(
                elem_id="rf-inpaint-editor",
                elem_classes=["rf-panel", "rf-preview-card"],
                height=600,
                type="numpy",
                visible='hidden',
                show_label=False,
                buttons=['download', 'share', 'fullscreen'],
                layers=False,
                interactive=True,
                transforms=(),
                brush=gr.Brush(colors=["#000000"], color_mode="fixed"),
            )
            add_ctrl("inpaint_view", inpaint_view)

            progress_html = gr.HTML(
                value=modules.html.make_progress_html(32, "Progress 32%"),
                visible='hidden',
                padding=False,
                elem_id="progress-bar",
                elem_classes="progress-bar",
            )

            gallery = gr.Gallery(
                elem_id="rf-result-strip",
                elem_classes=["rf-panel"],
                label=None,
                show_label=False,
                object_fit="scale-down",
                height=94,
                allow_preview=False,
                preview=False,
                interactive=False,
                visible=True,
                buttons=['download', 'share', 'fullscreen'],
                value=["html/studio_welcome.png"],
            )

            @gallery.select(
                api_visibility='undocumented',
                inputs=[gallery],
                outputs=[main_view, metadata_json],
                show_progress="hidden",
            )
            def gallery_change(files, sd: gr.SelectData):
                name = sd.value["image"]["path"]
                with Image.open(name) as im:
                    if im.info.get("parameters"):
                        metadata = im.info["parameters"]
                    else:
                        metadata = {"Data": "Preview Grid"}
                return {
                    main_view: gr.update(value=name),
                    metadata_json: gr.update(value=metadata),
                }

            with gr.Group(
                elem_id="rf-composer",
                elem_classes=["rf-panel", "rf-composer"],
            ):
                with gr.Row(elem_classes=["rf-composer-heading"]):
                    gr.Markdown("**Prompt** &nbsp; <span class='rf-status-chip'>Editable</span>")
                    enhance_button = gr.Button(
                        value=t("Enhance Prompt"),
                        variant="secondary",
                        size="sm",
                        elem_id="rf-enhance-prompt",
                    )
                enhance_status = gr.Markdown(
                    value=t("Optional local enhancement is off until requested."),
                    elem_classes=["rf-muted", "rf-enhance-status"],
                )
                with gr.Row(elem_classes=["rf-prompt-row"]):
                    with gr.Column(scale=5):
                        with gr.Group(elem_classes=["rf-field"]), gr.Row():
                            prompt = gr.Textbox(
                                show_label=False,
                                placeholder=t("Type prompt here."),
                                container=False,
                                autofocus=True,
                                elem_id="rf-prompt-input",
                                elem_classes=["rf-prompt-input"],
                                lines=3,
                                value=settings["prompt"],
                                scale=5,
                            )
                            add_ctrl("prompt", prompt)

                    with gr.Column(scale=1, min_width=180, elem_id="rf-action-group"):
                        run_button = gr.Button(
                            value=t("Generate"),
                            elem_id="generate",
                            variant="primary",
                        )
                        stop_button = gr.Button(
                            value=t("Stop"),
                            elem_id="rf-stop",
                            variant="stop",
                            interactive=False,
                            visible='hidden',
                        )

                initial_flux2 = _is_flux2_model_name(settings.get("base_model"))
                initial_identity_ready, _ = identity_model_status(
                    path_manager.model_paths,
                    verify_hashes=True,
                )
                with gr.Row(elem_id="rf-negative-row"):
                    negative_prompt = gr.Textbox(
                        label=t("Negative Prompt"),
                        show_label=True,
                        placeholder=(
                            t("Ignored for FLUX.2 models")
                            if initial_flux2
                            else t("Describe what to avoid.")
                        ),
                        value="" if initial_flux2 else settings["negative_prompt"],
                        interactive=not initial_flux2,
                        elem_classes=["rf-field", "rf-negative-prompt"],
                    )
                    add_ctrl("negative", negative_prompt)

                def enhance_prompt_clicked(prompt_text):
                    source = str(prompt_text or "").strip()
                    if not source:
                        return gr.update(), t("Enter a prompt before enhancing it.")
                    try:
                        from modules.llama_pipeline import run_llama
                        from modules.prompt_enhancement import constrain_prompt_enhancement

                        request = (
                            "system: Rewrite the user's image prompt for FLUX.2 Dev. "
                            "Begin with the original prompt reproduced verbatim. After it, append at "
                            "most one short comma-separated clause containing only useful camera, "
                            "lighting, texture, color, or composition terms. Never delete, reorder, "
                            "paraphrase, or contradict the original. Never introduce quotations, "
                            "names, captions, written text, objects, subjects, actions, or "
                            "relationships. Return only the prompt, with no commentary.\n\n"
                            + source
                        )
                        with model_operation_lock:
                            candidate = str(run_llama(None, request) or "").strip()
                        if not candidate or candidate.startswith("Error:"):
                            return gr.update(), t("Local enhancement was unavailable; the prompt was unchanged.")
                        enhanced, constrained = constrain_prompt_enhancement(source, candidate)
                        status = (
                            "The local rewrite was constrained to protect your subjects and counts. "
                            "The safe result is editable, and the LLM was unloaded afterward."
                            if constrained
                            else "Enhanced locally and left editable. The LLM was unloaded afterward."
                        )
                        return gr.update(value=enhanced), t(status)
                    except Exception as exc:
                        print(f"Prompt enhancement failed: {exc}")
                        return gr.update(), t("Local enhancement failed; the prompt was unchanged.")

                enhance_button.click(
                    fn=enhance_prompt_clicked,
                    api_visibility='undocumented',
                    inputs=[prompt],
                    outputs=[prompt, enhance_status],
                )

                with gr.Row(elem_classes=["rf-composer-tools"]):
                    spellcheck = gr.Dropdown(
                        label="Wildcards",
                        visible='hidden',
                        choices=[],
                        value="",
                        scale=1,
                    )

                    @prompt.input(api_visibility='undocumented', inputs=prompt, outputs=spellcheck)
                    def checkforwildcards(text):
                        test = find_unclosed_markers(text)
                        if test is not None:
                            filtered = [s for s in shared.wildcards if test in s]
                            filtered.append(" ")
                            return {
                                spellcheck: gr.update(
                                    interactive=True,
                                    visible=True,
                                    choices=filtered,
                                    value=" ",
                                )
                            }
                        else:
                            return {
                                spellcheck: gr.update(interactive=False, visible='hidden')
                            }

                    @spellcheck.select(api_visibility='undocumented', inputs=[prompt, spellcheck], outputs=prompt)
                    def select_spellcheck(text, selection):
                        last_idx = text.rindex("__")
                        newtext = f"{text[:last_idx]}__{selection}__"
                        return {prompt: gr.update(value=newtext)}


                    @main_view.upload(
                        api_visibility='undocumented',
                        inputs=[main_view, prompt],
                        outputs=[prompt, gallery]
                    )
                    def load_images_handler(file, prompt):
                        image = Image.open(file)
                        params = look(image, prompt, gr)
                        return params, [file]

        with gr.Column(scale=2, elem_id="rf-inspector") as right_col:
            with gr.Tab(label=t("Compose"), elem_id="rf-compose-tab"):
                preset_accordion = gr.Accordion(
                    label="Preset:",
                    open=False,
                )
                with preset_accordion:
                    with gr.Group(), gr.Column():
                        preset_image = gr.Image(
                            placeholder="Select or drop preset image here",
                            show_label=False,
                            type="filepath",
                            interactive=True,
                            sources=['upload'],
                        )
                        preset_gallery = gr.Gallery(
                            show_label=False,
                            height="auto",
                            allow_preview=False,
                            preview=False,
                            columns=[2],
                            rows=[3],
                            object_fit="contain",
                            visible=True,
                            buttons=['download', 'share', 'fullscreen'],
                            min_width=60,
                            selected_index=None,
                            value=path_manager.get_presets(),
                        )
                preset_selection = gr.Text(
                    value=None,
                    visible='hidden',
                )
                add_ctrl("preset_selection", preset_selection)

                performance_selection = gr.Dropdown(
                    label=t("Performance"),
                    choices=list(performance_settings.performance_options.keys())
                    + [performance_settings.CUSTOM_PERFORMANCE],
                    value=settings["performance"],
                )
                add_ctrl("performance_selection", performance_selection, True)
                campaign_reduction = round(
                    100 * sampling_step_reduction(
                        performance_settings.get_perf_options(
                            FLUX2_CAMPAIGN_PRESET
                        )["custom_steps"],
                        performance_settings.get_perf_options(
                            FLUX2_QUALITY_PRESET
                        )["custom_steps"],
                    )
                )
                gr.Markdown(
                    value=t(
                        f"**Campaign fast** keeps the full FLUX.2 model and social-ready resolution "
                        f"while using {campaign_reduction}% fewer sampling steps. Switch to "
                        f"**{FLUX2_QUALITY_PRESET}** for selected final artwork."
                    ),
                    elem_classes=["rf-muted"],
                )
                perf_name = gr.Textbox(
                    show_label=False,
                    placeholder=t("Name"),
                    interactive=True,
                    visible='hidden',
                )
                perf_save = gr.Button(
                    value=t("Save"),
                    visible='hidden',
                )
                custom_default_values = performance_settings.get_perf_options(
                    settings["performance"]
                )
                show_flux2_tuning = settings["performance"] in {
                    FLUX2_CAMPAIGN_PRESET,
                    FLUX2_QUALITY_PRESET,
                }
                custom_steps = gr.Slider(
                    label=t("Custom Steps"),
                    minimum=1,
                    maximum=200,
                    step=1,
                    value=custom_default_values["custom_steps"],
                    visible=True if show_flux2_tuning else 'hidden',
                )
                add_ctrl("custom_steps", custom_steps)

                cfg = gr.Slider(
                    label=t("CFG"),
                    minimum=0.0,
                    maximum=20.0,
                    step=0.1,
                    value=custom_default_values["cfg"],
                    visible=True if show_flux2_tuning else 'hidden',
                )
                add_ctrl("cfg", cfg)
                sampler_name = gr.Dropdown(
                    label=t("Sampler"),
                    choices=sorted(KSampler.SAMPLERS),
                    value=custom_default_values["sampler_name"],
                    visible=True if show_flux2_tuning else 'hidden',
                )
                add_ctrl("sampler_name", sampler_name)
                scheduler = gr.Dropdown(
                    label=(
                        t("Scheduler (Flux2 adaptive; normal fallback)")
                        if show_flux2_tuning
                        else t("Scheduler")
                    ),
                    choices=sorted(KSampler.SCHEDULERS),
                    value=custom_default_values["scheduler"],
                    visible=True if show_flux2_tuning else 'hidden',
                    interactive=not show_flux2_tuning,
                )
                add_ctrl("scheduler", scheduler)

                clip_skip = gr.Slider(
                    label=t("Clip Skip"),
                    minimum=1,
                    maximum=5,
                    step=1,
                    value=1,
                    visible=True if show_flux2_tuning else 'hidden',
                )

                add_ctrl("clip_skip", clip_skip)

                performance_outputs = [
                    perf_name,
                    perf_save,
                    cfg,
                    sampler_name,
                    scheduler,
                    clip_skip,
                    custom_steps,
                ]

                @perf_save.click(
                    api_visibility='undocumented',
                    inputs=performance_outputs,
                    outputs=[performance_selection],
                )
                def performance_save(
                    perf_name,
                    perf_save,
                    cfg,
                    sampler_name,
                    scheduler,
                    clip_skip,
                    custom_steps,
                ):
                    if perf_name != "":
                        perf_options = performance_settings.load_performance()
                        opts = {
                            "custom_steps": custom_steps,
                            "cfg": cfg,
                            "sampler_name": sampler_name,
                            "scheduler": scheduler,
                            "clip_skip": clip_skip,
                        }
                        perf_options[perf_name] = opts
                        performance_settings.save_performance(perf_options)
                        choices = list(perf_options.keys()) + [
                            performance_settings.CUSTOM_PERFORMANCE
                        ]
                        return gr.update(choices=choices, value=perf_name)
                    else:
                        return gr.update()

                with gr.Group():
                    aspect_ratios_selection = gr.Dropdown(
                        label=t("Aspect Ratios (width x height)"),
                        choices=list(resolution_settings.aspect_ratios.keys())
                        + [resolution_settings.CUSTOM_RESOLUTION],
                        value=settings["resolution"],
                    )
                    add_ctrl("aspect_ratios_selection", aspect_ratios_selection, True)
                    ratio_name = gr.Textbox(
                        show_label=False,
                        placeholder=t("Name"),
                        interactive=True,
                        visible='hidden',
                    )
                    default_resolution = resolution_settings.get_aspect_ratios(
                        settings["resolution"]
                    )
                    custom_width = gr.Slider(
                        label=t("Width"),
                        minimum=256,
                        maximum=4096,
                        step=2,
                        visible='hidden',
                        value=default_resolution[0],
                    )
                    add_ctrl("custom_width", custom_width)
                    custom_height = gr.Slider(
                        label=t("Height"),
                        minimum=256,
                        maximum=4096,
                        step=2,
                        visible='hidden',
                        value=default_resolution[1],
                    )
                    add_ctrl("custom_height", custom_height)
                    ratio_save = gr.Button(
                        value=t("Save"),
                        visible='hidden',
                    )

                    @ratio_save.click(
                        api_visibility='undocumented',
                        inputs=[ratio_name, custom_width, custom_height],
                        outputs=[aspect_ratios_selection],
                    )
                    def ratio_save_click(ratio_name, custom_width, custom_height):
                        if ratio_name != "":
                            ratio_options = resolution_settings.load_resolutions()
                            ratio_options[ratio_name] = (custom_width, custom_height)
                            resolution_settings.save_resolutions(ratio_options)
                            choices = list(resolution_settings.aspect_ratios.keys()) + [
                                resolution_settings.CUSTOM_RESOLUTION
                            ]
                            new_ratio_name = (
                                f"{custom_width}x{custom_height} ({ratio_name})"
                            )
                            return gr.update(choices=choices, value=new_ratio_name)
                        else:
                            return gr.update()

                    style_button = gr.Button(value=t("Apply style to prompt"), size="sm")
                    style_selection = gr.Dropdown(
                        label=t("Style Selection"),
                        multiselect=True,
                        container=True,
                        choices=list(load_styles().keys()),
                        buttons=[style_button],
                        value=list(
                            set(settings["style"]) &
                            set(load_styles().keys())
                        ),
                    )
                    add_ctrl("style_selection", style_selection)
                image_number = gr.Slider(
                    label=t("Image Number"),
                    minimum=0,
                    maximum=settings.get("image_number_max", 50),
                    step=1,
                    value=settings.get("image_number", 1),
                )
                add_ctrl("image_number", image_number, configurable=True)
                auto_negative_prompt = gr.Checkbox(
                    label=t("Auto Negative Prompt"),
                    show_label=True,
                    value=False if initial_flux2 else settings["auto_negative_prompt"],
                    interactive=not initial_flux2,
                )
                add_ctrl("auto_negative", auto_negative_prompt)
                seed_random = gr.Checkbox(
                    label=t("Random Seed"), value=settings["seed_random"]
                )
                image_seed = gr.Number(
                    label=t("Seed"),
                    value=settings["seed"],
                    precision=0,
                    visible='hidden' if settings["seed_random"] else True,
                )
                add_ctrl("seed", image_seed)

                @style_button.click(
                    api_visibility='undocumented',
                    inputs=[prompt, negative_prompt, style_selection],
                    outputs=[prompt, negative_prompt, style_selection],
                )
                def send_to_prompt(prompt_text, negative_text, style_inputs):
                    prompt_style, negative_style = apply_style(
                        style_inputs, prompt_text, negative_text, ""
                    )
                    return prompt_style, negative_style, []

                @seed_random.change(
                    api_visibility='undocumented',
                    inputs=[seed_random],
                    outputs=[image_seed]
                )
                def random_checked(r):
                    return gr.update(visible='hidden' if r else True) 

                def refresh_seed(r, s):
                    if r:
                        return -1
                    else:
                        return s

            model_tab = gr.Tab(
                label=t("Model"),
                visible=True,
                elem_id="rf-model-tab",
            )
            with model_tab:
                with gr.Tab(label=t("Model")):
                    model_current = gr.HTML(
                        value=f"{settings['base_model']}",
                    )
                    with gr.Group():
                        modelfilter = gr.Textbox(
                            placeholder=t("Model name"),
                            value="",
                            show_label=False,
                            container=False,
                        )
                        model_gallery = gr.Gallery(
                            label=f"SDXL model: {settings['base_model']}",
                            show_label=False,
                            height="auto",
                            allow_preview=False,
                            preview=False,
                            columns=[2],
                            rows=[3],
                            object_fit="contain",
                            visible=True,
                            buttons=None,
                            min_width=60,
                            value=list(
                                map(
                                    lambda x: (get_checkpoint_thumbnail(x), x),
                                    shared.models.get_names("checkpoints"),
                                )
                            ),
                        )

                    base_model = gr.Text(
                        visible='hidden',
                        value=settings["base_model"],
                    )
                    add_ctrl("base_model_name", base_model)

                    @modelfilter.input(
                        api_visibility='undocumented',
                        inputs=modelfilter,
                        outputs=[model_gallery]
                    )
                    @modelfilter.submit(
                        api_visibility='undocumented',
                        inputs=modelfilter,
                        outputs=[model_gallery]
                    )
                    def update_model_filter(filtered):
                        filtered_filenames = filter(
                            lambda filename: filtered.lower() in filename.lower(),
                            shared.models.get_names("checkpoints"),
                        )
                        newlist = list(
                            map(
                                lambda x: (get_checkpoint_thumbnail(x), x),
                                filtered_filenames,
                            )
                        )
                        return gr.update(value=newlist)

                    def update_model_select(evt: gr.SelectData):
                        model_name = f"{evt.value['caption']}"
                        model = shared.models.get_models_by_path(
                            "checkpoints",
                            model_name
                        )
                        model_base = shared.models.get_model_base(model)

                        txt = f"{evt.value['caption']}<br>{t('Model type')}: {model_base}"

                        return {
                            model_current: gr.update(value=txt),
                            base_model: gr.update(value=model_name),
                            negative_prompt: gr.update(
                                interactive=not _is_flux2_model_name(model_name),
                                value="" if _is_flux2_model_name(model_name) else settings["negative_prompt"],
                                placeholder=(
                                    t("Ignored for FLUX.2 models")
                                    if _is_flux2_model_name(model_name)
                                    else t("Describe what to avoid.")
                                ),
                            ),
                            auto_negative_prompt: gr.update(
                                interactive=not _is_flux2_model_name(model_name),
                                value=(
                                    False
                                    if _is_flux2_model_name(model_name)
                                    else settings["auto_negative_prompt"]
                                ),
                            ),
                            engine_status: gr.update(
                                value=_studio_engine_html(
                                    model_name,
                                    settings.get("performance"),
                                )
                            ),
                        }

                    model_gallery.select(
                        fn=update_model_select,
                        api_visibility='undocumented',
                        outputs=[
                            model_current,
                            base_model,
                            negative_prompt,
                            auto_negative_prompt,
                            engine_status,
                        ]
                    )

                with gr.Tab(label="LoRAs"):
                    with gr.Group(visible=False) as lora_add:
                        lorafilter = gr.Textbox(
                            placeholder=t("Search LoRA"),
                            value="",
                            show_label=False,
                            container=False,
                        )
                        lora_gallery = gr.Gallery(
                            label=None,
                            show_label=False,
                            height="auto",
                            allow_preview=False,
                            preview=False,
                            interactive=False,
                            selected_index=None,
                            columns=[2],
                            rows=[3],
                            object_fit="contain",
                            buttons=None,
                            min_width=60,
                            value=list(
                                map(
                                    lambda x: (get_lora_thumbnail(x), x),
                                    shared.models.get_names("loras"),
                                )
                            ),
                        )
                        lora_cancel_btn = gr.Button(
                            value="cancel",
                            scale=1,
                        )

                    default_active = []
                    for i in range(1, 6):
                        m = settings.get(f"lora_{i}_model", "None")
                        w = settings.get(f"lora_{i}_weight", 0.0)
                        if m != "" and m != "None":
                            default_active.append((get_lora_thumbnail(m), f"{w} - {m}"))

                    with gr.Group(visible=True) as lora_active:
                        with gr.Row():
                            lora_weight_slider = gr.Slider(
                                label=t("Weight"),
                                show_label=True,
                                minimum=settings.get("lora_min", 0),
                                maximum=settings.get("lora_max", 2),
                                step=0.05,
                                value=1.0,
                                interactive=True,
                            )
                        lora_active_gallery = gr.Gallery(
                            label=None,
                            show_label=False,
                            height="auto",
                            allow_preview=False,
                            preview=False,
                            interactive=False,
                            columns=[2],
                            rows=[3],
                            object_fit="contain",
                            visible=True,
                            buttons=None,
                            min_width=60,
                            value=default_active,
                        )
                        add_ctrl("loras", lora_active_gallery)

                        with gr.Group(), gr.Row():
                            lora_add_btn = gr.Button(
                                value="+",
                                scale=1,
                            )

                            lora_del_btn = gr.Button(
                                value="-",
                                scale=1,
                            )

                        lora_keywords = gr.Textbox(
                            label=t("LoRA Trigger Words"), interactive=False
                        )
                        add_ctrl("lora_keywords", lora_keywords)

                def gallery_toggle():
                    result = [
                        gr.update(visible=True),
                        gr.update(visible=False),
                    ]
                    return result

                # LoRA
                @lorafilter.input(
                    api_visibility='undocumented',
                    inputs=[lorafilter, lora_active_gallery],
                    outputs=[lora_gallery]
                )
                @lorafilter.submit(
                    api_visibility='undocumented',
                    inputs=[lorafilter, lora_active_gallery],
                    outputs=[lora_gallery]
                )
                def update_lora_filter(lorafilter, lora_active_gallery):
                    if lora_active_gallery:
                        active = list(
                            map(lambda x: x[1].split(" - ", 1)[1], lora_active_gallery)
                        )
                    else:
                        active = []
                    filtered_filenames = [
                        x
                        for x in map(
                            lambda x: (get_lora_thumbnail(x), x),
                            filter(
                                lambda filename: lorafilter.lower() in filename.lower(),
                                shared.models.get_names("loras"),
                            ),
                        )
                        if x[1] not in active
                    ]
                    # Sorry for this. It is supposed to show all LoRAs matching the filter and is not currently used.

                    return gr.update(value=filtered_filenames)

                lora_active_selected = None

                def lora_select(gallery, lorafilter, evt: gr.SelectData):
                    global lora_active_selected

                    w = 1.0

                    keywords = ""
                    active = []
                    if gallery is not None:
                        for lora_data in gallery:
                            w, l = lora_data[1].split(" - ", 1)
                            keywords = f"{keywords}, {load_keywords(l)} "
                            active.append(l)
                    else:
                        gallery = []
                    keywords = f"{keywords}, {load_keywords(evt.value['caption'])} "
                    gallery.append(
                        (
                            get_lora_thumbnail(evt.value["caption"]),
                            f"{w} - {evt.value['caption']}",
                        )
                    )
                    lora_active_selected = len(gallery) - 1
                    active.append(f"{evt.value['caption']}")

                    return {
                        lora_add: gr.update(visible=False),
                        lora_gallery: gr.update(),
                        lora_active: gr.update(visible=True),
                        lora_active_gallery: gr.update(
                            value=gallery,
                            selected_index=lora_active_selected,
                        ),
                        lora_keywords: gr.update(value=keywords),
                    }

                def lora_active_select(gallery, evt: gr.SelectData):
                    global lora_active_selected
                    lora_active_selected = evt.index
                    return {
                        lora_active: gr.update(),
                        lora_active_gallery: gr.update(),
                        lora_weight_slider: gr.update(
                            value=float(evt.value["caption"].split(" - ", 1)[0])
                        ),
                    }

                def lora_delete(gallery, lorafilter):
                    global lora_active_selected
                    if gallery == None or len(gallery) == 0:
                        return {
                            lora_gallery: gr.update(),
                            lora_active_gallery: gr.update(),
                            lora_keywords: gr.update(),
                        }
                    if lora_active_selected is not None and lora_active_selected < len(
                        gallery
                    ):
                        del gallery[lora_active_selected]
                    if lora_active_selected is not None:
                        lora_active_selected = min(
                            lora_active_selected, len(gallery) - 1
                        )
                    else:
                        lora_active_selected = len(gallery) - 1
                    keywords = ""
                    active = []
                    active_names = []
                    for lora_data in gallery:
                        w, l = lora_data[1].split(" - ", 1)
                        active.append(lora_data)
                        active_names.append(l)
                        keywords = f"{keywords}, {load_keywords(l)} "

                    loras = list(
                        filter(
                            lambda filename: lorafilter.lower() in filename.lower(),
                            shared.models.get_names("loras"),
                        )
                    )
                    if len(loras) == 0:
                        loras = shared.models.get_names("loras")

                    inactive = [
                        x
                        for x in map(lambda x: (get_lora_thumbnail(x), x), loras)
                        if x[1] not in active_names
                    ]
                    return {
                        lora_gallery: gr.update(
                            value=inactive,
                            selected_index=None,
                        ),
                        lora_active_gallery: gr.update(
                            value=active,
                            selected_index=lora_active_selected,
                        ),
                        lora_keywords: gr.update(value=keywords),
                    }

                def lora_weight_slider_update(gallery, w):
                    global lora_active_selected
                    if lora_active_selected is None:
                        return {lora_active_gallery: gr.update()}

                    loras = []
                    for lora_data in gallery:
                        loras.append((lora_data[0], lora_data[1]))
                    l = gallery[lora_active_selected][1].split(" - ")[1]
                    loras[lora_active_selected] = (get_lora_thumbnail(l), f"{w} - {l}")

                    return {
                        lora_active_gallery: gr.update(value=loras),
                    }

                lora_weight_slider.release(
                    fn=lora_weight_slider_update,
                    api_visibility='undocumented',
                    inputs=[lora_active_gallery, lora_weight_slider],
                    outputs=[lora_active_gallery],
                )
                lora_add_btn.click(
                    fn=gallery_toggle,
                    api_visibility='undocumented',
                    outputs=[lora_add, lora_active],
                )
                lora_cancel_btn.click(
                    fn=gallery_toggle,
                    api_visibility='undocumented',
                    outputs=[lora_active, lora_add],
                )
                lora_del_btn.click(
                    fn=lora_delete,
                    api_visibility='undocumented',
                    inputs=[lora_active_gallery, lorafilter],
                    outputs=[lora_gallery, lora_active_gallery, lora_keywords],
                )
                lora_gallery.select(
                    fn=lora_select,
                    api_visibility='undocumented',
                    inputs=[lora_active_gallery, lorafilter],
                    outputs=[
                        lora_add,
                        lora_gallery,
                        lora_active,
                        lora_active_gallery,
                        lora_keywords,
                    ],
                )
                lora_active_gallery.select(
                    fn=lora_active_select,
                    api_visibility='undocumented',
                    inputs=[lora_active_gallery],
                    outputs=[lora_active, lora_active_gallery, lora_weight_slider],
                )

                with gr.Tab(label=t("Character"), elem_id="rf-character-tab"):
                    character_compatibility = gr.Markdown(
                        value=_character_compatibility_text(settings.get("base_model")),
                        elem_classes=["rf-muted", "rf-compatibility-note"],
                    )
                    character_mode = gr.Checkbox(
                        label=t("Character Mode"),
                        value=False,
                        interactive=(initial_identity_ready or not initial_flux2),
                    )
                    add_ctrl("character_mode", character_mode)
                    character_trigger = gr.Textbox(
                        label=t("Trigger Token"),
                        value="" if initial_flux2 else settings.get("character_trigger", "char_af1"),
                        placeholder=(
                            t("Not used by FLUX.2")
                            if initial_flux2
                            else "char_af1"
                        ),
                        interactive=not initial_flux2,
                    )
                    add_ctrl("character_trigger", character_trigger)
                    character_lora_model = gr.Dropdown(
                        label=t("Character LoRA"),
                        choices=["None"] + shared.models.get_names("loras"),
                        value="None" if initial_flux2 else _default_character_lora(),
                        interactive=not initial_flux2,
                    )
                    add_ctrl("character_lora_model", character_lora_model)
                    character_lora_weight = gr.Slider(
                        label=t("LoRA Strength"),
                        minimum=0.0,
                        maximum=2.0,
                        step=0.05,
                        value=settings.get("character_lora_weight", 0.65),
                        interactive=not initial_flux2,
                    )
                    add_ctrl("character_lora_weight", character_lora_weight)
                    character_candidate_count = gr.Slider(
                        label=t("Candidates"),
                        minimum=1,
                        maximum=12,
                        step=1,
                        value=settings.get("character_candidate_count", 4),
                        interactive=(initial_identity_ready or not initial_flux2),
                    )
                    add_ctrl("character_candidate_count", character_candidate_count)
                    character_keep_best = gr.Checkbox(
                        label=t("Keep Best Identity Match"),
                        value=(
                            settings.get("character_keep_best", True)
                            if initial_identity_ready
                            else False
                        ),
                        interactive=initial_identity_ready,
                    )
                    add_ctrl("character_keep_best", character_keep_best)
                    character_reference_image = gr.Image(
                        label=t("Reference Image"),
                        type="pil",
                        interactive=initial_identity_ready,
                    )
                    add_ctrl("character_reference_image", character_reference_image)

                    def update_character_model_select(evt: gr.SelectData):
                        model_name = f"{evt.value['caption']}"
                        flux2_selected = _is_flux2_model_name(model_name)
                        identity_ready, _ = identity_model_status(
                            path_manager.model_paths,
                            verify_hashes=True,
                        )
                        return {
                            character_mode: gr.update(
                                interactive=(identity_ready or not flux2_selected),
                            ),
                            character_trigger: gr.update(
                                interactive=not flux2_selected,
                                value=(
                                    ""
                                    if flux2_selected
                                    else settings.get("character_trigger", "char_af1")
                                ),
                                placeholder=(
                                    t("Not used by FLUX.2")
                                    if flux2_selected
                                    else "char_af1"
                                ),
                            ),
                            character_lora_model: gr.update(
                                interactive=not flux2_selected,
                                value="None" if flux2_selected else _default_character_lora(),
                            ),
                            character_lora_weight: gr.update(
                                interactive=not flux2_selected,
                            ),
                            character_candidate_count: gr.update(
                                interactive=(identity_ready or not flux2_selected),
                            ),
                            character_keep_best: gr.update(
                                interactive=identity_ready,
                                value=(
                                    settings.get("character_keep_best", True)
                                    if identity_ready
                                    else False
                                ),
                            ),
                            character_reference_image: gr.update(
                                interactive=identity_ready,
                            ),
                            character_compatibility: gr.update(
                                value=_character_compatibility_text(model_name)
                            ),
                        }

                    model_gallery.select(
                        fn=update_character_model_select,
                        api_visibility='undocumented',
                        outputs=[
                            character_mode,
                            character_trigger,
                            character_lora_model,
                            character_lora_weight,
                            character_candidate_count,
                            character_keep_best,
                            character_reference_image,
                            character_compatibility,
                        ],
                    )

                with gr.Row():
                    model_refresh = gr.Button(
                        value=t("Refresh model files"),
                        variant="secondary",
                        elem_classes="refresh_button",
                    )

            @model_refresh.click(
                api_visibility='undocumented',
                inputs=[lora_active_gallery, base_model],
                outputs=[
                    modelfilter,
                    model_gallery,
                    lorafilter,
                    lora_gallery,
                    character_trigger,
                    character_lora_model,
                    character_lora_weight,
                    character_mode,
                    character_candidate_count,
                    character_keep_best,
                    character_reference_image,
                    character_compatibility,
                    style_selection,
                    preset_gallery,
                ],
            )
            def model_refresh_clicked(lora_active_gallery, selected_model):
                global civit_checkpoints, civit_loras, lora_active_selected
                lora_active_selected=None
                shared.models.update_all_models()
                flux2_selected = _is_flux2_model_name(selected_model)
                identity_ready, _ = identity_model_status(
                    path_manager.model_paths,
                    verify_hashes=True,
                )

                results = {
                    modelfilter: gr.update(value=""),
                    model_gallery: update_model_filter(""),
                    lorafilter: gr.update(value=""),
                    lora_gallery: update_lora_filter("", lora_active_gallery),
                    character_trigger: gr.update(
                        interactive=not flux2_selected,
                        value=(
                            ""
                            if flux2_selected
                            else settings.get("character_trigger", "char_af1")
                        ),
                        placeholder=(
                            t("Not used by FLUX.2")
                            if flux2_selected
                            else "char_af1"
                        ),
                    ),
                    character_lora_model: gr.update(
                        choices=["None"] + shared.models.get_names("loras"),
                        value="None" if flux2_selected else _default_character_lora(),
                        interactive=not flux2_selected,
                    ),
                    character_lora_weight: gr.update(
                        interactive=not flux2_selected,
                    ),
                    character_mode: gr.update(
                        interactive=(identity_ready or not flux2_selected),
                    ),
                    character_candidate_count: gr.update(
                        interactive=(identity_ready or not flux2_selected),
                    ),
                    character_keep_best: gr.update(
                        interactive=identity_ready,
                        value=(
                            settings.get("character_keep_best", True)
                            if identity_ready
                            else False
                        ),
                    ),
                    character_reference_image: gr.update(
                        interactive=identity_ready,
                    ),
                    character_compatibility: gr.update(
                        value=_character_compatibility_text(selected_model)
                    ),
                    style_selection: gr.update(choices=list(load_styles().keys())),
                    preset_gallery: gr.update(value=path_manager.get_presets()),
                }

                return results

            ui_onebutton.ui_onebutton(prompt, run_event)

            inpaint_toggle = ui_controlnet.add_controlnet_tab(
                main_view, inpaint_view, prompt, image_number, run_event
            )

            with gr.Tab(label=t("System"), elem_id="rf-system-tab"):
                with gr.Row():
                    metadata_json.render()
                with gr.Row():
                    gr.HTML(
                        value="""
                        <a href="https://discord.gg/CvpAFya9Rr"><img src="gradio_api/file=html/icon_clyde_white_RGB.svg" height="16" width="16" style="display:inline-block;">&nbsp;Discord</a><br>
                        <a href="https://github.com/runew0lf/RuinedFooocus"><img src="gradio_api/file=html/github-mark-white.svg" height="16" width="16" style="display:inline-block;">&nbsp;Github</a><br>
                        <a href="gradio_api/file/html/last_image.html" style="color: gray; text-decoration: none" target="_blank">&pi;</a>
                        """,
                    )

            try:
                with open('update_log.md', 'r', encoding='utf-8') as update_log:
                    hints = update_log.read()
            except:
                hints = ''
            hint_text = gr.Markdown(
                value=hints,
                elem_id="hint-container",
                elem_classes="hint-container",
                visible=False,
            )

            @performance_selection.change(
                api_visibility='undocumented',
                inputs=[performance_selection],
                outputs=[perf_name] + performance_outputs,
            )
            def performance_changed(selection):
                if selection == performance_settings.CUSTOM_PERFORMANCE:
                    return [gr.update(value="")] + [gr.update(visible=True)] * len(
                        performance_outputs
                    )
                elif selection in {FLUX2_CAMPAIGN_PRESET, FLUX2_QUALITY_PRESET}:
                    return [gr.update(visible='hidden')] + [
                        gr.update(visible='hidden'),
                        gr.update(visible='hidden'),
                    ] + [gr.update(visible=True)] * 5
                else:
                    return [gr.update(visible='hidden')] + [
                        gr.update(visible='hidden')
                    ] * len(performance_outputs)

            @performance_selection.change(
                api_visibility='undocumented',
                inputs=[performance_selection],
                outputs=[custom_steps]
                + [cfg]
                + [sampler_name]
                + [scheduler]
                + [clip_skip],
            )
            def performance_changed_update_custom(selection):
                # Skip if Custom was selected
                if selection == performance_settings.CUSTOM_PERFORMANCE:
                    return {
                        custom_steps: gr.update(),
                        cfg: gr.update(),
                        sampler_name: gr.update(),
                        scheduler: gr.update(
                            interactive=True,
                            label=t("Scheduler"),
                        ),
                        clip_skip: gr.update(),
                    }

                # Update Custom values based on selected Performance mode
                selected_perf_options = performance_settings.get_perf_options(selection)
                return {
                    custom_steps: gr.update(
                        value=selected_perf_options["custom_steps"]
                    ),
                    cfg: gr.update(value=selected_perf_options["cfg"]),
                    sampler_name: gr.update(
                        value=selected_perf_options["sampler_name"]
                    ),
                    scheduler: gr.update(
                        value=selected_perf_options["scheduler"],
                        interactive=selection not in {
                            FLUX2_CAMPAIGN_PRESET,
                            FLUX2_QUALITY_PRESET,
                        },
                        label=(
                            t("Scheduler (Flux2 adaptive; normal fallback)")
                            if selection in {
                                FLUX2_CAMPAIGN_PRESET,
                                FLUX2_QUALITY_PRESET,
                            }
                            else t("Scheduler")
                        ),
                    ),
                    clip_skip: gr.update(value=selected_perf_options["clip_skip"]),
                }

            @performance_selection.change(
                api_visibility='undocumented',
                inputs=[base_model, performance_selection],
                outputs=[engine_status],
            )
            def performance_changed_update_engine(model_name, selection):
                return gr.update(value=_studio_engine_html(model_name, selection))

            @aspect_ratios_selection.change(
                api_visibility='undocumented',
                inputs=[aspect_ratios_selection],
                outputs=[ratio_name, custom_width, custom_height, ratio_save],
            )
            def aspect_ratios_changed(selection):
                # Show resolution controls when selecting Custom
                if selection == resolution_settings.CUSTOM_RESOLUTION:
                    return [gr.update(visible=True)] * 4

                # Hide resolution controls and update with selected resolution
                selected_width, selected_height = resolution_settings.get_aspect_ratios(
                    selection
                )
                return {
                    ratio_name: gr.update(visible='hidden'),
                    custom_width: gr.update(visible='hidden', value=selected_width),
                    custom_height: gr.update(visible='hidden', value=selected_height),
                    ratio_save: gr.update(visible='hidden'),
                }

        run_event.change(
            fn=refresh_seed,
            api_visibility='undocumented',
            inputs=[seed_random, image_seed],
            outputs=image_seed
        ).then(
            fn=generate_clicked,
            api_visibility='undocumented',
            inputs=state["ctrls_obj"],
            outputs=[
                run_button,
                enhance_button,
                stop_button,
                progress_html,
                main_view,
                inpaint_view,
                inpaint_toggle,
                gallery,
                metadata_json,
                hint_text,
            ],
        )

        def poke(number):
            return number + 1

        run_button.click(fn=poke, api_visibility='undocumented', inputs=run_event, outputs=run_event)

        def stop_clicked():
            worker.interrupt_ruined_processing = True
            shared.state["interrupted"] = False

        stop_button.click(fn=stop_clicked, api_visibility='undocumented', queue=False)

        def update_cfg():
            # Update ui components
            # Only refresh things like minimum, maximum and choices. Assume the user already
            # have options selected and don't overwrite them. (They should restart if they want that)
            return {
                image_number: gr.update(maximum=settings.get("image_number_max", 50)),
                performance_selection: gr.update(
                    choices=list(performance_settings.performance_options.keys()) + [performance_settings.CUSTOM_PERFORMANCE]
                ),
                aspect_ratios_selection: gr.update(
                    choices=list(resolution_settings.aspect_ratios.keys())
                    + [resolution_settings.CUSTOM_RESOLUTION]
                ),
                cfg_timestamp: gr.update(value=shared.state["last_config"]),
            }
        # If cfg_timestamp has a new value, trigger an update
        cfg_timestamp.change(fn=update_cfg, api_visibility='undocumented', outputs=[cfg_timestamp] + state["cfg_items_obj"])

        # Preset functions
        def preset_select(preset_gallery, evt: gr.SelectData):
            path = evt.value['image']['path']
            preset = Path(path).with_suffix('').name
            return {
                preset_image: gr.update(value=path),
                preset_selection: gr.update(value=path),
                preset_accordion: gr.update(label=t("Preset:") + " " + preset),

                performance_selection: gr.update(visible='hidden'),
                perf_name: gr.update(visible='hidden'),
                perf_save: gr.update(visible='hidden'),
                cfg: gr.update(visible='hidden'),
                sampler_name: gr.update(visible='hidden'),
                scheduler: gr.update(visible='hidden'),
                clip_skip: gr.update(visible='hidden'),
                custom_steps: gr.update(visible='hidden'),
                aspect_ratios_selection: gr.update(visible='hidden'),
                ratio_name: gr.update(visible='hidden'),
                custom_width: gr.update(visible='hidden'),
                custom_height: gr.update(visible='hidden'),
                ratio_save: gr.update(visible='hidden'),
                model_tab: gr.update(visible=False),
            }

        def preset_unselect(performance_selection_val, aspect_ratios_selection_val):
            show_perf = True if (performance_selection_val == performance_settings.CUSTOM_PERFORMANCE) else 'hidden'
            show_size = True if (aspect_ratios_selection_val == resolution_settings.CUSTOM_RESOLUTION) else 'hidden'

            return {
                preset_selection: gr.update(value=''),
                preset_accordion: gr.update(label=t("Preset:")),

                performance_selection: gr.update(visible=True),
                perf_name: gr.update(visible=show_perf),
                perf_save: gr.update(visible=show_perf),
                cfg: gr.update(visible=show_perf),
                sampler_name: gr.update(visible=show_perf),
                scheduler: gr.update(visible=show_perf),
                clip_skip: gr.update(visible=show_perf),
                custom_steps: gr.update(visible=show_perf),

                aspect_ratios_selection: gr.update(visible=True),
                ratio_name: gr.update(visible=show_size),
                custom_width: gr.update(visible=show_size),
                custom_height: gr.update(visible=show_size),
                ratio_save: gr.update(visible=show_size),

                model_tab: gr.update(visible=True),
            }
        def preset_image_upload(preset_image):
            path = preset_image
            preset = Path(path).with_suffix('').name
            return {
                preset_selection: gr.update(value=path),
                preset_accordion: gr.update(label=t("Preset:" + " " + preset)),

                performance_selection: gr.update(visible='hidden'),
                perf_name: gr.update(visible='hidden'),
                perf_save: gr.update(visible='hidden'),
                cfg: gr.update(visible='hidden'),
                sampler_name: gr.update(visible='hidden'),
                scheduler: gr.update(visible='hidden'),
                clip_skip: gr.update(visible='hidden'),
                custom_steps: gr.update(visible='hidden'),
                aspect_ratios_selection: gr.update(visible='hidden'),
                ratio_name: gr.update(visible='hidden'),
                custom_width: gr.update(visible='hidden'),
                custom_height: gr.update(visible='hidden'),
                ratio_save: gr.update(visible='hidden'),
                model_tab: gr.update(visible=False),
            }

        preset_image.clear(
            fn=preset_unselect,
            api_visibility='undocumented',
            inputs=[
                performance_selection,
                aspect_ratios_selection,
            ],
            outputs=[
                preset_selection,
                preset_accordion,

                performance_selection,
                perf_name,
                perf_save,
                cfg,
                sampler_name,
                scheduler,
                clip_skip,
                custom_steps,
                aspect_ratios_selection,
                ratio_name,
                custom_width,
                custom_height,
                ratio_save,
                model_tab,
            ]
        )
        preset_image.upload(
            fn=preset_image_upload,
            api_visibility='undocumented',
            inputs=[
                preset_image,
            ],
            outputs=[
                preset_selection,
                preset_accordion,

                performance_selection,
                perf_name,
                perf_save,
                cfg,
                sampler_name,
                scheduler,
                clip_skip,
                custom_steps,
                aspect_ratios_selection,
                ratio_name,
                custom_width,
                custom_height,
                ratio_save,
                model_tab,
            ]
        )
        preset_gallery.select(
            fn=preset_select,
            api_visibility='undocumented',
            inputs=[preset_gallery],
            outputs=[
                preset_image,
                preset_selection,
                preset_accordion,

                performance_selection,
                perf_name,
                perf_save,
                cfg,
                sampler_name,
                scheduler,
                clip_skip,
                custom_steps,
                aspect_ratios_selection,
                ratio_name,
                custom_width,
                custom_height,
                ratio_save,
                model_tab,
            ]
        )

    add_api()

if isinstance(args.auth, str) and not "/" in args.auth:
    if len(args.auth):
        print(
            f'\nERROR! --auth need be in the form of "username/password" not "{args.auth}"\n'
        )
    if args.share:
        print(
            f"\nWARNING! Will not enable --share without proper --auth=username/password\n"
        )
        args.share = False
launch_app(args)

# Wait...
while True:
    time.sleep(100)

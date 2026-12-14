"""Dynamic ComfyUI API workflow builder for MiniMax H3 video and image generation."""

from __future__ import annotations

import dataclasses
from typing import Any

from .comfy_client import ServerCapabilities
from .schema import compile_h3_prompt, compute_resolution, snap_h3_frames

PIKA_FLEX_SIGMAS = "1.0, 0.972973, 0.923077, 0.8, 0.571429, 0.333333, 0.0"


@dataclasses.dataclass
class RenderSettings:
    """User-configurable pipeline parameters for MiniMax H3 video generation."""

    sampler_mode: str = "pika_flex"  # "pika_flex" | "turbo" | "full"
    megapixels: float = 0.98
    ref_image_size: str = "match"  # "match" | "max"
    enable_auto_bg: bool = True
    bg_gray: float = 0.5
    enable_color_balance: bool = True
    enable_upscale_2x: bool = False
    enable_realism_lora: bool = False
    realism_strength: float = 0.6
    action_lora_name: str = ""  # "", "auto_combat", or exact .safetensors name
    action_lora_strength: float = 0.85
    action_trigger: str = ""
    sampler_override: str = "auto"  # "auto" | "euler" | "res_multistep" | "lcm"
    scheduler_override: str = "auto"  # "auto" | "simple" | "beta"
    custom_steps: int = 20
    dered_strength: float = 0.16
    saturation: float = 0.95
    contrast: float = 1.03
    sharpen: float = 0.15
    color_match_strength: float = 0.25


def resolve_shot_render_settings(
    base: RenderSettings, shot: dict[str, Any]
) -> RenderSettings:
    """Resolve effective RenderSettings for a shot by applying its optional `action_preset`."""
    preset = str(shot.get("action_preset") or "default").strip().lower()
    if preset == "dialogue_fast":
        return dataclasses.replace(
            base,
            sampler_mode="pika_flex",
            action_lora_name="",
            action_trigger="",
            sampler_override="auto",
            scheduler_override="auto",
        )
    if preset == "combat":
        return dataclasses.replace(
            base,
            sampler_mode="full",
            action_lora_name="auto_combat",
            action_lora_strength=0.85,
            action_trigger="",
            sampler_override="euler",
            scheduler_override="beta",
            custom_steps=20,
        )
    if preset == "combat_intense":
        return dataclasses.replace(
            base,
            sampler_mode="full",
            action_lora_name="auto_combat",
            action_lora_strength=0.85,
            action_trigger="prfight2",
            sampler_override="euler",
            scheduler_override="beta",
            custom_steps=20,
        )
    if preset == "weapon":
        return dataclasses.replace(
            base,
            sampler_mode="full",
            action_lora_name="auto_weapon",
            action_lora_strength=0.85,
            action_trigger="BUNNY",
            sampler_override="euler",
            scheduler_override="beta",
            custom_steps=20,
        )
    if preset == "gunfu":
        return dataclasses.replace(
            base,
            sampler_mode="full",
            action_lora_name="auto_gunfu",
            action_lora_strength=0.85,
            action_trigger="BUNNY",
            sampler_override="euler",
            scheduler_override="beta",
            custom_steps=20,
        )
    if preset == "asmr_realistic":
        return dataclasses.replace(
            base,
            sampler_mode="full",
            action_lora_name="",
            action_trigger="",
            enable_realism_lora=False,
            sampler_override="euler",
            scheduler_override="simple",
            custom_steps=20,
            dered_strength=0.06,
            saturation=1.0,
            contrast=1.02,
            sharpen=0.18,
            color_match_strength=0.35,
        )
    if preset == "asmr_fast":
        return dataclasses.replace(
            base,
            sampler_mode="pika_flex",
            action_lora_name="",
            action_trigger="",
            enable_realism_lora=False,
            sampler_override="auto",
            scheduler_override="auto",
            dered_strength=0.06,
            saturation=1.0,
            contrast=1.02,
            sharpen=0.18,
            color_match_strength=0.35,
        )
    return base


def _add_lora_chain(
    graph: dict[str, Any],
    model_ref: list[Any],
    lora_name: str | None,
    strength: float,
    node_id: str,
) -> list[Any]:
    if not lora_name:
        return model_ref
    graph[node_id] = {
        "class_type": "LoraLoaderModelOnly",
        "inputs": {
            "model": model_ref,
            "lora_name": lora_name,
            "strength_model": float(strength),
        },
    }
    return [node_id, 0]


def build_shot_workflow(
    shot: dict[str, Any],
    project: dict[str, Any],
    uploaded_refs: list[dict[str, Any]],
    caps: ServerCapabilities,
    settings: RenderSettings,
    seed: int,
    uploaded_ref_videos: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Build an executable ComfyUI API graph for a single shot with selective ref routing.

    Reference routing guarantees:
    - Each entry in `uploaded_refs` maps in exact 1-based order to `<Picture 1..N>` via
      `ref_images.ref_image_0`, `ref_images.ref_image_1`, ... on `MiniMaxH3ReferenceToVideo`.
    - `H3AutoNeutralBG` is inserted ONLY for assets with `remove_bg=True` (characters),
      never for `start_frame` or `environment` references.
    - `H3AutoColorBalance.reference_image` points exclusively to the first `start_frame` or
      `environment` asset (never to a neutral-gray cutout character).
    """
    workflow = str(shot.get("workflow") or "ref2va").strip().lower()
    if workflow == "fl2va":
        workflow = "i2v"
    if workflow not in ("ref2va", "i2v", "t2v"):
        workflow = "ref2va"

    aspect_ratio = str(project.get("aspect_ratio") or "9:16")
    width, height = compute_resolution(aspect_ratio, settings.megapixels, multiple=32)
    length = snap_h3_frames(float(shot.get("duration", 5)))
    prompt_text = compile_h3_prompt(shot, project)
    trig = settings.action_trigger.strip()
    if trig and trig.lower() not in prompt_text.lower():
        prompt_text = f"{trig}\n{prompt_text}"
    project_id = str(project.get("id") or "h3_project")

    is_ref2va = workflow == "ref2va"
    unet_name = caps.ref2va_unet if is_ref2va else caps.fl2va_unet

    graph: dict[str, Any] = {
        "1": {
            "class_type": "UNETLoader",
            "inputs": {"unet_name": unet_name, "weight_dtype": "default"},
        },
        "2": {
            "class_type": "CLIPLoader",
            "inputs": {
                "clip_name": caps.clip_name,
                "type": "minimax",
                "device": "default",
            },
        },
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": caps.video_vae}},
        "4": {"class_type": "VAELoader", "inputs": {"vae_name": caps.audio_vae}},
    }

    model_ref: list[Any] = ["1", 0]
    using_pika = False

    if settings.sampler_mode == "pika_flex":
        pika_lora = caps.pika_ref2va_lora if is_ref2va else caps.pika_fl2va_lora
        if not pika_lora and not caps.available_loras:
            pika_lora = (
                "pika_h3_flex_ref2va_v1_bf16.safetensors"
                if is_ref2va
                else "pika_h3_flex_fl2va_v1_bf16.safetensors"
            )
        if pika_lora:
            model_ref = _add_lora_chain(graph, model_ref, pika_lora, 1.0, "5")
            using_pika = True
    elif settings.sampler_mode == "turbo":
        turbo_lora = caps.turbo_ref2v_lora if is_ref2va else caps.turbo_fl2v_lora
        if turbo_lora:
            model_ref = _add_lora_chain(graph, model_ref, turbo_lora, 1.0, "5")

    if settings.enable_realism_lora and caps.realism_lora:
        model_ref = _add_lora_chain(
            graph, model_ref, caps.realism_lora, settings.realism_strength, "6"
        )

    chosen_action_lora: str | None = None
    if settings.action_lora_name == "auto_combat":
        chosen_action_lora = caps.combat_lora
    elif settings.action_lora_name == "auto_weapon":
        chosen_action_lora = caps.weapon_combat_lora
    elif settings.action_lora_name == "auto_gunfu":
        chosen_action_lora = caps.gunfu_lora
    elif settings.action_lora_name not in ("", "none", "None"):
        chosen_action_lora = settings.action_lora_name
    if chosen_action_lora:
        model_ref = _add_lora_chain(
            graph, model_ref, chosen_action_lora, settings.action_lora_strength, "7"
        )

    color_ref_load_id: str | None = None

    if is_ref2va:
        ref_inputs: dict[str, Any] = {}
        for idx, ref in enumerate(uploaded_refs):
            load_id = f"ref_load_{idx}"
            graph[load_id] = {
                "class_type": "LoadImage",
                "inputs": {"image": ref["remote_path"]},
            }

            if (
                settings.enable_auto_bg
                and bool(ref.get("remove_bg"))
                and caps.has_auto_neutral_bg
            ):
                bg_id = f"ref_bg_{idx}"
                graph[bg_id] = {
                    "class_type": "H3AutoNeutralBG",
                    "inputs": {
                        "image": [load_id, 0],
                        "enabled": True,
                        "bg_gray": float(settings.bg_gray),
                    },
                }
                ref_inputs[f"ref_images.ref_image_{idx}"] = [bg_id, 0]
            else:
                ref_inputs[f"ref_images.ref_image_{idx}"] = [load_id, 0]

            if color_ref_load_id is None and ref.get("type") in ("start_frame", "environment"):
                color_ref_load_id = load_id

        for v_idx, rv in enumerate((uploaded_ref_videos or [])[:3]):
            v_load_id = f"ref_vid_load_{v_idx}"
            v_comp_id = f"ref_vid_comp_{v_idx}"
            graph[v_load_id] = {
                "class_type": "LoadVideo",
                "inputs": {"file": rv["remote_file"]},
            }
            graph[v_comp_id] = {
                "class_type": "GetVideoComponents",
                "inputs": {"video": [v_load_id, 0]},
            }
            ref_inputs[f"ref_videos.ref_video_{v_idx}"] = [v_comp_id, 0]
            if rv.get("include_audio"):
                ref_inputs[f"ref_video_audios.ref_video_audio_{v_idx}"] = [v_comp_id, 1]

        graph["10"] = {
            "class_type": "MiniMaxH3ReferenceToVideo",
            "inputs": {
                "clip": ["2", 0],
                "vae": ["3", 0],
                "audio_vae": ["4", 0],
                "prompt": prompt_text,
                "width": width,
                "height": height,
                "length": length,
                "ref_image_size": settings.ref_image_size,
                **ref_inputs,
            },
        }
    else:
        i2v_inputs: dict[str, Any] = {
            "clip": ["2", 0],
            "vae": ["3", 0],
            "prompt": prompt_text,
            "width": width,
            "height": height,
            "length": length,
        }
        if workflow == "i2v" and len(uploaded_refs) >= 1:
            graph["ref_load_0"] = {
                "class_type": "LoadImage",
                "inputs": {"image": uploaded_refs[0]["remote_path"]},
            }
            i2v_inputs["first_frame"] = ["ref_load_0", 0]
            color_ref_load_id = "ref_load_0"
        if workflow == "i2v" and len(uploaded_refs) >= 2:
            graph["ref_load_1"] = {
                "class_type": "LoadImage",
                "inputs": {"image": uploaded_refs[1]["remote_path"]},
            }
            i2v_inputs["last_frame"] = ["ref_load_1", 0]
        graph["10"] = {
            "class_type": "MiniMaxH3ImageToVideo",
            "inputs": i2v_inputs,
        }

    graph["11"] = {"class_type": "RandomNoise", "inputs": {"noise_seed": int(seed)}}
    graph["12"] = {
        "class_type": "BasicGuider",
        "inputs": {"model": model_ref, "conditioning": ["10", 0]},
    }

    if (
        using_pika
        and settings.sampler_override == "auto"
        and settings.scheduler_override == "auto"
    ):
        graph["13"] = {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "lcm"}}
        graph["14"] = {
            "class_type": "ManualSigmas",
            "inputs": {"sigmas": PIKA_FLEX_SIGMAS},
        }
    else:
        steps = (
            4
            if (settings.sampler_mode == "turbo" and is_ref2va)
            else (8 if settings.sampler_mode == "turbo" else max(1, int(settings.custom_steps)))
        )
        sampler_name = (
            settings.sampler_override if settings.sampler_override != "auto" else "euler"
        )
        if settings.scheduler_override != "auto":
            scheduler_name = settings.scheduler_override
        elif chosen_action_lora and settings.sampler_mode == "full":
            scheduler_name = "beta"
        else:
            scheduler_name = "simple"

        graph["13"] = {"class_type": "KSamplerSelect", "inputs": {"sampler_name": sampler_name}}
        graph["14"] = {
            "class_type": "BasicScheduler",
            "inputs": {
                "model": model_ref,
                "scheduler": scheduler_name,
                "steps": steps,
                "denoise": 1.0,
            },
        }

    graph["15"] = {
        "class_type": "SamplerCustomAdvanced",
        "inputs": {
            "noise": ["11", 0],
            "guider": ["12", 0],
            "sampler": ["13", 0],
            "sigmas": ["14", 0],
            "latent_image": ["10", 1],
        },
    }
    graph["16"] = {"class_type": "VAEDecode", "inputs": {"samples": ["15", 0], "vae": ["3", 0]}}
    graph["17"] = {"class_type": "VAEDecodeAudio", "inputs": {"samples": ["15", 0], "vae": ["4", 0]}}

    vid_img: list[Any] = ["16", 0]

    if settings.enable_color_balance and caps.has_auto_color_balance:
        cb_inputs: dict[str, Any] = {
            "images": vid_img,
            "dered_strength": float(settings.dered_strength),
            "saturation": float(settings.saturation),
            "contrast": float(settings.contrast),
            "sharpen": float(settings.sharpen),
        }
        if color_ref_load_id is not None:
            cb_inputs["reference_image"] = [color_ref_load_id, 0]
            cb_inputs["color_match_strength"] = float(settings.color_match_strength)
        graph["18"] = {"class_type": "H3AutoColorBalance", "inputs": cb_inputs}
        vid_img = ["18", 0]

    if settings.enable_upscale_2x and caps.upscaler_model:
        graph["19"] = {
            "class_type": "UpscaleModelLoader",
            "inputs": {"model_name": caps.upscaler_model},
        }
        graph["20"] = {
            "class_type": "ImageUpscaleWithModel",
            "inputs": {"upscale_model": ["19", 0], "image": vid_img},
        }
        vid_img = ["20", 0]

    graph["21"] = {
        "class_type": "CreateVideo",
        "inputs": {
            "images": vid_img,
            "fps": 24.0,
            "audio": ["17", 0],
            "bit_depth": "auto",
            "color_space": "sRGB",
            "chroma_subsampling": "auto",
            "codec": "none",
        },
    }

    save_inputs: dict[str, Any] = {
        "video": ["21", 0],
        "filename_prefix": f"h3_auto/{project_id}/{shot['id']}",
        "format": "mp4",
    }
    if caps.save_video_is_dynamic_combo:
        save_inputs["format.codec"] = "auto"
    else:
        save_inputs["codec"] = "auto"

    graph["22"] = {"class_type": "SaveVideo", "inputs": save_inputs}
    return graph


def build_image_t2i_workflow(
    prompt_text: str,
    aspect_ratio: str,
    caps: ServerCapabilities,
    filename_prefix: str,
    seed: int,
    megapixels: float = 4.0,
) -> dict[str, Any]:
    """Build a ComfyUI API graph to generate a missing reference asset via MiniMax H3 Image."""
    width, height = compute_resolution(aspect_ratio, megapixels=megapixels, multiple=32)
    return {
        "1": {
            "class_type": "UNETLoader",
            "inputs": {"unet_name": caps.image_unet, "weight_dtype": "default"},
        },
        "2": {
            "class_type": "CLIPLoader",
            "inputs": {
                "clip_name": caps.clip_name,
                "type": "minimax",
                "device": "default",
            },
        },
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": caps.image_vae}},
        "4": {
            "class_type": "MiniMaxH3ImageConditioning",
            "inputs": {
                "clip": ["2", 0],
                "vae": ["3", 0],
                "prompt": prompt_text,
                "width": width,
                "height": height,
            },
        },
        "5": {
            "class_type": "ConditioningZeroOut",
            "inputs": {"conditioning": ["4", 0]},
        },
        "6": {
            "class_type": "KSampler",
            "inputs": {
                "model": ["1", 0],
                "positive": ["4", 0],
                "negative": ["5", 0],
                "latent_image": ["4", 1],
                "seed": int(seed),
                "steps": 6,
                "cfg": 1.0,
                "sampler_name": "euler",
                "scheduler": "simple",
                "denoise": 1.0,
            },
        },
        "7": {"class_type": "VAEDecode", "inputs": {"samples": ["6", 0], "vae": ["3", 0]}},
        "8": {
            "class_type": "SaveImage",
            "inputs": {"images": ["7", 0], "filename_prefix": filename_prefix},
        },
    }


def build_image_edit_workflow(
    prompt_text: str,
    uploaded_image_paths: list[str],
    caps: ServerCapabilities,
    filename_prefix: str,
    seed: int,
    aspect_ratio: str | None = None,
    megapixels: float = 4.0,
) -> dict[str, Any]:
    """Build a ComfyUI API graph to edit/re-dress an asset via MiniMax H3 Image Edit."""
    if not uploaded_image_paths:
        raise ValueError("Edit Image cần ít nhất 1 ảnh nguồn (<Picture 1>).")

    if not aspect_ratio or aspect_ratio == "match_source":
        width, height = 0, 0
    else:
        width, height = compute_resolution(aspect_ratio, megapixels=megapixels, multiple=32)

    graph: dict[str, Any] = {
        "1": {
            "class_type": "UNETLoader",
            "inputs": {"unet_name": caps.image_unet, "weight_dtype": "default"},
        },
        "2": {
            "class_type": "CLIPLoader",
            "inputs": {
                "clip_name": caps.clip_name,
                "type": "minimax",
                "device": "default",
            },
        },
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": caps.image_vae}},
    }

    cond_inputs: dict[str, Any] = {
        "clip": ["2", 0],
        "vae": ["3", 0],
        "prompt": prompt_text,
        "width": width,
        "height": height,
    }
    for idx, remote_path in enumerate(uploaded_image_paths, start=1):
        load_id = f"edit_img_{idx}"
        graph[load_id] = {
            "class_type": "LoadImage",
            "inputs": {"image": remote_path},
        }
        cond_inputs[f"images.image_{idx}"] = [load_id, 0]

    graph["4"] = {
        "class_type": "MiniMaxH3ImageConditioning",
        "inputs": cond_inputs,
    }
    graph["5"] = {
        "class_type": "ConditioningZeroOut",
        "inputs": {"conditioning": ["4", 0]},
    }
    graph["6"] = {
        "class_type": "KSampler",
        "inputs": {
            "model": ["1", 0],
            "positive": ["4", 0],
            "negative": ["5", 0],
            "latent_image": ["4", 1],
            "seed": int(seed),
            "steps": 6,
            "cfg": 1.0,
            "sampler_name": "euler",
            "scheduler": "simple",
            "denoise": 1.0,
        },
    }
    graph["7"] = {"class_type": "VAEDecode", "inputs": {"samples": ["6", 0], "vae": ["3", 0]}}
    graph["8"] = {
        "class_type": "SaveImage",
        "inputs": {"images": ["7", 0], "filename_prefix": filename_prefix},
    }
    return graph

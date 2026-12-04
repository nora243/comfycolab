#!/usr/bin/env python3
"""Bootstrap ComfyUI + MiniMax H3 v3 Full Pro on Google Colab."""

import json
import os
import pathlib
import shutil
import subprocess
import sys
import time
import urllib.request

SELECTED_GPU = "__SELECTED_GPU__"
BUNDLE_VERSION = "v3.5_full_pro_action_loras"
STAMP_FILE = pathlib.Path("/content/.h3_bundle_version")
COMFY_DIR = pathlib.Path("/content/ComfyUI")
LOG_FILE = pathlib.Path("/content/comfyui.log")
COMFY_URL = "http://127.0.0.1:8188/system_stats"

HF_VIDEO_REPO = "Comfy-Org/MiniMax-H3"
HF_IMAGE_REPO = "Comfy-Org/MiniMax-H3-Image"
HF_LATENT_UP_REPO = "LBH-123-AI/Minimax_h3_latent_Upscaler"
HF_REALISM_LORA_REPO = "fal/MiniMax-H3-Realism-People-LoRA"
HF_COMBAT_LORA_REPO = "JOKER141/MiniMax-H3-Combat-Base-V2"
HF_WEAPON_LORA_REPO = "JOKER141/MiniMax-H3-Weapon-Combat-LoRA"
HF_GUNFU_LORA_REPO = "JOKER141/MiniMaxH3-GunFu-Gunfight-LORA"
HF_FACE_DET_REPO = "Bingsu/adetailer"
TEMPLATE_BASE_URL = "https://raw.githubusercontent.com/Comfy-Org/workflow_templates/main/templates"

UPSCALER_NAME = "RealESRGAN_x2plus.pth"
UPSCALER_URLS = [
    "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.1/RealESRGAN_x2plus.pth",
    "https://huggingface.co/dtarnow/UPscaler/resolve/main/RealESRGAN_x2plus.pth",
]

FL2V_TURBO_LORA = "minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16.safetensors"
REF2V_TURBO_LORA = "minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16.safetensors"
PIKA_FL2VA_LORA = "pika_h3_flex_fl2va_v1_bf16.safetensors"
PIKA_REF2VA_LORA = "pika_h3_flex_ref2va_v1_bf16.safetensors"

WORKFLOW_FILES = {
    "h3": "01_MiniMax_H3_FL2VA_T2V_Pro.json",
    "h3_i2v": "02_MiniMax_H3_FL2VA_I2V_Pro.json",
    "h3_ref2va": "03_MiniMax_H3_Ref2VA_Pro.json",
    "h3_3d_i2v": "04_MiniMax_H3_3D_Latent_Upscale_I2V.json",
    "h3_3d_r2v": "05_MiniMax_H3_3D_Latent_Upscale_Ref2VA.json",
    "h3_face": "06_MiniMax_H3_FaceRefine_PostProcess.json",
    "h3_img": "07_MiniMax_H3_Image_T2I.json",
    "h3_img_edit": "08_MiniMax_H3_Image_Edit.json",
}

LEGACY_WORKFLOW_FILES = (
    "01_MiniMax_H3_FL2VA_T2V_Default.json",
    "02_MiniMax_H3_FL2VA_I2V_FirstLastFrame.json",
    "03_MiniMax_H3_Ref2VA_Reference.json",
    "01_MiniMax_H3_FL2VA_T2V_Turbo_Upscale.json",
    "02_MiniMax_H3_FL2VA_I2V_Turbo_Upscale.json",
    "03_MiniMax_H3_Ref2VA_Turbo_Upscale.json",
    "04_MiniMax_H3_Image_T2I.json",
    "05_MiniMax_H3_Image_Edit.json",
)


def is_comfy_ready(timeout: float = 2.0) -> bool:
    """Return True if ComfyUI HTTP API is responding."""
    try:
        with urllib.request.urlopen(COMFY_URL, timeout=timeout) as resp:
            return resp.status == 200
    except Exception:
        return False


def run_cmd(cmd: list[str], cwd: pathlib.Path | None = None, check: bool = True) -> int:
    """Run subprocess streaming output to stdout."""
    print(f"$ {' '.join(cmd)}", flush=True)
    proc = subprocess.run(cmd, cwd=str(cwd) if cwd else None, check=False)
    if check and proc.returncode != 0:
        raise RuntimeError(f"Command failed ({proc.returncode}): {' '.join(cmd)}")
    return proc.returncode


def print_hardware_info() -> tuple[str, float, tuple[int, int]]:
    """Log GPU, VRAM, disk, and PyTorch/CUDA info."""
    run_cmd(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"], check=False)
    disk = shutil.disk_usage("/content")
    print(f"[Disk /content] Free: {disk.free / (1024**3):.1f} GB / Total: {disk.total / (1024**3):.1f} GB", flush=True)

    import torch

    if not torch.cuda.is_available():
        raise RuntimeError("Khong phat hien CUDA GPU tren phien Colab nay!")

    gpu_name = torch.cuda.get_device_name(0)
    vram_gb = torch.cuda.get_device_properties(0).total_memory / (1024**3)
    cuda_str = torch.version.cuda or "0.0"
    parts = cuda_str.split(".")
    cuda_tuple = (
        (int(parts[0]), int(parts[1]))
        if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit()
        else (0, 0)
    )
    print(
        f"[Runtime] GPU={gpu_name} | VRAM={vram_gb:.1f} GB | Torch={torch.__version__} | CUDA={cuda_str} | Selected={SELECTED_GPU}",
        flush=True,
    )
    return gpu_name, vram_gb, cuda_tuple


def install_or_update_comfyui() -> None:
    """Clone or update ComfyUI, install dependencies, and install Pro custom nodes."""
    if not COMFY_DIR.exists():
        print("[1/5] Dang clone ComfyUI moi nhat...", flush=True)
        run_cmd(["git", "clone", "--depth", "1", "https://github.com/comfyanonymous/ComfyUI.git", str(COMFY_DIR)])
    else:
        print("[1/5] Dang cap nhat ComfyUI...", flush=True)
        run_cmd(["git", "pull", "--ff-only"], cwd=COMFY_DIR, check=False)

    req_path = COMFY_DIR / "requirements.txt"
    filtered_req = pathlib.Path("/content/comfy_req_filtered.txt")
    if req_path.exists():
        lines = []
        skip_exact = {"torch", "torchvision", "torchaudio"}
        skip_prefixes = ("torch==", "torch>=", "torch<=", "torch ", "torchvision", "torchaudio")
        for line in req_path.read_text(encoding="utf-8", errors="ignore").splitlines():
            stripped = line.strip()
            low = stripped.lower()
            if stripped and not stripped.startswith("#") and (low in skip_exact or low.startswith(skip_prefixes)):
                continue
            lines.append(line)
        filtered_req.write_text("\n".join(lines) + "\n", encoding="utf-8")
        run_cmd([sys.executable, "-m", "pip", "install", "-q", "-r", str(filtered_req)])

    print("[2/5] Dang cai dat comfy-kitchen, custom nodes Pro (3D Latent Upscale, FaceRefine, AutoBG)...", flush=True)
    run_cmd(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "-q",
            "--upgrade",
            "huggingface_hub",
            "hf_transfer",
            "comfy-kitchen",
        ],
        check=False,
    )
    run_cmd(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "-q",
            "ultralytics",
            "scipy",
            "insightface",
            "scenedetect",
            "onnxruntime-gpu",
            "rembg",
        ],
        check=False,
    )

    custom_nodes_dir = COMFY_DIR / "custom_nodes"
    custom_nodes_dir.mkdir(parents=True, exist_ok=True)
    repos = [
        ("ComfyUI-Manager", "https://github.com/ltdrdata/ComfyUI-Manager.git"),
        ("Comfyui_Minimax_h3_latent_Upscaler", "https://github.com/LBH-123-AI/Comfyui_Minimax_h3_latent_Upscaler.git"),
        ("ComfyUI-H3-FaceRefine", "https://github.com/Carasibana/ComfyUI-H3-FaceRefine.git"),
    ]
    for folder_name, repo_url in repos:
        dest = custom_nodes_dir / folder_name
        if not dest.exists():
            run_cmd(["git", "clone", "--depth", "1", repo_url, str(dest)], check=False)
        else:
            run_cmd(["git", "pull", "--ff-only"], cwd=dest, check=False)
        node_req = dest / "requirements.txt"
        if folder_name != "ComfyUI-Manager" and node_req.exists():
            run_cmd([sys.executable, "-m", "pip", "install", "-q", "-r", str(node_req)], check=False)


def select_precision(cuda_tuple: tuple[int, int]) -> tuple[str, str, str, str]:
    """Choose optimal MiniMax H3 weight precision for the current CUDA + comfy-kitchen setup."""
    has_kitchen = False
    try:
        import comfy_kitchen  # noqa: F401
        has_kitchen = True
    except Exception:
        has_kitchen = False

    if has_kitchen and cuda_tuple >= (12, 8):
        return (
            "int8_convrot",
            "minimax_h3_fl2va_pruned_int8_convrot.safetensors",
            "minimax_h3_ref2va_pruned_int8_convrot.safetensors",
            "minimax_h3_image_pruned_int8_convrot.safetensors",
        )
    return (
        "fp8_scaled",
        "minimax_h3_fl2va_pruned_fp8_scaled.safetensors",
        "minimax_h3_ref2va_pruned_fp8_scaled.safetensors",
        "minimax_h3_image_pruned_w4a8.safetensors",
    )


def fetch_template_json(template_name: str) -> dict | None:
    """Fetch official MiniMax H3 workflow JSON from GitHub or installed templates package."""
    url = f"{TEMPLATE_BASE_URL}/{template_name}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "ComfyColab-H3/3.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            if resp.status == 200:
                return json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        print(f"  [Warn] Khong tai duoc {template_name} tu GitHub ({exc}), tim trong package local...", flush=True)

    search_roots: list[pathlib.Path] = [COMFY_DIR]
    try:
        import comfyui_workflow_templates  # type: ignore

        pkg_dir = pathlib.Path(comfyui_workflow_templates.__file__).resolve().parent
        search_roots.insert(0, pkg_dir)
    except Exception:
        pass

    for root in search_roots:
        for candidate in root.rglob(template_name):
            try:
                return json.loads(candidate.read_text(encoding="utf-8"))
            except Exception:
                continue
    return None


def download_from_hf_repo(repo_id: str, items: list[tuple[str, str, bool]], by_basename: dict[str, str]) -> dict[str, str]:
    """Download requested filenames from an HF repo into ComfyUI/models/<subdir>/<filename>."""
    from huggingface_hub import hf_hub_download

    stage_dir = pathlib.Path("/content/.hf_stage")
    stage_dir.mkdir(parents=True, exist_ok=True)
    resolved: dict[str, str] = {}

    for subdir, filename, is_required in items:
        dest_dir = COMFY_DIR / "models" / subdir
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest_path = dest_dir / filename

        if dest_path.exists() and dest_path.stat().st_size > 1_000_000:
            print(f"  [Skip] Da co san: {subdir}/{filename}", flush=True)
            resolved[filename] = filename
            continue

        repo_path = by_basename.get(filename)
        if not repo_path:
            msg = f"Khong tim thay file '{filename}' trong repo {repo_id}"
            if is_required:
                raise FileNotFoundError(msg)
            print(f"  [Info] Bo qua file tuy chon: {msg}", flush=True)
            continue

        print(f"  [Tai] {repo_path} -> models/{subdir}/{filename} ...", flush=True)
        downloaded = hf_hub_download(repo_id=repo_id, filename=repo_path, local_dir=str(stage_dir))
        src_path = pathlib.Path(downloaded)
        if src_path.resolve() != dest_path.resolve():
            shutil.move(str(src_path), str(dest_path))
        resolved[filename] = filename

    shutil.rmtree(stage_dir, ignore_errors=True)
    return resolved


def download_upscaler_model() -> str:
    """Download RealESRGAN_x2plus.pth into models/upscale_models."""
    dest_dir = COMFY_DIR / "models" / "upscale_models"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_path = dest_dir / UPSCALER_NAME

    if dest_path.exists() and dest_path.stat().st_size > 10_000_000:
        print(f"  [Skip] Da co san: upscale_models/{UPSCALER_NAME}", flush=True)
        return UPSCALER_NAME

    for url in UPSCALER_URLS:
        try:
            print(f"  [Tai] upscale_models/{UPSCALER_NAME} tu {url} ...", flush=True)
            req = urllib.request.Request(url, headers={"User-Agent": "ComfyColab-H3/3.0"})
            with urllib.request.urlopen(req, timeout=60) as resp, dest_path.open("wb") as out_f:
                shutil.copyfileobj(resp, out_f)
            if dest_path.exists() and dest_path.stat().st_size > 10_000_000:
                return UPSCALER_NAME
        except Exception as exc:
            print(f"  [Warn] Loi tai upscaler tu {url}: {exc}", flush=True)
            dest_path.unlink(missing_ok=True)

    raise RuntimeError(f"Khong the tai duoc model upscale {UPSCALER_NAME}!")


def template_uses_active_pe(templates: list[dict | None]) -> bool:
    """Return True if any active (mode == 0) node in the image templates references qwen3.8 or qwen3.5."""
    def check_nodes(nodes: list[dict]) -> bool:
        for node in nodes:
            if node.get("mode", 0) != 0:
                continue
            blob = json.dumps(node, ensure_ascii=False).lower()
            if "qwen3.8" in blob or "qwen3.5" in blob:
                return True
        return False

    for wf in templates:
        if not isinstance(wf, dict):
            continue
        if isinstance(wf.get("nodes"), list) and check_nodes(wf["nodes"]):
            return True
        for sg in wf.get("definitions", {}).get("subgraphs", []):
            if isinstance(sg, dict) and isinstance(sg.get("nodes"), list) and check_nodes(sg["nodes"]):
                return True
    return False


def download_all_models(
    fl2va_name: str,
    ref2va_name: str,
    img_preferred: str,
    need_pe_model: bool,
) -> dict:
    """Download Video, Pika Flex, Turbo LoRAs, Realism LoRA, 3D Latent Upscaler, Face YOLO, RealESRGAN, and Image models."""
    os.environ["HF_XET_HIGH_PERFORMANCE"] = "1"
    from huggingface_hub import HfApi, hf_hub_download

    api = HfApi()
    result: dict = {
        "upscaler": UPSCALER_NAME,
        "img_model": "",
        "fl2v_turbo": None,
        "ref2v_turbo": None,
        "pika_fl2va": None,
        "pika_ref2va": None,
        "realism_lora": None,
        "combat_lora": None,
        "weapon_lora": None,
        "gunfu_lora": None,
        "latent_upscaler": None,
        "face_detector": None,
        "latent_templates": {},
    }

    print(f"[3/5] Dang kiem tra & tai Video + Turbo + Pika Flex LoRAs ({HF_VIDEO_REPO})...", flush=True)
    video_files = api.list_repo_files(repo_id=HF_VIDEO_REPO)
    video_map = {pathlib.PurePosixPath(f).name: f for f in video_files}

    video_items = [
        ("diffusion_models", fl2va_name, True),
        ("diffusion_models", ref2va_name, True),
        ("text_encoders", "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors", True),
        ("vae", "minimax_h3_video_vae_fp16.safetensors", True),
        ("vae", "minimax_h3_audio_vae_fp32.safetensors", True),
        ("loras", FL2V_TURBO_LORA, False),
        ("loras", REF2V_TURBO_LORA, False),
        ("loras", PIKA_FL2VA_LORA, False),
        ("loras", PIKA_REF2VA_LORA, False),
    ]
    resolved_video = download_from_hf_repo(HF_VIDEO_REPO, video_items, video_map)
    if FL2V_TURBO_LORA in resolved_video:
        result["fl2v_turbo"] = FL2V_TURBO_LORA
    if REF2V_TURBO_LORA in resolved_video:
        result["ref2v_turbo"] = REF2V_TURBO_LORA
    if PIKA_FL2VA_LORA in resolved_video:
        result["pika_fl2va"] = PIKA_FL2VA_LORA
    if PIKA_REF2VA_LORA in resolved_video:
        result["pika_ref2va"] = PIKA_REF2VA_LORA

    # Realism LoRA (best-effort)
    try:
        realism_files = api.list_repo_files(repo_id=HF_REALISM_LORA_REPO)
        realism_map = {pathlib.PurePosixPath(f).name: f for f in realism_files}
        cand_real = next((name for name in realism_map if name.lower().endswith(".safetensors")), None)
        if cand_real:
            res_r = download_from_hf_repo(HF_REALISM_LORA_REPO, [("loras", cand_real, False)], realism_map)
            result["realism_lora"] = res_r.get(cand_real)
    except Exception as exc:
        print(f"  [Info] Bo qua Realism LoRA ({exc})", flush=True)

    # Action / Combat / Weapon / GunFu LoRAs (best-effort)
    action_lora_specs = (
        ("combat_lora", HF_COMBAT_LORA_REPO, ("H3_COMBAT_V3.safetensors", "H3_Combat_V2.safetensors")),
        ("weapon_lora", HF_WEAPON_LORA_REPO, ("Bunny_weapon_combatV1.safetensors",)),
        ("gunfu_lora", HF_GUNFU_LORA_REPO, ("GunFu.safetensors",)),
    )
    for key_name, repo_id, candidates in action_lora_specs:
        try:
            repo_files = api.list_repo_files(repo_id=repo_id)
            file_map = {pathlib.PurePosixPath(f).name: f for f in repo_files}
            chosen = next((c for c in candidates if c in file_map), None)
            if not chosen:
                chosen = next((n for n in file_map if n.lower().endswith(".safetensors")), None)
            if chosen:
                res_a = download_from_hf_repo(repo_id, [("loras", chosen, False)], file_map)
                result[key_name] = res_a.get(chosen)
        except Exception as exc:
            print(f"  [Info] Bo qua {key_name} ({exc})", flush=True)

    # LBH-123-AI 3D Latent Upscaler + templates
    try:
        print(f"[3/5] Dang tai 3D Latent Upscaler ({HF_LATENT_UP_REPO})...", flush=True)
        lu_files = api.list_repo_files(repo_id=HF_LATENT_UP_REPO)
        lu_map = {pathlib.PurePosixPath(f).name: f for f in lu_files}
        weight_cands = [n for n in lu_map if n.lower().endswith((".safetensors", ".pth", ".pt"))]
        chosen_lu = next(
            (n for n in weight_cands if "3d" in n.lower() and ("bf16" in n.lower() or "fp16" in n.lower())),
            None,
        ) or next((n for n in weight_cands if "3d" in n.lower()), None) or (weight_cands[0] if weight_cands else None)
        if chosen_lu:
            res_lu = download_from_hf_repo(HF_LATENT_UP_REPO, [("latent_upscale_models", chosen_lu, False)], lu_map)
            result["latent_upscaler"] = res_lu.get(chosen_lu)

        for fpath in lu_files:
            if fpath.lower().endswith(".json"):
                try:
                    local_json = hf_hub_download(repo_id=HF_LATENT_UP_REPO, filename=fpath, local_dir="/content/.hf_stage")
                    result["latent_templates"][pathlib.PurePosixPath(fpath).name] = json.loads(
                        pathlib.Path(local_json).read_text(encoding="utf-8")
                    )
                except Exception:
                    pass
        shutil.rmtree("/content/.hf_stage", ignore_errors=True)
    except Exception as exc:
        print(f"  [Warn] Loi tai 3D Latent Upscaler ({exc})", flush=True)

    # Face detector YOLO for FaceRefine
    try:
        det_files = api.list_repo_files(repo_id=HF_FACE_DET_REPO)
        det_map = {pathlib.PurePosixPath(f).name: f for f in det_files}
        for det_cand in ("face_yolov8m.pt", "face_yolov8n.pt"):
            if det_cand in det_map:
                res_det = download_from_hf_repo(HF_FACE_DET_REPO, [("ultralytics/bbox", det_cand, False)], det_map)
                if det_cand in res_det:
                    result["face_detector"] = det_cand
                    break
    except Exception as exc:
        print(f"  [Info] Bo qua Face Detector YOLO ({exc})", flush=True)

    print(f"[3/5] Dang tai model Upscale 2x ({UPSCALER_NAME})...", flush=True)
    result["upscaler"] = download_upscaler_model()

    print(f"[3/5] Dang kiem tra & tai weights MiniMax H3 Image ({HF_IMAGE_REPO})...", flush=True)
    try:
        image_files = api.list_repo_files(repo_id=HF_IMAGE_REPO)
        image_map = {pathlib.PurePosixPath(f).name: f for f in image_files}
        img_candidates = [
            img_preferred,
            "minimax_h3_image_pruned_int8_convrot.safetensors",
            "minimax_h3_image_pruned_w4a8.safetensors",
            "minimax_h3_image_pruned_bf16.safetensors",
        ]
        chosen_img_model = next((c for c in img_candidates if c in image_map), None)
        if chosen_img_model:
            image_items: list[tuple[str, str, bool]] = [
                ("diffusion_models", chosen_img_model, True),
                ("vae", "minimax_h3_image_vae_fp16.safetensors", True),
            ]
            if need_pe_model:
                for pe_cand in (
                    "qwen3.5_9b_w4a8_gptq.safetensors",
                    "qwen3.8_27b_minimax_h3_image_pe_w4a8_gptq.safetensors",
                ):
                    if pe_cand in image_map:
                        image_items.append(("text_encoders", pe_cand, False))
                        break
            resolved_img = download_from_hf_repo(HF_IMAGE_REPO, image_items, image_map)
            if chosen_img_model in resolved_img:
                result["img_model"] = chosen_img_model
    except Exception as exc:
        print(f"  [Warn] Loi tai MiniMax H3 Image ({exc})", flush=True)

    return result


# ---------------------------------------------------------------------------
# Graph inspection & splicing helpers (support both list links and dict links)
# ---------------------------------------------------------------------------

def _uses_dict_links(container: dict) -> bool:
    links = container.get("links") or []
    return bool(links and isinstance(links[0], dict))


def _get_link_parts(link) -> tuple[int, int, int, int, int, str]:
    if isinstance(link, dict):
        return (
            int(link["id"]),
            int(link["origin_id"]),
            int(link["origin_slot"]),
            int(link["target_id"]),
            int(link["target_slot"]),
            str(link.get("type", "*")),
        )
    return (
        int(link[0]),
        int(link[1]),
        int(link[2]),
        int(link[3]),
        int(link[4]),
        str(link[5]) if len(link) > 5 else "*",
    )


def _set_link_origin(link, origin_id: int, origin_slot: int) -> None:
    if isinstance(link, dict):
        link["origin_id"] = origin_id
        link["origin_slot"] = origin_slot
    else:
        link[1] = origin_id
        link[2] = origin_slot


def _set_link_target(link, target_id: int, target_slot: int) -> None:
    if isinstance(link, dict):
        link["target_id"] = target_id
        link["target_slot"] = target_slot
    else:
        link[3] = target_id
        link[4] = target_slot


def _append_link(
    container: dict,
    link_id: int,
    origin_id: int,
    origin_slot: int,
    target_id: int,
    target_slot: int,
    link_type: str,
) -> None:
    links = container.setdefault("links", [])
    if _uses_dict_links(container):
        links.append(
            {
                "id": link_id,
                "origin_id": origin_id,
                "origin_slot": origin_slot,
                "target_id": target_id,
                "target_slot": target_slot,
                "type": link_type,
            }
        )
    else:
        links.append([link_id, origin_id, origin_slot, target_id, target_slot, link_type])


def _next_node_id(wf: dict, container: dict) -> int:
    nodes = container.get("nodes") or []
    max_local = max((int(n.get("id", 0)) for n in nodes if str(n.get("id", "")).isdigit()), default=0)
    max_wf = int(wf.get("last_node_id", 0)) if str(wf.get("last_node_id", "")).isdigit() else 0
    new_id = max(max_local, max_wf) + 1
    wf["last_node_id"] = new_id
    return new_id


def _next_link_id(wf: dict, container: dict) -> int:
    links = container.get("links") or []
    max_local = max((_get_link_parts(lk)[0] for lk in links), default=0)
    max_wf = int(wf.get("last_link_id", 0)) if str(wf.get("last_link_id", "")).isdigit() else 0
    new_id = max(max_local, max_wf) + 1
    wf["last_link_id"] = new_id
    return new_id


def _next_order(container: dict) -> int:
    nodes = container.get("nodes") or []
    return max((int(n.get("order", 0)) for n in nodes if isinstance(n.get("order"), int)), default=0) + 1


def _graph_containers(wf: dict) -> list[dict]:
    containers: list[dict] = []
    if isinstance(wf.get("nodes"), list):
        containers.append(wf)
    for sg in wf.get("definitions", {}).get("subgraphs", []):
        if isinstance(sg, dict) and isinstance(sg.get("nodes"), list):
            containers.append(sg)
    return containers


def _set_widget_by_name(node: dict, target_names: tuple[str, ...], value) -> bool:
    """Update an unlinked widget value by inspecting node['inputs'] widget definitions."""
    wv = node.get("widgets_values")
    if isinstance(wv, dict):
        for name in target_names:
            if name in wv:
                wv[name] = value
                return True
        return False

    if not isinstance(wv, list):
        return False

    widget_inputs = [
        inp for inp in (node.get("inputs") or [])
        if isinstance(inp, dict) and isinstance(inp.get("widget"), dict)
    ]
    if not widget_inputs:
        return False

    has_extra_control = len(wv) > len(widget_inputs)
    idx = 0
    for inp in widget_inputs:
        wname = str(inp["widget"].get("name", ""))
        if wname in target_names and idx < len(wv):
            wv[idx] = value
            return True
        idx += 1
        if has_extra_control and wname in ("seed", "noise_seed"):
            idx += 1
    return False


def wire_turbo_lora(wf: dict, container: dict, lora_name: str, turbo_steps: int) -> bool:
    """Splice or activate LoraLoaderModelOnly right after UNETLoader inside container."""
    nodes = container.get("nodes") or []
    existing_loras = [n for n in nodes if n.get("type") in ("LoraLoaderModelOnly", "LoraLoader")]
    if existing_loras:
        for lora_node in existing_loras:
            lora_node["mode"] = 0
            wv = lora_node.get("widgets_values")
            if isinstance(wv, list) and len(wv) >= 2:
                wv[0] = lora_name
                wv[1] = 1.0
                if lora_node.get("type") == "LoraLoader" and len(wv) >= 3:
                    wv[2] = 1.0
            elif isinstance(wv, dict):
                wv["lora_name"] = lora_name
                if "strength_model" in wv:
                    wv["strength_model"] = 1.0
                if "strength_clip" in wv:
                    wv["strength_clip"] = 1.0
        return True

    unet_node = next((n for n in nodes if n.get("type") == "UNETLoader"), None)
    if not unet_node:
        return False

    unet_id = int(unet_node["id"])
    links = container.get("links") or []
    outgoing = [lk for lk in links if _get_link_parts(lk)[1] == unet_id and _get_link_parts(lk)[2] == 0]
    if not outgoing:
        return False

    lora_id = _next_node_id(wf, container)
    new_link_id = _next_link_id(wf, container)

    old_link_ids = [_get_link_parts(lk)[0] for lk in outgoing]
    for lk in outgoing:
        _set_link_origin(lk, lora_id, 0)

    unet_pos = unet_node.get("pos") or [0, 0]
    unet_size = unet_node.get("size") or [320, 80]
    lora_x = (unet_pos[0] if isinstance(unet_pos, list) else 0) + (unet_size[0] if isinstance(unet_size, list) else 320) + 40
    lora_y = unet_pos[1] if isinstance(unet_pos, list) and len(unet_pos) >= 2 else 0

    lora_node = {
        "id": lora_id,
        "type": "LoraLoaderModelOnly",
        "pos": [lora_x, lora_y],
        "size": [340, 82],
        "flags": {},
        "order": _next_order(container),
        "mode": 0,
        "inputs": [{"name": "model", "type": "MODEL", "link": new_link_id}],
        "outputs": [{"name": "MODEL", "type": "MODEL", "slot_index": 0, "links": old_link_ids}],
        "title": f"Turbo LoRA ({turbo_steps}-Step - Ctrl+B de tat)",
        "properties": {"Node name for S&R": "LoraLoaderModelOnly"},
        "widgets_values": [lora_name, 1.0],
        "color": "#232",
        "bgcolor": "#353",
    }
    nodes.append(lora_node)

    outputs = unet_node.get("outputs")
    if isinstance(outputs, list) and len(outputs) > 0 and isinstance(outputs[0], dict):
        outputs[0]["links"] = [new_link_id]

    _append_link(container, new_link_id, unet_id, 0, lora_id, 0, "MODEL")
    return True


def apply_sampling_params(
    container: dict,
    turbo_steps: int | None = None,
    target_megapixels: float = 0.5,
) -> None:
    """Set base megapixel (and optionally steps/cfg/scheduler when not using Pika native sigmas)."""
    nodes = container.get("nodes") or []
    links = container.get("links") or []
    nodes_by_id = {int(n["id"]): n for n in nodes if "id" in n}
    link_by_id = {_get_link_parts(lk)[0]: _get_link_parts(lk) for lk in links}

    def update_linked_primitive(node: dict, input_names: tuple[str, ...], val) -> bool:
        for inp in node.get("inputs") or []:
            if not isinstance(inp, dict):
                continue
            wname = inp.get("widget", {}).get("name") if isinstance(inp.get("widget"), dict) else None
            iname = inp.get("name")
            if (iname in input_names or wname in input_names) and inp.get("link") is not None:
                lk = link_by_id.get(int(inp["link"]))
                if lk:
                    src = nodes_by_id.get(lk[1])
                    if src and str(src.get("type", "")).startswith("Primitive"):
                        wv = src.get("widgets_values")
                        if isinstance(wv, list) and wv:
                            wv[0] = val
                            return True
        return False

    for node in nodes:
        ntype = str(node.get("type", ""))
        title_low = str(node.get("title", "")).lower()

        if ntype in ("PrimitiveInt", "PrimitiveFloat", "PrimitiveNode"):
            wv = node.get("widgets_values")
            if isinstance(wv, list) and wv:
                if "megapixel" in title_low:
                    wv[0] = float(target_megapixels)
                elif turbo_steps is not None:
                    if "step" in title_low:
                        wv[0] = int(turbo_steps)
                    elif "cfg" in title_low:
                        wv[0] = 1.0
            continue

        if not update_linked_primitive(node, ("megapixels", "megapixel"), float(target_megapixels)):
            _set_widget_by_name(node, ("megapixels", "megapixel"), float(target_megapixels))

        if turbo_steps is None:
            continue

        if ntype == "CFGGuider":
            if not update_linked_primitive(node, ("cfg",), 1.0):
                if not _set_widget_by_name(node, ("cfg",), 1.0):
                    wv = node.get("widgets_values")
                    if isinstance(wv, list) and wv:
                        wv[0] = 1.0
        elif ntype == "BasicScheduler":
            _set_widget_by_name(node, ("scheduler",), "simple")
            if not update_linked_primitive(node, ("steps",), int(turbo_steps)):
                if not _set_widget_by_name(node, ("steps",), int(turbo_steps)):
                    wv = node.get("widgets_values")
                    if isinstance(wv, list) and len(wv) >= 2:
                        wv[0] = "simple"
                        wv[1] = int(turbo_steps)
        elif ntype == "KSampler":
            if not update_linked_primitive(node, ("steps",), int(turbo_steps)):
                _set_widget_by_name(node, ("steps",), int(turbo_steps))
            if not update_linked_primitive(node, ("cfg",), 1.0):
                _set_widget_by_name(node, ("cfg",), 1.0)
            _set_widget_by_name(node, ("scheduler",), "simple")
        else:
            if not update_linked_primitive(node, ("steps",), int(turbo_steps)):
                _set_widget_by_name(node, ("steps",), int(turbo_steps))
            if not update_linked_primitive(node, ("cfg",), 1.0):
                _set_widget_by_name(node, ("cfg",), 1.0)


def wire_auto_neutral_bg(wf: dict, container: dict) -> bool:
    """Insert H3AutoNeutralBG right after the first LoadImage node in container."""
    nodes = container.get("nodes") or []
    if any(n.get("type") == "H3AutoNeutralBG" for n in nodes):
        return True

    links = container.get("links") or []
    for load_node in nodes:
        if load_node.get("type") != "LoadImage":
            continue
        load_id = int(load_node["id"])
        outgoing = [lk for lk in links if _get_link_parts(lk)[1] == load_id and _get_link_parts(lk)[2] == 0]
        if not outgoing:
            continue

        bg_id = _next_node_id(wf, container)
        new_link_id = _next_link_id(wf, container)
        old_link_ids = [_get_link_parts(lk)[0] for lk in outgoing]
        for lk in outgoing:
            _set_link_origin(lk, bg_id, 0)

        lpos = load_node.get("pos") or [0, 0]
        lsize = load_node.get("size") or [280, 300]
        bg_x = (lpos[0] if isinstance(lpos, list) else 0) + (lsize[0] if isinstance(lsize, list) else 280) + 35
        bg_y = lpos[1] if isinstance(lpos, list) and len(lpos) >= 2 else 0

        bg_node = {
            "id": bg_id,
            "type": "H3AutoNeutralBG",
            "pos": [bg_x, bg_y],
            "size": [270, 98],
            "flags": {},
            "order": _next_order(container),
            "mode": 0,
            "inputs": [{"name": "image", "type": "IMAGE", "link": new_link_id}],
            "outputs": [{"name": "IMAGE", "type": "IMAGE", "slot_index": 0, "links": old_link_ids}],
            "title": "Auto Tach Nen Xam (Ctrl+B de tat)",
            "properties": {"Node name for S&R": "H3AutoNeutralBG"},
            "widgets_values": [True, 0.5],
            "color": "#232",
            "bgcolor": "#353",
        }
        nodes.append(bg_node)

        outputs = load_node.get("outputs")
        if isinstance(outputs, list) and len(outputs) > 0 and isinstance(outputs[0], dict):
            outputs[0]["links"] = [new_link_id]

        _append_link(container, new_link_id, load_id, 0, bg_id, 0, "IMAGE")
        return True
    return False


def wire_video_upscaler(wf: dict, container: dict, upscale_model_name: str, bypassed: bool = True) -> bool:
    """Insert UpscaleModelLoader + ImageUpscaleWithModel before CreateVideo/VHS_VideoCombine."""
    nodes = container.get("nodes") or []
    if any(n.get("type") == "ImageUpscaleWithModel" for n in nodes):
        return True

    video_node = next((n for n in nodes if n.get("type") in ("CreateVideo", "VHS_VideoCombine")), None)
    if not video_node:
        return False

    inputs = video_node.get("inputs") or []
    img_slot_idx = None
    orig_link_id = None
    for idx, inp in enumerate(inputs):
        if isinstance(inp, dict) and inp.get("type") == "IMAGE" and inp.get("link") is not None:
            img_slot_idx = idx
            orig_link_id = int(inp["link"])
            break

    if img_slot_idx is None or orig_link_id is None:
        return False

    links = container.get("links") or []
    orig_link = next((lk for lk in links if _get_link_parts(lk)[0] == orig_link_id), None)
    if orig_link is None:
        return False

    loader_id = _next_node_id(wf, container)
    upscale_id = _next_node_id(wf, container)
    link_model_id = _next_link_id(wf, container)
    link_upscaled_id = _next_link_id(wf, container)

    vpos = video_node.get("pos") or [0, 0]
    vx = vpos[0] if isinstance(vpos, list) and len(vpos) >= 1 else 0
    vy = vpos[1] if isinstance(vpos, list) and len(vpos) >= 2 else 0
    node_mode = 4 if bypassed else 0

    loader_node = {
        "id": loader_id,
        "type": "UpscaleModelLoader",
        "pos": [vx - 700, vy - 150],
        "size": [315, 58],
        "flags": {},
        "order": _next_order(container),
        "mode": 0,
        "inputs": [],
        "outputs": [{"name": "UPSCALE_MODEL", "type": "UPSCALE_MODEL", "slot_index": 0, "links": [link_model_id]}],
        "title": "Load Upscaler 2x (RealESRGAN)",
        "properties": {"Node name for S&R": "UpscaleModelLoader"},
        "widgets_values": [upscale_model_name],
        "color": "#223",
        "bgcolor": "#335",
    }

    upscale_title = (
        "Upscale 2x RealESRGAN (Mac dinh TAT - Ctrl+B de bat)"
        if bypassed
        else "Upscale 2x RealESRGAN (Ctrl+B de tat/bat)"
    )

    upscale_node = {
        "id": upscale_id,
        "type": "ImageUpscaleWithModel",
        "pos": [vx - 340, vy - 40],
        "size": [300, 54],
        "flags": {},
        "order": _next_order(container),
        "mode": node_mode,
        "inputs": [
            {"name": "upscale_model", "type": "UPSCALE_MODEL", "link": link_model_id},
            {"name": "image", "type": "IMAGE", "link": orig_link_id},
        ],
        "outputs": [{"name": "IMAGE", "type": "IMAGE", "slot_index": 0, "links": [link_upscaled_id]}],
        "title": upscale_title,
        "properties": {"Node name for S&R": "ImageUpscaleWithModel"},
        "widgets_values": [],
        "color": "#223",
        "bgcolor": "#335",
    }

    _set_link_target(orig_link, upscale_id, 1)
    inputs[img_slot_idx]["link"] = link_upscaled_id

    _append_link(container, link_model_id, loader_id, 0, upscale_id, 0, "UPSCALE_MODEL")
    _append_link(container, link_upscaled_id, upscale_id, 0, int(video_node["id"]), img_slot_idx, "IMAGE")

    nodes.extend([loader_node, upscale_node])
    return True


def wire_color_balance(wf: dict, container: dict) -> bool:
    """Insert H3AutoColorBalance right before ImageUpscaleWithModel or CreateVideo/VHS_VideoCombine."""
    nodes = container.get("nodes") or []
    if any(n.get("type") == "H3AutoColorBalance" for n in nodes):
        return True

    target_node = next((n for n in nodes if n.get("type") == "ImageUpscaleWithModel"), None)
    if target_node is None:
        target_node = next((n for n in nodes if n.get("type") in ("CreateVideo", "VHS_VideoCombine")), None)
    if target_node is None:
        return False

    inputs = target_node.get("inputs") or []
    img_slot_idx = None
    orig_link_id = None
    for idx, inp in enumerate(inputs):
        if isinstance(inp, dict) and inp.get("type") == "IMAGE" and inp.get("link") is not None:
            img_slot_idx = idx
            orig_link_id = int(inp["link"])
            break

    if img_slot_idx is None or orig_link_id is None:
        return False

    links = container.get("links") or []
    orig_link = next((lk for lk in links if _get_link_parts(lk)[0] == orig_link_id), None)
    if orig_link is None:
        return False

    cb_id = _next_node_id(wf, container)
    link_out_id = _next_link_id(wf, container)

    # Optional reference_image from same container (prefer H3AutoNeutralBG, else LoadImage)
    ref_node = next((n for n in nodes if n.get("type") == "H3AutoNeutralBG"), None)
    if ref_node is None:
        ref_node = next((n for n in nodes if n.get("type") == "LoadImage"), None)

    ref_link_id = None
    if ref_node is not None and isinstance(ref_node.get("outputs"), list) and ref_node["outputs"]:
        ref_link_id = _next_link_id(wf, container)
        ref_out_links = ref_node["outputs"][0].setdefault("links", [])
        if isinstance(ref_out_links, list):
            ref_out_links.append(ref_link_id)
        _append_link(container, ref_link_id, int(ref_node["id"]), 0, cb_id, 1, "IMAGE")

    tpos = target_node.get("pos") or [0, 0]
    tx = tpos[0] if isinstance(tpos, list) and len(tpos) >= 1 else 0
    ty = tpos[1] if isinstance(tpos, list) and len(tpos) >= 2 else 0

    cb_node = {
        "id": cb_id,
        "type": "H3AutoColorBalance",
        "pos": [tx - 350, ty + 70],
        "size": [300, 178],
        "flags": {},
        "order": _next_order(container),
        "mode": 0,
        "inputs": [
            {"name": "images", "type": "IMAGE", "link": orig_link_id},
            {"name": "reference_image", "type": "IMAGE", "link": ref_link_id, "shape": 7},
        ],
        "outputs": [{"name": "IMAGE", "type": "IMAGE", "slot_index": 0, "links": [link_out_id]}],
        "title": "Khu Am Do & Can Bang Da (Ctrl+B de tat)",
        "properties": {"Node name for S&R": "H3AutoColorBalance"},
        "widgets_values": [0.16, 0.95, 1.03, 0.15, 0.25],
        "color": "#323",
        "bgcolor": "#535",
    }

    _set_link_target(orig_link, cb_id, 0)
    inputs[img_slot_idx]["link"] = link_out_id
    _append_link(container, link_out_id, cb_id, 0, int(target_node["id"]), img_slot_idx, "IMAGE")

    nodes.append(cb_node)
    return True


def ensure_image_preview(wf: dict) -> bool:
    """Ensure image workflows always have an active, large PreviewImage node visible on canvas."""
    containers = _graph_containers(wf)
    changed = False

    def attach_output_node(
        container: dict,
        src_node: dict,
        src_slot: int,
        node_type: str,
        title: str,
        pos_xy: list[int],
        size_wh: list[int],
        widgets: list,
    ) -> None:
        nodes = container.setdefault("nodes", [])
        src_id = int(src_node["id"])
        new_id = _next_node_id(wf, container)
        new_link_id = _next_link_id(wf, container)

        outputs = src_node.get("outputs")
        if isinstance(outputs, list) and 0 <= src_slot < len(outputs) and isinstance(outputs[src_slot], dict):
            out_links = outputs[src_slot].setdefault("links", [])
            if isinstance(out_links, list):
                out_links.append(new_link_id)

        new_node = {
            "id": new_id,
            "type": node_type,
            "pos": pos_xy,
            "size": size_wh,
            "flags": {},
            "order": _next_order(container),
            "mode": 0,
            "inputs": [{"name": "images", "type": "IMAGE", "link": new_link_id}],
            "outputs": [],
            "title": title,
            "properties": {"Node name for S&R": node_type},
            "widgets_values": widgets,
            "color": "#223",
            "bgcolor": "#335",
        }
        nodes.append(new_node)
        _append_link(container, new_link_id, src_id, src_slot, new_id, 0, "IMAGE")

    # 1. Activate, uncollapse, and enlarge any existing SaveImage / PreviewImage nodes;
    #    if a container only has SaveImage, branch a dedicated large PreviewImage beside it.
    for container in containers:
        nodes = container.get("nodes") or []
        links = container.get("links") or []
        nodes_by_id = {int(n["id"]): n for n in nodes if "id" in n}
        link_by_id = {_get_link_parts(lk)[0]: _get_link_parts(lk) for lk in links}

        existing_preview = [n for n in nodes if n.get("type") == "PreviewImage"]
        existing_save = [n for n in nodes if n.get("type") == "SaveImage"]

        for node in existing_preview + existing_save:
            node["mode"] = 0
            flags = node.get("flags")
            if isinstance(flags, dict):
                flags.pop("collapsed", None)
            sz = node.get("size")
            if isinstance(sz, list) and len(sz) >= 2:
                node["size"] = [max(int(sz[0]), 480), max(int(sz[1]), 540)]
            else:
                node["size"] = [480, 540]
            changed = True

        if existing_save and not existing_preview:
            save_node = existing_save[0]
            img_link_id = None
            for inp in save_node.get("inputs") or []:
                if isinstance(inp, dict) and inp.get("type") == "IMAGE" and inp.get("link") is not None:
                    img_link_id = int(inp["link"])
                    break
            if img_link_id is not None and img_link_id in link_by_id:
                _, orig_id, orig_slot, _, _, _ = link_by_id[img_link_id]
                src_node = nodes_by_id.get(orig_id)
                if src_node is not None:
                    spos = save_node.get("pos") or [0, 0]
                    sx = int(spos[0]) if isinstance(spos, list) and len(spos) >= 1 else 0
                    sy = int(spos[1]) if isinstance(spos, list) and len(spos) >= 2 else 0
                    ssize = save_node.get("size") or [480, 540]
                    sw = int(ssize[0]) if isinstance(ssize, list) and len(ssize) >= 1 else 480
                    attach_output_node(
                        container,
                        src_node,
                        orig_slot,
                        "PreviewImage",
                        "Xem Truoc Anh (Preview)",
                        [sx + sw + 40, sy],
                        [520, 560],
                        [],
                    )
                    changed = True

    has_any_save = any(
        n.get("type") == "SaveImage"
        for c in containers
        for n in (c.get("nodes") or [])
    )
    has_top_preview_or_save = any(
        n.get("type") in ("PreviewImage", "SaveImage")
        for n in (wf.get("nodes") or [])
    )

    # 2. If top-level has neither PreviewImage nor SaveImage, attach to last top-level IMAGE output.
    if not has_top_preview_or_save and isinstance(wf.get("nodes"), list):
        skip_types = {"LoadImage", "LoadImageMask", "EmptyImage"}
        candidate_node = None
        candidate_slot = 0
        for node in reversed(wf["nodes"]):
            if str(node.get("type", "")) in skip_types:
                continue
            for s_idx, out in enumerate(node.get("outputs") or []):
                if isinstance(out, dict) and out.get("type") == "IMAGE":
                    candidate_node = node
                    candidate_slot = s_idx
                    break
            if candidate_node is not None:
                break

        if candidate_node is not None:
            npos = candidate_node.get("pos") or [0, 0]
            nsize = candidate_node.get("size") or [320, 200]
            nx = int(npos[0]) if isinstance(npos, list) and len(npos) >= 1 else 0
            ny = int(npos[1]) if isinstance(npos, list) and len(npos) >= 2 else 0
            nw = int(nsize[0]) if isinstance(nsize, list) and len(nsize) >= 1 else 320
            attach_output_node(
                wf,
                candidate_node,
                candidate_slot,
                "PreviewImage",
                "Xem Truoc Anh (Preview)",
                [nx + nw + 60, ny],
                [520, 560],
                [],
            )
            if not has_any_save:
                attach_output_node(
                    wf,
                    candidate_node,
                    candidate_slot,
                    "SaveImage",
                    "Save Image",
                    [nx + nw + 60, ny + 600],
                    [480, 540],
                    ["MiniMax_H3_Image"],
                )
            changed = True

    # 3. Last-resort fallback inside subgraphs if still no PreviewImage anywhere.
    has_any_preview_or_save = any(
        n.get("type") in ("PreviewImage", "SaveImage")
        for c in containers
        for n in (c.get("nodes") or [])
    )
    if not has_any_preview_or_save:
        for container in containers[1:]:
            nodes = container.get("nodes") or []
            vae_node = next((n for n in reversed(nodes) if n.get("type") in ("VAEDecode", "VAEDecodeTiled")), None)
            if vae_node is not None:
                npos = vae_node.get("pos") or [0, 0]
                nx = int(npos[0]) if isinstance(npos, list) and len(npos) >= 1 else 0
                ny = int(npos[1]) if isinstance(npos, list) and len(npos) >= 2 else 0
                attach_output_node(
                    container,
                    vae_node,
                    0,
                    "PreviewImage",
                    "Xem Truoc Anh (Preview)",
                    [nx + 360, ny],
                    [520, 560],
                    [],
                )
                attach_output_node(
                    container,
                    vae_node,
                    0,
                    "SaveImage",
                    "Save Image",
                    [nx + 360, ny + 600],
                    [480, 540],
                    ["MiniMax_H3_Image"],
                )
                changed = True
                break

    return changed


def patch_workflow_json(
    wf: dict,
    fl2va_name: str,
    ref2va_name: str,
    models_info: dict,
    gpu_name: str,
    vram_gb: float,
    precision_label: str,
    pe_model_name: str | None = None,
    turbo_lora_name: str | None = None,
    turbo_steps: int | None = None,
    target_megapixels: float | None = 0.5,
    wire_neutral_bg: bool = False,
    wire_upscale: bool = True,
    upscale_bypassed: bool = True,
    wire_color: bool = True,
    is_image_workflow: bool = False,
) -> dict:
    """Point workflow loaders to downloaded weights, splice Pro nodes, and inject Vietnamese Note."""
    img_model_name = models_info.get("img_model") or "minimax_h3_image_pruned_int8_convrot.safetensors"
    pika_fl2va = models_info.get("pika_fl2va") or PIKA_FL2VA_LORA
    pika_ref2va = models_info.get("pika_ref2va") or PIKA_REF2VA_LORA
    latent_upscaler = models_info.get("latent_upscaler")
    realism_lora = models_info.get("realism_lora")
    face_detector = models_info.get("face_detector") or "face_yolov8m.pt"
    upscaler_name = models_info.get("upscaler") or UPSCALER_NAME

    replacements = [
        ("pika_h3_flex_fl2va", pika_fl2va),
        ("pika_h3_flex_ref2va", pika_ref2va),
        ("fl2va", fl2va_name),
        ("ref2va", ref2va_name),
        ("minimax_h3_image_vae", "minimax_h3_image_vae_fp16.safetensors"),
        ("minimax_h3_image", img_model_name),
        ("qwen3vl", "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors"),
        ("video_vae", "minimax_h3_video_vae_fp16.safetensors"),
        ("audio_vae", "minimax_h3_audio_vae_fp32.safetensors"),
    ]
    if pe_model_name:
        replacements.extend([("qwen3.8", pe_model_name), ("qwen3.5", pe_model_name)])
    if latent_upscaler:
        replacements.extend([("3d_conv", latent_upscaler), ("2d_conv", latent_upscaler), ("latent_upscal", latent_upscaler)])
    if realism_lora:
        replacements.append(("realism", realism_lora))

    def map_model_filename(val: str) -> str:
        low = val.lower()
        if "face_yolov8" in low and face_detector:
            return face_detector
        if not low.endswith((".safetensors", ".pth", ".pt")):
            return val
        for key, target in replacements:
            if key in low and target:
                return target
        return val

    def process_nodes(nodes: list[dict]) -> None:
        for node in nodes:
            wv = node.get("widgets_values")
            if isinstance(wv, list):
                node["widgets_values"] = [
                    map_model_filename(item) if isinstance(item, str) else item for item in wv
                ]
            elif isinstance(wv, dict):
                for k, v in list(wv.items()):
                    if isinstance(v, str):
                        wv[k] = map_model_filename(v)

            props = node.get("properties")
            if isinstance(props, dict) and isinstance(props.get("models"), list):
                if node.get("mode", 0) != 0 and not pe_model_name:
                    props["models"] = [
                        m for m in props["models"]
                        if isinstance(m, dict) and not any(k in str(m.get("name", "")).lower() for k in ("qwen3.8", "qwen3.5"))
                    ]
                for model_entry in props["models"]:
                    if isinstance(model_entry, dict) and isinstance(model_entry.get("name"), str):
                        model_entry["name"] = map_model_filename(model_entry["name"])
                        model_entry.pop("url", None)

    containers = _graph_containers(wf)
    for container in containers:
        process_nodes(container["nodes"])

    if not is_image_workflow:
        for container in containers:
            if wire_neutral_bg:
                wire_auto_neutral_bg(wf, container)
            if turbo_lora_name and turbo_steps:
                wire_turbo_lora(wf, container, turbo_lora_name, turbo_steps)
            if target_megapixels is not None or turbo_steps is not None:
                apply_sampling_params(
                    container,
                    turbo_steps=turbo_steps,
                    target_megapixels=target_megapixels if target_megapixels is not None else 0.5,
                )
            if wire_upscale:
                wire_video_upscaler(wf, container, upscaler_name, bypassed=upscale_bypassed)
            if wire_color:
                wire_color_balance(wf, container)
    else:
        ensure_image_preview(wf)

    top_nodes = wf.get("nodes")
    if isinstance(top_nodes, list):
        top_nodes = [
            n for n in top_nodes
            if not str(n.get("title", "")).startswith("Huong dan nhanh MiniMax H3")
        ]
        xs = [n["pos"][0] for n in top_nodes if isinstance(n.get("pos"), list) and len(n["pos"]) >= 2]
        ys = [n["pos"][1] for n in top_nodes if isinstance(n.get("pos"), list) and len(n["pos"]) >= 2]
        note_x = (min(xs) - 480) if xs else -480
        note_y = min(ys) if ys else 0
        new_id = _next_node_id(wf, wf)

        realism_tip = (
            f"- Realism LoRA da tai san: {realism_lora} (them tu khoa 'r34l1sm' vao prompt neu gan them LoRA nay).\n"
            if realism_lora else ""
        )
        combat_loras = [
            n
            for n in (
                models_info.get("combat_lora"),
                models_info.get("weapon_lora"),
                models_info.get("gunfu_lora"),
            )
            if n
        ]
        combat_tip = (
            f"- Action/Combat LoRAs da tai san: {', '.join(combat_loras)} (chon trong Tab 3 cua H3 Director).\n"
            if combat_loras else ""
        )
        note_text = (
            f"GPU Colab: {gpu_name} ({vram_gb:.0f} GB VRAM) | Weights: {precision_label}\n\n"
            "BO 8 WORKFLOW MINIMAX H3 FULL PRO (Phim W hoac menu Workflows):\n"
            "1. 01_MiniMax_H3_FL2VA_T2V_Pro.json -> Mac dinh: Pika Flex 6-step + Khu am do (Upscale 2x tat san)\n"
            "2. 02_MiniMax_H3_FL2VA_I2V_Pro.json -> Anh dau/cuoi + Pika Flex 6-step + Khu am do (Upscale 2x tat san)\n"
            "3. 03_MiniMax_H3_Ref2VA_Pro.json -> Auto Tach nen + Pika Flex 6-step + Khu am do (Upscale 2x tat san)\n"
            "4. 04_MiniMax_H3_3D_Latent_Upscale_I2V.json -> 2-Pass 3D Latent Upscale (da/toc sieu that)\n"
            "5. 05_MiniMax_H3_3D_Latent_Upscale_Ref2VA.json -> Auto Tach nen + 2-Pass 3D Latent Upscale\n"
            "6. 06_MiniMax_H3_FaceRefine_PostProcess.json -> Cuu net mat canh xa + khoa Lip-sync\n"
            "7. 07_MiniMax_H3_Image_T2I.json -> Tao anh MiniMax H3 Image (6-step)\n"
            "8. 08_MiniMax_H3_Image_Edit.json -> Sua anh / ghep tham chieu MiniMax H3 Image\n\n"
            "MEO DIEU KHIEN NHANH:\n"
            "- Click vao node bat ky (Auto Tach Nen Xam / Khu Am Do / Upscale 2x) roi bam Ctrl+B de tat/bat nhanh.\n"
            "- Dung Ref2VA / Image Edit: go the <Picture 1>, <Video 1>, <Audio 1> trong prompt.\n"
            f"{realism_tip}"
            f"{combat_tip}"
            "- Xong viec nho bam [S] o launcher hoac chay Stop-ComfyH3.bat de tai video & tat GPU."
        )
        note_node = {
            "id": new_id,
            "type": "Note",
            "pos": [note_x, note_y],
            "size": [450, 420],
            "flags": {},
            "order": _next_order(wf),
            "mode": 0,
            "inputs": [],
            "outputs": [],
            "title": "Huong dan nhanh MiniMax H3 Full Pro",
            "properties": {"text": ""},
            "widgets_values": [note_text],
            "color": "#223",
            "bgcolor": "#335",
        }
        top_nodes.append(note_node)
        wf["nodes"] = top_nodes

    return wf


def _find_repo_workflows(search_dir: pathlib.Path) -> list[pathlib.Path]:
    if not search_dir.exists():
        return []
    return sorted(search_dir.rglob("*.json"))


def _pick_template_from_dict(templates: dict[str, dict], keywords: tuple[str, ...]) -> dict | None:
    for fname, data in templates.items():
        low = fname.lower()
        if any(k in low for k in keywords):
            return json.loads(json.dumps(data))
    return None


def install_workflows_and_autoloader(
    fl2va_name: str,
    ref2va_name: str,
    models_info: dict,
    pe_model_name: str | None,
    gpu_name: str,
    vram_gb: float,
    precision: str,
    prefetched_templates: dict[str, dict | None],
) -> None:
    """Patch and save all 8 Pro workflows and install comfy_h3_autoloader + Pro nodes."""
    print("[4/5] Dang toi uu hoa bo 8 workflow Full Pro (Pika + 3D Latent + FaceRefine + Color + Image)...", flush=True)
    wf_dir = COMFY_DIR / "user" / "default" / "workflows"
    wf_dir.mkdir(parents=True, exist_ok=True)

    for legacy_name in LEGACY_WORKFLOW_FILES:
        legacy_path = wf_dir / legacy_name
        if legacy_path.exists():
            legacy_path.unlink()

    # Load 3D latent templates from HF repo or cloned custom_node folder
    lu_templates: dict[str, dict] = dict(models_info.get("latent_templates") or {})
    if not lu_templates:
        for jp in _find_repo_workflows(COMFY_DIR / "custom_nodes" / "Comfyui_Minimax_h3_latent_Upscaler"):
            try:
                lu_templates[jp.name] = json.loads(jp.read_text(encoding="utf-8"))
            except Exception:
                pass

    # Load FaceRefine templates from cloned custom_node folder
    fr_templates: dict[str, dict] = {}
    for jp in _find_repo_workflows(COMFY_DIR / "custom_nodes" / "ComfyUI-H3-FaceRefine"):
        try:
            fr_templates[jp.name] = json.loads(jp.read_text(encoding="utf-8"))
        except Exception:
            pass

    def save_wf(key: str, wf_obj: dict | None, **kwargs) -> None:
        if wf_obj is None:
            print(f"  [Warn] Bo qua {WORKFLOW_FILES[key]} (khong tim thay template goc).", flush=True)
            return
        patched = patch_workflow_json(
            json.loads(json.dumps(wf_obj)),
            fl2va_name=fl2va_name,
            ref2va_name=ref2va_name,
            models_info=models_info,
            gpu_name=gpu_name,
            vram_gb=vram_gb,
            precision_label=precision,
            pe_model_name=pe_model_name,
            **kwargs,
        )
        dst_path = wf_dir / WORKFLOW_FILES[key]
        dst_path.write_text(json.dumps(patched, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"  [OK] Da luu workflow: {WORKFLOW_FILES[key]}", flush=True)

    # 01: FL2VA T2V Pro (prefer Pika H3 Flex 6-step; fallback official T2V + Turbo 8-step)
    pika_t2v = prefetched_templates.get("video_pika_h3_flex_t2v.json")
    if pika_t2v is not None and models_info.get("pika_fl2va"):
        save_wf("h3", pika_t2v, turbo_lora_name=None, turbo_steps=None, target_megapixels=0.5, wire_upscale=True, wire_color=True)
    else:
        save_wf(
            "h3",
            prefetched_templates.get("video_minimax_h3_t2v.json"),
            turbo_lora_name=models_info.get("fl2v_turbo"),
            turbo_steps=8,
            target_megapixels=0.5,
            wire_upscale=True,
            wire_color=True,
        )

    # 02: FL2VA I2V Pro (prefer Pika H3 Flex FL2VA; fallback official I2V + Turbo 8-step)
    pika_fl2va = prefetched_templates.get("video_pika_h3_flex_fl2va.json")
    if pika_fl2va is not None and models_info.get("pika_fl2va"):
        save_wf("h3_i2v", pika_fl2va, turbo_lora_name=None, turbo_steps=None, target_megapixels=0.5, wire_upscale=True, wire_color=True)
    else:
        save_wf(
            "h3_i2v",
            prefetched_templates.get("video_minimax_h3_i2v.json"),
            turbo_lora_name=models_info.get("fl2v_turbo"),
            turbo_steps=8,
            target_megapixels=0.5,
            wire_upscale=True,
            wire_color=True,
        )

    # 03: Ref2VA Pro (Auto Neutral BG + Pika H3 Flex Ref2VA; fallback official R2V + Turbo 4-step)
    pika_r2v = prefetched_templates.get("video_pika_h3_flex_ref2va.json")
    if pika_r2v is not None and models_info.get("pika_ref2va"):
        save_wf(
            "h3_ref2va",
            pika_r2v,
            turbo_lora_name=None,
            turbo_steps=None,
            target_megapixels=0.5,
            wire_neutral_bg=True,
            wire_upscale=True,
            wire_color=True,
        )
    else:
        save_wf(
            "h3_ref2va",
            prefetched_templates.get("video_minimax_h3_r2v.json"),
            turbo_lora_name=models_info.get("ref2v_turbo"),
            turbo_steps=4,
            target_megapixels=0.5,
            wire_neutral_bg=True,
            wire_upscale=True,
            wire_color=True,
        )

    # 04 & 05: 2-Pass 3D Latent Upscale (I2V & Ref2VA)
    lu_i2v = _pick_template_from_dict(lu_templates, ("i2v", "fl2v")) or (
        next(iter(lu_templates.values())) if lu_templates else None
    )
    lu_r2v = _pick_template_from_dict(lu_templates, ("r2v", "ref2v", "ref")) or lu_i2v
    save_wf(
        "h3_3d_i2v",
        lu_i2v,
        turbo_lora_name=None,
        turbo_steps=None,
        target_megapixels=None,
        wire_upscale=True,
        upscale_bypassed=True,
        wire_color=True,
    )
    save_wf(
        "h3_3d_r2v",
        lu_r2v,
        turbo_lora_name=None,
        turbo_steps=None,
        target_megapixels=None,
        wire_neutral_bg=True,
        wire_upscale=True,
        upscale_bypassed=True,
        wire_color=True,
    )

    # 06: FaceRefine Post-Process
    fr_wf = _pick_template_from_dict(fr_templates, ("auto",)) or (
        next(iter(fr_templates.values())) if fr_templates else None
    )
    save_wf(
        "h3_face",
        fr_wf,
        turbo_lora_name=None,
        turbo_steps=None,
        target_megapixels=None,
        wire_upscale=False,
        wire_color=True,
    )

    # 07 & 08: MiniMax H3 Image T2I & Edit
    save_wf("h3_img", prefetched_templates.get("image_minimax_h3_image_t2i.json"), is_image_workflow=True)
    save_wf("h3_img_edit", prefetched_templates.get("image_minimax_h3_image_edit.json"), is_image_workflow=True)

    # Install custom_nodes/comfy_h3_autoloader with Pro nodes + web autoloader
    ext_dir = COMFY_DIR / "custom_nodes" / "comfy_h3_autoloader"
    web_dir = ext_dir / "web"
    web_dir.mkdir(parents=True, exist_ok=True)

    init_py = r'''"""MiniMax H3 Pro Tools (H3AutoNeutralBG, H3AutoColorBalance) & Workflow AutoLoader."""
import json
import pathlib
import tarfile
from aiohttp import web
import torch
import torch.nn.functional as F

_REMBG_SESSION = None


class H3AutoNeutralBG:
    """Remove distracting backgrounds from reference portraits and composite onto neutral gray."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": ("IMAGE",),
                "enabled": ("BOOLEAN", {"default": True}),
                "bg_gray": ("FLOAT", {"default": 0.5, "min": 0.0, "max": 1.0, "step": 0.05}),
            }
        }

    RETURN_TYPES = ("IMAGE",)
    FUNCTION = "process"
    CATEGORY = "MiniMax H3/Pro Tools"

    def process(self, image, enabled=True, bg_gray=0.5):
        if not enabled:
            return (image,)
        global _REMBG_SESSION
        try:
            import numpy as np
            from PIL import Image as PILImage
            from rembg import new_session, remove

            if _REMBG_SESSION is None:
                _REMBG_SESSION = new_session("u2net")

            frames = []
            arr = (image[..., :3].detach().cpu().clamp(0.0, 1.0).numpy() * 255.0).astype("uint8")
            for idx in range(arr.shape[0]):
                pil_in = PILImage.fromarray(arr[idx], mode="RGB")
                pil_out = remove(pil_in, session=_REMBG_SESSION).convert("RGBA")
                rgba = np.asarray(pil_out, dtype=np.float32) / 255.0
                alpha = rgba[..., 3:4]
                fg = rgba[..., :3]
                comp = fg * alpha + float(bg_gray) * (1.0 - alpha)
                frames.append(torch.from_numpy(comp))

            out = torch.stack(frames, dim=0).to(device=image.device, dtype=image.dtype)
            return (out,)
        except Exception as exc:
            print(f"[H3AutoNeutralBG] Fallback to original image ({exc})")
            return (image,)


class H3AutoColorBalance:
    """Fast GPU de-red, optional reference color match, contrast, and micro-sharpen for H3 video."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "images": ("IMAGE",),
                "dered_strength": ("FLOAT", {"default": 0.16, "min": 0.0, "max": 0.5, "step": 0.02}),
                "saturation": ("FLOAT", {"default": 0.95, "min": 0.5, "max": 1.5, "step": 0.02}),
                "contrast": ("FLOAT", {"default": 1.03, "min": 0.8, "max": 1.3, "step": 0.01}),
                "sharpen": ("FLOAT", {"default": 0.15, "min": 0.0, "max": 1.0, "step": 0.05}),
            },
            "optional": {
                "reference_image": ("IMAGE",),
                "color_match_strength": ("FLOAT", {"default": 0.25, "min": 0.0, "max": 1.0, "step": 0.05}),
            },
        }

    RETURN_TYPES = ("IMAGE",)
    FUNCTION = "process"
    CATEGORY = "MiniMax H3/Pro Tools"

    def process(
        self,
        images,
        dered_strength=0.16,
        saturation=0.95,
        contrast=1.03,
        sharpen=0.15,
        reference_image=None,
        color_match_strength=0.25,
    ):
        x = images[..., :3].float()

        if dered_strength > 0.0:
            gb_mean = 0.5 * (x[..., 1] + x[..., 2])
            excess_r = torch.clamp(x[..., 0] - gb_mean, min=0.0)
            x_r = x[..., 0] - float(dered_strength) * excess_r
            x = torch.stack((x_r, x[..., 1], x[..., 2]), dim=-1)

        if reference_image is not None and color_match_strength > 0.0:
            ref = reference_image[..., :3].float().to(device=x.device)
            src_mean = x.mean(dim=(0, 1, 2), keepdim=True)
            src_std = x.std(dim=(0, 1, 2), keepdim=True).clamp(min=1e-4)
            ref_mean = ref.mean(dim=(0, 1, 2), keepdim=True)
            ref_std = ref.std(dim=(0, 1, 2), keepdim=True).clamp(min=1e-4)
            matched = (x - src_mean) * (ref_std / src_std) + ref_mean
            x = torch.lerp(x, matched, float(color_match_strength))

        if contrast != 1.0:
            x = (x - 0.5) * float(contrast) + 0.5

        if saturation != 1.0:
            luma = (0.299 * x[..., 0] + 0.587 * x[..., 1] + 0.114 * x[..., 2]).unsqueeze(-1)
            x = luma + (x - luma) * float(saturation)

        if sharpen > 0.0:
            x_chw = x.permute(0, 3, 1, 2)
            blur = F.avg_pool2d(F.pad(x_chw, (1, 1, 1, 1), mode="reflect"), 3, stride=1)
            x_chw = x_chw + float(sharpen) * (x_chw - blur)
            x = x_chw.permute(0, 2, 3, 1)

        return (x.clamp(0.0, 1.0).to(dtype=images.dtype),)


NODE_CLASS_MAPPINGS = {
    "H3AutoNeutralBG": H3AutoNeutralBG,
    "H3AutoColorBalance": H3AutoColorBalance,
}
NODE_DISPLAY_NAME_MAPPINGS = {
    "H3AutoNeutralBG": "H3 Auto Neutral BG (Tach Nen Anh Mau)",
    "H3AutoColorBalance": "H3 Auto Color Balance (Khu Am Do)",
}
WEB_DIRECTORY = "./web"

WORKFLOW_DIR = pathlib.Path(__file__).resolve().parents[2] / "user" / "default" / "workflows"
KEY_MAP = {
    "h3": "01_MiniMax_H3_FL2VA_T2V_Pro.json",
    "default": "01_MiniMax_H3_FL2VA_T2V_Pro.json",
    "h3_i2v": "02_MiniMax_H3_FL2VA_I2V_Pro.json",
    "h3_ref2va": "03_MiniMax_H3_Ref2VA_Pro.json",
    "h3_3d_i2v": "04_MiniMax_H3_3D_Latent_Upscale_I2V.json",
    "h3_3d_r2v": "05_MiniMax_H3_3D_Latent_Upscale_Ref2VA.json",
    "h3_face": "06_MiniMax_H3_FaceRefine_PostProcess.json",
    "h3_img": "07_MiniMax_H3_Image_T2I.json",
    "h3_img_edit": "08_MiniMax_H3_Image_Edit.json",
}

try:
    from server import PromptServer

    @PromptServer.instance.routes.get("/h3_autoload/workflow/{key}")
    async def get_h3_autoload_workflow(request):
        key = request.match_info.get("key", "h3")
        filename = KEY_MAP.get(key)
        if not filename:
            return web.json_response({"error": "Unknown workflow key"}, status=404)
        wf_path = WORKFLOW_DIR / filename
        if not wf_path.exists() and key == "h3_3d_r2v":
            wf_path = WORKFLOW_DIR / KEY_MAP["h3_3d_i2v"]
        if not wf_path.exists():
            return web.json_response({"error": f"Workflow not found: {filename}"}, status=404)
        data = json.loads(wf_path.read_text(encoding="utf-8"))
        return web.json_response(data)

    @PromptServer.instance.routes.get("/h3_autoload/logs")
    async def get_h3_autoload_logs(request):
        try:
            n_lines = int(request.query.get("lines", "50"))
        except Exception:
            n_lines = 50
        n_lines = max(1, min(500, n_lines))
        log_path = pathlib.Path("/content/comfyui.log")
        if not log_path.exists():
            return web.Response(text="Chua co file log (/content/comfyui.log).", content_type="text/plain")
        lines = log_path.read_text(encoding="utf-8", errors="ignore").splitlines()
        return web.Response(text="\n".join(lines[-n_lines:]), content_type="text/plain")

    @PromptServer.instance.routes.get("/h3_autoload/outputs_archive")
    async def get_h3_outputs_archive(request):
        out_dir = pathlib.Path(__file__).resolve().parents[2] / "output"
        if not out_dir.exists():
            return web.Response(status=204)
        media_exts = {".mp4", ".webm", ".mkv", ".gif", ".png", ".jpg", ".jpeg", ".webp", ".wav", ".flac", ".mp3"}
        files = [p for p in out_dir.rglob("*") if p.is_file() and p.suffix.lower() in media_exts]
        if not files:
            return web.Response(status=204)
        archive_path = pathlib.Path("/content/comfy_outputs_sync.tar.gz")
        with tarfile.open(archive_path, "w:gz") as tar:
            for file_path in files:
                tar.add(file_path, arcname=str(file_path.relative_to(out_dir)))
        return web.FileResponse(str(archive_path), headers={"X-Packed-Count": str(len(files))})
except Exception as exc:
    print(f"[comfy_h3_autoloader] Route registration skipped: {exc}")
'''
    (ext_dir / "__init__.py").write_text(init_py, encoding="utf-8")

    autoload_js = r'''import { app } from "../../scripts/app.js";

const WORKFLOW_TITLES = {
  h3: "01_MiniMax_H3_FL2VA_T2V_Pro",
  h3_i2v: "02_MiniMax_H3_FL2VA_I2V_Pro",
  h3_ref2va: "03_MiniMax_H3_Ref2VA_Pro",
  h3_3d_i2v: "04_MiniMax_H3_3D_Latent_Upscale_I2V",
  h3_3d_r2v: "05_MiniMax_H3_3D_Latent_Upscale_Ref2VA",
  h3_face: "06_MiniMax_H3_FaceRefine_PostProcess",
  h3_img: "07_MiniMax_H3_Image_T2I",
  h3_img_edit: "08_MiniMax_H3_Image_Edit",
};

app.registerExtension({
  name: "ComfyColab.MiniMaxH3AutoLoad",
  async setup() {
    const match = window.location.hash.match(
      /^#autoload=(h3|h3_i2v|h3_ref2va|h3_3d_i2v|h3_3d_r2v|h3_face|h3_img|h3_img_edit)$/
    );
    if (!match) return;
    const key = match[1];
    try {
      const resp = await fetch(`/h3_autoload/workflow/${key}`);
      if (!resp.ok) return;
      const wf = await resp.json();
      await new Promise((resolve) => setTimeout(resolve, 450));
      await app.loadGraphData(wf, true, true, WORKFLOW_TITLES[key] || key);
      window.history.replaceState(null, "", window.location.pathname + window.location.search);
    } catch (err) {
      console.error("[ComfyColab.MiniMaxH3AutoLoad] Failed:", err);
    }
  },
});
'''
    (web_dir / "h3_autoload.js").write_text(autoload_js, encoding="utf-8")


def start_comfyui_detached(vram_gb: float) -> None:
    """Start ComfyUI in background and wait until HTTP API responds."""
    print("[5/5] Dang khoi dong ComfyUI server...", flush=True)
    args = [sys.executable, "main.py", "--listen", "127.0.0.1", "--port", "8188"]
    if vram_gb >= 70.0:
        args.append("--highvram")
    elif vram_gb < 35.0:
        args.extend(["--reserve-vram", "1.5"])

    with LOG_FILE.open("w", encoding="utf-8") as log_f:
        subprocess.Popen(
            args,
            cwd=str(COMFY_DIR),
            stdout=log_f,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )

    deadline = time.time() + 180
    while time.time() < deadline:
        if is_comfy_ready(timeout=2.0):
            STAMP_FILE.write_text(BUNDLE_VERSION, encoding="utf-8")
            print("COMFYUI_READY", flush=True)
            return
        time.sleep(2.0)

    print("[LOI] ComfyUI khong phan hoi sau 180 giay. 60 dong log cuoi:", flush=True)
    if LOG_FILE.exists():
        lines = LOG_FILE.read_text(encoding="utf-8", errors="ignore").splitlines()
        print("\n".join(lines[-60:]), flush=True)
    sys.exit(1)


def main() -> None:
    if is_comfy_ready() and STAMP_FILE.exists() and STAMP_FILE.read_text(encoding="utf-8", errors="ignore").strip() == BUNDLE_VERSION:
        print("[OK] ComfyUI + MiniMax H3 v3 Full Pro dang chay san tren Colab!", flush=True)
        print("COMFYUI_READY", flush=True)
        return

    if is_comfy_ready():
        print("[Update] Phat hien phien ban workflow cu. Dang nang cap len v3 Full Pro...", flush=True)
        subprocess.run(["pkill", "-f", "ComfyUI/main.py"], check=False)
        subprocess.run(["pkill", "-f", "main.py --listen"], check=False)
        time.sleep(2.0)

    gpu_name, vram_gb, cuda_tuple = print_hardware_info()
    install_or_update_comfyui()
    precision, fl2va_name, ref2va_name, img_preferred = select_precision(cuda_tuple)
    print(f"[Precision] Da chon {precision}: {fl2va_name}, {ref2va_name}, {img_preferred}", flush=True)

    template_names = (
        "video_pika_h3_flex_t2v.json",
        "video_pika_h3_flex_fl2va.json",
        "video_pika_h3_flex_ref2va.json",
        "video_minimax_h3_t2v.json",
        "video_minimax_h3_i2v.json",
        "video_minimax_h3_r2v.json",
        "image_minimax_h3_image_t2i.json",
        "image_minimax_h3_image_edit.json",
    )
    prefetched = {name: fetch_template_json(name) for name in template_names}
    need_pe = template_uses_active_pe([prefetched["image_minimax_h3_image_t2i.json"], prefetched["image_minimax_h3_image_edit.json"]])

    models_info = download_all_models(
        fl2va_name=fl2va_name,
        ref2va_name=ref2va_name,
        img_preferred=img_preferred,
        need_pe_model=need_pe,
    )

    pe_model_name = None
    if need_pe:
        for cand in ("qwen3.5_9b_w4a8_gptq.safetensors", "qwen3.8_27b_minimax_h3_image_pe_w4a8_gptq.safetensors"):
            if (COMFY_DIR / "models" / "text_encoders" / cand).exists():
                pe_model_name = cand
                break

    install_workflows_and_autoloader(
        fl2va_name=fl2va_name,
        ref2va_name=ref2va_name,
        models_info=models_info,
        pe_model_name=pe_model_name,
        gpu_name=gpu_name,
        vram_gb=vram_gb,
        precision=precision,
        prefetched_templates=prefetched,
    )
    start_comfyui_detached(vram_gb)


if __name__ == "__main__":
    main()

"""HTTP & WebSocket client for ComfyUI (Colab / Local) with MD5-cached asset uploads."""

from __future__ import annotations

import dataclasses
import hashlib
import io
import json
import pathlib
import re
import threading
import time
import urllib.parse
from typing import Any, Callable

import requests
import websocket
from PIL import Image, ImageOps

from .schema import compute_resolution


class ComfyConnectionLostError(ConnectionError):
    """ComfyUI was unreachable for too many consecutive status polls."""


@dataclasses.dataclass
class ServerCapabilities:
    """Detected ComfyUI model checkpoints, LoRAs, and custom nodes."""

    gpu_name: str = "Unknown GPU"
    vram_gb: float = 0.0
    ref2va_unet: str = "minimax_h3_ref2va_pruned_int8_convrot.safetensors"
    fl2va_unet: str = "minimax_h3_fl2va_pruned_int8_convrot.safetensors"
    image_unet: str = "minimax_h3_image_pruned_int8_convrot.safetensors"
    clip_name: str = "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors"
    video_vae: str = "minimax_h3_video_vae_fp16.safetensors"
    audio_vae: str = "minimax_h3_audio_vae_fp32.safetensors"
    image_vae: str = "minimax_h3_image_vae_fp16.safetensors"
    pika_ref2va_lora: str | None = None
    turbo_ref2v_lora: str | None = None
    pika_fl2va_lora: str | None = None
    turbo_fl2v_lora: str | None = None
    realism_lora: str | None = None
    available_loras: list[str] = dataclasses.field(default_factory=list)
    combat_lora: str | None = None
    weapon_combat_lora: str | None = None
    gunfu_lora: str | None = None
    upscaler_model: str | None = None
    has_auto_neutral_bg: bool = False
    has_auto_color_balance: bool = False
    has_load_video: bool = True
    save_video_is_dynamic_combo: bool = True


def discover_comfy_urls(project_root: pathlib.Path) -> list[str]:
    """Discover candidate ComfyUI URLs from .cache files and default local tunnel ports."""
    candidates: list[str] = []
    for rel in (".cache/last_url.txt", ".cache/acc2/last_url.txt"):
        p = project_root / rel
        if p.is_file():
            raw = p.read_text(encoding="utf-8", errors="ignore").strip()
            if raw.startswith(("http://", "https://")):
                candidates.append(raw.rstrip("/"))
    for default_url in ("http://127.0.0.1:8188", "http://127.0.0.1:8189"):
        if default_url not in candidates:
            candidates.append(default_url)
    return candidates


def _extract_combo_options(field_spec: Any) -> list[str]:
    if isinstance(field_spec, (list, tuple)) and len(field_spec) >= 1:
        first = field_spec[0]
        if isinstance(first, list):
            return [str(x) for x in first]
        if first == "COMBO" and len(field_spec) >= 2 and isinstance(field_spec[1], dict):
            return [str(x) for x in field_spec[1].get("options", [])]
    return []


def _pick_first(options: list[str], preferred_substrs: list[str], fallback: str | None = None) -> str | None:
    for sub in preferred_substrs:
        sub_low = sub.lower()
        for opt in options:
            if sub_low in opt.lower():
                return opt
    return fallback


def _parse_aspect_ratio(aspect_ratio: str) -> tuple[float, float]:
    parts = str(aspect_ratio or "9:16").strip().split(":")
    try:
        rw = float(parts[0])
        rh = float(parts[1]) if len(parts) > 1 else 1.0
        if rw <= 0 or rh <= 0:
            return (9.0, 16.0)
        return (rw, rh)
    except Exception:
        return (9.0, 16.0)


def _normalize_image_for_aspect(
    img: Image.Image, target_aspect_ratio: str, max_megapixels: float = 4.0
) -> Image.Image:
    """Center-crop and cap an RGB image to `target_aspect_ratio` (multiples of 32, <= `max_megapixels`)."""
    rw, rh = _parse_aspect_ratio(target_aspect_ratio)
    tgt_r = rw / rh
    max_w, max_h = compute_resolution(target_aspect_ratio, megapixels=max_megapixels, multiple=32)

    w, h = img.size
    if w <= 0 or h <= 0:
        return img

    if (w / float(h)) > tgt_r:
        crop_h = h
        crop_w = max(1, int(round(h * tgt_r)))
    else:
        crop_w = w
        crop_h = max(1, int(round(w / tgt_r)))

    if crop_w > max_w or crop_h > max_h:
        out_size = (max_w, max_h)
    else:
        out_w = max(256, (crop_w // 32) * 32)
        out_h = max(256, int(round((out_w / tgt_r) / 32.0)) * 32)
        if out_w > max_w or out_h > max_h:
            out_w, out_h = max_w, max_h
        out_size = (out_w, out_h)

    if img.size != out_size:
        return ImageOps.fit(img, out_size, method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
    return img


class ComfyClient:
    """Thread-safe ComfyUI API client with MD5 image upload deduplication."""

    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.strip().rstrip("/")
        self._session = requests.Session()
        self._upload_cache: dict[tuple[str, str], tuple[str, str]] = {}
        self._lock = threading.Lock()

    def _url(self, path: str) -> str:
        return f"{self.base_url}{path}"

    def check_connection(self, timeout: float = 5.0) -> dict[str, Any]:
        """Verify ComfyUI is reachable via /system_stats and return GPU metadata."""
        resp = self._session.get(self._url("/system_stats"), timeout=timeout)
        resp.raise_for_status()
        stats = resp.json()
        devices = stats.get("devices") or []
        gpu_name = "Unknown GPU"
        vram_gb = 0.0
        if devices:
            dev = devices[0]
            gpu_name = str(dev.get("name", gpu_name))
            vram_bytes = float(dev.get("vram_total", 0))
            vram_gb = round(vram_bytes / (1024 ** 3), 1)
        return {"gpu_name": gpu_name, "vram_gb": vram_gb, "raw": stats}

    def get_queue_counts(self, timeout: float = 3.0) -> tuple[int, int]:
        """Return (running_count, pending_count) from ComfyUI /queue."""
        resp = self._session.get(self._url("/queue"), timeout=timeout)
        resp.raise_for_status()
        data = resp.json()
        running = data.get("queue_running") or []
        pending = data.get("queue_pending") or []
        return len(running), len(pending)

    def is_prompt_in_queue(self, prompt_id: str, timeout: float = 10.0) -> bool:
        """Return True if `prompt_id` is currently running or pending in ComfyUI /queue."""
        resp = self._session.get(self._url("/queue"), timeout=timeout)
        resp.raise_for_status()
        data = resp.json()
        target = str(prompt_id)
        for key in ("queue_running", "queue_pending"):
            for item in data.get(key) or []:
                if isinstance(item, (list, tuple)) and len(item) >= 2 and str(item[1]) == target:
                    return True
        return False

    def _get_node_info(self, node_type: str, timeout: float = 8.0) -> dict[str, Any] | None:
        for attempt in range(2):
            try:
                resp = self._session.get(self._url(f"/object_info/{node_type}"), timeout=timeout)
                if resp.status_code != 200:
                    return None
                data = resp.json()
                return data.get(node_type) if isinstance(data, dict) else None
            except Exception:
                if attempt == 0:
                    time.sleep(0.8)
        return None

    def inspect_capabilities(self, timeout: float = 10.0) -> ServerCapabilities:
        """Inspect installed weights, LoRAs, and Pro custom nodes on the ComfyUI server."""
        stats = self.check_connection(timeout=timeout)
        caps = ServerCapabilities(gpu_name=stats["gpu_name"], vram_gb=stats["vram_gb"])

        unet_info = self._get_node_info("UNETLoader", timeout)
        if unet_info:
            unets = _extract_combo_options(
                unet_info.get("input", {}).get("required", {}).get("unet_name")
            )
            caps.ref2va_unet = (
                _pick_first(
                    unets,
                    [
                        "minimax_h3_ref2va_pruned_int8_convrot",
                        "minimax_h3_ref2va_pruned_fp8_scaled",
                        "ref2va",
                    ],
                    caps.ref2va_unet,
                )
                or caps.ref2va_unet
            )
            caps.fl2va_unet = (
                _pick_first(
                    unets,
                    [
                        "minimax_h3_fl2va_pruned_int8_convrot",
                        "minimax_h3_fl2va_pruned_fp8_scaled",
                        "fl2va",
                    ],
                    caps.fl2va_unet,
                )
                or caps.fl2va_unet
            )
            caps.image_unet = (
                _pick_first(
                    unets,
                    [
                        "minimax_h3_image_pruned_int8_convrot",
                        "minimax_h3_image_pruned_w4a8",
                        "minimax_h3_image_pruned_bf16",
                        "minimax_h3_image",
                    ],
                    caps.image_unet,
                )
                or caps.image_unet
            )

        clip_info = self._get_node_info("CLIPLoader", timeout)
        if clip_info:
            clips = _extract_combo_options(
                clip_info.get("input", {}).get("required", {}).get("clip_name")
            )
            caps.clip_name = (
                _pick_first(
                    clips,
                    ["qwen3vl_32b_minimax_h3_nvfp4_awq", "qwen3vl"],
                    caps.clip_name,
                )
                or caps.clip_name
            )

        vae_info = self._get_node_info("VAELoader", timeout)
        if vae_info:
            vaes = _extract_combo_options(
                vae_info.get("input", {}).get("required", {}).get("vae_name")
            )
            caps.video_vae = (
                _pick_first(
                    vaes,
                    ["minimax_h3_video_vae_fp16", "minimax_h3_video_vae_int8_convrot", "video_vae"],
                    caps.video_vae,
                )
                or caps.video_vae
            )
            caps.audio_vae = (
                _pick_first(vaes, ["minimax_h3_audio_vae_fp32", "audio_vae"], caps.audio_vae)
                or caps.audio_vae
            )
            caps.image_vae = (
                _pick_first(vaes, ["minimax_h3_image_vae_fp16", "image_vae"], caps.image_vae)
                or caps.image_vae
            )

        lora_info = self._get_node_info("LoraLoaderModelOnly", timeout)
        if lora_info:
            loras = _extract_combo_options(
                lora_info.get("input", {}).get("required", {}).get("lora_name")
            )
            caps.available_loras = list(loras)
            caps.pika_ref2va_lora = _pick_first(loras, ["pika_h3_flex_ref2va"])
            caps.turbo_ref2v_lora = _pick_first(loras, ["ref2v_turbo"])
            caps.pika_fl2va_lora = _pick_first(loras, ["pika_h3_flex_fl2va"])
            caps.turbo_fl2v_lora = _pick_first(loras, ["fl2v_turbo"])
            caps.realism_lora = _pick_first(loras, ["realism"])
            caps.combat_lora = _pick_first(
                loras, ["H3_COMBAT_V3", "H3_Combat_V2", "combat", "wushu"]
            )
            caps.weapon_combat_lora = _pick_first(
                loras, ["Bunny_weapon_combat", "weapon_combat"]
            )
            caps.gunfu_lora = _pick_first(loras, ["GunFu", "gunfu"])

        up_info = self._get_node_info("UpscaleModelLoader", timeout)
        if up_info:
            ups = _extract_combo_options(
                up_info.get("input", {}).get("required", {}).get("model_name")
            )
            caps.upscaler_model = _pick_first(ups, ["RealESRGAN_x2plus", "RealESRGAN"])

        caps.has_auto_neutral_bg = self._get_node_info("H3AutoNeutralBG", timeout) is not None
        caps.has_auto_color_balance = self._get_node_info("H3AutoColorBalance", timeout) is not None
        caps.has_load_video = (
            self._get_node_info("LoadVideo", timeout) is not None
            and self._get_node_info("GetVideoComponents", timeout) is not None
        )

        save_vid_info = self._get_node_info("SaveVideo", timeout)
        if save_vid_info:
            fmt_spec = save_vid_info.get("input", {}).get("required", {}).get("format")
            if isinstance(fmt_spec, (list, tuple)) and fmt_spec:
                caps.save_video_is_dynamic_combo = fmt_spec[0] == "COMFY_DYNAMICCOMBO_V3"

        return caps

    def upload_image(
        self,
        local_path: pathlib.Path,
        subfolder: str,
        force: bool = False,
        target_aspect_ratio: str | None = None,
        max_megapixels: float = 4.0,
    ) -> str:
        """Normalize an image to RGB PNG (EXIF rotation + optional aspect crop) and upload with MD5 deduplication."""
        with Image.open(local_path) as img:
            fixed = ImageOps.exif_transpose(img).convert("RGB")
            if target_aspect_ratio:
                fixed = _normalize_image_for_aspect(
                    fixed, target_aspect_ratio, max_megapixels=max_megapixels
                )
            buf = io.BytesIO()
            fixed.save(buf, format="PNG")
            png_bytes = buf.getvalue()

        digest = hashlib.md5(png_bytes).hexdigest()
        if target_aspect_ratio:
            safe_ratio = re.sub(r"[^a-zA-Z0-9]+", "x", str(target_aspect_ratio).strip()).strip("x") or "ar"
            target_name = f"{local_path.stem}_ar{safe_ratio}.png"
        else:
            target_name = f"{local_path.stem}.png"
        cache_key = (subfolder, target_name)

        with self._lock:
            cached = self._upload_cache.get(cache_key)
            if not force and cached and cached[0] == digest:
                return cached[1]

        resp = self._session.post(
            self._url("/upload/image"),
            files={"image": (target_name, png_bytes, "image/png")},
            data={"type": "input", "subfolder": subfolder, "overwrite": "true"},
            timeout=60,
        )
        resp.raise_for_status()
        payload = resp.json()
        name = str(payload.get("name") or target_name)
        sub = str(payload.get("subfolder") or "").strip("/")
        remote_path = f"{sub}/{name}" if sub else name

        with self._lock:
            self._upload_cache[cache_key] = (digest, remote_path)
        return remote_path

    def upload_video(
        self, local_path: pathlib.Path, prefix: str = "h3_refvid", force: bool = False
    ) -> str:
        """Upload a video clip into ComfyUI root input/ directory (required by LoadVideo)."""
        video_bytes = local_path.read_bytes()
        digest = hashlib.md5(video_bytes).hexdigest()
        safe_stem = re.sub(r"[^a-zA-Z0-9_-]+", "_", local_path.stem).strip("_") or "clip"
        ext = local_path.suffix.lower() or ".mp4"
        target_name = f"{prefix}_{safe_stem}{ext}"
        cache_key = ("", target_name)

        with self._lock:
            cached = self._upload_cache.get(cache_key)
            if not force and cached and cached[0] == digest:
                return cached[1]

        mime = {
            ".mp4": "video/mp4",
            ".webm": "video/webm",
            ".mov": "video/quicktime",
            ".mkv": "video/x-matroska",
            ".avi": "video/x-msvideo",
        }.get(ext, "application/octet-stream")

        resp = self._session.post(
            self._url("/upload/image"),
            files={"image": (target_name, video_bytes, mime)},
            data={"type": "input", "subfolder": "", "overwrite": "true"},
            timeout=180,
        )
        resp.raise_for_status()
        payload = resp.json()
        remote_name = str(payload.get("name") or target_name)

        with self._lock:
            self._upload_cache[cache_key] = (digest, remote_name)
        return remote_name

    def queue_prompt(self, prompt_graph: dict[str, Any], client_id: str) -> str:
        """Submit a ComfyUI API prompt graph and return its prompt_id."""
        resp = self._session.post(
            self._url("/prompt"),
            json={"prompt": prompt_graph, "client_id": client_id},
            timeout=60,
        )
        if resp.status_code != 200:
            if resp.status_code in (401, 403, 404, 502, 503, 504):
                raise ComfyConnectionLostError(
                    f"Mất kết nối tới ComfyUI/Colab khi gửi prompt (HTTP {resp.status_code}): {resp.text[:200]}"
                )
            raise RuntimeError(f"ComfyUI từ chối prompt ({resp.status_code}): {resp.text}")
        data = resp.json()
        if data.get("error") or data.get("node_errors"):
            raise RuntimeError(f"Lỗi node ComfyUI: {json.dumps(data, ensure_ascii=False)}")
        prompt_id = data.get("prompt_id")
        if not prompt_id:
            raise RuntimeError(f"Không nhận được prompt_id từ ComfyUI: {data}")
        return str(prompt_id)

    def interrupt(self) -> None:
        """Request ComfyUI to interrupt the currently executing prompt."""
        try:
            self._session.post(self._url("/interrupt"), timeout=5)
        except Exception:
            pass

    def _collect_outputs_from_history(
        self, prompt_id: str, timeout: float = 30.0
    ) -> list[dict[str, Any]] | None:
        resp = self._session.get(self._url(f"/history/{prompt_id}"), timeout=timeout)
        resp.raise_for_status()
        hist = resp.json()
        entry = hist.get(prompt_id)
        if not entry:
            return None

        status = entry.get("status") or {}
        if status.get("status_str") == "error":
            msgs = status.get("messages") or []
            raise RuntimeError(f"ComfyUI thực thi thất bại: {msgs}")

        outputs = entry.get("outputs") or {}
        collected: list[dict[str, Any]] = []
        for node_out in outputs.values():
            if not isinstance(node_out, dict):
                continue
            for key in ("videos", "gifs", "images"):
                items = node_out.get(key)
                if isinstance(items, list):
                    for item in items:
                        if isinstance(item, dict) and item.get("filename"):
                            collected.append({"media_kind": key, **item})

        non_temp = [x for x in collected if x.get("type", "output") != "temp"]
        return non_temp or collected

    def wait_for_prompt(
        self,
        prompt_id: str,
        client_id: str,
        on_progress: Callable[[int, int, str], None] | None = None,
        cancel_event: threading.Event | None = None,
        timeout_sec: float = 3600.0,
        max_poll_errors: int = 6,
        max_404_errors: int = 3,
        poll_interval_sec: float = 3.0,
        queue_check_interval_sec: float = 15.0,
        queue_missing_limit: int = 3,
    ) -> list[dict[str, Any]]:
        """Wait for prompt completion over WebSocket, falling back to HTTP history polling."""
        parsed = urllib.parse.urlparse(self.base_url)
        ws_scheme = "wss" if parsed.scheme == "https" else "ws"
        ws_url = f"{ws_scheme}://{parsed.netloc}/ws?clientId={urllib.parse.quote(client_id)}"

        started_at = time.monotonic()
        deadline = started_at + timeout_sec
        ws = None
        next_ws_retry = 0.0
        try:
            ws = websocket.create_connection(ws_url, timeout=10.0)
            ws.settimeout(2.0)
        except Exception:
            ws = None
            next_ws_retry = time.monotonic() + 15.0

        last_history_poll = started_at
        last_queue_check = started_at
        consecutive_poll_errors = 0
        consecutive_404_errors = 0
        consecutive_queue_missing = 0

        def _drop_ws() -> None:
            nonlocal ws, next_ws_retry
            if ws is not None:
                try:
                    ws.close()
                except Exception:
                    pass
                ws = None
            next_ws_retry = time.monotonic() + 10.0

        def _poll_history_safe() -> list[dict[str, Any]] | None:
            nonlocal consecutive_poll_errors, consecutive_404_errors, last_history_poll
            last_history_poll = time.monotonic()
            try:
                res = self._collect_outputs_from_history(prompt_id, timeout=30.0)
                consecutive_poll_errors = 0
                consecutive_404_errors = 0
                return res
            except (InterruptedError, RuntimeError):
                raise
            except requests.HTTPError as exc:
                status_code = exc.response.status_code if exc.response is not None else None
                consecutive_poll_errors += 1
                if status_code == 404:
                    consecutive_404_errors += 1
                    if consecutive_404_errors >= max_404_errors:
                        raise ComfyConnectionLostError(
                            f"Phiên Colab/ComfyUI đã ngắt hoặc hết hạn (HTTP 404 liên tiếp {consecutive_404_errors} lần)."
                        ) from exc
                else:
                    consecutive_404_errors = 0
                if consecutive_poll_errors >= max_poll_errors:
                    raise ComfyConnectionLostError(
                        f"Mất kết nối tới ComfyUI ({consecutive_poll_errors} lần liên tiếp, HTTP {status_code}): {exc}"
                    ) from exc
                if ws is not None:
                    _drop_ws()
                return None
            except requests.RequestException as exc:
                consecutive_404_errors = 0
                consecutive_poll_errors += 1
                if consecutive_poll_errors >= max_poll_errors:
                    raise ComfyConnectionLostError(
                        f"Mất kết nối tới ComfyUI ({consecutive_poll_errors} lần liên tiếp): {exc}"
                    ) from exc
                if ws is not None:
                    _drop_ws()
                return None

        def _check_prompt_alive_in_queue() -> list[dict[str, Any]] | None:
            nonlocal consecutive_queue_missing, last_queue_check
            now = time.monotonic()
            if (
                consecutive_poll_errors != 0
                or (now - started_at) < min(10.0, queue_check_interval_sec)
                or (now - last_queue_check) < queue_check_interval_sec
            ):
                return None
            last_queue_check = now
            try:
                in_queue = self.is_prompt_in_queue(prompt_id, timeout=10.0)
            except requests.RequestException:
                return None
            if in_queue:
                consecutive_queue_missing = 0
                return None
            # Handle race where prompt finished between /history and /queue
            res = _poll_history_safe()
            if res is not None:
                return res
            if consecutive_poll_errors == 0:
                consecutive_queue_missing += 1
                if consecutive_queue_missing >= queue_missing_limit:
                    raise ComfyConnectionLostError(
                        f"Prompt {prompt_id} biến mất khỏi cả /queue và /history sau {consecutive_queue_missing} lần kiểm tra (ComfyUI có thể đã restart hoặc OOM)."
                    )
            return None

        try:
            while time.monotonic() < deadline:
                if cancel_event and cancel_event.is_set():
                    self.interrupt()
                    raise InterruptedError("Đã dừng theo yêu cầu người dùng.")

                if ws is not None:
                    try:
                        raw_msg = ws.recv()
                        consecutive_poll_errors = 0
                        consecutive_404_errors = 0
                        if isinstance(raw_msg, str):
                            msg = json.loads(raw_msg)
                            mtype = msg.get("type")
                            mdata = msg.get("data") or {}
                            if mtype == "progress" and mdata.get("prompt_id") in (None, prompt_id):
                                if mdata.get("prompt_id") == prompt_id:
                                    consecutive_queue_missing = 0
                                    last_queue_check = time.monotonic()
                                if on_progress:
                                    on_progress(
                                        int(mdata.get("value", 0)),
                                        int(mdata.get("max", 100)),
                                        str(mdata.get("node", "")),
                                    )
                            elif mtype == "executing" and mdata.get("prompt_id") == prompt_id:
                                consecutive_queue_missing = 0
                                last_queue_check = time.monotonic()
                                node_id = mdata.get("node")
                                if node_id is None:
                                    res = _poll_history_safe()
                                    if res is not None:
                                        return res
                                elif on_progress:
                                    on_progress(0, 0, str(node_id))
                            elif mtype == "execution_success" and mdata.get("prompt_id") == prompt_id:
                                res = _poll_history_safe()
                                if res is not None:
                                    return res
                            elif mtype == "execution_error" and mdata.get("prompt_id") == prompt_id:
                                raise RuntimeError(
                                    f"Lỗi thực thi tại node {mdata.get('node_type')}: {mdata.get('exception_message')}"
                                )
                    except websocket.WebSocketTimeoutException:
                        if (time.monotonic() - last_history_poll) >= 8.0:
                            res = _poll_history_safe()
                            if res is not None:
                                return res
                            res = _check_prompt_alive_in_queue()
                            if res is not None:
                                return res
                    except (InterruptedError, RuntimeError, ComfyConnectionLostError):
                        raise
                    except Exception:
                        # Progress WebSocket dropped (e.g. WinError 10053 via local proxy):
                        # never fail the shot; fall back to HTTP polling and reconnect later.
                        _drop_ws()
                else:
                    res = _poll_history_safe()
                    if res is not None:
                        return res
                    res = _check_prompt_alive_in_queue()
                    if res is not None:
                        return res
                    if time.monotonic() >= next_ws_retry:
                        try:
                            ws = websocket.create_connection(ws_url, timeout=10.0)
                            ws.settimeout(2.0)
                        except Exception:
                            ws = None
                            next_ws_retry = time.monotonic() + 15.0
                    if ws is None:
                        if cancel_event:
                            cancel_event.wait(poll_interval_sec)
                        else:
                            time.sleep(poll_interval_sec)

            raise TimeoutError(f"Quá thời gian chờ ({timeout_sec}s) cho prompt {prompt_id}.")
        finally:
            if ws is not None:
                try:
                    ws.close()
                except Exception:
                    pass

    def download_file(self, file_info: dict[str, Any], dest_path: pathlib.Path) -> pathlib.Path:
        """Download a generated image or video from ComfyUI /view atomically."""
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = dest_path.with_suffix(dest_path.suffix + ".part")
        params = {
            "filename": file_info["filename"],
            "subfolder": file_info.get("subfolder", ""),
            "type": file_info.get("type", "output"),
        }
        with self._session.get(self._url("/view"), params=params, stream=True, timeout=300) as resp:
            resp.raise_for_status()
            with tmp_path.open("wb") as out_f:
                for chunk in resp.iter_content(chunk_size=1024 * 128):
                    if chunk:
                        out_f.write(chunk)
        tmp_path.replace(dest_path)
        return dest_path

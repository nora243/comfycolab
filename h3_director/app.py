"""Tkinter Desktop GUI for MiniMax H3 video automation on ComfyUI (Colab / Local)."""

from __future__ import annotations

import datetime
import hashlib
import inspect
import json
import os
import pathlib
import queue
import random
import re
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
import uuid
import webbrowser
from tkinter import filedialog, messagebox, scrolledtext, ttk
from typing import Any, Callable

from PIL import Image, ImageDraw, ImageTk

if not __package__:
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from h3_director.batch_production import (
    BatchAssetTask,
    BatchProductionPlan,
    BatchScriptItem,
    BatchShotJob,
    build_asset_dependency_map,
    build_asset_pool_jobs,
    build_batch_plan,
    build_cross_script_shot_pool_jobs,
    build_shot_pool_jobs,
    collect_needed_asset_ids,
    compute_pending_shot_indices,
    load_project_state,
    resolve_asset_dest_path,
    save_project_state,
)
from h3_director.colab_manager import (
    GPU_TIERS,
    ColabProfileManager,
    ConnectionProfile,
    ProfileRuntime,
)
from h3_director.comfy_client import ComfyClient, ServerCapabilities
from h3_director.postprocess import (
    BGM_AUDIO_EXTS,
    BgmConfig,
    ClipSpec,
    FONT_PRESETS,
    OutroConfig,
    PostProcessBatchItem,
    SUBTITLE_COLOR_PRESETS,
    SUBTITLE_POSITION_PRESETS,
    SubtitleEntry,
    SubtitleStyle,
    assemble_video_with_subtitles,
    build_item_title_style,
    build_script_post_clips,
    build_timeline_subtitles,
    compute_post_output_path,
    encode_wav_bytes,
    export_bilingual_srt_files,
    export_script_srt_only,
    export_srt,
    export_voice_only_wav,
    extract_item_display_name,
    extract_last_frame,
    inspect_post_batch_item,
    list_bgm_mood_folders,
    list_outro_sfx_presets,
    load_outro_buffer,
    merge_videos_ffmpeg,
    parse_srt,
    pick_outro_track,
    probe_video_info,
    render_item_title_on_image,
    render_subtitle_on_image,
    resolve_post_script_audio_title_options,
    write_srt,
)
from h3_director.tts_dubbing import (
    EDGE_VOICE_LABEL_BY_ID,
    EDGE_VOICE_PRESETS,
    PV_VOICE_SAME_LABEL,
    TTS_ENGINE_LABEL_BY_KEY,
    TTS_ENGINE_PRESETS,
    TtsDubConfig,
    VIENEU_AUTO_VOICE_LABEL,
    load_vieneu_preset_voice_map,
)
from h3_director.script_catalog import (
    PUBLISH_PLATFORM_SHORT,
    ScriptCatalogEntry,
    ScriptCatalogSnapshot,
    build_multi_platform_publish_json,
    filter_catalog_entries,
    format_size_mb,
    scan_scripts_catalog,
    update_publish_status,
)
from h3_director.publish_manager import (
    PublishManagerSnapshot,
    PublishQueueFile,
    PublishVideoItem,
    VALID_PUBLISH_MODES,
    VALID_VISIBILITIES,
    delete_publish_videos,
    filter_publish_videos,
    format_copy_content,
    move_publish_video,
    parse_hashtag_text,
    parse_tags_text,
    save_publish_queue_settings,
    save_publish_video_edits,
    scan_publish_directory,
    validate_publish_queue_file,
)
from h3_director.telegram_notifier import TelegramNotifier
from h3_director.schema import (
    REQUIRED_PROMPT_KEYS,
    compile_h3_prompt,
    compute_resolution,
    format_from_video_label,
    get_shot_asmr_last_ref,
    get_shot_dependencies,
    is_shot_using_asmr_last_frame,
    load_script,
    make_unique_id,
    parse_frame_ref,
    parse_imported_shots,
    randomize_script_durations,
    resolve_asset_path,
    resolve_video_source_path,
    save_script,
    set_project_asmr_last_frame,
    set_shot_asmr_last_frame,
    snap_h3_frames,
    validate_project,
)
from h3_director.video_frames import (
    VideoFrameReader,
    extract_frame_by_spec,
    resolve_frame_index,
)
from h3_director.workflow_builder import (
    RenderSettings,
    build_image_edit_workflow,
    build_image_t2i_workflow,
    build_shot_workflow,
    resolve_shot_render_settings,
)
from h3_director.worker_pool import PoolJob, WorkerPool

PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[1]
DEFAULT_SCRIPTS_DIR = PROJECT_ROOT / "kich-ban"
DEFAULT_PUBLISH_DIR = PROJECT_ROOT / "DangDaKenh"
DEFAULT_SCRIPT = PROJECT_ROOT / "kich-ban" / "gate_keeper_tap_3_canh_1-5_standard.json"

CATALOG_STATUS_CHOICES = (
    ("all", "Tất cả trạng thái"),
    ("merged", "✅ Đã có video dài (đã ghép)"),
    ("shots_done", "🎬 Đủ cảnh (chưa ghép)"),
    ("in_progress", "⏳ Đang làm dở"),
    ("has_video", "🎞 Đã có ít nhất 1 video"),
    ("not_started", "⬜ Chưa tạo video"),
    ("error", "⚠ Lỗi đọc JSON"),
)
CATALOG_STATUS_LABEL_BY_KEY = dict(CATALOG_STATUS_CHOICES)
CATALOG_STATUS_KEY_BY_LABEL = {lbl: k for k, lbl in CATALOG_STATUS_CHOICES}

CATALOG_PUBLISH_CHOICES = (
    ("all", "Tất cả đăng bài"),
    ("ready_to_publish", "🆕 Sẵn sàng đăng (đã ghép, chưa đăng)"),
    ("unpublished", "⬜ Chưa đăng / chưa vào gói"),
    ("queued", "📤 Đã vào file JSON đăng đa kênh"),
    ("published_any", "🟡 Đã đăng (ít nhất 1 kênh)"),
    ("published_all", "✅ Đã đăng đủ 3 kênh (TT·YT·FB)"),
)
CATALOG_PUBLISH_LABEL_BY_KEY = dict(CATALOG_PUBLISH_CHOICES)
CATALOG_PUBLISH_KEY_BY_LABEL = {lbl: k for k, lbl in CATALOG_PUBLISH_CHOICES}

PUBMGR_PLATFORM_CHOICES = (
    ("all", "Tất cả kênh (TT·YT·FB)"),
    ("tiktok", "TikTok"),
    ("youtube", "YouTube Shorts"),
    ("facebook", "Facebook Reels"),
)
PUBMGR_PLATFORM_LABEL_BY_KEY = dict(PUBMGR_PLATFORM_CHOICES)
PUBMGR_PLATFORM_KEY_BY_LABEL = {lbl: k for k, lbl in PUBMGR_PLATFORM_CHOICES}

PUBMGR_STATE_CHOICES = (
    ("all", "Tất cả trạng thái"),
    ("unpublished", "⬜ Chưa đăng"),
    ("published_partial", "🟡 Đã đăng một phần"),
    ("published_all", "✅ Đã đăng đủ kênh"),
    ("missing_file", "❌ Thiếu file video"),
    ("valid_file", "🎬 Có đủ file video"),
)
PUBMGR_STATE_LABEL_BY_KEY = dict(PUBMGR_STATE_CHOICES)
PUBMGR_STATE_KEY_BY_LABEL = {lbl: k for k, lbl in PUBMGR_STATE_CHOICES}

STATUS_LABELS = {
    "pending": "Chờ render",
    "running": "Đang render...",
    "done": "Đã xong",
    "error": "Lỗi",
}

SHOT_PRESET_CHOICES = (
    ("default", "Mặc định (theo Tab 3)", "Mặc định"),
    ("dialogue_fast", "Thoại / Nhanh (Pika Flex 6 bước)", "Nhanh 6b"),
    ("combat", "🥋 Võ thuật (H3_COMBAT_V3 • 20 bước euler/beta)", "🥋 Võ thuật"),
    ("combat_intense", "🥋 Võ thuật gắt (H3_COMBAT_V3 + prfight2)", "🥋 Võ gắt"),
    ("weapon", "🗡 Vũ khí lạnh (Weapon Combat + BUNNY)", "🗡 Vũ khí"),
    ("gunfu", "🔫 Đấu súng (GunFu + BUNNY)", "🔫 GunFu"),
    ("asmr_fast", "🔪 ASMR Nhanh (FL2VA Pika Flex 6 bước)", "🔪 ASMR 6b"),
    ("asmr_realistic", "🔪 ASMR Siêu thực (FL2VA Full 20 bước • euler/simple)", "🔪 ASMR Thực"),
)
SHOT_PRESET_LABEL_BY_KEY = {k: lbl for k, lbl, _ in SHOT_PRESET_CHOICES}
SHOT_PRESET_KEY_BY_LABEL = {lbl: k for k, lbl, _ in SHOT_PRESET_CHOICES}
SHOT_PRESET_BADGE_BY_KEY = {k: badge for k, _, badge in SHOT_PRESET_CHOICES}

ASSET_SOURCE_CHOICES = (
    ("auto", "auto - AI tự tạo (T2I / Edit)"),
    ("local", "local - Ảnh chụp thật từ máy"),
)
ASSET_SOURCE_LABEL_BY_KEY = dict(ASSET_SOURCE_CHOICES)
ASSET_SOURCE_KEY_BY_LABEL = {lbl: k for k, lbl in ASSET_SOURCE_CHOICES}


def _upload_image_compat(
    client: Any,
    local_path: pathlib.Path,
    subfolder: str,
    target_aspect_ratio: str | None = None,
) -> str:
    """Upload image, passing `target_aspect_ratio` only if supported by the client implementation."""
    if target_aspect_ratio:
        try:
            sig = inspect.signature(client.upload_image)
            if "target_aspect_ratio" in sig.parameters or any(
                p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()
            ):
                return client.upload_image(
                    local_path,
                    subfolder=subfolder,
                    target_aspect_ratio=target_aspect_ratio,
                )
        except Exception:
            pass
    return client.upload_image(local_path, subfolder=subfolder)


class H3DirectorApp:
    """Main desktop application controller for MiniMax H3 batch automation."""

    def __init__(self, root: tk.Tk, auto_load: bool = True) -> None:
        self.root = root
        self.root.title("MiniMax H3 Director - Tự động hóa ComfyUI")
        self.root.geometry("1280x840")
        self.root.minsize(1060, 700)

        try:
            style = ttk.Style(self.root)
            if "clam" in style.theme_names():
                style.theme_use("clam")
        except Exception:
            pass

        self.assets_dir = PROJECT_ROOT / "assets"
        self.outputs_dir = PROJECT_ROOT / "outputs"
        self.assets_dir.mkdir(parents=True, exist_ok=True)
        self.outputs_dir.mkdir(parents=True, exist_ok=True)

        self.script_path: pathlib.Path | None = None
        self.script_data: dict[str, Any] | None = None
        self.render_state: dict[str, dict[str, Any]] = {}
        self._state_lock = threading.RLock()
        self._frame_extract_lock = threading.Lock()

        self.profile_mgr = ColabProfileManager(PROJECT_ROOT)
        self.pool = WorkerPool(self.profile_mgr)
        self.notifier = TelegramNotifier(PROJECT_ROOT)
        self.selected_profile_id: str | None = None
        self._last_synced_profile_id: str | None = None

        self.cancel_event = threading.Event()
        self._quick_scan_lock = threading.Lock()
        self.is_running = False
        self._tk_images: list[ImageTk.PhotoImage] = []
        self._asset_preview_img: ImageTk.PhotoImage | None = None
        self.selected_asset_id: str | None = None
        self.selected_shot_idx: int | None = None

        # Tk Variables
        self.var_script = tk.StringVar()
        self.var_assets_dir = tk.StringVar(value=str(self.assets_dir))
        self.var_outputs_dir = tk.StringVar(value=str(self.outputs_dir))
        self.var_quick_profile = tk.StringVar()
        self.var_quick_gpu = tk.StringVar(value="AUTO")
        self.var_quick_cu = tk.StringVar(value="⚡ CU: --")
        self.var_profile_cu_detail = tk.StringVar(
            value="⚡ Đơn vị điện toán: chưa kiểm tra (bấm '⚡ Kiểm tra đơn vị ĐT (CU)')"
        )
        self.var_tab_gpu = tk.StringVar(value="AUTO")
        self.var_pool_summary = tk.StringVar(value="⚪ Chưa có GPU kết nối")
        self.var_progress_text = tk.StringVar(value="Sẵn sàng")

        # Asset editor variables
        self.var_asset_type = tk.StringVar(value="character")
        self.var_asset_remove_bg = tk.BooleanVar(value=True)
        self.var_asset_file = tk.StringVar()
        self.var_asset_source_mode = tk.StringVar(value=ASSET_SOURCE_LABEL_BY_KEY["auto"])

        # Shot editor variables
        self.var_shot_duration = tk.StringVar(value="9")
        self.var_shot_frames_info = tk.StringVar(value="= 226 frames (24fps)")
        self.var_shot_workflow = tk.StringVar(value="ref2va")
        self.var_shot_seed = tk.StringVar(value="")
        self.var_shot_preset = tk.StringVar(value=SHOT_PRESET_LABEL_BY_KEY["default"])
        self.var_shot_ref_video = tk.StringVar(value="Chưa gắn video mẫu (<Video 1>)")
        self.var_shot_ref_video_audio = tk.BooleanVar(value=False)
        self.var_asmr_all_last_frame = tk.BooleanVar(value=False)
        self.var_shot_use_last_frame = tk.BooleanVar(value=False)

        # RenderSettings variables
        self.var_sampler_mode = tk.StringVar(value="pika_flex")
        self.var_megapixels = tk.StringVar(value="0.98")
        self.var_ref_size = tk.StringVar(value="match")
        self.var_auto_bg = tk.BooleanVar(value=True)
        self.var_color_bal = tk.BooleanVar(value=True)
        self.var_upscale_2x = tk.BooleanVar(value=False)
        self.var_realism = tk.BooleanVar(value=False)
        self.var_overwrite_done = tk.BooleanVar(value=False)
        self.var_action_lora = tk.StringVar(value="Không dùng")
        self.var_action_strength = tk.StringVar(value="0.85")
        self.var_action_trigger = tk.StringVar(value="")
        self.var_sampler_preset = tk.StringVar(value="auto")
        self.var_custom_steps = tk.StringVar(value="20")

        # Telegram Bot notification variables
        self.var_tg_enabled = tk.BooleanVar(value=self.notifier.config.enabled)
        self.var_tg_on_done = tk.BooleanVar(value=self.notifier.config.notify_on_done)
        self.var_tg_on_error = tk.BooleanVar(value=self.notifier.config.notify_on_error)
        self.var_tg_token = tk.StringVar(value=self.notifier.config.bot_token)
        self.var_tg_chat_id = tk.StringVar(value=self.notifier.config.chat_id)
        self.var_tg_show_token = tk.BooleanVar(value=False)
        self.var_tg_status = tk.StringVar(value=self._format_telegram_status())

        # Post-processing & VietSub Tab 5 state
        self._post_clips: list[ClipSpec] = []
        self._post_subs: list[SubtitleEntry] = []
        self._post_clip_durations: dict[str, float] = {}
        self._post_preview_tk_img: ImageTk.PhotoImage | None = None
        self._post_last_output: pathlib.Path | None = None
        self._post_running: bool = False
        self.post_cancel_event = threading.Event()
        self._post_batch_items: list[PostProcessBatchItem] = []
        self._post_batch_lock = threading.RLock()
        self.var_post_batch_summary = tk.StringVar(
            value="Chưa chọn hàng đợi nhiều JSON (đang ở chế độ ghép 1 kịch bản hiện tại)."
        )

        self.var_post_burn_sub = tk.BooleanVar(value=True)
        self.var_post_show_item_title = tk.BooleanVar(value=False)
        self.var_post_audio_fade_out = tk.StringVar(value="0.0")
        self.var_post_auto_srt = tk.BooleanVar(value=True)
        self.var_post_sub_source = tk.StringVar(value="script")
        self.var_post_srt_path = tk.StringVar(value="")
        self.var_post_font = tk.StringVar(value="Segoe UI Bold")
        self.var_post_font_size = tk.StringVar(value="34")
        self.var_post_color = tk.StringVar(value="Trắng (#FFFFFF)")
        self.var_post_outline = tk.StringVar(value="3")
        self.var_post_bg_box = tk.BooleanVar(value=True)
        self.var_post_position = tk.StringVar(value="Dưới cùng (bottom)")
        self.var_post_margin_v = tk.StringVar(value="110")
        self.var_post_crf = tk.StringVar(value="18 - Rất nét (khuyên dùng)")
        self.var_post_output_path = tk.StringVar(value="")
        self.var_post_summary = tk.StringVar(value="Chưa có clip nào sẵn sàng.")
        self.var_sub_edit_start = tk.StringVar(value="0.0")
        self.var_sub_edit_end = tk.StringVar(value="3.0")
        self.var_sub_edit_text = tk.StringVar(value="")
        self.var_sub_edit_text_en = tk.StringVar(value="")

        # Post-processing 3-bus audio: Local TTS (.SRT dubbing) + Seamless BGM library
        self.bgm_dir = PROJECT_ROOT / "bgm"
        self._bgm_preset_paths: dict[str, str] = {}
        self._vieneu_voice_map: dict[str, str] = load_vieneu_preset_voice_map()
        self.var_post_tts_enabled = tk.BooleanVar(value=False)
        self.var_post_tts_engine = tk.StringVar(value=TTS_ENGINE_LABEL_BY_KEY["vieneu"])
        self.var_post_tts_voice = tk.StringVar(value=VIENEU_AUTO_VOICE_LABEL)
        self.var_post_tts_pv_voice = tk.StringVar(value=PV_VOICE_SAME_LABEL)
        self.var_post_tts_ref_audio = tk.StringVar(value="")
        self.var_post_tts_speed = tk.StringVar(value="1.0")
        self.var_post_export_voice_wav = tk.BooleanVar(value=True)
        self.var_post_bgm_enabled = tk.BooleanVar(value=False)
        self.var_post_bgm_source = tk.StringVar(value="")
        self.var_post_bgm_volume = tk.StringVar(value="22")
        self.var_post_sfx_duck = tk.StringVar(value="42")
        self.var_post_normalize_audio = tk.BooleanVar(value=True)

        # Post-processing Outro SFX & smooth fade-to-black
        self.outro_dir = PROJECT_ROOT / "sfx_outro"
        self._outro_preset_paths: dict[str, str] = {}
        self.var_post_outro_enabled = tk.BooleanVar(value=False)
        self.var_post_outro_source = tk.StringVar(value="")
        self.var_post_outro_volume = tk.StringVar(value="90")
        self.var_post_outro_fade_sec = tk.StringVar(value="1.8")
        self.var_post_outro_extend_black = tk.BooleanVar(value=True)

        # Multi-JSON Batch Production Tab 6 state
        self.batch_script_paths: list[pathlib.Path] = []
        self.batch_plan: BatchProductionPlan | None = None
        self.var_batch_auto_assets = tk.BooleanVar(value=True)
        self.var_batch_continue_on_error = tk.BooleanVar(value=True)
        self.var_batch_auto_merge = tk.BooleanVar(value=False)
        self.var_batch_auto_merge_dub_nosub = tk.BooleanVar(value=False)
        self.var_batch_asmr_last_frame = tk.BooleanVar(value=False)
        self.var_batch_random_duration = tk.BooleanVar(value=False)
        self.var_batch_show_item_title = tk.BooleanVar(value=False)
        self.var_batch_summary = tk.StringVar(
            value="Chưa chọn kịch bản nào. Bấm '+ Chọn nhiều file JSON...' để thêm vào hàng đợi sản xuất."
        )

        # Script & Video Catalog Tab 7 state (metadata-only, zero video decoding)
        self.catalog_root = DEFAULT_SCRIPTS_DIR
        self.catalog_publish_dir = DEFAULT_PUBLISH_DIR
        self.catalog_snapshot: ScriptCatalogSnapshot | None = None
        self.catalog_selected_folder: str = ""
        self.catalog_entry_by_iid: dict[str, ScriptCatalogEntry] = {}
        self.catalog_selected_entry: ScriptCatalogEntry | None = None
        self._catalog_scanning: bool = False
        self.var_catalog_root = tk.StringVar(value=str(self.catalog_root))
        self.var_catalog_search = tk.StringVar(value="")
        self.var_catalog_status_filter = tk.StringVar(value=CATALOG_STATUS_LABEL_BY_KEY["all"])
        self.var_catalog_publish_filter = tk.StringVar(value=CATALOG_PUBLISH_LABEL_BY_KEY["all"])
        self.var_catalog_summary = tk.StringVar(
            value="Mở Tab này hoặc bấm '🔄 Quét lại' để xem toàn bộ kịch bản trong thư mục kich-ban."
        )
        self.var_catalog_detail_info = tk.StringVar(
            value="Chọn một kịch bản ở bảng trên để xem đã tạo đến phân cảnh nào và mở đường dẫn video."
        )

        # Multi-Platform Publish Queue Manager Tab 8 state (`DangDaKenh/`)
        self.pubmgr_dir = DEFAULT_PUBLISH_DIR
        self.pubmgr_snapshot: PublishManagerSnapshot | None = None
        self.pubmgr_selected_file: PublishQueueFile | None = None
        self.pubmgr_file_by_iid: dict[str, PublishQueueFile] = {}
        self.pubmgr_video_by_iid: dict[str, PublishVideoItem] = {}
        self.pubmgr_selected_video: PublishVideoItem | None = None
        self._pubmgr_scanning: bool = False
        self.var_pubmgr_dir = tk.StringVar(value=str(self.pubmgr_dir))
        self.var_pubmgr_search = tk.StringVar(value="")
        self.var_pubmgr_platform_filter = tk.StringVar(value=PUBMGR_PLATFORM_LABEL_BY_KEY["all"])
        self.var_pubmgr_state_filter = tk.StringVar(value=PUBMGR_STATE_LABEL_BY_KEY["all"])
        self.var_pubmgr_summary = tk.StringVar(
            value="Mở Tab này hoặc bấm '🔄 Quét lại' để quản lý các file JSON đăng đa kênh trong DangDaKenh."
        )
        self.var_pubmgr_file_info = tk.StringVar(
            value="Chọn một file JSON bên trái để xem và kiểm soát nội dung đăng trên TikTok · YouTube · Facebook."
        )
        self.var_pubmgr_ed_id = tk.StringVar(value="")
        self.var_pubmgr_ed_title = tk.StringVar(value="")
        self.var_pubmgr_ed_title_len = tk.StringVar(value="0/100")
        self.var_pubmgr_ed_hashtags = tk.StringVar(value="")
        self.var_pubmgr_ed_tags = tk.StringVar(value="")
        self.var_pubmgr_ed_vpath = tk.StringVar(value="")
        self.var_pubmgr_ed_mode = tk.StringVar(value="post")
        self.var_pubmgr_ed_vis = tk.StringVar(value="public")
        self.var_pubmgr_ed_sched = tk.StringVar(value="")
        self.var_pubmgr_ed_tt = tk.BooleanVar(value=True)
        self.var_pubmgr_ed_yt = tk.BooleanVar(value=True)
        self.var_pubmgr_ed_fb = tk.BooleanVar(value=True)
        self.var_pubmgr_ed_title.trace_add("write", lambda *_: self._update_pubmgr_title_counter())

        self._build_ui()
        self.refresh_profiles_ui()

        if auto_load and DEFAULT_SCRIPT.is_file():
            self.load_script_file(DEFAULT_SCRIPT)

        if auto_load and self.root.state() != "withdrawn":
            self._on_quick_connect_all(silent=True)
            self._on_refresh_usage_all(silent=True)

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        # Top control panel
        top = ttk.Frame(self.root, padding=(10, 8))
        top.pack(fill=tk.X)

        row1 = ttk.Frame(top)
        row1.pack(fill=tk.X, pady=(0, 6))

        ttk.Label(row1, text="Kịch bản JSON:").pack(side=tk.LEFT)
        ttk.Entry(row1, textvariable=self.var_script, width=36).pack(side=tk.LEFT, padx=(4, 4))
        ttk.Button(row1, text="Mở JSON...", command=self._on_browse_script).pack(side=tk.LEFT, padx=2)
        ttk.Button(row1, text="📚 Chọn nhiều JSON...", command=self._on_quick_pick_batch_scripts).pack(
            side=tk.LEFT, padx=2
        )
        ttk.Button(row1, text="Lưu JSON", command=self._on_save_script).pack(side=tk.LEFT, padx=2)

        ttk.Label(row1, text="  Assets:").pack(side=tk.LEFT, padx=(10, 0))
        ttk.Entry(row1, textvariable=self.var_assets_dir, width=24).pack(side=tk.LEFT, padx=4)
        ttk.Button(row1, text="Chọn...", command=self._on_browse_assets_dir).pack(side=tk.LEFT, padx=1)
        ttk.Button(row1, text="Mở", command=lambda: self._open_path(self.assets_dir)).pack(side=tk.LEFT, padx=1)

        ttk.Label(row1, text="  Outputs:").pack(side=tk.LEFT, padx=(10, 0))
        ttk.Entry(row1, textvariable=self.var_outputs_dir, width=22).pack(side=tk.LEFT, padx=4)
        ttk.Button(row1, text="Mở", command=lambda: self._open_path(self._project_output_dir())).pack(
            side=tk.LEFT, padx=1
        )

        row2 = ttk.Frame(top)
        row2.pack(fill=tk.X)

        ttk.Label(row2, text="Profile:").pack(side=tk.LEFT)
        self.cmb_quick_profile = ttk.Combobox(
            row2, textvariable=self.var_quick_profile, state="readonly", width=24
        )
        self.cmb_quick_profile.pack(side=tk.LEFT, padx=4)
        self.cmb_quick_profile.bind("<<ComboboxSelected>>", self._on_quick_profile_selected)

        ttk.Label(row2, text="GPU:").pack(side=tk.LEFT)
        ttk.Combobox(
            row2, textvariable=self.var_quick_gpu, values=GPU_TIERS, state="readonly", width=7
        ).pack(side=tk.LEFT, padx=3)
        ttk.Button(row2, text="▶ Mở GPU", command=self._on_quick_start_gpu).pack(
            side=tk.LEFT, padx=2
        )
        ttk.Button(
            row2, text="🔗 Kết nối nhanh", command=lambda: self._on_quick_connect_all(silent=False)
        ).pack(side=tk.LEFT, padx=2)
        self.btn_quick_stop = ttk.Button(
            row2, text="⏹ Tắt GPU", command=self._on_quick_stop_gpu
        )
        self.btn_quick_stop.pack(side=tk.LEFT, padx=2)
        self.lbl_quick_cu = ttk.Label(
            row2,
            textvariable=self.var_quick_cu,
            foreground="#0f766e",
            font=("Segoe UI", 9, "bold"),
        )
        self.lbl_quick_cu.pack(side=tk.LEFT, padx=(6, 4))
        self.lbl_conn = ttk.Label(row2, textvariable=self.var_pool_summary, foreground="#4b5563")
        self.lbl_conn.pack(side=tk.LEFT, padx=(8, 8))

        self.btn_stop = ttk.Button(row2, text="■ Dừng", command=self._on_stop, state=tk.DISABLED)
        self.btn_stop.pack(side=tk.RIGHT, padx=2)
        self.btn_run_one = ttk.Button(
            row2, text="▶ Chạy cảnh đang chọn", command=self._on_run_selected_shot
        )
        self.btn_run_one.pack(side=tk.RIGHT, padx=2)
        self.btn_run_all = ttk.Button(
            row2, text="▶ Chạy tất cả (Đa GPU)", command=self._on_run_all
        )
        self.btn_run_all.pack(side=tk.RIGHT, padx=2)
        ttk.Button(row2, text="Kiểm tra kịch bản", command=self._on_validate).pack(
            side=tk.RIGHT, padx=4
        )

        # Notebook (8 tabs)
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 6))

        self.tab_connections = ttk.Frame(self.notebook, padding=10)
        self.tab_assets = ttk.Frame(self.notebook, padding=8)
        self.tab_shots = ttk.Frame(self.notebook, padding=8)
        self.tab_settings = ttk.Frame(self.notebook, padding=10)
        self.tab_postprocess = ttk.Frame(self.notebook, padding=8)
        self.tab_batch = ttk.Frame(self.notebook, padding=8)
        self.tab_catalog = ttk.Frame(self.notebook, padding=8)
        self.tab_pubmgr = ttk.Frame(self.notebook, padding=8)

        self.notebook.add(self.tab_connections, text="1. Kết nối & GPU (Profiles)")
        self.notebook.add(self.tab_assets, text="2. Ảnh tham chiếu (Assets)")
        self.notebook.add(self.tab_shots, text="3. Danh sách Cảnh & Render (Shots)")
        self.notebook.add(self.tab_settings, text="4. Cài đặt")
        self.notebook.add(self.tab_postprocess, text="5. Hậu kỳ & Ghép Video (VietSub)")
        self.notebook.add(self.tab_batch, text="6. Sản xuất hàng loạt (Nhiều JSON)")
        self.notebook.add(self.tab_catalog, text="7. Quản lý Kịch bản (kich-ban)")
        self.notebook.add(self.tab_pubmgr, text="8. Quản lý Đăng đa kênh (DangDaKenh)")

        self._build_connections_tab()
        self._build_assets_tab()
        self._build_shots_tab()
        self._build_settings_tab()
        self._build_postprocess_tab()
        self._build_batch_tab()
        self._build_catalog_tab()
        self._build_publish_manager_tab()
        self.notebook.bind("<<NotebookTabChanged>>", self._on_notebook_tab_changed)

        # Progress + Log area
        bottom = ttk.Frame(self.root, padding=(10, 0, 10, 10))
        bottom.pack(fill=tk.X)

        prog_row = ttk.Frame(bottom)
        prog_row.pack(fill=tk.X, pady=(0, 4))
        self.progress = ttk.Progressbar(prog_row, mode="determinate", maximum=100)
        self.progress.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))
        ttk.Label(prog_row, textvariable=self.var_progress_text, width=42, anchor=tk.E).pack(
            side=tk.RIGHT
        )

        self.log_box = scrolledtext.ScrolledText(
            bottom,
            height=7,
            bg="#111827",
            fg="#e5e7eb",
            insertbackground="#e5e7eb",
            font=("Consolas", 9),
            state=tk.DISABLED,
        )
        self.log_box.pack(fill=tk.X)

    def _build_connections_tab(self) -> None:
        info_banner = ttk.Label(
            self.tab_connections,
            text=(
                "Quản lý nhiều tài khoản Google Colab / máy ComfyUI cùng lúc. "
                "Khi bấm 'Chạy tất cả (Đa GPU)', phần mềm sẽ tự phân chia các cảnh cho những GPU đang rảnh "
                "(ưu tiên GPU mạnh hơn và kiểm tra hàng đợi thực tế /queue)."
            ),
            wraplength=1180,
            foreground="#1f2937",
        )
        info_banner.pack(anchor=tk.W, pady=(0, 8))

        tree_frame = ttk.Frame(self.tab_connections)
        tree_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 8))

        cols = ("id", "name", "auth", "cu", "gpu_pref", "status", "gpu_real", "url", "task")
        self.tree_profiles = ttk.Treeview(
            tree_frame, columns=cols, show="headings", selectmode="browse"
        )
        self.tree_profiles.heading("id", text="ID")
        self.tree_profiles.heading("name", text="Tên Profile")
        self.tree_profiles.heading("auth", text="Loại / Xác thực")
        self.tree_profiles.heading("cu", text="Đơn vị ĐT")
        self.tree_profiles.heading("gpu_pref", text="GPU ưu tiên")
        self.tree_profiles.heading("status", text="Trạng thái")
        self.tree_profiles.heading("gpu_real", text="GPU thực tế")
        self.tree_profiles.heading("url", text="URL")
        self.tree_profiles.heading("task", text="Tác vụ đang chạy")

        self.tree_profiles.column("id", width=60)
        self.tree_profiles.column("name", width=185)
        self.tree_profiles.column("auth", width=125, anchor=tk.CENTER)
        self.tree_profiles.column("cu", width=120, anchor=tk.CENTER)
        self.tree_profiles.column("gpu_pref", width=75, anchor=tk.CENTER)
        self.tree_profiles.column("status", width=105, anchor=tk.CENTER)
        self.tree_profiles.column("gpu_real", width=165)
        self.tree_profiles.column("url", width=160)
        self.tree_profiles.column("task", width=155)

        ysb = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.tree_profiles.yview)
        self.tree_profiles.configure(yscrollcommand=ysb.set)
        self.tree_profiles.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        ysb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_profiles.bind("<<TreeviewSelect>>", self._on_select_profile)

        ttk.Label(
            self.tab_connections,
            textvariable=self.var_profile_cu_detail,
            foreground="#0f766e",
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor=tk.W, pady=(0, 6))

        crud_bar = ttk.LabelFrame(
            self.tab_connections, text="Quản lý danh sách Profile", padding=8
        )
        crud_bar.pack(fill=tk.X, pady=(0, 8))
        ttk.Button(
            crud_bar, text="+ Tạo Profile mới...", command=self._on_open_create_profile_dialog
        ).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(
            crud_bar, text="✏ Sửa Profile...", command=self._on_open_edit_profile_dialog
        ).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(
            crud_bar, text="🔑 Đăng nhập Google", command=self._on_open_oauth_dialog
        ).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(
            crud_bar, text="✕ Xóa Profile", command=self._on_delete_selected_profile
        ).pack(side=tk.LEFT)
        ttk.Button(
            crud_bar,
            text="⚡ Kiểm tra đơn vị ĐT (CU)",
            command=lambda: self._on_refresh_usage_all(silent=False),
        ).pack(side=tk.RIGHT)

        conn_bar = ttk.LabelFrame(
            self.tab_connections, text="Điều khiển phiên GPU & Kết nối", padding=8
        )
        conn_bar.pack(fill=tk.X)
        ttk.Label(conn_bar, text="Chọn GPU khi mở:").pack(side=tk.LEFT)
        ttk.Combobox(
            conn_bar, textvariable=self.var_tab_gpu, values=GPU_TIERS, state="readonly", width=9
        ).pack(side=tk.LEFT, padx=(4, 10))
        ttk.Button(
            conn_bar,
            text="▶ Khởi động & Kết nối GPU",
            command=self._on_start_selected_profile,
        ).pack(side=tk.LEFT, padx=(0, 6))
        self.btn_cancel_gpu = ttk.Button(
            conn_bar,
            text="✖ Hủy chờ GPU",
            command=self._on_cancel_selected_profile_connect,
            state=tk.DISABLED,
        )
        self.btn_cancel_gpu.pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(
            conn_bar,
            text="🔗 Quét & Kết nối nhanh tất cả",
            command=lambda: self._on_quick_connect_all(silent=False),
        ).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(
            conn_bar,
            text="⏹ Ngắt & TẮT GPU Colab",
            command=lambda: self._on_disconnect_selected_profile(stop_gpu=True),
        ).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(
            conn_bar,
            text="🔌 Ngắt kết nối (giữ GPU)",
            command=lambda: self._on_disconnect_selected_profile(stop_gpu=False),
        ).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(
            conn_bar,
            text="🌐 Mở ComfyUI web",
            command=self._on_open_profile_web,
        ).pack(side=tk.RIGHT)

    def _build_assets_tab(self) -> None:
        paned = ttk.PanedWindow(self.tab_assets, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True)

        left = ttk.Frame(paned)
        paned.add(left, weight=3)

        cols = ("id", "type", "file", "bg", "status")
        self.tree_assets = ttk.Treeview(left, columns=cols, show="headings", selectmode="browse")
        self.tree_assets.heading("id", text="Asset ID")
        self.tree_assets.heading("type", text="Loại")
        self.tree_assets.heading("file", text="Tên file")
        self.tree_assets.heading("bg", text="Tách nền")
        self.tree_assets.heading("status", text="Trạng thái")

        self.tree_assets.column("id", width=165)
        self.tree_assets.column("type", width=95)
        self.tree_assets.column("file", width=180)
        self.tree_assets.column("bg", width=85, anchor=tk.CENTER)
        self.tree_assets.column("status", width=105, anchor=tk.CENTER)

        ysb = ttk.Scrollbar(left, orient=tk.VERTICAL, command=self.tree_assets.yview)
        self.tree_assets.configure(yscrollcommand=ysb.set)
        self.tree_assets.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        ysb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_assets.bind("<<TreeviewSelect>>", self._on_select_asset)

        right = ttk.Frame(paned, padding=(10, 0, 0, 0))
        paned.add(right, weight=2)

        top_right = ttk.Frame(right)
        top_right.pack(fill=tk.X, pady=(0, 8))

        self.lbl_asset_preview = tk.Label(
            top_right,
            text="Chọn 1 asset\nđể xem trước",
            width=26,
            height=15,
            bg="#1f2937",
            fg="#9ca3af",
            relief=tk.SUNKEN,
        )
        self.lbl_asset_preview.pack(side=tk.LEFT, padx=(0, 12))

        form = ttk.Frame(top_right)
        form.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        ttk.Label(form, text="Loại tài sản:").pack(anchor=tk.W)
        ttk.Combobox(
            form,
            textvariable=self.var_asset_type,
            values=("start_frame", "environment", "character"),
            state="readonly",
            width=20,
        ).pack(anchor=tk.W, pady=(2, 6))

        ttk.Label(form, text="Nguồn ảnh:").pack(anchor=tk.W)
        ttk.Combobox(
            form,
            textvariable=self.var_asset_source_mode,
            values=[lbl for _, lbl in ASSET_SOURCE_CHOICES],
            state="readonly",
            width=28,
        ).pack(anchor=tk.W, pady=(2, 6))

        ttk.Checkbutton(
            form,
            text="Tách nền xám tự động (H3AutoNeutralBG)",
            variable=self.var_asset_remove_bg,
        ).pack(anchor=tk.W, pady=(0, 6))

        ttk.Label(form, text="Tên/đường dẫn file:").pack(anchor=tk.W)
        ttk.Entry(form, textvariable=self.var_asset_file, width=32).pack(
            fill=tk.X, pady=(2, 6)
        )

        fbtn = ttk.Frame(form)
        fbtn.pack(fill=tk.X, pady=(0, 8))
        ttk.Button(fbtn, text="Chọn file ảnh...", command=self._on_pick_asset_file).pack(
            side=tk.LEFT, padx=(0, 4)
        )
        ttk.Button(
            fbtn, text="🎞 Lấy từ Video...", command=self._on_pick_asset_from_video
        ).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Button(fbtn, text="Lưu sửa Asset", command=self._on_save_asset_edit).pack(side=tk.LEFT)

        ttk.Label(right, text="Prompt tạo ảnh mới (gen_prompt - dùng khi thiếu ảnh):").pack(
            anchor=tk.W
        )
        self.txt_asset_gen_prompt = scrolledtext.ScrolledText(
            right, height=8, wrap=tk.WORD, font=("Segoe UI", 9)
        )
        self.txt_asset_gen_prompt.pack(fill=tk.BOTH, expand=True, pady=(4, 8))

        gbtn = ttk.Frame(right)
        gbtn.pack(fill=tk.X)
        ttk.Button(
            gbtn,
            text="✨ Tạo ảnh này (T2I)",
            command=self._on_generate_selected_asset,
        ).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(
            gbtn,
            text="✏ Tạo bằng Edit Image...",
            command=self._on_open_edit_image_dialog,
        ).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(
            gbtn,
            text="✨ Tạo tất cả ảnh còn thiếu",
            command=self._on_generate_all_missing_assets,
        ).pack(side=tk.LEFT)

    def _build_shots_tab(self) -> None:
        paned = ttk.PanedWindow(self.tab_shots, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True)

        left = ttk.Frame(paned)
        paned.add(left, weight=2)

        tree_wrap = ttk.Frame(left)
        tree_wrap.pack(fill=tk.BOTH, expand=True)

        cols = ("id", "title", "dur", "refs", "mode", "status", "video")
        self.tree_shots = ttk.Treeview(tree_wrap, columns=cols, show="headings", selectmode="browse")
        self.tree_shots.heading("id", text="Mã cảnh")
        self.tree_shots.heading("title", text="Tiêu đề")
        self.tree_shots.heading("dur", text="Giây / Frame")
        self.tree_shots.heading("refs", text="Ảnh")
        self.tree_shots.heading("mode", text="Chế độ")
        self.tree_shots.heading("status", text="Trạng thái")
        self.tree_shots.heading("video", text="Video")

        self.tree_shots.column("id", width=100)
        self.tree_shots.column("title", width=190)
        self.tree_shots.column("dur", width=80, anchor=tk.CENTER)
        self.tree_shots.column("refs", width=40, anchor=tk.CENTER)
        self.tree_shots.column("mode", width=82, anchor=tk.CENTER)
        self.tree_shots.column("status", width=92, anchor=tk.CENTER)
        self.tree_shots.column("video", width=90, anchor=tk.CENTER)

        ysb = ttk.Scrollbar(tree_wrap, orient=tk.VERTICAL, command=self.tree_shots.yview)
        self.tree_shots.configure(yscrollcommand=ysb.set)
        self.tree_shots.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        ysb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_shots.bind("<<TreeviewSelect>>", self._on_select_shot)

        shot_mgr = ttk.Frame(left, padding=(0, 6, 0, 0))
        shot_mgr.pack(fill=tk.X)
        ttk.Button(
            shot_mgr, text="+ Import JSON...", command=self._on_open_import_shot_dialog
        ).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Button(shot_mgr, text="▲ Lên", width=7, command=lambda: self._on_move_shot(-1)).pack(
            side=tk.LEFT, padx=2
        )
        ttk.Button(shot_mgr, text="▼ Xuống", width=8, command=lambda: self._on_move_shot(1)).pack(
            side=tk.LEFT, padx=2
        )
        ttk.Button(
            shot_mgr, text="🎲 Random 5–10s", command=self._on_randomize_durations
        ).pack(side=tk.LEFT, padx=4)
        ttk.Button(
            shot_mgr, text="✕ Xóa", width=7, command=self._on_delete_selected_shot
        ).pack(side=tk.RIGHT)

        self.frm_asmr_controls = ttk.Frame(left, padding=(0, 6, 0, 0))
        self.frm_asmr_controls.pack(fill=tk.X)
        self.chk_asmr_all_last_frame = ttk.Checkbutton(
            self.frm_asmr_controls,
            text="🔪 Dùng ảnh cuối (Last Frame) cho toàn bộ video (tắt = chỉ First Frame)",
            variable=self.var_asmr_all_last_frame,
            command=self._on_toggle_asmr_all_last_frame,
        )
        self.chk_asmr_all_last_frame.pack(side=tk.LEFT, anchor=tk.W)

        right = ttk.Frame(paned, padding=(10, 0, 0, 0))
        paned.add(right, weight=3)

        # Visual <Picture 1..N> strip
        self.frm_ref_strip = ttk.LabelFrame(
            right, text="Thứ tự ảnh tham chiếu gửi vào MiniMax H3 (<Picture 1..N>)", padding=6
        )
        self.frm_ref_strip.pack(fill=tk.X, pady=(0, 8))
        self.lbl_ref_empty = ttk.Label(
            self.frm_ref_strip, text="Chọn một cảnh ở bên trái để xem bộ ảnh tham chiếu."
        )
        self.lbl_ref_empty.pack(anchor=tk.W)

        # Optional <Video 1> motion reference bar
        frm_vid = ttk.LabelFrame(
            right,
            text="Video tham chiếu chuyển động (<Video 1> — Khóa thế võ / hành động)",
            padding=6,
        )
        frm_vid.pack(fill=tk.X, pady=(0, 8))
        vid_top = ttk.Frame(frm_vid)
        vid_top.pack(fill=tk.X)
        ttk.Label(
            vid_top, textvariable=self.var_shot_ref_video, foreground="#1e40af"
        ).pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(
            vid_top, text="🎞 Chọn Video mẫu...", command=self._on_pick_shot_ref_video
        ).pack(side=tk.LEFT, padx=2)
        ttk.Button(
            vid_top, text="+ Chèn mẫu <Video 1>", command=self._on_insert_video_ref_prompt
        ).pack(side=tk.LEFT, padx=2)
        ttk.Button(
            vid_top, text="✕ Bỏ", width=6, command=self._clear_shot_ref_video
        ).pack(side=tk.LEFT, padx=2)
        ttk.Checkbutton(
            frm_vid,
            text="Dùng luôn âm thanh của video mẫu (<Audio 1>)",
            variable=self.var_shot_ref_video_audio,
            command=self._on_toggle_shot_ref_video_audio,
        ).pack(anchor=tk.W, pady=(4, 0))

        # Quick shot controls
        meta_row = ttk.Frame(right)
        meta_row.pack(fill=tk.X, pady=(0, 6))

        ttk.Label(meta_row, text="Thời lượng (giây):").pack(side=tk.LEFT)
        spn_dur = ttk.Spinbox(
            meta_row,
            from_=1,
            to=30,
            width=5,
            textvariable=self.var_shot_duration,
            command=self._update_shot_frame_hint,
        )
        spn_dur.pack(side=tk.LEFT, padx=4)
        self.var_shot_duration.trace_add("write", lambda *_: self._update_shot_frame_hint())
        ttk.Label(meta_row, textvariable=self.var_shot_frames_info, foreground="#2563eb").pack(
            side=tk.LEFT, padx=(2, 12)
        )

        ttk.Label(meta_row, text="Workflow:").pack(side=tk.LEFT)
        ttk.Combobox(
            meta_row,
            textvariable=self.var_shot_workflow,
            values=("ref2va", "i2v", "t2v"),
            state="readonly",
            width=8,
        ).pack(side=tk.LEFT, padx=4)

        ttk.Label(meta_row, text="Seed (trống = ngẫu nhiên):").pack(side=tk.LEFT, padx=(10, 0))
        ttk.Entry(meta_row, textvariable=self.var_shot_seed, width=16).pack(side=tk.LEFT, padx=4)

        preset_row = ttk.Frame(right)
        preset_row.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(preset_row, text="Chế độ cảnh (áp dụng riêng cho cảnh này):").pack(side=tk.LEFT)
        cmb_shot_preset = ttk.Combobox(
            preset_row,
            textvariable=self.var_shot_preset,
            values=[lbl for _, lbl, _ in SHOT_PRESET_CHOICES],
            state="readonly",
            width=46,
        )
        cmb_shot_preset.pack(side=tk.LEFT, padx=6)
        cmb_shot_preset.bind("<<ComboboxSelected>>", self._on_shot_preset_changed)

        # Prompt sub-notebook
        self.nb_prompt = ttk.Notebook(right)
        self.nb_prompt.pack(fill=tk.BOTH, expand=True, pady=(0, 8))
        self.prompt_editors: dict[str, scrolledtext.ScrolledText] = {}
        tab_labels = {
            "subjects": "subjects (<Subject>/<Picture>)",
            "summary": "summary",
            "retention": "retention",
            "detail": "detail (Hành động & Máy quay)",
            "sound": "sound (Thoại & Âm thanh)",
        }
        for key in REQUIRED_PROMPT_KEYS:
            f = ttk.Frame(self.nb_prompt, padding=4)
            self.nb_prompt.add(f, text=tab_labels[key])
            txt = scrolledtext.ScrolledText(f, wrap=tk.WORD, font=("Segoe UI", 9), height=10)
            txt.pack(fill=tk.BOTH, expand=True)
            self.prompt_editors[key] = txt

        # Shot action buttons
        sbtn = ttk.Frame(right)
        sbtn.pack(fill=tk.X)
        ttk.Button(sbtn, text="💾 Lưu sửa đổi cảnh", command=self._on_save_shot_edit).pack(
            side=tk.LEFT, padx=(0, 4)
        )
        ttk.Button(sbtn, text="👁 Xem Prompt đầy đủ", command=self._on_preview_full_prompt).pack(
            side=tk.LEFT, padx=4
        )
        ttk.Button(sbtn, text="▶ Render cảnh này", command=self._on_run_selected_shot).pack(
            side=tk.LEFT, padx=4
        )
        ttk.Button(sbtn, text="↻ Render lại (Seed mới)", command=self._on_rerender_new_seed).pack(
            side=tk.LEFT, padx=4
        )
        ttk.Button(sbtn, text="🎬 Mở video", command=self._on_open_selected_video).pack(
            side=tk.LEFT, padx=4
        )
        ttk.Button(sbtn, text="Đặt lại Chờ", command=self._on_reset_shot_status).pack(
            side=tk.RIGHT
        )

    def _build_settings_tab(self) -> None:
        # Scrollable container so all 4 settings sections fit cleanly at any window height
        wrap = ttk.Frame(self.tab_settings)
        wrap.pack(fill=tk.BOTH, expand=True)

        canvas = tk.Canvas(wrap, highlightthickness=0)
        vsb = ttk.Scrollbar(wrap, orient=tk.VERTICAL, command=canvas.yview)
        canvas.configure(yscrollcommand=vsb.set)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        settings_body = ttk.Frame(canvas, padding=(0, 0, 6, 0))
        win_id = canvas.create_window((0, 0), window=settings_body, anchor=tk.NW)

        def _on_body_cfg(_event=None) -> None:
            canvas.configure(scrollregion=canvas.bbox("all"))

        def _on_canvas_cfg(event) -> None:
            canvas.itemconfigure(win_id, width=event.width)

        settings_body.bind("<Configure>", _on_body_cfg)
        canvas.bind("<Configure>", _on_canvas_cfg)

        cfg = ttk.LabelFrame(settings_body, text="Cấu hình Render MiniMax H3", padding=12)
        cfg.pack(fill=tk.X, pady=(0, 12))

        grid = ttk.Frame(cfg)
        grid.pack(fill=tk.X)

        ttk.Label(grid, text="Chế độ Sampler:").grid(row=0, column=0, sticky=tk.W, pady=4)
        ttk.Combobox(
            grid,
            textvariable=self.var_sampler_mode,
            values=("pika_flex", "turbo", "full"),
            state="readonly",
            width=18,
        ).grid(row=0, column=1, sticky=tk.W, padx=8, pady=4)
        ttk.Label(
            grid,
            text="pika_flex = 6 bước Pika Flex (khuyên dùng) | turbo = 4/8 bước | full = 20 bước",
            foreground="#4b5563",
        ).grid(row=0, column=2, sticky=tk.W)

        ttk.Label(grid, text="Độ phân giải (Megapixels):").grid(row=1, column=0, sticky=tk.W, pady=4)
        ttk.Combobox(
            grid,
            textvariable=self.var_megapixels,
            values=("0.5", "0.75", "0.98"),
            width=18,
        ).grid(row=1, column=1, sticky=tk.W, padx=8, pady=4)
        ttk.Label(
            grid,
            text="0.5 MP (~544x928, nhanh & ổn định VRAM) | 0.98 MP (~736x1312, nét cao)",
            foreground="#4b5563",
        ).grid(row=1, column=2, sticky=tk.W)

        ttk.Label(grid, text="Cỡ ảnh tham chiếu (ref_image_size):").grid(
            row=2, column=0, sticky=tk.W, pady=4
        )
        ttk.Combobox(
            grid,
            textvariable=self.var_ref_size,
            values=("match", "max"),
            state="readonly",
            width=18,
        ).grid(row=2, column=1, sticky=tk.W, padx=8, pady=4)
        ttk.Label(
            grid,
            text="match = khớp vùng pixel video (nhanh) | max = giữ chi tiết 2048px (chậm hơn nhiều)",
            foreground="#4b5563",
        ).grid(row=2, column=2, sticky=tk.W)

        checks = ttk.Frame(cfg)
        checks.pack(fill=tk.X, pady=(10, 0))
        ttk.Checkbutton(
            checks,
            text="Tự tách nền xám ảnh nhân vật (chỉ áp dụng cho asset có remove_bg=true)",
            variable=self.var_auto_bg,
        ).pack(anchor=tk.W, pady=2)
        ttk.Checkbutton(
            checks,
            text="Tự khử ám đỏ & cân bằng màu theo bối cảnh (H3AutoColorBalance)",
            variable=self.var_color_bal,
        ).pack(anchor=tk.W, pady=2)
        ttk.Checkbutton(
            checks,
            text="Bật Upscale 2x RealESRGAN trên GPU Colab (render lâu hơn)",
            variable=self.var_upscale_2x,
        ).pack(anchor=tk.W, pady=2)
        ttk.Checkbutton(
            checks,
            text="Bật Realism LoRA (giảm da nhựa nếu trên Colab đã tải LoRA này)",
            variable=self.var_realism,
        ).pack(anchor=tk.W, pady=2)
        ttk.Checkbutton(
            checks,
            text="Render lại cả các cảnh đã xong (nếu tắt, 'Chạy tất cả' sẽ tự động Resume cảnh chưa xong)",
            variable=self.var_overwrite_done,
        ).pack(anchor=tk.W, pady=2)

        combat = ttk.LabelFrame(
            settings_body,
            text="Hành động / Võ thuật (Combat LoRA & Sampler chuyên dụng)",
            padding=12,
        )
        combat.pack(fill=tk.X, pady=(0, 12))

        cgrid = ttk.Frame(combat)
        cgrid.pack(fill=tk.X)

        ttk.Label(cgrid, text="Action / Combat LoRA:").grid(row=0, column=0, sticky=tk.W, pady=4)
        self.cmb_action_lora = ttk.Combobox(
            cgrid,
            textvariable=self.var_action_lora,
            values=(
                "Không dùng",
                "Tự động (H3_COMBAT_V3)",
                "H3_COMBAT_V3.safetensors",
                "Bunny_weapon_combatV1.safetensors",
                "GunFu.safetensors",
            ),
            width=36,
        )
        self.cmb_action_lora.grid(row=0, column=1, sticky=tk.W, padx=8, pady=4)
        ttk.Label(cgrid, text="Strength:").grid(row=0, column=2, sticky=tk.W, padx=(8, 4))
        ttk.Spinbox(
            cgrid,
            from_=0.1,
            to=1.5,
            increment=0.05,
            width=6,
            textvariable=self.var_action_strength,
        ).grid(row=0, column=3, sticky=tk.W, pady=4)

        ttk.Label(cgrid, text="Trigger word (tùy chọn):").grid(row=1, column=0, sticky=tk.W, pady=4)
        ttk.Combobox(
            cgrid,
            textvariable=self.var_action_trigger,
            values=("", "prfight2", "prfight2, prfin1", "BUNNY", "wushu_action"),
            width=36,
        ).grid(row=1, column=1, sticky=tk.W, padx=8, pady=4)
        ttk.Label(
            cgrid,
            text="(H3_COMBAT_V3: trống hoặc prfight2 | Weapon/GunFu: BUNNY)",
            foreground="#4b5563",
        ).grid(row=1, column=2, columnspan=2, sticky=tk.W, padx=8)

        ttk.Label(cgrid, text="Sampler / Scheduler:").grid(row=2, column=0, sticky=tk.W, pady=4)
        ttk.Combobox(
            cgrid,
            textvariable=self.var_sampler_preset,
            values=(
                "auto",
                "euler + beta (Combat V3)",
                "res_multistep + simple (Combat V3)",
                "euler + simple",
            ),
            state="readonly",
            width=36,
        ).grid(row=2, column=1, sticky=tk.W, padx=8, pady=4)
        ttk.Label(cgrid, text="Số bước (Full):").grid(row=2, column=2, sticky=tk.W, padx=(8, 4))
        ttk.Spinbox(
            cgrid, from_=6, to=40, width=6, textvariable=self.var_custom_steps
        ).grid(row=2, column=3, sticky=tk.W, pady=4)

        cbtn = ttk.Frame(combat)
        cbtn.pack(fill=tk.X, pady=(6, 0))
        ttk.Button(
            cbtn,
            text="🥋 Áp dụng Preset Võ thuật / Hành động (Full 20 bước + H3_COMBAT_V3 + euler/beta)",
            command=self._apply_combat_preset,
        ).pack(side=tk.LEFT)

        tg_frame = ttk.LabelFrame(
            settings_body,
            text="Thông báo Telegram Bot (Hoàn thành & Lỗi dừng)",
            padding=10,
        )
        tg_frame.pack(fill=tk.X, pady=(0, 12))

        tg_chk = ttk.Frame(tg_frame)
        tg_chk.pack(fill=tk.X, pady=(0, 6))
        ttk.Checkbutton(
            tg_chk,
            text="Bật thông báo Telegram",
            variable=self.var_tg_enabled,
            command=lambda: self._sync_telegram_ui_to_config(save=True),
        ).pack(side=tk.LEFT, padx=(0, 14))
        ttk.Checkbutton(
            tg_chk,
            text="Báo khi hoàn thành",
            variable=self.var_tg_on_done,
            command=lambda: self._sync_telegram_ui_to_config(save=True),
        ).pack(side=tk.LEFT, padx=(0, 14))
        ttk.Checkbutton(
            tg_chk,
            text="Báo khi có lỗi dừng",
            variable=self.var_tg_on_error,
            command=lambda: self._sync_telegram_ui_to_config(save=True),
        ).pack(side=tk.LEFT)

        tg_grid = ttk.Frame(tg_frame)
        tg_grid.pack(fill=tk.X)

        ttk.Label(tg_grid, text="Bot Token:").grid(row=0, column=0, sticky=tk.W, pady=3)
        self.ent_tg_token = ttk.Entry(
            tg_grid, textvariable=self.var_tg_token, show="*", width=50
        )
        self.ent_tg_token.grid(row=0, column=1, columnspan=3, sticky=tk.W, padx=(8, 6), pady=3)
        ttk.Checkbutton(
            tg_grid,
            text="Hiện",
            variable=self.var_tg_show_token,
            command=self._toggle_telegram_token_visibility,
        ).grid(row=0, column=4, sticky=tk.W, padx=2, pady=3)

        ttk.Label(tg_grid, text="Chat ID:").grid(row=1, column=0, sticky=tk.W, pady=3)
        ttk.Entry(tg_grid, textvariable=self.var_tg_chat_id, width=22).grid(
            row=1, column=1, sticky=tk.W, padx=(8, 6), pady=3
        )
        ttk.Button(
            tg_grid, text="🔍 Tự dò Chat ID", command=self._on_telegram_detect_chat_id
        ).grid(row=1, column=2, sticky=tk.W, padx=2, pady=3)
        ttk.Button(
            tg_grid, text="💾 Lưu cấu hình", command=self._on_telegram_save_config
        ).grid(row=1, column=3, sticky=tk.W, padx=2, pady=3)
        ttk.Button(
            tg_grid, text="📨 Gửi tin nhắn thử", command=self._on_telegram_test
        ).grid(row=1, column=4, sticky=tk.W, padx=4, pady=3)

        ttk.Label(
            tg_frame,
            textvariable=self.var_tg_status,
            foreground="#1d4ed8",
        ).pack(anchor=tk.W, pady=(6, 2))
        ttk.Label(
            tg_frame,
            text="Mẹo: Mở Telegram nhắn '/start' hoặc 'hi' cho @thic_autu_bot rồi bấm 'Tự dò Chat ID' (hoặc dán Chat ID lấy từ @userinfobot).",
            foreground="#4b5563",
        ).pack(anchor=tk.W)

        post = ttk.LabelFrame(settings_body, text="Quản lý phiên dự án", padding=12)
        post.pack(fill=tk.X)

        pbtn = ttk.Frame(post)
        pbtn.pack(fill=tk.X)
        ttk.Button(
            pbtn,
            text="🎬 Mở Tab Hậu kỳ & Ghép Video (VietSub)",
            command=lambda: self.notebook.select(self.tab_postprocess),
        ).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(
            pbtn,
            text="🔄 Tải lại trạng thái từ state.json",
            command=self._reload_state_and_refresh,
        ).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(
            pbtn,
            text="📂 Mở thư mục output dự án",
            command=lambda: self._open_path(self._project_output_dir()),
        ).pack(side=tk.LEFT)

    def _build_postprocess_tab(self) -> None:
        paned = ttk.PanedWindow(self.tab_postprocess, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True)

        left = ttk.Frame(paned, padding=(0, 0, 6, 0))
        right = ttk.Frame(paned, padding=(6, 0, 0, 0))
        paned.add(left, weight=3)
        paned.add(right, weight=3)

        # ---- Left pane: vertical paned window (0. Batch JSON queue | 1. Clips | 2. VietSub) ----
        left_paned = ttk.PanedWindow(left, orient=tk.VERTICAL)
        left_paned.pack(fill=tk.BOTH, expand=True)

        # ---- Left top: Multi-JSON batch post-processing queue ----
        batch_lf = ttk.LabelFrame(
            left_paned, text="0. Hàng đợi nhiều file JSON (chạy hậu kỳ 1 lượt)", padding=6
        )
        left_paned.add(batch_lf, weight=2)

        pb_btns = ttk.Frame(batch_lf)
        pb_btns.pack(fill=tk.X, pady=(0, 4))
        self.btn_post_batch_add = ttk.Button(
            pb_btns,
            text="+ Chọn nhiều JSON...",
            command=self._on_post_batch_add_files,
        )
        self.btn_post_batch_add.pack(side=tk.LEFT, padx=(0, 3))
        self.btn_post_batch_add_cur = ttk.Button(
            pb_btns,
            text="+ Kịch bản đang mở",
            command=self._on_post_batch_add_current,
        )
        self.btn_post_batch_add_cur.pack(side=tk.LEFT, padx=2)
        self.btn_post_batch_toggle = ttk.Button(
            pb_btns,
            text="☑ Bật/Tắt",
            command=self._on_post_batch_toggle_selected,
        )
        self.btn_post_batch_toggle.pack(side=tk.LEFT, padx=2)
        self.btn_post_batch_up = ttk.Button(
            pb_btns, text="▲", width=3, command=lambda: self._on_post_batch_move(-1)
        )
        self.btn_post_batch_up.pack(side=tk.LEFT, padx=1)
        self.btn_post_batch_down = ttk.Button(
            pb_btns, text="▼", width=3, command=lambda: self._on_post_batch_move(1)
        )
        self.btn_post_batch_down.pack(side=tk.LEFT, padx=1)
        self.btn_post_batch_remove = ttk.Button(
            pb_btns, text="✕ Gỡ", width=6, command=self._on_post_batch_remove_selected
        )
        self.btn_post_batch_remove.pack(side=tk.LEFT, padx=2)
        self.btn_post_batch_clear = ttk.Button(
            pb_btns, text="🗑 Xóa hết", command=self._on_post_batch_clear
        )
        self.btn_post_batch_clear.pack(side=tk.LEFT, padx=2)
        self.btn_post_batch_rescan = ttk.Button(
            pb_btns,
            text="🔄",
            width=3,
            command=lambda: self.refresh_post_batch_queue(preserve_status=False),
        )
        self.btn_post_batch_rescan.pack(side=tk.LEFT, padx=2)
        self.btn_post_batch_preview = ttk.Button(
            pb_btns, text="👁 Xem", command=self._on_post_batch_load_selected
        )
        self.btn_post_batch_preview.pack(side=tk.RIGHT)

        pb_wrap = ttk.Frame(batch_lf)
        pb_wrap.pack(fill=tk.BOTH, expand=True)
        pb_cols = ("use", "idx", "file", "ready", "status")
        self.tree_post_batch = ttk.Treeview(
            pb_wrap, columns=pb_cols, show="headings", selectmode="extended", height=4
        )
        for col, heading, width, anchor in [
            ("use", "Chạy", 40, tk.CENTER),
            ("idx", "#", 28, tk.CENTER),
            ("file", "File JSON / Dự án", 210, tk.W),
            ("ready", "Cảnh", 62, tk.CENTER),
            ("status", "Trạng thái hậu kỳ", 185, tk.W),
        ]:
            self.tree_post_batch.heading(col, text=heading)
            self.tree_post_batch.column(col, width=width, anchor=anchor)

        self.tree_post_batch.tag_configure("pb_ready", foreground="#15803d")
        self.tree_post_batch.tag_configure("pb_partial", foreground="#b45309")
        self.tree_post_batch.tag_configure("pb_missing", foreground="#6b7280")
        self.tree_post_batch.tag_configure("pb_pending", foreground="#4b5563")
        self.tree_post_batch.tag_configure("pb_running", foreground="#1d4ed8")
        self.tree_post_batch.tag_configure("pb_done", foreground="#15803d")
        self.tree_post_batch.tag_configure("pb_error", foreground="#b91c1c")
        self.tree_post_batch.tag_configure("pb_skipped", foreground="#6b7280")
        self.tree_post_batch.tag_configure("pb_cancelled", foreground="#b45309")

        pb_vsb = ttk.Scrollbar(
            pb_wrap, orient=tk.VERTICAL, command=self.tree_post_batch.yview
        )
        self.tree_post_batch.configure(yscrollcommand=pb_vsb.set)
        self.tree_post_batch.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        pb_vsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_post_batch.bind("<Double-1>", self._on_post_batch_double_click)

        ttk.Label(
            batch_lf, textvariable=self.var_post_batch_summary, foreground="#0f766e"
        ).pack(anchor=tk.W, pady=(2, 0))

        # ---- Left middle: Clip sequence ----
        clips_lf = ttk.LabelFrame(
            left_paned, text="1. Danh sách phân cảnh ghép thành video dài", padding=8
        )
        left_paned.add(clips_lf, weight=2)

        clips_wrap = ttk.Frame(clips_lf)
        clips_wrap.pack(fill=tk.BOTH, expand=True)

        clip_cols = ("use", "idx", "id", "title", "dur", "subs", "status")
        self.tree_post_clips = ttk.Treeview(
            clips_wrap, columns=clip_cols, show="headings", selectmode="browse", height=5
        )
        clip_specs = [
            ("use", "Ghép", 44, tk.CENTER),
            ("idx", "#", 32, tk.CENTER),
            ("id", "Mã cảnh / Clip", 125, tk.W),
            ("title", "Tiêu đề / File", 210, tk.W),
            ("dur", "Thời lượng", 78, tk.CENTER),
            ("subs", "Sub", 44, tk.CENTER),
            ("status", "Trạng thái", 95, tk.CENTER),
        ]
        for col, heading, width, anchor in clip_specs:
            self.tree_post_clips.heading(col, text=heading)
            self.tree_post_clips.column(col, width=width, anchor=anchor)

        clip_vsb = ttk.Scrollbar(
            clips_wrap, orient=tk.VERTICAL, command=self.tree_post_clips.yview
        )
        self.tree_post_clips.configure(yscrollcommand=clip_vsb.set)
        self.tree_post_clips.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        clip_vsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_post_clips.bind("<<TreeviewSelect>>", self._on_post_clip_select)
        self.tree_post_clips.bind("<Double-1>", lambda _e: self._on_post_toggle_clip())

        clip_btns = ttk.Frame(clips_lf)
        clip_btns.pack(fill=tk.X, pady=(6, 2))
        ttk.Button(
            clip_btns,
            text="🔄 Đồng bộ Kịch bản",
            command=lambda: self.refresh_postprocess_tab(preserve_custom=False),
        ).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Button(
            clip_btns,
            text="+ Thêm video...",
            command=self._on_post_add_external_video,
        ).pack(side=tk.LEFT, padx=2)
        ttk.Button(
            clip_btns,
            text="☑ Bật/Tắt",
            command=self._on_post_toggle_clip,
        ).pack(side=tk.LEFT, padx=2)
        ttk.Button(
            clip_btns, text="▲", width=3, command=lambda: self._on_post_move_clip(-1)
        ).pack(side=tk.LEFT, padx=2)
        ttk.Button(
            clip_btns, text="▼", width=3, command=lambda: self._on_post_move_clip(1)
        ).pack(side=tk.LEFT, padx=2)
        ttk.Button(
            clip_btns, text="✕ Gỡ", width=6, command=self._on_post_remove_clip
        ).pack(side=tk.LEFT, padx=2)
        ttk.Button(
            clip_btns,
            text="📂 Mở Output",
            command=lambda: self._open_path(self._project_output_dir()),
        ).pack(side=tk.RIGHT)

        ttk.Label(
            clips_lf, textvariable=self.var_post_summary, foreground="#1d4ed8"
        ).pack(anchor=tk.W, pady=(2, 0))

        # ---- Left bottom: Bilingual VietSub / EngSub timeline & inline editor ----
        subs_lf = ttk.LabelFrame(
            left_paned,
            text="2. Phụ đề VietSub / EngSub (tự động đồng bộ theo thời lượng video thực)",
            padding=8,
        )
        left_paned.add(subs_lf, weight=3)

        src_row = ttk.Frame(subs_lf)
        src_row.pack(fill=tk.X, pady=(0, 6))
        ttk.Radiobutton(
            src_row,
            text="Từ Kịch bản",
            variable=self.var_post_sub_source,
            value="script",
            command=self._on_post_sub_source_changed,
        ).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Radiobutton(
            src_row,
            text="File .SRT ngoài:",
            variable=self.var_post_sub_source,
            value="srt",
            command=self._on_post_sub_source_changed,
        ).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Entry(src_row, textvariable=self.var_post_srt_path, width=24).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4)
        )
        ttk.Button(
            src_row, text="Chọn .SRT...", command=self._on_post_browse_srt
        ).pack(side=tk.LEFT, padx=2)
        ttk.Button(
            src_row, text="📝 Xuất .SRT", command=self._on_post_export_srt
        ).pack(side=tk.LEFT, padx=(4, 0))

        subs_wrap = ttk.Frame(subs_lf)
        subs_wrap.pack(fill=tk.BOTH, expand=True)
        sub_cols = ("shot", "start", "end", "text", "text_en")
        self.tree_post_subs = ttk.Treeview(
            subs_wrap, columns=sub_cols, show="headings", selectmode="browse", height=5
        )
        for col, heading, width, anchor in [
            ("shot", "Cảnh", 85, tk.W),
            ("start", "Từ (s)", 58, tk.CENTER),
            ("end", "Đến (s)", 58, tk.CENTER),
            ("text", "Nội dung VietSub", 220, tk.W),
            ("text_en", "Nội dung EngSub (EN)", 220, tk.W),
        ]:
            self.tree_post_subs.heading(col, text=heading)
            self.tree_post_subs.column(col, width=width, anchor=anchor)
        sub_vsb = ttk.Scrollbar(
            subs_wrap, orient=tk.VERTICAL, command=self.tree_post_subs.yview
        )
        self.tree_post_subs.configure(yscrollcommand=sub_vsb.set)
        self.tree_post_subs.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sub_vsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_post_subs.bind("<<TreeviewSelect>>", self._on_post_sub_select)

        edit_row = ttk.Frame(subs_lf)
        edit_row.pack(fill=tk.X, pady=(6, 0))
        ttk.Label(edit_row, text="Từ(s):").pack(side=tk.LEFT)
        ttk.Entry(edit_row, textvariable=self.var_sub_edit_start, width=6).pack(
            side=tk.LEFT, padx=(2, 6)
        )
        ttk.Label(edit_row, text="Đến(s):").pack(side=tk.LEFT)
        ttk.Entry(edit_row, textvariable=self.var_sub_edit_end, width=6).pack(
            side=tk.LEFT, padx=(2, 6)
        )
        ttk.Label(edit_row, text="VietSub:").pack(side=tk.LEFT)
        ttk.Entry(edit_row, textvariable=self.var_sub_edit_text).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=(4, 4)
        )
        ttk.Button(
            edit_row, text="💾 Lưu dòng", command=self._on_post_save_sub_row
        ).pack(side=tk.LEFT, padx=2)
        ttk.Button(
            edit_row, text="+ Thêm", command=self._on_post_add_sub_row
        ).pack(side=tk.LEFT, padx=2)
        ttk.Button(
            edit_row, text="✕ Xóa", width=6, command=self._on_post_delete_sub_row
        ).pack(side=tk.LEFT, padx=(2, 0))

        edit_row_en = ttk.Frame(subs_lf)
        edit_row_en.pack(fill=tk.X, pady=(3, 0))
        ttk.Label(edit_row_en, text="EngSub (EN):").pack(side=tk.LEFT)
        ttk.Entry(edit_row_en, textvariable=self.var_sub_edit_text_en).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=(4, 0)
        )

        # ---- Right pane: Pinned export footer + vertically scrollable preview/settings body ----
        right_footer = ttk.Frame(right)
        right_footer.pack(side=tk.BOTTOM, fill=tk.X, pady=(6, 0))

        right_scroll_wrap = ttk.Frame(right)
        right_scroll_wrap.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        right_canvas = tk.Canvas(right_scroll_wrap, highlightthickness=0, borderwidth=0)
        right_vsb = ttk.Scrollbar(
            right_scroll_wrap, orient=tk.VERTICAL, command=right_canvas.yview
        )
        right_canvas.configure(yscrollcommand=right_vsb.set)
        right_vsb.pack(side=tk.RIGHT, fill=tk.Y)
        right_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        right_body = ttk.Frame(right_canvas, padding=(0, 0, 4, 0))
        right_win_id = right_canvas.create_window((0, 0), window=right_body, anchor=tk.NW)

        def _sync_right_scrollregion(_event=None) -> None:
            right_canvas.configure(scrollregion=right_canvas.bbox("all"))

        def _sync_right_width(event) -> None:
            right_canvas.itemconfigure(right_win_id, width=max(200, event.width))

        def _on_right_mousewheel(event) -> None:
            delta = int(-1 * (event.delta / 120)) if getattr(event, "delta", 0) else 0
            if delta != 0:
                right_canvas.yview_scroll(delta, "units")

        right_body.bind("<Configure>", _sync_right_scrollregion)
        right_canvas.bind("<Configure>", _sync_right_width)
        right_canvas.bind(
            "<Enter>", lambda _e: right_canvas.bind_all("<MouseWheel>", _on_right_mousewheel)
        )
        right_canvas.bind("<Leave>", lambda _e: right_canvas.unbind_all("<MouseWheel>"))

        # ---- Right top: Live VietSub visual preview ----
        prev_lf = ttk.LabelFrame(
            right_body, text="Xem trước VietSub trên khung hình thực", padding=6
        )
        prev_lf.pack(fill=tk.X, pady=(0, 6))

        prev_box = tk.Frame(prev_lf, bg="#111827", height=150)
        prev_box.pack(fill=tk.BOTH, expand=True)
        prev_box.pack_propagate(False)
        self.lbl_sub_preview = tk.Label(
            prev_box,
            bg="#111827",
            fg="#9ca3af",
            text="Chưa có khung hình xem trước",
        )
        self.lbl_sub_preview.pack(fill=tk.BOTH, expand=True)

        # ---- Right bottom: VietSub, Local TTS & Seamless BGM Export ----
        cfg_lf = ttk.LabelFrame(
            right_body, text="3. VietSub, Lồng Tiếng (.SRT) & Nhạc Nền Liền Mạch", padding=8
        )
        cfg_lf.pack(fill=tk.X)

        chk_row = ttk.Frame(cfg_lf)
        chk_row.pack(fill=tk.X, pady=(0, 4))
        chk_row.columnconfigure(0, weight=1)
        chk_row.columnconfigure(1, weight=1)
        ttk.Checkbutton(
            chk_row,
            text="Ghép cứng VietSub vào video",
            variable=self.var_post_burn_sub,
        ).grid(row=0, column=0, sticky=tk.W, pady=1)
        ttk.Checkbutton(
            chk_row,
            text="Xuất kèm file .SRT đồng bộ (VI + EN)",
            variable=self.var_post_auto_srt,
        ).grid(row=0, column=1, sticky=tk.W, padx=(6, 0), pady=1)
        ttk.Checkbutton(
            chk_row,
            text="🏷 Hiện tên vật phẩm phía trên",
            variable=self.var_post_show_item_title,
        ).grid(row=1, column=0, sticky=tk.W, pady=1)
        ttk.Checkbutton(
            chk_row,
            text="Nền hộp tối mờ sau phụ đề",
            variable=self.var_post_bg_box,
        ).grid(row=1, column=1, sticky=tk.W, padx=(6, 0), pady=1)
        fade_row = ttk.Frame(cfg_lf)
        fade_row.pack(fill=tk.X, pady=(2, 2))
        ttk.Label(fade_row, text="🎵 Nhỏ dần nhạc cuối mỗi cảnh (giây, 0 = tắt):").pack(side=tk.LEFT)
        ttk.Spinbox(
            fade_row,
            from_=0.0,
            to=4.0,
            increment=0.2,
            width=5,
            textvariable=self.var_post_audio_fade_out,
        ).pack(side=tk.LEFT, padx=(6, 0))

        sgrid = ttk.Frame(cfg_lf)
        sgrid.pack(fill=tk.X, pady=4)
        sgrid.columnconfigure(1, weight=1)
        sgrid.columnconfigure(3, weight=1)

        ttk.Label(sgrid, text="Font chữ:").grid(row=0, column=0, sticky=tk.W, pady=3)
        cmb_font = ttk.Combobox(
            sgrid,
            textvariable=self.var_post_font,
            values=tuple(FONT_PRESETS.keys()),
            state="readonly",
            width=16,
        )
        cmb_font.grid(row=0, column=1, sticky=tk.EW, padx=(4, 8), pady=3)

        ttk.Label(sgrid, text="Cỡ chữ:").grid(row=0, column=2, sticky=tk.W, pady=3)
        ttk.Spinbox(
            sgrid, from_=18, to=72, width=6, textvariable=self.var_post_font_size
        ).grid(row=0, column=3, sticky=tk.W, padx=(4, 0), pady=3)

        ttk.Label(sgrid, text="Màu chữ:").grid(row=1, column=0, sticky=tk.W, pady=3)
        ttk.Combobox(
            sgrid,
            textvariable=self.var_post_color,
            values=tuple(SUBTITLE_COLOR_PRESETS.keys()),
            state="readonly",
            width=16,
        ).grid(row=1, column=1, sticky=tk.EW, padx=(4, 8), pady=3)

        ttk.Label(sgrid, text="Viền chữ:").grid(row=1, column=2, sticky=tk.W, pady=3)
        ttk.Spinbox(
            sgrid, from_=0, to=8, width=6, textvariable=self.var_post_outline
        ).grid(row=1, column=3, sticky=tk.W, padx=(4, 0), pady=3)

        ttk.Label(sgrid, text="Vị trí:").grid(row=2, column=0, sticky=tk.W, pady=3)
        ttk.Combobox(
            sgrid,
            textvariable=self.var_post_position,
            values=tuple(SUBTITLE_POSITION_PRESETS.keys()),
            state="readonly",
            width=16,
        ).grid(row=2, column=1, sticky=tk.EW, padx=(4, 8), pady=3)

        ttk.Label(sgrid, text="Lề dọc (px):").grid(row=2, column=2, sticky=tk.W, pady=3)
        ttk.Spinbox(
            sgrid, from_=20, to=300, increment=10, width=6, textvariable=self.var_post_margin_v
        ).grid(row=2, column=3, sticky=tk.W, padx=(4, 0), pady=3)

        ttk.Label(sgrid, text="Chất lượng:").grid(row=3, column=0, sticky=tk.W, pady=3)
        ttk.Combobox(
            sgrid,
            textvariable=self.var_post_crf,
            values=(
                "16 - Siêu nét",
                "18 - Rất nét (khuyên dùng)",
                "21 - Cân bằng",
                "24 - Nhẹ dung lượng",
            ),
            state="readonly",
            width=22,
        ).grid(row=3, column=1, columnspan=3, sticky=tk.EW, padx=(4, 0), pady=3)

        # ---- 3-Bus Audio: Local TTS (.SRT dubbing) ----
        tts_lf = ttk.LabelFrame(cfg_lf, text="🎙️ Lồng tiếng Việt từ phụ đề (.SRT)", padding=6)
        tts_lf.pack(fill=tk.X, pady=(4, 4))

        tts_top = ttk.Frame(tts_lf)
        tts_top.pack(fill=tk.X, pady=(0, 3))
        ttk.Checkbutton(
            tts_top,
            text="Tự động đọc thoại từ VietSub/.SRT (khớp từng câu)",
            variable=self.var_post_tts_enabled,
        ).pack(side=tk.LEFT)
        ttk.Label(tts_top, text="Tốc độ:").pack(side=tk.RIGHT, padx=(6, 2))
        ttk.Spinbox(
            tts_top,
            from_=0.8,
            to=1.35,
            increment=0.05,
            width=5,
            textvariable=self.var_post_tts_speed,
        ).pack(side=tk.RIGHT)

        tts_row1 = ttk.Frame(tts_lf)
        tts_row1.pack(fill=tk.X, pady=2)
        ttk.Label(tts_row1, text="Engine:").pack(side=tk.LEFT)
        self.cmb_post_tts_engine = ttk.Combobox(
            tts_row1,
            textvariable=self.var_post_tts_engine,
            values=tuple(TTS_ENGINE_PRESETS.keys()),
            state="readonly",
            width=18,
        )
        self.cmb_post_tts_engine.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(4, 0))
        self.cmb_post_tts_engine.bind(
            "<<ComboboxSelected>>", self._on_post_tts_engine_changed
        )

        tts_row_voice = ttk.Frame(tts_lf)
        tts_row_voice.pack(fill=tk.X, pady=2)
        ttk.Label(tts_row_voice, text="Giọng chính:").pack(side=tk.LEFT)
        self.cmb_post_tts_voice = ttk.Combobox(
            tts_row_voice,
            textvariable=self.var_post_tts_voice,
            values=tuple(self._vieneu_voice_map.keys()),
            state="readonly",
            width=38,
        )
        self.cmb_post_tts_voice.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(4, 0))

        tts_row_pv = ttk.Frame(tts_lf)
        tts_row_pv.pack(fill=tk.X, pady=2)
        ttk.Label(tts_row_pv, text="Giọng PV (dòng 'PV:'):").pack(side=tk.LEFT)
        self.cmb_post_tts_pv_voice = ttk.Combobox(
            tts_row_pv,
            textvariable=self.var_post_tts_pv_voice,
            values=(PV_VOICE_SAME_LABEL,) + tuple(self._vieneu_voice_map.keys())[1:],
            state="readonly",
            width=28,
        )
        self.cmb_post_tts_pv_voice.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(4, 0))

        tts_row2 = ttk.Frame(tts_lf)
        tts_row2.pack(fill=tk.X, pady=(2, 0))
        ttk.Label(tts_row2, text="Clone giọng (.wav 3–8s):").pack(side=tk.LEFT)
        ttk.Entry(tts_row2, textvariable=self.var_post_tts_ref_audio).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=4
        )
        ttk.Button(
            tts_row2, text="Chọn...", width=7, command=self._on_post_browse_tts_ref
        ).pack(side=tk.LEFT, padx=(0, 2))
        ttk.Button(
            tts_row2,
            text="✕",
            width=3,
            command=lambda: self.var_post_tts_ref_audio.set(""),
        ).pack(side=tk.LEFT)

        tts_row3 = ttk.Frame(tts_lf)
        tts_row3.pack(fill=tk.X, pady=(3, 0))
        ttk.Checkbutton(
            tts_row3,
            text="💾 Xuất kèm audio tách (.wav: giọng + nền)",
            variable=self.var_post_export_voice_wav,
        ).pack(side=tk.LEFT)
        self.btn_post_export_voice = ttk.Button(
            tts_row3,
            text="🎙️ Chỉ xuất file giọng (.wav)",
            command=self._on_post_export_voice_only,
        )
        self.btn_post_export_voice.pack(side=tk.RIGHT)

        # ---- 3-Bus Audio: Seamless BGM & Auto-Ducking ----
        bgm_lf = ttk.LabelFrame(
            cfg_lf, text="🎵 Nhạc nền liền mạch (BGM) & Trộn âm 3 lớp", padding=6
        )
        bgm_lf.pack(fill=tk.X, pady=(0, 4))

        bgm_top = ttk.Frame(bgm_lf)
        bgm_top.pack(fill=tk.X, pady=(0, 3))
        ttk.Checkbutton(
            bgm_top,
            text="Phủ 1 bài nhạc nền liền mạch cả tập (tự hạ nhạc khi nói)",
            variable=self.var_post_bgm_enabled,
        ).pack(side=tk.LEFT)
        ttk.Checkbutton(
            bgm_top,
            text="🔊 -14 LUFS",
            variable=self.var_post_normalize_audio,
        ).pack(side=tk.RIGHT)

        bgm_row1 = ttk.Frame(bgm_lf)
        bgm_row1.pack(fill=tk.X, pady=2)
        ttk.Label(bgm_row1, text="Kho / File:").pack(side=tk.LEFT)
        self.cmb_post_bgm_source = ttk.Combobox(
            bgm_row1,
            textvariable=self.var_post_bgm_source,
            width=20,
        )
        self.cmb_post_bgm_source.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=4)
        ttk.Button(
            bgm_row1, text="File...", width=6, command=self._on_post_browse_bgm_file
        ).pack(side=tk.LEFT, padx=(0, 2))
        ttk.Button(
            bgm_row1, text="Thư mục...", width=9, command=self._on_post_browse_bgm_dir
        ).pack(side=tk.LEFT)

        bgm_row2 = ttk.Frame(bgm_lf)
        bgm_row2.pack(fill=tk.X, pady=(2, 0))
        ttk.Label(bgm_row2, text="Âm lượng BGM (%):").pack(side=tk.LEFT)
        ttk.Spinbox(
            bgm_row2,
            from_=5,
            to=80,
            increment=2,
            width=5,
            textvariable=self.var_post_bgm_volume,
        ).pack(side=tk.LEFT, padx=(4, 10))
        ttk.Label(bgm_row2, text="Nền H3 khi có thoại (%):").pack(side=tk.LEFT)
        ttk.Spinbox(
            bgm_row2,
            from_=0,
            to=100,
            increment=5,
            width=5,
            textvariable=self.var_post_sfx_duck,
        ).pack(side=tk.LEFT, padx=(4, 0))

        # ---- Outro SFX (Audience Laugh / Meme Sting) & Fade-to-Black ----
        outro_lf = ttk.LabelFrame(
            cfg_lf, text="😂 Hiệu ứng kết video & Tắt đen dần (Outro SFX)", padding=6
        )
        outro_lf.pack(fill=tk.X, pady=(0, 4))

        outro_top = ttk.Frame(outro_lf)
        outro_top.pack(fill=tk.X, pady=(0, 3))
        ttk.Checkbutton(
            outro_top,
            text="Bật tiếng cười / SFX kết & tắt đen dần cuối video",
            variable=self.var_post_outro_enabled,
        ).pack(side=tk.LEFT)
        ttk.Checkbutton(
            outro_top,
            text="Nối đen khớp hết audio",
            variable=self.var_post_outro_extend_black,
        ).pack(side=tk.RIGHT)

        outro_row1 = ttk.Frame(outro_lf)
        outro_row1.pack(fill=tk.X, pady=2)
        ttk.Label(outro_row1, text="Kho / File:").pack(side=tk.LEFT)
        self.cmb_post_outro_source = ttk.Combobox(
            outro_row1,
            textvariable=self.var_post_outro_source,
            width=18,
        )
        self.cmb_post_outro_source.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=4)
        ttk.Button(
            outro_row1, text="▶ Nghe", width=7, command=self._on_post_preview_outro
        ).pack(side=tk.LEFT, padx=(0, 2))
        ttk.Button(
            outro_row1, text="File...", width=6, command=self._on_post_browse_outro_file
        ).pack(side=tk.LEFT, padx=(0, 2))
        ttk.Button(
            outro_row1, text="Thư mục...", width=9, command=self._on_post_browse_outro_dir
        ).pack(side=tk.LEFT)

        outro_row2 = ttk.Frame(outro_lf)
        outro_row2.pack(fill=tk.X, pady=(2, 0))
        ttk.Label(outro_row2, text="Âm lượng (%):").pack(side=tk.LEFT)
        ttk.Spinbox(
            outro_row2,
            from_=20,
            to=150,
            increment=5,
            width=5,
            textvariable=self.var_post_outro_volume,
        ).pack(side=tk.LEFT, padx=(4, 10))
        ttk.Label(outro_row2, text="Tắt đen dần (s):").pack(side=tk.LEFT)
        ttk.Spinbox(
            outro_row2,
            from_=0.5,
            to=5.0,
            increment=0.2,
            width=5,
            textvariable=self.var_post_outro_fade_sec,
        ).pack(side=tk.LEFT, padx=(4, 0))

        self._refresh_bgm_mood_presets()
        self._refresh_outro_sfx_presets()
        self._on_post_tts_engine_changed()

        out_row = ttk.Frame(right_footer)
        out_row.pack(fill=tk.X, pady=(0, 4))
        ttk.Label(out_row, text="File xuất:").pack(side=tk.LEFT)
        self.ent_post_output_path = ttk.Entry(out_row, textvariable=self.var_post_output_path)
        self.ent_post_output_path.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=4)
        self.btn_post_browse_output = ttk.Button(
            out_row, text="Chọn...", command=self._on_post_browse_output
        )
        self.btn_post_browse_output.pack(side=tk.LEFT)

        act_row = ttk.Frame(right_footer)
        act_row.pack(fill=tk.X)
        self.btn_post_render = ttk.Button(
            act_row,
            text="🎬 Ghép Video Hoàn Chỉnh (+ VietSub)",
            command=self._on_post_assemble_video,
        )
        self.btn_post_render.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
        self.btn_post_export_srt_only = ttk.Button(
            act_row,
            text="📝 Chỉ xuất .SRT (VI+EN)",
            command=self._on_post_export_srt,
        )
        self.btn_post_export_srt_only.pack(side=tk.LEFT, padx=(0, 4))
        self.btn_post_cancel = ttk.Button(
            act_row,
            text="⏹ Hủy",
            state=tk.DISABLED,
            command=self._on_post_cancel,
        )
        self.btn_post_cancel.pack(side=tk.LEFT, padx=2)
        self.btn_post_open_result = ttk.Button(
            act_row,
            text="▶ Mở Video Kết Quả",
            command=self._on_post_open_result,
        )
        self.btn_post_open_result.pack(side=tk.LEFT, padx=(4, 0))

        for var in (
            self.var_post_burn_sub,
            self.var_post_show_item_title,
            self.var_post_bg_box,
            self.var_post_font,
            self.var_post_font_size,
            self.var_post_color,
            self.var_post_outline,
            self.var_post_position,
            self.var_post_margin_v,
        ):
            var.trace_add("write", lambda *_args: self._schedule_post_preview_update())

    def _build_batch_tab(self) -> None:
        banner = ttk.Label(
            self.tab_batch,
            text=(
                "Chọn nhiều kịch bản JSON cùng lúc → Bấm '🚀 Sản xuất tất cả (Tạo ảnh → Tạo video)' → "
                "Hệ thống tự động tạo toàn bộ ảnh tham chiếu còn thiếu (hỗ trợ cả T2I và Edit Image theo thứ tự phụ thuộc) "
                "rồi tự động render video từng kịch bản trên đa GPU."
            ),
            wraplength=1180,
            foreground="#1f2937",
        )
        banner.pack(anchor=tk.W, pady=(0, 8))

        toolbar = ttk.Frame(self.tab_batch)
        toolbar.pack(fill=tk.X, pady=(0, 6))

        self.btn_batch_add = ttk.Button(
            toolbar, text="+ Chọn nhiều file JSON...", command=self._on_batch_add_files
        )
        self.btn_batch_add.pack(side=tk.LEFT, padx=(0, 4))
        self.btn_batch_add_cur = ttk.Button(
            toolbar, text="+ Thêm kịch bản đang mở", command=self._on_batch_add_current
        )
        self.btn_batch_add_cur.pack(side=tk.LEFT, padx=2)
        self.btn_batch_up = ttk.Button(
            toolbar, text="▲ Lên", width=7, command=lambda: self._on_batch_move(-1)
        )
        self.btn_batch_up.pack(side=tk.LEFT, padx=2)
        self.btn_batch_down = ttk.Button(
            toolbar, text="▼ Xuống", width=8, command=lambda: self._on_batch_move(1)
        )
        self.btn_batch_down.pack(side=tk.LEFT, padx=2)
        self.btn_batch_remove = ttk.Button(
            toolbar, text="✕ Gỡ chọn", width=9, command=self._on_batch_remove_selected
        )
        self.btn_batch_remove.pack(side=tk.LEFT, padx=2)
        self.btn_batch_clear = ttk.Button(
            toolbar, text="🗑 Xóa hết", width=9, command=self._on_batch_clear
        )
        self.btn_batch_clear.pack(side=tk.LEFT, padx=2)
        self.btn_batch_rescan = ttk.Button(
            toolbar,
            text="🔄 Quét lại",
            command=lambda: self.refresh_batch_tab(keep_live_status=False),
        )
        self.btn_batch_rescan.pack(side=tk.LEFT, padx=(6, 2))
        ttk.Button(
            toolbar,
            text="👁 Mở xem kịch bản",
            command=self._on_batch_open_selected_script,
        ).pack(side=tk.RIGHT)

        paned = ttk.PanedWindow(self.tab_batch, orient=tk.VERTICAL)
        paned.pack(fill=tk.BOTH, expand=True, pady=(0, 6))

        scripts_lf = ttk.LabelFrame(paned, text="1. Hàng đợi kịch bản JSON", padding=6)
        paned.add(scripts_lf, weight=3)

        scripts_wrap = ttk.Frame(scripts_lf)
        scripts_wrap.pack(fill=tk.BOTH, expand=True)

        scols = ("order", "file", "project", "assets", "shots", "phase")
        self.tree_batch_scripts = ttk.Treeview(
            scripts_wrap, columns=scols, show="headings", selectmode="extended", height=7
        )
        for col, heading, width, anchor in [
            ("order", "#", 36, tk.CENTER),
            ("file", "File JSON", 230, tk.W),
            ("project", "Dự án / Project ID", 320, tk.W),
            ("assets", "Ảnh tham chiếu", 160, tk.CENTER),
            ("shots", "Cảnh video", 140, tk.CENTER),
            ("phase", "Trạng thái sản xuất", 240, tk.W),
        ]:
            self.tree_batch_scripts.heading(col, text=heading)
            self.tree_batch_scripts.column(col, width=width, anchor=anchor)

        sc_vsb = ttk.Scrollbar(
            scripts_wrap, orient=tk.VERTICAL, command=self.tree_batch_scripts.yview
        )
        self.tree_batch_scripts.configure(yscrollcommand=sc_vsb.set)
        self.tree_batch_scripts.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sc_vsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_batch_scripts.bind(
            "<Double-1>", lambda _e: self._on_batch_open_selected_script()
        )

        assets_lf = ttk.LabelFrame(
            paned,
            text="2. Ảnh tham chiếu còn thiếu sẽ tự động tạo (đã gộp trùng giữa các file)",
            padding=6,
        )
        paned.add(assets_lf, weight=2)

        assets_wrap = ttk.Frame(assets_lf)
        assets_wrap.pack(fill=tk.BOTH, expand=True)

        acols = ("asset_id", "file", "method", "scripts", "status")
        self.tree_batch_assets = ttk.Treeview(
            assets_wrap, columns=acols, show="headings", selectmode="browse", height=6
        )
        for col, heading, width, anchor in [
            ("asset_id", "Asset ID", 190, tk.W),
            ("file", "File ảnh đích", 210, tk.W),
            ("method", "Phương pháp tạo", 170, tk.CENTER),
            ("scripts", "Dùng trong kịch bản", 260, tk.W),
            ("status", "Trạng thái", 180, tk.W),
        ]:
            self.tree_batch_assets.heading(col, text=heading)
            self.tree_batch_assets.column(col, width=width, anchor=anchor)

        as_vsb = ttk.Scrollbar(
            assets_wrap, orient=tk.VERTICAL, command=self.tree_batch_assets.yview
        )
        self.tree_batch_assets.configure(yscrollcommand=as_vsb.set)
        self.tree_batch_assets.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        as_vsb.pack(side=tk.RIGHT, fill=tk.Y)

        ttk.Label(
            self.tab_batch,
            textvariable=self.var_batch_summary,
            foreground="#0f766e",
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor=tk.W, pady=(0, 6))

        opt_row = ttk.Frame(self.tab_batch)
        opt_row.pack(fill=tk.X, pady=(0, 6))
        ttk.Checkbutton(
            opt_row,
            text="Tự động tạo ảnh tham chiếu còn thiếu",
            variable=self.var_batch_auto_assets,
            command=lambda: self.refresh_batch_tab(keep_live_status=False),
        ).pack(side=tk.LEFT, padx=(0, 14))
        ttk.Checkbutton(
            opt_row,
            text="Render lại cả các cảnh đã xong",
            variable=self.var_overwrite_done,
            command=lambda: self.refresh_batch_tab(keep_live_status=False),
        ).pack(side=tk.LEFT, padx=(0, 14))
        ttk.Checkbutton(
            opt_row,
            text="Tiếp tục kịch bản tiếp theo nếu có lỗi",
            variable=self.var_batch_continue_on_error,
        ).pack(side=tk.LEFT, padx=(0, 14))
        ttk.Checkbutton(
            opt_row,
            text="Tự động ghép video dài (+ VietSub / Lồng tiếng & BGM từ Tab 5)",
            variable=self.var_batch_auto_merge,
            command=self._on_toggle_batch_auto_merge,
        ).pack(side=tk.LEFT, padx=(0, 14))

        opt_row_asmr = ttk.Frame(self.tab_batch)
        opt_row_asmr.pack(fill=tk.X, pady=(0, 6))
        ttk.Checkbutton(
            opt_row_asmr,
            text="🔪 Bật Last Frame cho tất cả ASMR (mặc định chỉ First Frame)",
            variable=self.var_batch_asmr_last_frame,
            command=lambda: self.refresh_batch_tab(keep_live_status=False),
        ).pack(side=tk.LEFT, padx=(0, 16))
        ttk.Checkbutton(
            opt_row_asmr,
            text="🎲 Random thời lượng 5–10s mỗi cảnh (tránh độ dài cố định)",
            variable=self.var_batch_random_duration,
            command=lambda: self.refresh_batch_tab(keep_live_status=False),
        ).pack(side=tk.LEFT, padx=(0, 16))
        ttk.Checkbutton(
            opt_row_asmr,
            text="🏷 Hiện tên vật phẩm phía trên video (khi ghép)",
            variable=self.var_batch_show_item_title,
        ).pack(side=tk.LEFT, padx=(0, 16))
        ttk.Checkbutton(
            opt_row_asmr,
            text="🎙 Tự động ghép video dài + Lồng tiếng (không chèn phụ đề)",
            variable=self.var_batch_auto_merge_dub_nosub,
            command=self._on_toggle_batch_auto_merge_dub_nosub,
        ).pack(side=tk.LEFT)

        act_row = ttk.Frame(self.tab_batch)
        act_row.pack(fill=tk.X)
        self.btn_batch_produce = ttk.Button(
            act_row,
            text="🚀 Sản xuất tất cả (Tạo ảnh → Tạo video)",
            command=self._on_start_batch_production,
        )
        self.btn_batch_produce.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))
        self.btn_batch_stop = ttk.Button(
            act_row,
            text="■ Dừng sản xuất",
            command=self._on_stop,
            state=tk.DISABLED,
        )
        self.btn_batch_stop.pack(side=tk.LEFT)

    def _build_catalog_tab(self) -> None:
        # Row 1: Root folder selector & quick actions
        top_bar = ttk.Frame(self.tab_catalog)
        top_bar.pack(fill=tk.X, pady=(0, 6))

        ttk.Label(top_bar, text="Thư mục kịch bản:").pack(side=tk.LEFT)
        ttk.Entry(top_bar, textvariable=self.var_catalog_root, width=38).pack(
            side=tk.LEFT, padx=(4, 4)
        )
        ttk.Button(top_bar, text="Chọn...", command=self._on_browse_catalog_root).pack(
            side=tk.LEFT, padx=2
        )
        self.btn_catalog_rescan = ttk.Button(
            top_bar, text="🔄 Quét lại", command=lambda: self.refresh_catalog_tab(async_scan=True)
        )
        self.btn_catalog_rescan.pack(side=tk.LEFT, padx=(4, 2))
        ttk.Button(
            top_bar,
            text="📂 Mở kich-ban",
            command=lambda: self._open_path(pathlib.Path(self.var_catalog_root.get().strip() or self.catalog_root)),
        ).pack(side=tk.LEFT, padx=2)
        ttk.Button(
            top_bar,
            text="📂 Mở DangDaKenh",
            command=lambda: self._open_path(self.catalog_publish_dir),
        ).pack(side=tk.LEFT, padx=2)

        filter_bar = ttk.Frame(self.tab_catalog)
        filter_bar.pack(fill=tk.X, pady=(0, 6))

        ttk.Label(filter_bar, text="🔍 Tìm:").pack(side=tk.LEFT)
        ent_search = ttk.Entry(filter_bar, textvariable=self.var_catalog_search, width=26)
        ent_search.pack(side=tk.LEFT, padx=(4, 10))
        ent_search.bind("<KeyRelease>", lambda _e: self._apply_catalog_filters())

        ttk.Label(filter_bar, text="Trạng thái video:").pack(side=tk.LEFT)
        cb_status = ttk.Combobox(
            filter_bar,
            textvariable=self.var_catalog_status_filter,
            values=[lbl for _, lbl in CATALOG_STATUS_CHOICES],
            state="readonly",
            width=25,
        )
        cb_status.pack(side=tk.LEFT, padx=(4, 10))
        cb_status.bind("<<ComboboxSelected>>", lambda _e: self._apply_catalog_filters())

        ttk.Label(filter_bar, text="Đăng đa kênh:").pack(side=tk.LEFT)
        cb_pub = ttk.Combobox(
            filter_bar,
            textvariable=self.var_catalog_publish_filter,
            values=[lbl for _, lbl in CATALOG_PUBLISH_CHOICES],
            state="readonly",
            width=30,
        )
        cb_pub.pack(side=tk.LEFT, padx=(4, 0))
        cb_pub.bind("<<ComboboxSelected>>", lambda _e: self._apply_catalog_filters())

        ttk.Label(
            self.tab_catalog,
            textvariable=self.var_catalog_summary,
            foreground="#0f766e",
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor=tk.W, pady=(0, 6))

        # Main split: Left = Topic Folder Tree | Right = Scripts table + Shot breakdown
        main_paned = ttk.PanedWindow(self.tab_catalog, orient=tk.HORIZONTAL)
        main_paned.pack(fill=tk.BOTH, expand=True)

        # Left pane: Folder tree by topic
        left_frame = ttk.LabelFrame(main_paned, text="Chủ đề / Thư mục con", padding=6)
        main_paned.add(left_frame, weight=1)

        ftree_wrap = ttk.Frame(left_frame)
        ftree_wrap.pack(fill=tk.BOTH, expand=True)
        self.tree_catalog_folders = ttk.Treeview(
            ftree_wrap,
            columns=("stats",),
            show="tree headings",
            selectmode="browse",
        )
        self.tree_catalog_folders.heading("#0", text="Thư mục / Chủ đề")
        self.tree_catalog_folders.heading("stats", text="Tiến độ")
        self.tree_catalog_folders.column("#0", width=190, minwidth=130, stretch=True)
        self.tree_catalog_folders.column("stats", width=95, minwidth=75, anchor=tk.E, stretch=False)
        self.tree_catalog_folders.tag_configure("folder_all_done", foreground="#15803d")
        self.tree_catalog_folders.tag_configure("folder_partial", foreground="#b45309")
        self.tree_catalog_folders.tag_configure("folder_empty", foreground="#6b7280")
        ft_vsb = ttk.Scrollbar(
            ftree_wrap, orient=tk.VERTICAL, command=self.tree_catalog_folders.yview
        )
        self.tree_catalog_folders.configure(yscrollcommand=ft_vsb.set)
        self.tree_catalog_folders.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        ft_vsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_catalog_folders.bind("<<TreeviewSelect>>", self._on_catalog_folder_select)

        folder_btn_row = ttk.Frame(left_frame)
        folder_btn_row.pack(fill=tk.X, pady=(6, 0))
        ttk.Button(
            folder_btn_row,
            text="📂 Mở thư mục chủ đề",
            command=self._on_catalog_open_selected_folder,
        ).pack(side=tk.LEFT, fill=tk.X, expand=True)

        # Right pane: Vertical split (top = script list, bottom = shot breakdown & open buttons)
        right_paned = ttk.PanedWindow(main_paned, orient=tk.VERTICAL)
        main_paned.add(right_paned, weight=3)

        scripts_frame = ttk.LabelFrame(
            right_paned, text="Danh sách kịch bản trong chủ đề (chọn 1 hoặc nhiều)", padding=6
        )
        right_paned.add(scripts_frame, weight=3)

        stree_wrap = ttk.Frame(scripts_frame)
        stree_wrap.pack(fill=tk.BOTH, expand=True)
        scols = ("file", "title", "ratio", "progress", "reached", "merged", "publish", "status")
        self.tree_catalog_scripts = ttk.Treeview(
            stree_wrap,
            columns=scols,
            show="headings",
            selectmode="extended",
        )
        self.tree_catalog_scripts.heading("file", text="File JSON")
        self.tree_catalog_scripts.heading("title", text="Tiêu đề / Dự án")
        self.tree_catalog_scripts.heading("ratio", text="Tỷ lệ")
        self.tree_catalog_scripts.heading("progress", text="Số cảnh")
        self.tree_catalog_scripts.heading("reached", text="Đã tạo đến phân cảnh")
        self.tree_catalog_scripts.heading("merged", text="Video hoàn chỉnh")
        self.tree_catalog_scripts.heading("publish", text="Đăng đa kênh")
        self.tree_catalog_scripts.heading("status", text="Trạng thái")

        self.tree_catalog_scripts.column("file", width=175, minwidth=120)
        self.tree_catalog_scripts.column("title", width=220, minwidth=145)
        self.tree_catalog_scripts.column("ratio", width=48, minwidth=44, anchor=tk.CENTER, stretch=False)
        self.tree_catalog_scripts.column("progress", width=74, minwidth=62, anchor=tk.CENTER, stretch=False)
        self.tree_catalog_scripts.column("reached", width=165, minwidth=120)
        self.tree_catalog_scripts.column("merged", width=135, minwidth=100)
        self.tree_catalog_scripts.column("publish", width=150, minwidth=115)
        self.tree_catalog_scripts.column("status", width=135, minwidth=105)

        self.tree_catalog_scripts.tag_configure("merged", foreground="#15803d")
        self.tree_catalog_scripts.tag_configure("shots_done", foreground="#0369a1")
        self.tree_catalog_scripts.tag_configure("in_progress", foreground="#b45309")
        self.tree_catalog_scripts.tag_configure("not_started", foreground="#4b5563")
        self.tree_catalog_scripts.tag_configure("error", foreground="#b91c1c")

        st_vsb = ttk.Scrollbar(
            stree_wrap, orient=tk.VERTICAL, command=self.tree_catalog_scripts.yview
        )
        self.tree_catalog_scripts.configure(yscrollcommand=st_vsb.set)
        self.tree_catalog_scripts.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        st_vsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_catalog_scripts.bind("<<TreeviewSelect>>", self._on_catalog_script_select)
        self.tree_catalog_scripts.bind("<Double-1>", lambda _e: self._on_catalog_open_video_path())

        s_act = ttk.Frame(scripts_frame)
        s_act.pack(fill=tk.X, pady=(6, 0))
        self.btn_catalog_open_path = ttk.Button(
            s_act,
            text="📂 Mở đường dẫn Video",
            command=self._on_catalog_open_video_path,
            state=tk.DISABLED,
        )
        self.btn_catalog_open_path.pack(side=tk.LEFT, padx=(0, 4))
        self.btn_catalog_play_merged = ttk.Button(
            s_act,
            text="▶ Mở Video hoàn chỉnh",
            command=self._on_catalog_play_merged_video,
            state=tk.DISABLED,
        )
        self.btn_catalog_play_merged.pack(side=tk.LEFT, padx=2)
        self.btn_catalog_copy_path = ttk.Button(
            s_act,
            text="📋 Copy đường dẫn",
            command=self._on_catalog_copy_video_path,
            state=tk.DISABLED,
        )
        self.btn_catalog_copy_path.pack(side=tk.LEFT, padx=2)
        self.btn_catalog_open_tab3 = ttk.Button(
            s_act,
            text="📝 Mở kịch bản (Tab 3)",
            command=self._on_catalog_open_in_editor,
            state=tk.DISABLED,
        )
        self.btn_catalog_open_tab3.pack(side=tk.LEFT, padx=(8, 2))
        self.btn_catalog_send_batch = ttk.Button(
            s_act,
            text="📚 Đưa vào Sản xuất hàng loạt (Tab 6)",
            command=self._on_catalog_send_to_batch,
            state=tk.DISABLED,
        )
        self.btn_catalog_send_batch.pack(side=tk.RIGHT)
        self.btn_catalog_send_postprocess = ttk.Button(
            s_act,
            text="🎬 Mở ở Hậu kỳ (Tab 5)",
            command=self._on_catalog_send_to_postprocess,
            state=tk.DISABLED,
        )
        self.btn_catalog_send_postprocess.pack(side=tk.RIGHT, padx=(0, 4))

        pub_act = ttk.Frame(scripts_frame)
        pub_act.pack(fill=tk.X, pady=(4, 0))
        self.btn_catalog_mark_pub_all = ttk.Button(
            pub_act,
            text="✅ Đánh dấu đã đăng 3 kênh (TT·YT·FB)",
            command=self._on_catalog_mark_published_all,
            state=tk.DISABLED,
        )
        self.btn_catalog_mark_pub_all.pack(side=tk.LEFT, padx=(0, 4))
        self.btn_catalog_edit_pub = ttk.Button(
            pub_act,
            text="📌 Chọn nền tảng đã đăng...",
            command=self._on_catalog_edit_publish_dialog,
            state=tk.DISABLED,
        )
        self.btn_catalog_edit_pub.pack(side=tk.LEFT, padx=2)
        self.btn_catalog_export_pub = ttk.Button(
            pub_act,
            text="↗ Xuất JSON Đăng đa kênh (các mục đã chọn)",
            command=self._on_catalog_export_publish_json,
            state=tk.DISABLED,
        )
        self.btn_catalog_export_pub.pack(side=tk.RIGHT)

        # Bottom-Right: Lightweight shot breakdown (no video preview loading)
        detail_frame = ttk.LabelFrame(
            right_paned,
            text="Chi tiết phân cảnh & file video (chỉ đọc thông tin file, không tải video)",
            padding=6,
        )
        right_paned.add(detail_frame, weight=2)

        ttk.Label(
            detail_frame,
            textvariable=self.var_catalog_detail_info,
            foreground="#1f2937",
            wraplength=920,
            justify=tk.LEFT,
        ).pack(anchor=tk.W, pady=(0, 6))

        dtree_wrap = ttk.Frame(detail_frame)
        dtree_wrap.pack(fill=tk.BOTH, expand=True)
        dcols = ("idx", "shot_id", "title", "duration", "status", "file", "updated")
        self.tree_catalog_shots = ttk.Treeview(
            dtree_wrap,
            columns=dcols,
            show="headings",
            selectmode="browse",
        )
        self.tree_catalog_shots.heading("idx", text="#")
        self.tree_catalog_shots.heading("shot_id", text="Shot ID")
        self.tree_catalog_shots.heading("title", text="Tên phân cảnh")
        self.tree_catalog_shots.heading("duration", text="Giây")
        self.tree_catalog_shots.heading("status", text="Trạng thái")
        self.tree_catalog_shots.heading("file", text="File video & Dung lượng")
        self.tree_catalog_shots.heading("updated", text="Cập nhật")

        self.tree_catalog_shots.column("idx", width=38, minwidth=34, anchor=tk.CENTER, stretch=False)
        self.tree_catalog_shots.column("shot_id", width=125, minwidth=95, stretch=False)
        self.tree_catalog_shots.column("title", width=265, minwidth=150)
        self.tree_catalog_shots.column("duration", width=48, minwidth=42, anchor=tk.CENTER, stretch=False)
        self.tree_catalog_shots.column("status", width=115, minwidth=95, anchor=tk.CENTER, stretch=False)
        self.tree_catalog_shots.column("file", width=190, minwidth=130)
        self.tree_catalog_shots.column("updated", width=125, minwidth=105, anchor=tk.CENTER, stretch=False)

        self.tree_catalog_shots.tag_configure("shot_done", foreground="#15803d")
        self.tree_catalog_shots.tag_configure("shot_pending", foreground="#6b7280")
        self.tree_catalog_shots.tag_configure("shot_error", foreground="#b91c1c")

        dt_vsb = ttk.Scrollbar(
            dtree_wrap, orient=tk.VERTICAL, command=self.tree_catalog_shots.yview
        )
        self.tree_catalog_shots.configure(yscrollcommand=dt_vsb.set)
        self.tree_catalog_shots.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        dt_vsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_catalog_shots.bind("<<TreeviewSelect>>", self._on_catalog_shot_select)
        self.tree_catalog_shots.bind("<Double-1>", lambda _e: self._on_catalog_open_shot_path())

        d_act = ttk.Frame(detail_frame)
        d_act.pack(fill=tk.X, pady=(6, 0))
        self.btn_catalog_open_shot = ttk.Button(
            d_act,
            text="📂 Mở đường dẫn phân cảnh đang chọn",
            command=self._on_catalog_open_shot_path,
            state=tk.DISABLED,
        )
        self.btn_catalog_open_shot.pack(side=tk.LEFT, padx=(0, 4))
        self.btn_catalog_play_shot = ttk.Button(
            d_act,
            text="▶ Mở file phân cảnh đang chọn",
            command=self._on_catalog_play_shot_video,
            state=tk.DISABLED,
        )
        self.btn_catalog_play_shot.pack(side=tk.LEFT, padx=2)
        self.btn_catalog_open_json = ttk.Button(
            d_act,
            text="📄 Mở đường dẫn file JSON",
            command=self._on_catalog_open_json_path,
            state=tk.DISABLED,
        )
        self.btn_catalog_open_json.pack(side=tk.RIGHT)

    def _build_publish_manager_tab(self) -> None:
        # Row 1: DangDaKenh folder selector & top actions
        top_bar = ttk.Frame(self.tab_pubmgr)
        top_bar.pack(fill=tk.X, pady=(0, 6))

        ttk.Label(top_bar, text="Thư mục DangDaKenh:").pack(side=tk.LEFT)
        ttk.Entry(top_bar, textvariable=self.var_pubmgr_dir, width=38).pack(
            side=tk.LEFT, padx=(4, 4)
        )
        ttk.Button(top_bar, text="Chọn...", command=self._on_browse_pubmgr_dir).pack(
            side=tk.LEFT, padx=2
        )
        self.btn_pubmgr_rescan = ttk.Button(
            top_bar,
            text="🔄 Quét lại",
            command=lambda: self.refresh_publish_manager_tab(async_scan=True),
        )
        self.btn_pubmgr_rescan.pack(side=tk.LEFT, padx=(4, 2))
        ttk.Button(
            top_bar,
            text="📂 Mở DangDaKenh",
            command=lambda: self._open_path(
                pathlib.Path(self.var_pubmgr_dir.get().strip() or self.pubmgr_dir)
            ),
        ).pack(side=tk.LEFT, padx=2)
        self.btn_pubmgr_validate = ttk.Button(
            top_bar,
            text="✔ Kiểm tra lỗi gói JSON",
            command=self._on_pubmgr_validate_file,
            state=tk.DISABLED,
        )
        self.btn_pubmgr_validate.pack(side=tk.RIGHT, padx=(4, 0))

        # Row 2: Filters
        filter_bar = ttk.Frame(self.tab_pubmgr)
        filter_bar.pack(fill=tk.X, pady=(0, 6))

        ttk.Label(filter_bar, text="🔍 Tìm:").pack(side=tk.LEFT)
        ent_search = ttk.Entry(filter_bar, textvariable=self.var_pubmgr_search, width=28)
        ent_search.pack(side=tk.LEFT, padx=(4, 10))
        ent_search.bind("<KeyRelease>", lambda _e: self._apply_pubmgr_video_filters())

        ttk.Label(filter_bar, text="Kênh:").pack(side=tk.LEFT)
        cb_plat = ttk.Combobox(
            filter_bar,
            textvariable=self.var_pubmgr_platform_filter,
            values=[lbl for _, lbl in PUBMGR_PLATFORM_CHOICES],
            state="readonly",
            width=22,
        )
        cb_plat.pack(side=tk.LEFT, padx=(4, 10))
        cb_plat.bind("<<ComboboxSelected>>", lambda _e: self._apply_pubmgr_video_filters())

        ttk.Label(filter_bar, text="Trạng thái:").pack(side=tk.LEFT)
        cb_state = ttk.Combobox(
            filter_bar,
            textvariable=self.var_pubmgr_state_filter,
            values=[lbl for _, lbl in PUBMGR_STATE_CHOICES],
            state="readonly",
            width=24,
        )
        cb_state.pack(side=tk.LEFT, padx=(4, 0))
        cb_state.bind("<<ComboboxSelected>>", lambda _e: self._apply_pubmgr_video_filters())

        ttk.Label(
            self.tab_pubmgr,
            textvariable=self.var_pubmgr_summary,
            foreground="#0f766e",
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor=tk.W, pady=(0, 6))

        # Main horizontal split: Left = JSON package files | Right = Video queue + Inline editor
        main_paned = ttk.PanedWindow(self.tab_pubmgr, orient=tk.HORIZONTAL)
        main_paned.pack(fill=tk.BOTH, expand=True)

        # Left pane: DangDaKenh/*.json files
        left_frame = ttk.LabelFrame(main_paned, text="Danh sách file JSON (DangDaKenh)", padding=6)
        main_paned.add(left_frame, weight=1)

        ftree_wrap = ttk.Frame(left_frame)
        ftree_wrap.pack(fill=tk.BOTH, expand=True)
        self.tree_pubmgr_files = ttk.Treeview(
            ftree_wrap,
            columns=("count", "progress"),
            show="tree headings",
            selectmode="browse",
        )
        self.tree_pubmgr_files.heading("#0", text="File JSON")
        self.tree_pubmgr_files.heading("count", text="Video")
        self.tree_pubmgr_files.heading("progress", text="Tiến độ")
        self.tree_pubmgr_files.column("#0", width=190, minwidth=130, stretch=True)
        self.tree_pubmgr_files.column("count", width=48, minwidth=42, anchor=tk.CENTER, stretch=False)
        self.tree_pubmgr_files.column("progress", width=115, minwidth=90, anchor=tk.E, stretch=False)
        self.tree_pubmgr_files.tag_configure("pkg_done", foreground="#15803d")
        self.tree_pubmgr_files.tag_configure("pkg_partial", foreground="#b45309")
        self.tree_pubmgr_files.tag_configure("pkg_todo", foreground="#1f2937")
        self.tree_pubmgr_files.tag_configure("pkg_error", foreground="#b91c1c")

        f_vsb = ttk.Scrollbar(ftree_wrap, orient=tk.VERTICAL, command=self.tree_pubmgr_files.yview)
        self.tree_pubmgr_files.configure(yscrollcommand=f_vsb.set)
        self.tree_pubmgr_files.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        f_vsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_pubmgr_files.bind("<<TreeviewSelect>>", self._on_pubmgr_file_select)
        self.tree_pubmgr_files.bind("<Double-1>", lambda _e: self._on_pubmgr_open_json_file())

        f_btn_row = ttk.Frame(left_frame)
        f_btn_row.pack(fill=tk.X, pady=(6, 0))
        self.btn_pubmgr_pkg_cfg = ttk.Button(
            f_btn_row,
            text="⚙ Cấu hình gói (Profile / Lịch / Page)",
            command=self._on_pubmgr_edit_package_settings,
            state=tk.DISABLED,
        )
        self.btn_pubmgr_pkg_cfg.pack(fill=tk.X, pady=(0, 4))
        self.btn_pubmgr_open_json = ttk.Button(
            f_btn_row,
            text="📄 Mở vị trí file JSON",
            command=self._on_pubmgr_open_json_file,
            state=tk.DISABLED,
        )
        self.btn_pubmgr_open_json.pack(fill=tk.X)

        # Right pane: Vertical split (top = videos table, bottom = quick editor + copy)
        right_paned = ttk.PanedWindow(main_paned, orient=tk.VERTICAL)
        main_paned.add(right_paned, weight=3)

        videos_frame = ttk.LabelFrame(
            right_paned, text="Danh sách video trong gói đăng (chọn 1 hoặc nhiều)", padding=6
        )
        right_paned.add(videos_frame, weight=3)

        ttk.Label(
            videos_frame,
            textvariable=self.var_pubmgr_file_info,
            foreground="#374151",
            wraplength=920,
            justify=tk.LEFT,
        ).pack(anchor=tk.W, pady=(0, 4))

        vtree_wrap = ttk.Frame(videos_frame)
        vtree_wrap.pack(fill=tk.BOTH, expand=True)
        vcols = ("idx", "vid_id", "title", "file", "plats", "mode", "pub_status")
        self.tree_pubmgr_videos = ttk.Treeview(
            vtree_wrap,
            columns=vcols,
            show="headings",
            selectmode="extended",
        )
        self.tree_pubmgr_videos.heading("idx", text="#")
        self.tree_pubmgr_videos.heading("vid_id", text="ID")
        self.tree_pubmgr_videos.heading("title", text="Tiêu đề đăng")
        self.tree_pubmgr_videos.heading("file", text="File Video")
        self.tree_pubmgr_videos.heading("plats", text="Kênh")
        self.tree_pubmgr_videos.heading("mode", text="Chế độ / Lịch")
        self.tree_pubmgr_videos.heading("pub_status", text="Trạng thái đăng")

        self.tree_pubmgr_videos.column("idx", width=34, minwidth=30, anchor=tk.CENTER, stretch=False)
        self.tree_pubmgr_videos.column("vid_id", width=85, minwidth=68, stretch=False)
        self.tree_pubmgr_videos.column("title", width=260, minwidth=160)
        self.tree_pubmgr_videos.column("file", width=195, minwidth=130)
        self.tree_pubmgr_videos.column("plats", width=72, minwidth=58, anchor=tk.CENTER, stretch=False)
        self.tree_pubmgr_videos.column("mode", width=120, minwidth=90, anchor=tk.CENTER, stretch=False)
        self.tree_pubmgr_videos.column("pub_status", width=140, minwidth=110, anchor=tk.CENTER, stretch=False)

        self.tree_pubmgr_videos.tag_configure("vid_pub_all", foreground="#15803d")
        self.tree_pubmgr_videos.tag_configure("vid_pub_partial", foreground="#b45309")
        self.tree_pubmgr_videos.tag_configure("vid_todo", foreground="#1f2937")
        self.tree_pubmgr_videos.tag_configure("vid_missing", foreground="#b91c1c")

        v_vsb = ttk.Scrollbar(vtree_wrap, orient=tk.VERTICAL, command=self.tree_pubmgr_videos.yview)
        self.tree_pubmgr_videos.configure(yscrollcommand=v_vsb.set)
        self.tree_pubmgr_videos.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        v_vsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_pubmgr_videos.bind("<<TreeviewSelect>>", self._on_pubmgr_video_select)
        self.tree_pubmgr_videos.bind("<Double-1>", lambda _e: self._on_pubmgr_open_video_path())

        v_act1 = ttk.Frame(videos_frame)
        v_act1.pack(fill=tk.X, pady=(6, 0))
        self.btn_pubmgr_up = ttk.Button(
            v_act1, text="▲ Lên", command=lambda: self._on_pubmgr_move_video(-1), state=tk.DISABLED
        )
        self.btn_pubmgr_up.pack(side=tk.LEFT, padx=(0, 2))
        self.btn_pubmgr_down = ttk.Button(
            v_act1, text="▼ Xuống", command=lambda: self._on_pubmgr_move_video(1), state=tk.DISABLED
        )
        self.btn_pubmgr_down.pack(side=tk.LEFT, padx=2)
        self.btn_pubmgr_del = ttk.Button(
            v_act1, text="🗑 Xóa khỏi gói", command=self._on_pubmgr_delete_videos, state=tk.DISABLED
        )
        self.btn_pubmgr_del.pack(side=tk.LEFT, padx=(6, 6))
        self.btn_pubmgr_open_vid = ttk.Button(
            v_act1, text="📂 Mở thư mục Video", command=self._on_pubmgr_open_video_path, state=tk.DISABLED
        )
        self.btn_pubmgr_open_vid.pack(side=tk.LEFT, padx=2)
        self.btn_pubmgr_play_vid = ttk.Button(
            v_act1, text="▶ Mở Video", command=self._on_pubmgr_play_video, state=tk.DISABLED
        )
        self.btn_pubmgr_play_vid.pack(side=tk.LEFT, padx=2)
        self.btn_pubmgr_edit_pub = ttk.Button(
            v_act1,
            text="📌 Chọn kênh đã đăng...",
            command=self._on_pubmgr_edit_publish_dialog,
            state=tk.DISABLED,
        )
        self.btn_pubmgr_edit_pub.pack(side=tk.RIGHT, padx=(4, 0))
        self.btn_pubmgr_mark_pub_all = ttk.Button(
            v_act1,
            text="✅ Đánh dấu đã đăng 3 kênh",
            command=self._on_pubmgr_mark_published_all,
            state=tk.DISABLED,
        )
        self.btn_pubmgr_mark_pub_all.pack(side=tk.RIGHT)

        # Bottom-Right: Inline content editor & 1-click Copy for manual posting
        ed_frame = ttk.LabelFrame(
            right_paned,
            text="Chỉnh sửa nội dung đăng & Copy nhanh (TikTok · YouTube · Facebook)",
            padding=6,
        )
        right_paned.add(ed_frame, weight=2)

        r1 = ttk.Frame(ed_frame)
        r1.pack(fill=tk.X, pady=(0, 4))
        ttk.Label(r1, text="Tiêu đề (YT):", width=12).pack(side=tk.LEFT)
        self.ent_pubmgr_title = ttk.Entry(r1, textvariable=self.var_pubmgr_ed_title)
        self.ent_pubmgr_title.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))
        self.lbl_pubmgr_title_len = ttk.Label(
            r1, textvariable=self.var_pubmgr_ed_title_len, width=9, anchor=tk.E
        )
        self.lbl_pubmgr_title_len.pack(side=tk.RIGHT)

        r2 = ttk.Frame(ed_frame)
        r2.pack(fill=tk.BOTH, expand=True, pady=(0, 4))
        ttk.Label(r2, text="Mô tả / Cap:", width=12).pack(side=tk.LEFT, anchor=tk.N, pady=2)
        self.txt_pubmgr_desc = tk.Text(r2, height=3, wrap=tk.WORD, font=("Segoe UI", 9))
        self.txt_pubmgr_desc.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        r3 = ttk.Frame(ed_frame)
        r3.pack(fill=tk.X, pady=(0, 4))
        ttk.Label(r3, text="Hashtags:", width=12).pack(side=tk.LEFT)
        ttk.Entry(r3, textvariable=self.var_pubmgr_ed_hashtags, width=32).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8)
        )
        ttk.Label(r3, text="Tags YT/FB:").pack(side=tk.LEFT)
        ttk.Entry(r3, textvariable=self.var_pubmgr_ed_tags, width=36).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=(4, 0)
        )

        r4 = ttk.Frame(ed_frame)
        r4.pack(fill=tk.X, pady=(0, 4))
        ttk.Label(r4, text="Kênh & Lịch:", width=12).pack(side=tk.LEFT)
        ttk.Checkbutton(r4, text="TikTok", variable=self.var_pubmgr_ed_tt).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Checkbutton(r4, text="YouTube", variable=self.var_pubmgr_ed_yt).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Checkbutton(r4, text="Facebook", variable=self.var_pubmgr_ed_fb).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Label(r4, text="Chế độ:").pack(side=tk.LEFT)
        ttk.Combobox(
            r4,
            textvariable=self.var_pubmgr_ed_mode,
            values=VALID_PUBLISH_MODES,
            state="readonly",
            width=9,
        ).pack(side=tk.LEFT, padx=(3, 8))
        ttk.Label(r4, text="Quyền:").pack(side=tk.LEFT)
        ttk.Combobox(
            r4,
            textvariable=self.var_pubmgr_ed_vis,
            values=VALID_VISIBILITIES,
            state="readonly",
            width=8,
        ).pack(side=tk.LEFT, padx=(3, 8))
        ttk.Label(r4, text="Hẹn giờ:").pack(side=tk.LEFT)
        ttk.Entry(r4, textvariable=self.var_pubmgr_ed_sched, width=17).pack(side=tk.LEFT, padx=(3, 0))

        r5 = ttk.Frame(ed_frame)
        r5.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(r5, text="File Video:", width=12).pack(side=tk.LEFT)
        ttk.Entry(r5, textvariable=self.var_pubmgr_ed_vpath).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4)
        )
        self.btn_pubmgr_browse_vid = ttk.Button(
            r5, text="Chọn file...", command=self._on_pubmgr_browse_video_path, state=tk.DISABLED
        )
        self.btn_pubmgr_browse_vid.pack(side=tk.RIGHT)

        r6 = ttk.Frame(ed_frame)
        r6.pack(fill=tk.X)
        self.btn_pubmgr_save = ttk.Button(
            r6,
            text="💾 Lưu thay đổi vào file JSON",
            command=self._on_pubmgr_save_video_edits,
            state=tk.DISABLED,
        )
        self.btn_pubmgr_save.pack(side=tk.LEFT, padx=(0, 8))
        self.btn_pubmgr_copy_fb = ttk.Button(
            r6,
            text="📋 Copy Facebook",
            command=lambda: self._on_pubmgr_copy_content("facebook"),
            state=tk.DISABLED,
        )
        self.btn_pubmgr_copy_fb.pack(side=tk.RIGHT, padx=(4, 0))
        self.btn_pubmgr_copy_tt = ttk.Button(
            r6,
            text="📋 Copy TikTok",
            command=lambda: self._on_pubmgr_copy_content("tiktok"),
            state=tk.DISABLED,
        )
        self.btn_pubmgr_copy_tt.pack(side=tk.RIGHT, padx=2)
        self.btn_pubmgr_copy_yt = ttk.Button(
            r6,
            text="📋 Copy YouTube",
            command=lambda: self._on_pubmgr_copy_content("youtube"),
            state=tk.DISABLED,
        )
        self.btn_pubmgr_copy_yt.pack(side=tk.RIGHT, padx=2)

    # ------------------------------------------------------------------
    # Logging & Helpers
    # ------------------------------------------------------------------
    def log(self, message: str) -> None:
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        line = f"[{ts}] {message}\n"

        def _append() -> None:
            self.log_box.configure(state=tk.NORMAL)
            self.log_box.insert(tk.END, line)
            self.log_box.see(tk.END)
            self.log_box.configure(state=tk.DISABLED)

        if threading.current_thread() is threading.main_thread():
            _append()
        else:
            self.root.after(0, _append)

    def _set_progress(self, pct: float, text: str) -> None:
        def _apply() -> None:
            self.progress["value"] = max(0.0, min(100.0, pct))
            self.var_progress_text.set(text)

        if threading.current_thread() is threading.main_thread():
            _apply()
        else:
            self.root.after(0, _apply)

    def _set_running_ui(self, running: bool) -> None:
        self.is_running = running
        state_idle = tk.DISABLED if running else tk.NORMAL
        state_run = tk.NORMAL if running else tk.DISABLED
        self.btn_run_all.configure(state=state_idle)
        self.btn_run_one.configure(state=state_idle)
        self.btn_stop.configure(state=state_run)
        for attr in (
            "btn_batch_produce",
            "btn_batch_add",
            "btn_batch_add_cur",
            "btn_batch_up",
            "btn_batch_down",
            "btn_batch_remove",
            "btn_batch_clear",
            "btn_batch_rescan",
        ):
            btn = getattr(self, attr, None)
            if btn is not None:
                btn.configure(state=state_idle)
        if hasattr(self, "btn_batch_stop"):
            self.btn_batch_stop.configure(state=state_run)

    def _project_id(self) -> str:
        if self.script_data:
            return str(self.script_data.get("project", {}).get("id") or "h3_project")
        return "h3_project"

    def _project_display_name(self) -> str:
        if self.script_data:
            proj = self.script_data.get("project") or {}
            title = str(proj.get("title") or "").strip()
            pid = str(proj.get("id") or "").strip()
            if title and pid and title != pid:
                return f"{title} ({pid})"
            return title or pid or "h3_project"
        return "h3_project"

    @staticmethod
    def _format_elapsed(seconds: float) -> str:
        total_s = max(0, int(round(seconds)))
        h, rem = divmod(total_s, 3600)
        m, s = divmod(rem, 60)
        if h > 0:
            return f"{h}h {m:02d}m {s:02d}s"
        if m > 0:
            return f"{m}m {s:02d}s"
        return f"{s}s"

    def _format_telegram_status(self) -> str:
        cfg = self.notifier.config
        bot_lbl = f"@{cfg.bot_username}" if cfg.bot_username else "Telegram Bot"
        if not cfg.enabled:
            return "Trạng thái: Đã tắt thông báo Telegram."
        if not cfg.bot_token:
            return "Trạng thái: Chưa nhập Bot Token."
        if not cfg.chat_id:
            return f"Trạng thái: {bot_lbl} — Chưa có Chat ID (hãy nhắn bot rồi bấm 'Tự dò Chat ID')."
        return f"Trạng thái: Sẵn sàng ({bot_lbl} -> Chat ID {cfg.chat_id})."

    def _toggle_telegram_token_visibility(self) -> None:
        self.ent_tg_token.configure(show="" if self.var_tg_show_token.get() else "*")

    def _sync_telegram_ui_to_config(self, save: bool = True) -> None:
        self.notifier.update_config(
            save=save,
            enabled=self.var_tg_enabled.get(),
            notify_on_done=self.var_tg_on_done.get(),
            notify_on_error=self.var_tg_on_error.get(),
            bot_token=self.var_tg_token.get(),
            chat_id=self.var_tg_chat_id.get(),
        )
        self.var_tg_status.set(self._format_telegram_status())

    def _on_telegram_save_config(self) -> None:
        self._sync_telegram_ui_to_config(save=True)
        self.log("Đã lưu cấu hình Telegram.")

    def _on_telegram_detect_chat_id(self) -> None:
        self._sync_telegram_ui_to_config(save=True)
        if not self.notifier.config.bot_token:
            messagebox.showwarning("Thiếu Bot Token", "Hãy nhập Bot Token trước.")
            return
        self.var_tg_status.set("Đang kiểm tra Bot & tự dò Chat ID...")

        def _worker() -> None:
            self.notifier.get_me()
            cid, msg = self.notifier.detect_chat_id()

            def _ui() -> None:
                if cid:
                    self.var_tg_chat_id.set(cid)
                    self.log(f"[Telegram] {msg}")
                    messagebox.showinfo("Thành công", msg)
                else:
                    self.log(f"[Telegram] {msg}")
                    messagebox.showwarning("Chưa dò được Chat ID", msg)
                self.var_tg_status.set(self._format_telegram_status())

            self.root.after(0, _ui)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_telegram_test(self) -> None:
        self._sync_telegram_ui_to_config(save=True)
        if not self.notifier.config.bot_token:
            messagebox.showwarning("Thiếu Bot Token", "Hãy nhập Bot Token trước.")
            return
        self.var_tg_status.set("Đang gửi tin nhắn thử qua Telegram...")

        def _on_res(ok: bool, msg: str) -> None:
            def _ui() -> None:
                if self.notifier.config.chat_id and not self.var_tg_chat_id.get().strip():
                    self.var_tg_chat_id.set(self.notifier.config.chat_id)
                self.var_tg_status.set(self._format_telegram_status())
                self.log(f"[Telegram Test] {msg}")
                if ok:
                    messagebox.showinfo("Telegram Test", msg)
                else:
                    messagebox.showwarning("Telegram Test thất bại", msg)

            self.root.after(0, _ui)

        self.notifier.send_async(
            f"🔔 [H3 Director] Kiểm tra kết nối Telegram Bot thành công!\n📁 Dự án hiện tại: {self._project_display_name()}",
            on_result=_on_res,
            force=True,
        )

    def _project_output_dir(self) -> pathlib.Path:
        p = self.outputs_dir / self._project_id()
        p.mkdir(parents=True, exist_ok=True)
        return p

    def _state_path(self) -> pathlib.Path:
        return self._project_output_dir() / "state.json"

    def _load_state(self) -> None:
        with self._state_lock:
            sp = self._state_path()
            if sp.is_file():
                try:
                    self.render_state = json.loads(sp.read_text(encoding="utf-8"))
                    return
                except Exception:
                    pass
            self.render_state = {}

    def _save_state(self) -> None:
        with self._state_lock:
            sp = self._state_path()
            sp.parent.mkdir(parents=True, exist_ok=True)
            sp.write_text(
                json.dumps(self.render_state, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )

    def _get_shot_state(self, shot_id: str) -> dict[str, Any]:
        with self._state_lock:
            return self.render_state.setdefault(shot_id, {"status": "pending"})

    def _apply_combat_preset(self) -> None:
        self.var_sampler_mode.set("full")
        self.var_action_lora.set("Tự động (H3_COMBAT_V3)")
        self.var_action_strength.set("0.85")
        self.var_sampler_preset.set("euler + beta (Combat V3)")
        self.var_custom_steps.set("20")
        self.log(
            "Đã bật Preset Võ thuật / Hành động: Full 20 bước + H3_COMBAT_V3 (0.85) + euler/beta."
        )

    def _current_render_settings(self) -> RenderSettings:
        try:
            mp = float(self.var_megapixels.get())
        except ValueError:
            mp = 0.98
        try:
            action_strength = float(self.var_action_strength.get())
        except ValueError:
            action_strength = 0.85
        try:
            custom_steps = max(1, int(float(self.var_custom_steps.get())))
        except ValueError:
            custom_steps = 20

        raw_lora = self.var_action_lora.get().strip()
        if raw_lora in ("", "Không dùng", "None"):
            action_lora_name = ""
        elif raw_lora.startswith("Tự động"):
            action_lora_name = "auto_combat"
        else:
            action_lora_name = raw_lora

        preset = self.var_sampler_preset.get().strip()
        if preset.startswith("euler + beta"):
            sampler_override, scheduler_override = "euler", "beta"
        elif preset.startswith("res_multistep + simple"):
            sampler_override, scheduler_override = "res_multistep", "simple"
        elif preset.startswith("euler + simple"):
            sampler_override, scheduler_override = "euler", "simple"
        else:
            sampler_override, scheduler_override = "auto", "auto"

        return RenderSettings(
            sampler_mode=self.var_sampler_mode.get(),
            megapixels=mp,
            ref_image_size=self.var_ref_size.get(),
            enable_auto_bg=self.var_auto_bg.get(),
            enable_color_balance=self.var_color_bal.get(),
            enable_upscale_2x=self.var_upscale_2x.get(),
            enable_realism_lora=self.var_realism.get(),
            action_lora_name=action_lora_name,
            action_lora_strength=action_strength,
            action_trigger=self.var_action_trigger.get().strip(),
            sampler_override=sampler_override,
            scheduler_override=scheduler_override,
            custom_steps=custom_steps,
        )

    def _open_path(self, path: pathlib.Path) -> None:
        target = pathlib.Path(path)
        try:
            if not target.is_file():
                target.mkdir(parents=True, exist_ok=True)
            os.startfile(str(target))
        except Exception as exc:
            messagebox.showerror("Lỗi", f"Không thể mở đường dẫn:\n{target}\n\n{exc}")

    def _reveal_in_explorer(self, path: pathlib.Path) -> None:
        """Open file explorer pointing to `path` (selecting the exact file on Windows without playing it)."""
        target = pathlib.Path(path)
        try:
            if target.is_file():
                if os.name == "nt":
                    subprocess.Popen(["explorer", "/select,", str(target.resolve())])
                else:
                    os.startfile(str(target.parent.resolve()))
            elif target.is_dir():
                os.startfile(str(target.resolve()))
            elif target.parent.is_dir():
                os.startfile(str(target.parent.resolve()))
            else:
                messagebox.showinfo(
                    "Chưa có thư mục",
                    f"Đường dẫn chưa tồn tại trên máy:\n{target}",
                )
        except Exception as exc:
            messagebox.showerror("Lỗi mở đường dẫn", f"Không thể mở đường dẫn:\n{target}\n\n{exc}")

    # ------------------------------------------------------------------
    # Script Loading & Refreshing
    # ------------------------------------------------------------------
    def load_script_file(self, path: pathlib.Path) -> None:
        try:
            data = load_script(path)
        except Exception as exc:
            messagebox.showerror("Lỗi đọc JSON", f"Không thể đọc file kịch bản:\n{exc}")
            return

        self.script_path = path
        self.script_data = data
        self.var_script.set(str(path))
        self.selected_asset_id = None
        self.selected_shot_idx = None
        self._load_state()
        self.refresh_assets_tree()
        self.refresh_shots_tree()
        self._sync_asmr_last_frame_controls()
        proj_cfg = data.get("project") or {}
        if "show_item_title" in proj_cfg:
            self.var_post_show_item_title.set(bool(proj_cfg["show_item_title"]))
        if "audio_fade_out_sec" in proj_cfg:
            try:
                self.var_post_audio_fade_out.set(f"{max(0.0, float(proj_cfg['audio_fade_out_sec'])):g}")
            except (TypeError, ValueError):
                self.var_post_audio_fade_out.set("0.0")
        else:
            self.var_post_audio_fade_out.set("0.0")
        if hasattr(self, "tree_post_clips"):
            self.refresh_postprocess_tab(preserve_custom=False)
        self.log(
            f"Đã mở kịch bản '{data['project']['title']}' ({len(data['assets'])} assets, {len(data['shots'])} shots)."
        )
        if data.get("template") in ("asmr_cut_half", "laser_cleaning", "choice_showcase"):
            pid = self._project_id()
            local_total = 0
            local_missing = 0
            auto_total = 0
            for aid, ainfo in (data.get("assets") or {}).items():
                if not aid.endswith("_FIRST"):
                    continue
                if str(ainfo.get("source_mode") or "auto").lower() == "local":
                    local_total += 1
                    p_local = resolve_asset_path(ainfo.get("file", ""), self.assets_dir, pid)
                    if not (ainfo.get("file") and p_local.is_file()):
                        local_missing += 1
                else:
                    auto_total += 1
            if data.get("template") == "choice_showcase":
                tag_lbl = "Video Chọn Lựa"
                hook_txt = str((data.get("project") or {}).get("choice_hook") or "").strip()
                mode_summary = (
                    f"Câu hỏi chọn lựa: '{hook_txt}' | I2V 1 ảnh đầu chân thực"
                    if hook_txt
                    else "Chế độ I2V 1 ảnh đầu siêu thực (hiển thị tiêu đề lựa chọn phía trên video)"
                )
            else:
                last_enabled_n = sum(
                    1
                    for s in (data.get("shots") or [])
                    if is_shot_using_asmr_last_frame(s, data.get("assets"))
                )
                mode_summary = (
                    f"Last Frame: Đang bật {last_enabled_n}/{len(data['shots'])} cảnh"
                    if last_enabled_n > 0
                    else "Chế độ mặc định: CHỈ DÙNG FIRST FRAME (I2V thuần; có thể bật Last Frame cho toàn bộ hoặc từng cảnh ở Tab 3)"
                )
                tag_lbl = "Laser Tẩy Rỉ Sét" if data.get("template") == "laser_cleaning" else "ASMR Cắt đôi"
            self.log(
                f"[{tag_lbl}] Đã nhận diện {len(data['shots'])} vật thể "
                f"(First Frame: {auto_total} AI tự tạo, {local_total} ảnh chụp thật"
                + (f" — thiếu {local_missing} ảnh thật" if local_missing else "")
                + f"; {mode_summary})."
            )

        with self._state_lock:
            state_snap = {k: dict(v) for k, v in self.render_state.items()}
        report = validate_project(
            data,
            self.assets_dir,
            outputs_dir=self.outputs_dir,
            shot_state_map=state_snap,
        )
        if report["missing_assets"]:
            self.log(
                f"[Cảnh báo] Thiếu {len(report['missing_assets'])} file ảnh trong '{self.assets_dir}': {', '.join(report['missing_assets'])}"
            )

    def _project_shot_ids(self) -> set[str]:
        if not self.script_data:
            return set()
        return {str(s.get("id", "")) for s in (self.script_data.get("shots") or []) if s.get("id")}

    def _default_extracted_asset_path(
        self, ref_id: str, output_dir: pathlib.Path | None = None
    ) -> pathlib.Path:
        safe_id = re.sub(r"[^a-zA-Z0-9_-]+", "_", str(ref_id or "asset")).strip("_") or "asset"
        base_out = output_dir if output_dir is not None else self._project_output_dir()
        return base_out / "_extracted_frames" / f"asset_{safe_id}.png"

    def _read_video_frame_pil_for_spec(
        self, video_path: pathlib.Path, spec: dict[str, Any]
    ) -> tuple[Image.Image | None, int | None]:
        try:
            with VideoFrameReader(video_path) as reader:
                info = reader.get_info()
                idx = resolve_frame_index(info, spec)
                return reader.read_frame_pil(idx), idx
        except Exception:
            return None, None

    def _extract_frame_for_spec(
        self,
        fv_spec: dict[str, Any],
        dest_png: pathlib.Path,
        context_label: str,
        project_id: str | None = None,
        shot_ids: set[str] | None = None,
        state_snap: dict[str, dict[str, Any]] | None = None,
    ) -> tuple[pathlib.Path, int, pathlib.Path]:
        pid = project_id if project_id is not None else self._project_id()
        eff_shot_ids = shot_ids if shot_ids is not None else self._project_shot_ids()
        if state_snap is None:
            with self._state_lock:
                eff_state = {k: dict(v) for k, v in self.render_state.items()}
        else:
            eff_state = state_snap
        v_path, src_shot_id = resolve_video_source_path(
            source=str(fv_spec.get("source") or ""),
            assets_dir=self.assets_dir,
            outputs_dir=self.outputs_dir,
            project_id=pid,
            shot_state_map=eff_state,
            project_shot_ids=eff_shot_ids,
            explicit_shot=bool(fv_spec.get("explicit_shot")),
        )
        if v_path is None or not v_path.is_file():
            if src_shot_id:
                raise RuntimeError(
                    f"{context_label}: Chưa có video của cảnh '{src_shot_id}' để trích frame."
                )
            raise FileNotFoundError(
                f"{context_label}: Không tìm thấy file video nguồn '{fv_spec.get('source', '')}'."
            )
        with self._frame_extract_lock:
            saved_path, frame_idx, _info = extract_frame_by_spec(v_path, fv_spec, dest_png)
        return saved_path, frame_idx, v_path

    def refresh_assets_tree(self) -> None:
        for iid in self.tree_assets.get_children():
            self.tree_assets.delete(iid)
        if not self.script_data:
            return
        pid = self._project_id()
        shot_ids = self._project_shot_ids()
        with self._state_lock:
            state_snap = {k: dict(v) for k, v in self.render_state.items()}
        for ref_id, info in self.script_data["assets"].items():
            fv = info.get("from_video")
            bg_text = "Tách nền" if info.get("remove_bg") else "Giữ gốc"
            if isinstance(fv, dict):
                file_col = info.get("file") or f"🎞 {format_from_video_label(fv)}"
                v_path, src_sid = resolve_video_source_path(
                    source=str(fv.get("source") or ""),
                    assets_dir=self.assets_dir,
                    outputs_dir=self.outputs_dir,
                    project_id=pid,
                    shot_state_map=state_snap,
                    project_shot_ids=shot_ids,
                )
                extracted_path = (
                    resolve_asset_path(info["file"], self.assets_dir, pid)
                    if info.get("file")
                    else self._default_extracted_asset_path(ref_id)
                )
                if v_path and v_path.is_file():
                    status_text = "✓ Đã trích" if extracted_path.is_file() else "🎞 Sẵn sàng trích"
                elif src_sid:
                    status_text = f"⏳ Chờ {src_sid}"
                else:
                    status_text = "✗ Thiếu video"
            else:
                file_col = info.get("file", "")
                resolved = resolve_asset_path(file_col, self.assets_dir, pid)
                exists = bool(file_col) and resolved.is_file()
                src_mode = str(info.get("source_mode") or "auto").strip().lower()
                if exists:
                    status_text = "✓ Ảnh thật" if src_mode == "local" else "✓ Có file"
                elif src_mode == "local":
                    status_text = "📷 Thiếu ảnh thật"
                elif info.get("edit_refs"):
                    status_text = "✗ Thiếu (Edit)"
                else:
                    status_text = "✗ Thiếu (T2I)"
            self.tree_assets.insert(
                "",
                tk.END,
                iid=ref_id,
                values=(ref_id, info.get("type", ""), file_col, bg_text, status_text),
            )
        if self.selected_asset_id and self.tree_assets.exists(self.selected_asset_id):
            self.tree_assets.selection_set(self.selected_asset_id)
        elif self.script_data["assets"]:
            first_id = next(iter(self.script_data["assets"]))
            self.tree_assets.selection_set(first_id)
            self._show_asset_details(first_id)

    def refresh_shots_tree(self) -> None:
        for iid in self.tree_shots.get_children():
            self.tree_shots.delete(iid)
        if not self.script_data:
            return
        for idx, shot in enumerate(self.script_data["shots"]):
            sid = shot["id"]
            st = self._get_shot_state(sid)
            status = st.get("status", "pending")
            out_file = st.get("output_file") or ""
            if status == "done" and out_file and not pathlib.Path(out_file).is_file():
                status = "pending"
                st["status"] = "pending"
            dur = shot.get("duration", 5)
            frames = snap_h3_frames(dur)
            preset_key = str(shot.get("action_preset") or "default").lower()
            mode_badge = SHOT_PRESET_BADGE_BY_KEY.get(preset_key, "Mặc định")
            vid_name = pathlib.Path(out_file).name if (out_file and pathlib.Path(out_file).is_file()) else "-"
            status_lbl = STATUS_LABELS.get(status, status)
            if status == "running" and st.get("worker_id"):
                status_lbl = f"Đang chạy [{st['worker_id']}]"
            self.tree_shots.insert(
                "",
                tk.END,
                iid=str(idx),
                values=(
                    sid,
                    shot.get("title", ""),
                    f"{dur:g}s ({frames}f)",
                    len(shot.get("refs", [])),
                    mode_badge,
                    status_lbl,
                    vid_name,
                ),
            )
        if self.selected_shot_idx is not None and self.tree_shots.exists(str(self.selected_shot_idx)):
            self.tree_shots.selection_set(str(self.selected_shot_idx))
        elif self.script_data["shots"]:
            self.tree_shots.selection_set("0")
            self._show_shot_details(0)
        if hasattr(self, "tree_post_clips"):
            self.refresh_postprocess_tab(preserve_custom=True)

    def _reload_state_and_refresh(self) -> None:
        self._load_state()
        self.refresh_shots_tree()
        self.log("Đã tải lại state.json.")

    # ------------------------------------------------------------------
    # Asset Tab Interactions
    # ------------------------------------------------------------------
    def _on_select_asset(self, _event=None) -> None:
        sel = self.tree_assets.selection()
        if not sel:
            return
        self._show_asset_details(sel[0])

    def _show_asset_details(self, ref_id: str) -> None:
        if not self.script_data or ref_id not in self.script_data["assets"]:
            return
        self.selected_asset_id = ref_id
        info = self.script_data["assets"][ref_id]
        self.var_asset_type.set(info.get("type", "environment"))
        self.var_asset_remove_bg.set(bool(info.get("remove_bg", False)))
        self.var_asset_file.set(info.get("file", ""))
        sm_key = str(info.get("source_mode") or "auto").strip().lower()
        if sm_key not in ASSET_SOURCE_LABEL_BY_KEY:
            sm_key = "auto"
        self.var_asset_source_mode.set(ASSET_SOURCE_LABEL_BY_KEY[sm_key])

        self.txt_asset_gen_prompt.delete("1.0", tk.END)
        if info.get("gen_prompt"):
            self.txt_asset_gen_prompt.insert("1.0", info["gen_prompt"])

        path = (
            resolve_asset_path(info["file"], self.assets_dir, self._project_id())
            if info.get("file")
            else self._default_extracted_asset_path(ref_id)
        )
        fv = info.get("from_video")
        preview_pil: Image.Image | None = None
        preview_err: str | None = None

        if path.is_file():
            try:
                with Image.open(path) as img:
                    preview_pil = img.copy()
            except Exception as exc:
                preview_err = f"Lỗi đọc ảnh:\n{exc}"
        elif isinstance(fv, dict):
            with self._state_lock:
                state_snap = {k: dict(v) for k, v in self.render_state.items()}
            v_path, _src_sid = resolve_video_source_path(
                source=str(fv.get("source") or ""),
                assets_dir=self.assets_dir,
                outputs_dir=self.outputs_dir,
                project_id=self._project_id(),
                shot_state_map=state_snap,
                project_shot_ids=self._project_shot_ids(),
            )
            if v_path and v_path.is_file():
                preview_pil, _fidx = self._read_video_frame_pil_for_spec(v_path, fv)

        if preview_pil is not None:
            thumb = preview_pil
            thumb.thumbnail((190, 260))
            self._asset_preview_img = ImageTk.PhotoImage(thumb)
            self.lbl_asset_preview.configure(
                image=self._asset_preview_img, text="", width=190, height=260
            )
        elif preview_err:
            self._asset_preview_img = None
            self.lbl_asset_preview.configure(
                image="", text=preview_err, width=26, height=15
            )
        elif isinstance(fv, dict):
            self._asset_preview_img = None
            self.lbl_asset_preview.configure(
                image="",
                text=(
                    "TỰ ĐỘNG TRÍCH FRAME\n\n"
                    f"Nguồn: {fv.get('source', '')}\n"
                    f"Mốc: {format_from_video_label(fv)}\n\n"
                    "(Chưa có video nguồn để xem trước)"
                ),
                width=26,
                height=15,
            )
        else:
            self._asset_preview_img = None
            self.lbl_asset_preview.configure(
                image="",
                text=f"THIẾU FILE\n\n{info.get('file', '')}\n\nĐặt vào thư mục:\nassets\\",
                width=26,
                height=15,
            )

    def _on_pick_asset_file(self) -> None:
        if not self.script_data or not self.selected_asset_id:
            return
        chosen = filedialog.askopenfilename(
            title="Chọn ảnh tham chiếu",
            filetypes=[("Image files", "*.png *.jpg *.jpeg *.webp *.bmp"), ("All files", "*.*")],
        )
        if not chosen:
            return
        src = pathlib.Path(chosen)
        expected_name = self.var_asset_file.get().strip() or src.name
        dest = self.assets_dir / expected_name

        if src.resolve() != dest.resolve():
            copy_into = messagebox.askyesnocancel(
                "Sao chép vào thư mục assets\\",
                f"Bạn có muốn sao chép ảnh này vào:\n{dest}\n\n"
                "(Chọn Yes để copy vào assets\\ theo tên chuẩn của kịch bản; "
                "No để dùng trực tiếp đường dẫn gốc)",
            )
            if copy_into is None:
                return
            if copy_into:
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dest)
                self.var_asset_file.set(expected_name)
                self.log(f"Đã chép {src.name} -> {dest}")
            else:
                self.var_asset_file.set(str(src))
        if self.selected_asset_id in self.script_data["assets"]:
            self.script_data["assets"][self.selected_asset_id].pop("from_video", None)
        self.var_asset_source_mode.set(ASSET_SOURCE_LABEL_BY_KEY["local"])
        self._on_save_asset_edit()

    def _on_pick_asset_from_video(self) -> tk.Toplevel | None:
        if not self.script_data or not self.selected_asset_id:
            return None
        ref_id = self.selected_asset_id
        default_name = self.var_asset_file.get().strip() or f"{ref_id}.png"

        def _on_chosen(
            saved_path: pathlib.Path, _atype: str, _remove_bg: bool, _pos: str
        ) -> None:
            try:
                rel = saved_path.relative_to(self.assets_dir)
                self.var_asset_file.set(str(rel))
            except ValueError:
                self.var_asset_file.set(str(saved_path))
            if ref_id in self.script_data["assets"]:
                self.script_data["assets"][ref_id].pop("from_video", None)
            self._on_save_asset_edit()
            self.log(f"Đã cập nhật ảnh cho asset '{ref_id}' từ video -> {saved_path.name}")

        return self._open_video_frame_picker(
            title=f"Lấy ảnh từ Video cho {ref_id}",
            default_filename=default_name,
            on_selected=_on_chosen,
            ask_asset_meta=False,
        )

    def _on_save_asset_edit(self) -> None:
        if not self.script_data or not self.selected_asset_id:
            return
        info = self.script_data["assets"][self.selected_asset_id]
        info["type"] = self.var_asset_type.get()
        info["remove_bg"] = bool(self.var_asset_remove_bg.get())
        info["file"] = self.var_asset_file.get().strip()
        sm_key = ASSET_SOURCE_KEY_BY_LABEL.get(self.var_asset_source_mode.get(), "auto")
        if sm_key == "local" or "source_mode" in info:
            info["source_mode"] = sm_key
        gp = self.txt_asset_gen_prompt.get("1.0", tk.END).strip()
        if gp:
            info["gen_prompt"] = gp
        else:
            info.pop("gen_prompt", None)

        self.refresh_assets_tree()
        self._show_asset_details(self.selected_asset_id)
        if self.selected_shot_idx is not None:
            self._show_shot_details(self.selected_shot_idx)
        self.log(f"Đã cập nhật cấu hình asset '{self.selected_asset_id}'.")

    # ------------------------------------------------------------------
    # Shot Tab Interactions
    # ------------------------------------------------------------------
    def _on_select_shot(self, _event=None) -> None:
        sel = self.tree_shots.selection()
        if not sel:
            return
        self._show_shot_details(int(sel[0]))

    def _update_shot_frame_hint(self) -> None:
        try:
            dur = float(self.var_shot_duration.get())
            frames = snap_h3_frames(dur)
            self.var_shot_frames_info.set(f"= {frames} frames (24fps)")
        except Exception:
            self.var_shot_frames_info.set("= ? frames")

    def _make_placeholder_thumb(self, label: str, bg_hex: str) -> ImageTk.PhotoImage:
        img = Image.new("RGB", (88, 118), bg_hex)
        draw = ImageDraw.Draw(img)
        draw.rectangle([1, 1, 86, 116], outline="#9ca3af", width=1)
        draw.text((8, 48), label[:13], fill="#ffffff")
        return ImageTk.PhotoImage(img)

    def _make_thumb_from_pil(self, pil_img: Image.Image) -> ImageTk.PhotoImage:
        im_copy = pil_img.copy()
        im_copy.thumbnail((88, 118))
        canvas = Image.new("RGB", (88, 118), "#111827")
        ox = (88 - im_copy.width) // 2
        oy = (118 - im_copy.height) // 2
        canvas.paste(im_copy, (ox, oy))
        return ImageTk.PhotoImage(canvas)

    def _render_shot_ref_strip(self, shot: dict[str, Any]) -> None:
        for child in self.frm_ref_strip.winfo_children():
            child.destroy()
        self._tk_images.clear()

        ref_bar = ttk.Frame(self.frm_ref_strip)
        ref_bar.pack(fill=tk.X, pady=(0, 6))
        ttk.Button(ref_bar, text="+ Từ Asset", command=self._on_add_ref_from_asset).pack(
            side=tk.LEFT, padx=(0, 4)
        )
        ttk.Button(ref_bar, text="+ Ảnh từ máy", command=self._on_add_ref_from_file).pack(
            side=tk.LEFT, padx=(0, 4)
        )
        ttk.Button(
            ref_bar, text="🎞 Frame từ Video...", command=self._on_add_ref_from_video
        ).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Button(
            ref_bar,
            text="+ @PREV_LAST_FRAME",
            command=lambda: self._add_shot_ref("@PREV_LAST_FRAME"),
        ).pack(side=tk.LEFT)

        assets_map = self.script_data.get("assets") if self.script_data else {}
        if get_shot_asmr_last_ref(shot, assets_map):
            self.var_shot_use_last_frame.set(is_shot_using_asmr_last_frame(shot, assets_map))
            ttk.Checkbutton(
                ref_bar,
                text="🔪 Dùng ảnh cuối (Last Frame) cho cảnh này",
                variable=self.var_shot_use_last_frame,
                command=self._on_toggle_shot_use_last_frame,
            ).pack(side=tk.RIGHT, padx=(8, 0))

        refs = shot.get("refs") or []
        if not refs:
            ttk.Label(self.frm_ref_strip, text="Cảnh này không sử dụng ảnh tham chiếu.").pack(
                anchor=tk.W
            )
            return

        pid = self._project_id()
        shot_ids = self._project_shot_ids()
        assets = self.script_data["assets"] if self.script_data else {}
        with self._state_lock:
            state_snap = {k: dict(v) for k, v in self.render_state.items()}
        strip = ttk.Frame(self.frm_ref_strip)
        strip.pack(fill=tk.X)

        for idx, ref_id in enumerate(refs, start=1):
            slot_i = idx - 1
            card = ttk.Frame(strip, padding=4, relief=tk.GROOVE, borderwidth=1)
            card.pack(side=tk.LEFT, padx=(0, 6), pady=2)

            is_real_asset = False
            parsed_fr = parse_frame_ref(ref_id)
            if ref_id == "@PREV_LAST_FRAME":
                tk_img = self._make_placeholder_thumb("PREV FRAME", "#92400e")
                badge_text = "Frame cuối trước"
                badge_fg = "#b45309"
            elif parsed_fr is not None:
                if parsed_fr.get("error"):
                    tk_img = self._make_placeholder_thumb("ERR FRAME", "#7f1d1d")
                    badge_text = "SAI CÚ PHÁP"
                    badge_fg = "#dc2626"
                else:
                    v_path, src_sid = resolve_video_source_path(
                        source=str(parsed_fr.get("source") or ""),
                        assets_dir=self.assets_dir,
                        outputs_dir=self.outputs_dir,
                        project_id=pid,
                        shot_state_map=state_snap,
                        project_shot_ids=shot_ids,
                        explicit_shot=bool(parsed_fr.get("explicit_shot")),
                    )
                    if v_path and v_path.is_file():
                        pil_img, f_idx = self._read_video_frame_pil_for_spec(v_path, parsed_fr)
                        if pil_img is not None:
                            tk_img = self._make_thumb_from_pil(pil_img)
                            badge_text = f"Frame @ {f_idx}"
                            badge_fg = "#15803d"
                        else:
                            tk_img = self._make_placeholder_thumb("ERR VIDEO", "#7f1d1d")
                            badge_text = "LỖI ĐỌC VIDEO"
                            badge_fg = "#dc2626"
                    elif src_sid:
                        tk_img = self._make_placeholder_thumb("AUTO FRAME", "#92400e")
                        badge_text = f"Chờ {src_sid}"
                        badge_fg = "#b45309"
                    else:
                        tk_img = self._make_placeholder_thumb("THIEU VIDEO", "#7f1d1d")
                        badge_text = "THIẾU VIDEO"
                        badge_fg = "#dc2626"
            else:
                info = assets.get(ref_id)
                if not info:
                    tk_img = self._make_placeholder_thumb("UNKNOWN", "#7f1d1d")
                    badge_text = "KHÔNG TỒN TẠI"
                    badge_fg = "#dc2626"
                else:
                    is_real_asset = True
                    fv = info.get("from_video")
                    p = (
                        resolve_asset_path(info["file"], self.assets_dir, pid)
                        if info.get("file")
                        else self._default_extracted_asset_path(ref_id)
                    )
                    if p.is_file():
                        try:
                            with Image.open(p) as im:
                                tk_img = self._make_thumb_from_pil(im)
                            if info.get("remove_bg") and self.var_auto_bg.get():
                                badge_text = "Tách nền xám"
                                badge_fg = "#1d4ed8"
                            elif str(info.get("source_mode") or "auto").lower() == "local":
                                badge_text = "Ảnh thật (local)"
                                badge_fg = "#0f766e"
                            else:
                                badge_text = "Giữ nguyên nền"
                                badge_fg = "#15803d"
                        except Exception:
                            tk_img = self._make_placeholder_thumb("ERR IMG", "#7f1d1d")
                            badge_text = "LỖI ĐỌC ẢNH"
                            badge_fg = "#dc2626"
                    elif isinstance(fv, dict):
                        v_path, src_sid = resolve_video_source_path(
                            source=str(fv.get("source") or ""),
                            assets_dir=self.assets_dir,
                            outputs_dir=self.outputs_dir,
                            project_id=pid,
                            shot_state_map=state_snap,
                            project_shot_ids=shot_ids,
                        )
                        if v_path and v_path.is_file():
                            pil_img, _fidx = self._read_video_frame_pil_for_spec(v_path, fv)
                            if pil_img is not None:
                                tk_img = self._make_thumb_from_pil(pil_img)
                                if info.get("remove_bg") and self.var_auto_bg.get():
                                    badge_text = "🎞 Tự trích (nền)"
                                    badge_fg = "#1d4ed8"
                                else:
                                    badge_text = "🎞 Tự trích"
                                    badge_fg = "#15803d"
                            else:
                                tk_img = self._make_placeholder_thumb("ERR VIDEO", "#7f1d1d")
                                badge_text = "LỖI ĐỌC VIDEO"
                                badge_fg = "#dc2626"
                        elif src_sid:
                            tk_img = self._make_placeholder_thumb("AUTO FRAME", "#92400e")
                            badge_text = f"Chờ {src_sid}"
                            badge_fg = "#b45309"
                        else:
                            tk_img = self._make_placeholder_thumb("THIEU VIDEO", "#7f1d1d")
                            badge_text = "THIẾU VIDEO"
                            badge_fg = "#dc2626"
                    else:
                        tk_img = self._make_placeholder_thumb("THIEU FILE", "#7f1d1d")
                        if str(info.get("source_mode") or "auto").lower() == "local":
                            badge_text = "THIẾU ẢNH THẬT"
                        else:
                            badge_text = "THIẾU FILE"
                        badge_fg = "#dc2626"

            self._tk_images.append(tk_img)
            wf_cur = str(shot.get("workflow") or "ref2va").strip().lower()
            if wf_cur in ("i2v", "fl2va") and idx == 1:
                slot_lbl = "First Frame (0.0s)"
            elif wf_cur in ("i2v", "fl2va") and idx == 2:
                slot_lbl = "Last Frame (Cuối)"
            else:
                slot_lbl = f"<Picture {idx}>"
            ttk.Label(card, text=slot_lbl, font=("Segoe UI", 8, "bold")).pack()
            ttk.Label(card, image=tk_img).pack(pady=2)
            ttk.Label(card, text=ref_id[:16], font=("Segoe UI", 8)).pack()
            ttk.Label(card, text=badge_text, foreground=badge_fg, font=("Segoe UI", 8, "bold")).pack()

            ctrl = ttk.Frame(card)
            ctrl.pack(fill=tk.X, pady=(3, 0))
            ttk.Button(
                ctrl,
                text="◀",
                width=2,
                state=tk.DISABLED if slot_i == 0 else tk.NORMAL,
                command=lambda i=slot_i: self._move_shot_ref(i, -1),
            ).pack(side=tk.LEFT, padx=1)
            ttk.Button(
                ctrl,
                text="▶",
                width=2,
                state=tk.DISABLED if slot_i >= len(refs) - 1 else tk.NORMAL,
                command=lambda i=slot_i: self._move_shot_ref(i, 1),
            ).pack(side=tk.LEFT, padx=1)
            ttk.Button(
                ctrl,
                text="Đổi",
                width=4,
                command=lambda i=slot_i: self._on_replace_shot_ref(i),
            ).pack(side=tk.LEFT, padx=1)
            ttk.Button(
                ctrl,
                text="BG",
                width=3,
                state=tk.NORMAL if is_real_asset else tk.DISABLED,
                command=lambda i=slot_i: self._toggle_shot_ref_bg(i),
            ).pack(side=tk.LEFT, padx=1)
            ttk.Button(
                ctrl,
                text="✕",
                width=2,
                command=lambda i=slot_i: self._remove_shot_ref(i),
            ).pack(side=tk.RIGHT, padx=1)

    # ------------------------------------------------------------------
    # Flexible Shot & Reference Management
    # ------------------------------------------------------------------
    def _refresh_after_ref_change(self) -> None:
        self.refresh_assets_tree()
        self.refresh_shots_tree()
        if self.selected_shot_idx is not None:
            self._show_shot_details(self.selected_shot_idx)

    def _register_file_as_asset(
        self,
        src_path: pathlib.Path,
        asset_type: str = "environment",
        remove_bg: bool = False,
        copy_to_assets: bool = True,
        preferred_id: str | None = None,
    ) -> str:
        """Ensure an image file is registered as an asset in script_data['assets'] and return its ref_id."""
        assert self.script_data is not None
        assets = self.script_data["assets"]
        stored_file = str(src_path)

        if copy_to_assets:
            dest = self.assets_dir / src_path.name
            if src_path.resolve() != dest.resolve():
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src_path, dest)
            stored_file = src_path.name
        else:
            try:
                stored_file = str(src_path.relative_to(self.assets_dir))
            except ValueError:
                stored_file = str(src_path)

        base = preferred_id or (
            "".join(ch if ch.isalnum() or ch in ("_", "-") else "_" for ch in src_path.stem).upper()
            or "REF_IMAGE"
        )
        ref_id = make_unique_id(base, set(assets.keys()))
        assets[ref_id] = {
            "type": asset_type,
            "file": stored_file,
            "remove_bg": bool(remove_bg),
        }
        return ref_id

    def _add_shot_ref(self, ref_id: str, position: str = "end") -> None:
        if not self.script_data or self.selected_shot_idx is None:
            return
        shot = self.script_data["shots"][self.selected_shot_idx]
        refs = shot.setdefault("refs", [])
        if position == "first":
            refs.insert(0, ref_id)
        else:
            refs.append(ref_id)
        self._refresh_after_ref_change()
        self.log(f"{shot['id']}: đã thêm ảnh tham chiếu '{ref_id}' ({len(refs)} ảnh).")

    def _move_shot_ref(self, idx: int, delta: int) -> None:
        if not self.script_data or self.selected_shot_idx is None:
            return
        refs = self.script_data["shots"][self.selected_shot_idx].setdefault("refs", [])
        target = idx + delta
        if not (0 <= idx < len(refs) and 0 <= target < len(refs)):
            return
        refs[idx], refs[target] = refs[target], refs[idx]
        self._refresh_after_ref_change()

    def _remove_shot_ref(self, idx: int) -> None:
        if not self.script_data or self.selected_shot_idx is None:
            return
        shot = self.script_data["shots"][self.selected_shot_idx]
        refs = shot.setdefault("refs", [])
        if 0 <= idx < len(refs):
            removed = refs.pop(idx)
            self._refresh_after_ref_change()
            self.log(f"{shot['id']}: đã bỏ <Picture {idx + 1}> ({removed}).")

    def _toggle_shot_ref_bg(self, idx: int) -> None:
        if not self.script_data or self.selected_shot_idx is None:
            return
        refs = self.script_data["shots"][self.selected_shot_idx].get("refs") or []
        if not (0 <= idx < len(refs)):
            return
        ref_id = refs[idx]
        info = self.script_data["assets"].get(ref_id)
        if not info:
            return
        info["remove_bg"] = not bool(info.get("remove_bg", False))
        self._refresh_after_ref_change()
        if self.selected_asset_id == ref_id:
            self._show_asset_details(ref_id)

    def _pick_asset_id_dialog(self, title: str, on_pick: Callable[[str], None]) -> tk.Toplevel | None:
        if not self.script_data or not self.script_data["assets"]:
            messagebox.showinfo("Thông báo", "Chưa có asset nào trong kịch bản.")
            return None
        pid = self._project_id()
        shot_ids = self._project_shot_ids()
        assets = self.script_data["assets"]
        with self._state_lock:
            state_snap = {k: dict(v) for k, v in self.render_state.items()}
        choices = []
        for aid, info in assets.items():
            fv = info.get("from_video")
            if isinstance(fv, dict):
                v_path, _src_sid = resolve_video_source_path(
                    source=str(fv.get("source") or ""),
                    assets_dir=self.assets_dir,
                    outputs_dir=self.outputs_dir,
                    project_id=pid,
                    shot_state_map=state_snap,
                    project_shot_ids=shot_ids,
                )
                v_ok = bool(v_path and v_path.is_file())
                choices.append(
                    f"{aid} (🎞 {format_from_video_label(fv)}) [{'✓' if v_ok else '🎞'}]"
                )
            else:
                p = resolve_asset_path(info.get("file", ""), self.assets_dir, pid)
                choices.append(f"{aid} ({info.get('file', '')}) [{'✓' if p.is_file() else '✗'}]")

        dlg = tk.Toplevel(self.root)
        dlg.title(title)
        dlg.geometry("460x160")
        dlg.transient(self.root)
        dlg.grab_set()
        frm = ttk.Frame(dlg, padding=12)
        frm.pack(fill=tk.BOTH, expand=True)
        ttk.Label(frm, text="Chọn Asset có sẵn trong dự án:").pack(anchor=tk.W)
        var = tk.StringVar(value=choices[0])
        ttk.Combobox(frm, textvariable=var, values=choices, state="readonly", width=55).pack(
            fill=tk.X, pady=8
        )
        btns = ttk.Frame(frm)
        btns.pack(fill=tk.X)

        def _ok() -> None:
            aid = var.get().split(" (", 1)[0].strip()
            dlg.destroy()
            if aid:
                on_pick(aid)

        ttk.Button(btns, text="Chọn", command=_ok).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(btns, text="Hủy", command=dlg.destroy).pack(side=tk.RIGHT)
        return dlg

    def _on_add_ref_from_asset(self) -> None:
        if not self.script_data or self.selected_shot_idx is None:
            return
        self._pick_asset_id_dialog(
            "Thêm ảnh tham chiếu từ Asset",
            lambda aid: self._add_shot_ref(aid, position="end"),
        )

    def _on_add_ref_from_file(self) -> None:
        if not self.script_data or self.selected_shot_idx is None:
            return
        chosen = filedialog.askopenfilename(
            title="Chọn ảnh từ máy tính để thêm vào cảnh",
            filetypes=[("Image files", "*.png *.jpg *.jpeg *.webp *.bmp"), ("All files", "*.*")],
        )
        if not chosen:
            return
        src = pathlib.Path(chosen)
        is_char = messagebox.askyesno(
            "Tách nền ảnh mới?",
            f"Ảnh '{src.name}' có phải là ẢNH NHÂN VẬT cần tự tách nền xám không?\n"
            "(Yes = Nhân vật tách nền xám | No = Khung đầu / Bối cảnh giữ nguyên nền)",
        )
        ref_id = self._register_file_as_asset(
            src,
            asset_type="character" if is_char else "environment",
            remove_bg=is_char,
            copy_to_assets=True,
        )
        self._add_shot_ref(ref_id, position="end")

    def _on_add_ref_from_video(self) -> tk.Toplevel | None:
        if not self.script_data or self.selected_shot_idx is None:
            return None
        shot = self.script_data["shots"][self.selected_shot_idx]

        def _on_chosen(
            saved_path: pathlib.Path, atype: str, remove_bg: bool, pos_choice: str
        ) -> None:
            ref_id = self._register_file_as_asset(
                saved_path,
                asset_type=atype,
                remove_bg=remove_bg,
                copy_to_assets=False,
            )
            pos = "first" if "Picture 1" in pos_choice else "end"
            self._add_shot_ref(ref_id, position=pos)

        return self._open_video_frame_picker(
            title=f"Trích khung hình Video cho {shot['id']}",
            default_filename=f"FRAME_{shot['id']}.png",
            on_selected=_on_chosen,
            ask_asset_meta=True,
            show_insert_pos=True,
        )

    def _on_replace_shot_ref(self, slot_idx: int) -> tk.Toplevel | None:
        if not self.script_data or self.selected_shot_idx is None:
            return None
        shot = self.script_data["shots"][self.selected_shot_idx]
        refs = shot.get("refs") or []
        if not (0 <= slot_idx < len(refs)):
            return None

        dlg = tk.Toplevel(self.root)
        dlg.title(f"Đổi ảnh cho <Picture {slot_idx + 1}> - {shot['id']}")
        dlg.geometry("420x210")
        dlg.transient(self.root)
        dlg.grab_set()
        frm = ttk.Frame(dlg, padding=14)
        frm.pack(fill=tk.BOTH, expand=True)

        ttk.Label(
            frm,
            text=f"Chọn nguồn ảnh mới thay thế cho <Picture {slot_idx + 1}> (hiện tại: {refs[slot_idx]}):",
            wraplength=390,
        ).pack(anchor=tk.W, pady=(0, 10))

        def _replace_with_asset() -> None:
            dlg.destroy()

            def _apply(aid: str) -> None:
                refs[slot_idx] = aid
                self._refresh_after_ref_change()
                self.log(f"{shot['id']}: đã đổi <Picture {slot_idx + 1}> -> {aid}")

            self._pick_asset_id_dialog(f"Chọn Asset cho <Picture {slot_idx + 1}>", _apply)

        def _replace_with_file() -> None:
            dlg.destroy()
            chosen = filedialog.askopenfilename(
                title=f"Chọn ảnh cho <Picture {slot_idx + 1}>",
                filetypes=[("Image files", "*.png *.jpg *.jpeg *.webp *.bmp"), ("All files", "*.*")],
            )
            if not chosen:
                return
            src = pathlib.Path(chosen)
            is_char = messagebox.askyesno(
                "Tách nền ảnh?",
                f"Ảnh '{src.name}' có cần tự tách nền xám (nhân vật) không?",
            )
            aid = self._register_file_as_asset(
                src,
                asset_type="character" if is_char else "environment",
                remove_bg=is_char,
                copy_to_assets=True,
            )
            refs[slot_idx] = aid
            self._refresh_after_ref_change()
            self.log(f"{shot['id']}: đã đổi <Picture {slot_idx + 1}> -> {aid}")

        def _replace_with_video() -> None:
            dlg.destroy()

            def _on_chosen(
                saved_path: pathlib.Path, atype: str, remove_bg: bool, _pos: str
            ) -> None:
                aid = self._register_file_as_asset(
                    saved_path,
                    asset_type=atype,
                    remove_bg=remove_bg,
                    copy_to_assets=False,
                )
                refs[slot_idx] = aid
                self._refresh_after_ref_change()
                self.log(f"{shot['id']}: đã đổi <Picture {slot_idx + 1}> -> {aid} (từ video)")

            self._open_video_frame_picker(
                title=f"Chọn Frame Video cho <Picture {slot_idx + 1}> ({shot['id']})",
                default_filename=f"FRAME_{shot['id']}_p{slot_idx + 1}.png",
                on_selected=_on_chosen,
                ask_asset_meta=True,
                show_insert_pos=False,
            )

        ttk.Button(frm, text="1. Chọn từ Asset có sẵn trong dự án", command=_replace_with_asset).pack(
            fill=tk.X, pady=3
        )
        ttk.Button(frm, text="2. Chọn ảnh từ máy tính...", command=_replace_with_file).pack(
            fill=tk.X, pady=3
        )
        ttk.Button(
            frm, text="3. 🎞 Trích khung hình bất kỳ từ Video...", command=_replace_with_video
        ).pack(fill=tk.X, pady=3)
        ttk.Button(frm, text="Hủy", command=dlg.destroy).pack(anchor=tk.E, pady=(8, 0))
        return dlg

    def import_shots_from_json(
        self,
        raw_text: str,
        insert_mode: str = "end",
        auto_rename_dup: bool = True,
        merge_assets: bool = True,
    ) -> tuple[int, int]:
        """Parse JSON snippet/bundle and insert shots (and optional new assets) into project."""
        if not self.script_data:
            raise RuntimeError("Chưa có kịch bản nào đang mở.")

        new_shots, new_assets = parse_imported_shots(raw_text)
        assets_added = 0
        if merge_assets and new_assets:
            existing_assets = self.script_data["assets"]
            for aid, ainfo in new_assets.items():
                if aid not in existing_assets:
                    existing_assets[aid] = ainfo
                    assets_added += 1

        shots_list = self.script_data["shots"]
        existing_ids = {s["id"] for s in shots_list}
        for s in new_shots:
            if auto_rename_dup and s["id"] in existing_ids:
                s["id"] = make_unique_id(s["id"], existing_ids)
            existing_ids.add(s["id"])

        if insert_mode == "after" and self.selected_shot_idx is not None:
            ins_idx = self.selected_shot_idx + 1
        elif insert_mode == "before" and self.selected_shot_idx is not None:
            ins_idx = self.selected_shot_idx
        else:
            ins_idx = len(shots_list)

        for offset, s in enumerate(new_shots):
            shots_list.insert(ins_idx + offset, s)

        self.selected_shot_idx = ins_idx
        self.refresh_assets_tree()
        self.refresh_shots_tree()
        self._show_shot_details(ins_idx)
        self.log(
            f"Đã import {len(new_shots)} cảnh mới"
            + (f" và {assets_added} asset mới" if assets_added else "")
            + "."
        )
        return len(new_shots), assets_added

    def _on_open_import_shot_dialog(self) -> tk.Toplevel | None:
        if not self.script_data:
            messagebox.showinfo("Thông báo", "Chưa mở file kịch bản JSON.")
            return None

        dlg = tk.Toplevel(self.root)
        dlg.title("Import cảnh mới từ JSON")
        dlg.geometry("740x590")
        dlg.minsize(600, 460)
        dlg.transient(self.root)
        dlg.grab_set()

        body = ttk.Frame(dlg, padding=12)
        body.pack(fill=tk.BOTH, expand=True)

        ttk.Label(
            body,
            text=(
                "Dán đoạn JSON của 1 cảnh, mảng nhiều cảnh [...], hoặc gói {assets, shots} "
                "(hỗ trợ cả mẫu chuẩn v1.0, mẫu cũ, hoặc khối ```json):"
            ),
            wraplength=700,
        ).pack(anchor=tk.W, pady=(0, 6))

        top_btns = ttk.Frame(body)
        top_btns.pack(fill=tk.X, pady=(0, 6))

        txt = scrolledtext.ScrolledText(body, height=18, wrap=tk.WORD, font=("Consolas", 9))

        def _load_file() -> None:
            p = filedialog.askopenfilename(
                parent=dlg,
                title="Chọn file JSON chứa cảnh",
                filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
            )
            if p:
                txt.delete("1.0", tk.END)
                txt.insert("1.0", pathlib.Path(p).read_text(encoding="utf-8"))

        def _paste_clip() -> None:
            try:
                clip = self.root.clipboard_get()
                txt.delete("1.0", tk.END)
                txt.insert("1.0", clip)
            except tk.TclError:
                pass

        ttk.Button(top_btns, text="📂 Nạp từ file .json...", command=_load_file).pack(
            side=tk.LEFT, padx=(0, 4)
        )
        ttk.Button(top_btns, text="📋 Dán từ Clipboard", command=_paste_clip).pack(
            side=tk.LEFT, padx=4
        )
        ttk.Button(top_btns, text="Xóa ô nhập", command=lambda: txt.delete("1.0", tk.END)).pack(
            side=tk.LEFT, padx=4
        )

        txt.pack(fill=tk.BOTH, expand=True, pady=(0, 8))

        opt = ttk.Frame(body)
        opt.pack(fill=tk.X, pady=(0, 8))
        ttk.Label(opt, text="Vị trí chèn:").pack(side=tk.LEFT)
        pos_map = {
            "Cuối danh sách": "end",
            "Ngay sau cảnh đang chọn": "after",
            "Ngay trước cảnh đang chọn": "before",
        }
        var_pos = tk.StringVar(value="Cuối danh sách")
        ttk.Combobox(
            opt, textvariable=var_pos, values=list(pos_map.keys()), state="readonly", width=26
        ).pack(side=tk.LEFT, padx=(4, 14))

        var_rename = tk.BooleanVar(value=True)
        var_merge_assets = tk.BooleanVar(value=True)
        ttk.Checkbutton(opt, text="Tự đổi mã ID nếu bị trùng", variable=var_rename).pack(
            side=tk.LEFT, padx=(0, 10)
        )
        ttk.Checkbutton(opt, text="Tự thêm asset mới (nếu có)", variable=var_merge_assets).pack(
            side=tk.LEFT
        )

        f_actions = ttk.Frame(body)
        f_actions.pack(fill=tk.X)

        def _do_import() -> None:
            raw = txt.get("1.0", tk.END)
            try:
                n_shots, _n_assets = self.import_shots_from_json(
                    raw_text=raw,
                    insert_mode=pos_map.get(var_pos.get(), "end"),
                    auto_rename_dup=var_rename.get(),
                    merge_assets=var_merge_assets.get(),
                )
                dlg.destroy()
                messagebox.showinfo(
                    "Import thành công",
                    f"Đã thêm {n_shots} cảnh mới vào danh sách.\n"
                    "(Nhớ bấm 'Lưu JSON' ở thanh trên nếu muốn ghi vào file kịch bản.)",
                )
            except Exception as exc:
                messagebox.showerror("Lỗi JSON", str(exc), parent=dlg)

        ttk.Button(f_actions, text="+ Thêm cảnh vào danh sách", command=_do_import).pack(
            side=tk.RIGHT, padx=(6, 0)
        )
        ttk.Button(f_actions, text="Hủy", command=dlg.destroy).pack(side=tk.RIGHT)
        return dlg

    def _on_move_shot(self, delta: int) -> bool:
        if not self.script_data or self.selected_shot_idx is None:
            return False
        shots = self.script_data["shots"]
        idx = self.selected_shot_idx
        target = idx + delta
        if not (0 <= idx < len(shots) and 0 <= target < len(shots)):
            return False
        shots[idx], shots[target] = shots[target], shots[idx]
        self.selected_shot_idx = target
        self.refresh_shots_tree()
        self._show_shot_details(target)
        self.log(f"Đã di chuyển cảnh '{shots[target]['id']}' tới vị trí {target + 1}/{len(shots)}.")
        return True

    def delete_shot_at(self, idx: int) -> bool:
        if not self.script_data:
            return False
        shots = self.script_data["shots"]
        if not (0 <= idx < len(shots)):
            return False
        removed = shots.pop(idx)
        if not shots:
            self.selected_shot_idx = None
        else:
            self.selected_shot_idx = min(idx, len(shots) - 1)
        self.refresh_shots_tree()
        if self.selected_shot_idx is not None:
            self._show_shot_details(self.selected_shot_idx)
        else:
            self._render_shot_ref_strip({"refs": []})
        self.log(f"Đã xóa cảnh '{removed['id']}' khỏi danh sách.")
        return True

    def _on_delete_selected_shot(self) -> None:
        if not self.script_data or self.selected_shot_idx is None:
            return
        shot = self.script_data["shots"][self.selected_shot_idx]
        if messagebox.askyesno(
            "Xác nhận xóa cảnh",
            f"Bạn có chắc muốn xóa cảnh '{shot['id']} - {shot.get('title', '')}' khỏi kịch bản?",
        ):
            self.delete_shot_at(self.selected_shot_idx)

    # ------------------------------------------------------------------
    # Video Frame Picker Dialog
    # ------------------------------------------------------------------
    def _discover_available_videos(self) -> list[tuple[str, pathlib.Path]]:
        found: list[tuple[str, pathlib.Path]] = []
        seen: set[pathlib.Path] = set()

        def _add(label: str, path: pathlib.Path) -> None:
            if not path.is_file():
                return
            rp = path.resolve()
            if rp in seen:
                return
            seen.add(rp)
            found.append((label, path))

        if self.script_data:
            for shot in self.script_data.get("shots") or []:
                sid = shot["id"]
                out_f = self._get_shot_state(sid).get("output_file")
                if out_f:
                    p = pathlib.Path(out_f)
                    _add(f"{sid} - {shot.get('title', '')} ({p.name})", p)

        video_exts = {".mp4", ".mkv", ".mov", ".webm", ".avi"}
        for folder in (self._project_output_dir(), self.outputs_dir / "video", self.outputs_dir):
            if folder.is_dir():
                for p in sorted(folder.iterdir()):
                    if p.is_file() and p.suffix.lower() in video_exts:
                        _add(f"[Output] {p.name}", p)
        return found

    def _open_video_frame_picker(
        self,
        title: str,
        default_filename: str,
        on_selected: Callable[[pathlib.Path, str, bool, str], None],
        ask_asset_meta: bool = True,
        show_insert_pos: bool = False,
        initial_video: pathlib.Path | None = None,
    ) -> tk.Toplevel:
        dlg = tk.Toplevel(self.root)
        dlg.title(title)
        dlg.geometry("780x690")
        dlg.minsize(680, 580)
        dlg.transient(self.root)
        dlg.grab_set()

        discovered = self._discover_available_videos()
        label_to_path: dict[str, pathlib.Path] = {lbl: p for lbl, p in discovered}

        state_box: dict[str, Any] = {
            "reader": None,
            "info": None,
            "cur_frame": 0,
            "tk_img": None,
            "pending_job": None,
            "user_edited_name": False,
        }

        body = ttk.Frame(dlg, padding=10)
        body.pack(fill=tk.BOTH, expand=True)

        # Source video row
        src_row = ttk.Frame(body)
        src_row.pack(fill=tk.X, pady=(0, 8))
        ttk.Label(src_row, text="Nguồn Video:").pack(side=tk.LEFT)
        var_vid_choice = tk.StringVar(value=discovered[0][0] if discovered else "")
        cmb_vid = ttk.Combobox(
            src_row, textvariable=var_vid_choice, values=[lbl for lbl, _ in discovered], width=56
        )
        cmb_vid.pack(side=tk.LEFT, padx=4, fill=tk.X, expand=True)

        # Preview area
        preview_wrap = ttk.Frame(body)
        preview_wrap.pack(fill=tk.BOTH, expand=True, pady=(0, 6))
        lbl_preview = tk.Label(
            preview_wrap,
            text="Chọn 1 video ở trên (hoặc bấm 'Chọn video từ máy...')\nđể duyệt từng khung hình",
            bg="#111827",
            fg="#9ca3af",
            relief=tk.SUNKEN,
        )
        lbl_preview.pack(fill=tk.BOTH, expand=True)

        lbl_info = ttk.Label(body, text="Frame: 0/0 | 0.00s / 0.00s", foreground="#1f2937")
        lbl_info.pack(anchor=tk.W, pady=(0, 4))

        var_scale = tk.DoubleVar(value=0.0)
        scale = ttk.Scale(body, from_=0, to=0, orient=tk.HORIZONTAL, variable=var_scale)
        scale.pack(fill=tk.X, pady=(0, 6))

        step_row = ttk.Frame(body)
        step_row.pack(fill=tk.X, pady=(0, 8))

        # Bottom save metadata
        save_frm = ttk.LabelFrame(body, text="Tùy chọn lưu ảnh khung hình", padding=8)
        save_frm.pack(fill=tk.X, pady=(0, 8))

        r_file = ttk.Frame(save_frm)
        r_file.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(r_file, text="Tên file lưu vào assets\\:").pack(side=tk.LEFT)
        var_fname = tk.StringVar(value=default_filename)
        ent_fname = ttk.Entry(r_file, textvariable=var_fname, width=40)
        ent_fname.pack(side=tk.LEFT, padx=6, fill=tk.X, expand=True)
        ent_fname.bind("<KeyPress>", lambda _e: state_box.__setitem__("user_edited_name", True))

        var_atype = tk.StringVar(value="start_frame")
        var_rbg = tk.BooleanVar(value=False)
        var_ins_pos = tk.StringVar(value="Đặt làm <Picture 1>")

        if ask_asset_meta:
            r_meta = ttk.Frame(save_frm)
            r_meta.pack(fill=tk.X)
            ttk.Label(r_meta, text="Loại:").pack(side=tk.LEFT)
            ttk.Combobox(
                r_meta,
                textvariable=var_atype,
                values=("start_frame", "environment", "character"),
                state="readonly",
                width=14,
            ).pack(side=tk.LEFT, padx=(4, 12))
            ttk.Checkbutton(
                r_meta, text="Tách nền xám (nhân vật)", variable=var_rbg
            ).pack(side=tk.LEFT, padx=(0, 12))
            if show_insert_pos:
                ttk.Label(r_meta, text="Vị trí:").pack(side=tk.LEFT)
                ttk.Combobox(
                    r_meta,
                    textvariable=var_ins_pos,
                    values=("Đặt làm <Picture 1>", "Thêm vào cuối"),
                    state="readonly",
                    width=20,
                ).pack(side=tk.LEFT, padx=4)

        def _close_reader() -> None:
            if state_box["pending_job"] is not None:
                try:
                    dlg.after_cancel(state_box["pending_job"])
                except Exception:
                    pass
                state_box["pending_job"] = None
            if state_box["reader"] is not None:
                state_box["reader"].close()
                state_box["reader"] = None

        def _close_dlg() -> None:
            _close_reader()
            dlg.destroy()

        dlg.protocol("WM_DELETE_WINDOW", _close_dlg)

        def _render_frame(frame_idx: int) -> None:
            reader: VideoFrameReader | None = state_box["reader"]
            info = state_box["info"]
            if reader is None or info is None:
                return
            max_idx = max(0, info.frame_count - 1)
            clamped = max(0, min(int(frame_idx), max_idx))
            state_box["cur_frame"] = clamped

            pil_img = reader.read_frame_pil(clamped)
            if pil_img is None:
                return
            disp = pil_img.copy()
            disp.thumbnail((520, 320))
            tk_img = ImageTk.PhotoImage(disp)
            state_box["tk_img"] = tk_img
            lbl_preview.configure(image=tk_img, text="")

            cur_sec = clamped / info.fps if info.fps > 0 else 0.0
            lbl_info.configure(
                text=(
                    f"Frame: {clamped} / {max_idx}   |   "
                    f"Thời gian: {cur_sec:.2f}s / {info.duration_sec:.2f}s   |   "
                    f"Kích thước: {info.width}x{info.height} ({info.fps:.1f} fps)"
                )
            )
            if ask_asset_meta and not state_box["user_edited_name"]:
                var_fname.set(f"FRAME_{info.path.stem}_f{clamped}.png")

        def _on_scale_move(_val: str) -> None:
            if state_box["reader"] is None:
                return
            if state_box["pending_job"] is not None:
                dlg.after_cancel(state_box["pending_job"])
            target = round(var_scale.get())
            state_box["pending_job"] = dlg.after(25, lambda f=target: _render_frame(f))

        scale.configure(command=_on_scale_move)

        def _jump(delta_frames: int | None = None, absolute: int | None = None) -> None:
            info = state_box["info"]
            if info is None:
                return
            max_idx = max(0, info.frame_count - 1)
            target = absolute if absolute is not None else state_box["cur_frame"] + (delta_frames or 0)
            target = max(0, min(int(target), max_idx))
            var_scale.set(float(target))
            _render_frame(target)

        def _load_video(vpath: pathlib.Path) -> None:
            _close_reader()
            try:
                reader = VideoFrameReader(vpath)
                info = reader.get_info()
            except Exception as exc:
                messagebox.showerror("Lỗi mở video", str(exc), parent=dlg)
                return
            state_box["reader"] = reader
            state_box["info"] = info
            max_idx = max(0, info.frame_count - 1)
            scale.configure(from_=0, to=max_idx)
            var_scale.set(0.0)
            _render_frame(0)

        def _browse_video() -> None:
            chosen = filedialog.askopenfilename(
                parent=dlg,
                title="Chọn file video từ máy tính",
                filetypes=[
                    ("Video files", "*.mp4 *.mkv *.mov *.webm *.avi"),
                    ("All files", "*.*"),
                ],
            )
            if not chosen:
                return
            vp = pathlib.Path(chosen)
            lbl = f"[Máy tính] {vp.name}"
            label_to_path[lbl] = vp
            vals = list(cmb_vid["values"])
            if lbl not in vals:
                vals.append(lbl)
                cmb_vid["values"] = vals
            var_vid_choice.set(lbl)
            _load_video(vp)

        def _on_combo_select(_e=None) -> None:
            lbl = var_vid_choice.get()
            vp = label_to_path.get(lbl)
            if vp is None and lbl and pathlib.Path(lbl).is_file():
                vp = pathlib.Path(lbl)
            if vp:
                _load_video(vp)

        cmb_vid.bind("<<ComboboxSelected>>", _on_combo_select)
        ttk.Button(src_row, text="📂 Chọn video từ máy...", command=_browse_video).pack(
            side=tk.LEFT, padx=(4, 0)
        )

        ttk.Button(step_row, text="⏮ Đầu", command=lambda: _jump(absolute=0)).pack(
            side=tk.LEFT, padx=2
        )
        ttk.Button(
            step_row,
            text="-1s",
            command=lambda: _jump(
                delta_frames=-round((state_box["info"].fps if state_box["info"] else 24))
            ),
        ).pack(side=tk.LEFT, padx=2)
        ttk.Button(step_row, text="-1f", command=lambda: _jump(delta_frames=-1)).pack(
            side=tk.LEFT, padx=2
        )
        ttk.Button(step_row, text="+1f", command=lambda: _jump(delta_frames=1)).pack(
            side=tk.LEFT, padx=2
        )
        ttk.Button(
            step_row,
            text="+1s",
            command=lambda: _jump(
                delta_frames=round((state_box["info"].fps if state_box["info"] else 24))
            ),
        ).pack(side=tk.LEFT, padx=2)
        ttk.Button(
            step_row,
            text="⏭ Cuối",
            command=lambda: _jump(
                absolute=(state_box["info"].frame_count - 1) if state_box["info"] else 0
            ),
        ).pack(side=tk.LEFT, padx=2)

        btn_row = ttk.Frame(body)
        btn_row.pack(fill=tk.X)

        def _confirm() -> None:
            reader: VideoFrameReader | None = state_box["reader"]
            if reader is None:
                messagebox.showwarning("Chưa chọn video", "Vui lòng chọn 1 video trước.", parent=dlg)
                return
            fname = var_fname.get().strip() or default_filename
            if not fname.lower().endswith(".png"):
                fname = f"{pathlib.Path(fname).stem}.png"
            dest = pathlib.Path(fname)
            if not dest.is_absolute():
                dest = self.assets_dir / dest
            try:
                reader.save_frame_png(state_box["cur_frame"], dest)
            except Exception as exc:
                messagebox.showerror("Lỗi lưu ảnh", str(exc), parent=dlg)
                return
            atype = var_atype.get()
            rbg = bool(var_rbg.get())
            ins_pos = var_ins_pos.get()
            _close_dlg()
            on_selected(dest, atype, rbg, ins_pos)

        ttk.Button(btn_row, text="✓ Chọn khung hình này", command=_confirm).pack(
            side=tk.RIGHT, padx=(6, 0)
        )
        ttk.Button(btn_row, text="Hủy", command=_close_dlg).pack(side=tk.RIGHT)

        if initial_video and initial_video.is_file():
            lbl = f"[Video] {initial_video.name}"
            label_to_path[lbl] = initial_video
            vals = list(cmb_vid["values"])
            if lbl not in vals:
                vals.insert(0, lbl)
                cmb_vid["values"] = vals
            var_vid_choice.set(lbl)
            _load_video(initial_video)
        elif discovered:
            _load_video(discovered[0][1])

        return dlg

    def _show_shot_details(self, idx: int) -> None:
        if not self.script_data or not (0 <= idx < len(self.script_data["shots"])):
            return
        self.selected_shot_idx = idx
        shot = self.script_data["shots"][idx]

        self.var_shot_duration.set(str(shot.get("duration", 5)))
        self._update_shot_frame_hint()
        self.var_shot_workflow.set(shot.get("workflow", "ref2va"))
        preset_key = str(shot.get("action_preset") or "default").lower()
        self.var_shot_preset.set(
            SHOT_PRESET_LABEL_BY_KEY.get(preset_key, SHOT_PRESET_LABEL_BY_KEY["default"])
        )
        st = self._get_shot_state(shot["id"])
        self.var_shot_seed.set(str(st.get("seed_override", "")))

        prompt = shot.get("prompt") or {}
        for key, widget in self.prompt_editors.items():
            widget.delete("1.0", tk.END)
            widget.insert("1.0", str(prompt.get(key, "")))

        self._render_shot_ref_strip(shot)
        self._refresh_shot_ref_video_ui(shot)
        self._sync_asmr_last_frame_controls()

    def _sync_asmr_last_frame_controls(self) -> None:
        if not self.script_data:
            self.var_asmr_all_last_frame.set(False)
            self.var_shot_use_last_frame.set(False)
            if hasattr(self, "chk_asmr_all_last_frame"):
                self.chk_asmr_all_last_frame.configure(state=tk.DISABLED)
            return
        assets = self.script_data.get("assets") or {}
        shots = self.script_data.get("shots") or []
        eligible = [s for s in shots if get_shot_asmr_last_ref(s, assets)]
        if hasattr(self, "chk_asmr_all_last_frame"):
            self.chk_asmr_all_last_frame.configure(
                state=tk.NORMAL if eligible else tk.DISABLED
            )
        all_on = bool(eligible) and all(
            is_shot_using_asmr_last_frame(s, assets) for s in eligible
        )
        self.var_asmr_all_last_frame.set(all_on)
        if self.selected_shot_idx is not None and 0 <= self.selected_shot_idx < len(shots):
            cur_shot = shots[self.selected_shot_idx]
            self.var_shot_use_last_frame.set(is_shot_using_asmr_last_frame(cur_shot, assets))
        else:
            self.var_shot_use_last_frame.set(False)

    def _on_toggle_asmr_all_last_frame(self) -> None:
        if not self.script_data:
            return
        enabled = bool(self.var_asmr_all_last_frame.get())
        updated = set_project_asmr_last_frame(self.script_data, enabled)
        self.refresh_shots_tree()
        if self.selected_shot_idx is not None:
            self._show_shot_details(self.selected_shot_idx)
        else:
            self._sync_asmr_last_frame_controls()
        mode_txt = "BẬT Last Frame (2 ảnh FL2VA)" if enabled else "TẮT Last Frame (chỉ First Frame I2V)"
        self.log(f"[ASMR] Đã chuyển {updated} cảnh sang chế độ: {mode_txt}.")

    def _on_toggle_shot_use_last_frame(self) -> None:
        if not self.script_data or self.selected_shot_idx is None:
            return
        shots = self.script_data.get("shots") or []
        if not (0 <= self.selected_shot_idx < len(shots)):
            return
        shot = shots[self.selected_shot_idx]
        enabled = bool(self.var_shot_use_last_frame.get())
        if set_shot_asmr_last_frame(shot, enabled, assets=self.script_data.get("assets")):
            self.refresh_shots_tree()
            self._show_shot_details(self.selected_shot_idx)
            mode_txt = "BẬT Last Frame (2 ảnh)" if enabled else "TẮT Last Frame (chỉ First Frame)"
            self.log(f"{shot['id']}: đã {mode_txt}.")

    def _on_randomize_durations(self) -> None:
        if not self.script_data or not (self.script_data.get("shots") or []):
            return
        updated = randomize_script_durations(self.script_data, min_sec=5.0, max_sec=10.0)
        self.refresh_shots_tree()
        if self.selected_shot_idx is not None:
            self._show_shot_details(self.selected_shot_idx)
        shots = self.script_data.get("shots") or []
        total_actual = sum(snap_h3_frames(float(s.get("duration", 6))) / 24.0 for s in shots)
        durs_preview = ", ".join(f"{int(round(float(s.get('duration', 6))))}s" for s in shots)
        self.log(
            f"[Random Thời Lượng] Đã random {updated} cảnh trong khoảng 5–10s "
            f"(tổng thực tế ~{total_actual:.1f}s): {durs_preview}."
        )

    def _refresh_shot_ref_video_ui(self, shot: dict[str, Any]) -> None:
        vids = list(shot.get("ref_videos") or [])
        self.var_shot_ref_video_audio.set(bool(shot.get("ref_video_audio", False)))
        if not vids:
            self.var_shot_ref_video.set("Chưa gắn video mẫu (<Video 1>)")
            return
        vp = resolve_asset_path(vids[0], self.assets_dir, self._project_id())
        if vp.is_file():
            self.var_shot_ref_video.set(f"<Video 1>: {vp.name} (✓ sẵn sàng)")
        else:
            self.var_shot_ref_video.set(f"<Video 1>: {vids[0]} (✗ thiếu file)")

    def _set_shot_ref_video(self, video_path: pathlib.Path) -> None:
        if not self.script_data or self.selected_shot_idx is None:
            return
        shot = self.script_data["shots"][self.selected_shot_idx]
        try:
            stored = str(video_path.relative_to(self.assets_dir))
        except ValueError:
            stored = str(video_path)
        shot["ref_videos"] = [stored]
        self._refresh_shot_ref_video_ui(shot)
        self.log(f"{shot['id']}: đã gắn video tham chiếu chuyển động <Video 1> -> {video_path.name}")

    def _clear_shot_ref_video(self) -> None:
        if not self.script_data or self.selected_shot_idx is None:
            return
        shot = self.script_data["shots"][self.selected_shot_idx]
        shot.pop("ref_videos", None)
        shot.pop("ref_video_audio", None)
        self._refresh_shot_ref_video_ui(shot)
        self.log(f"{shot['id']}: đã bỏ video tham chiếu chuyển động (<Video 1>).")

    def _on_toggle_shot_ref_video_audio(self) -> None:
        if not self.script_data or self.selected_shot_idx is None:
            return
        shot = self.script_data["shots"][self.selected_shot_idx]
        shot["ref_video_audio"] = bool(self.var_shot_ref_video_audio.get())

    def _on_pick_shot_ref_video(self) -> None:
        if not self.script_data or self.selected_shot_idx is None:
            return
        chosen = filedialog.askopenfilename(
            title="Chọn video mẫu chuyển động võ thuật/hành động (<Video 1>)",
            filetypes=[
                ("Video files", "*.mp4 *.mkv *.mov *.webm *.avi"),
                ("All files", "*.*"),
            ],
        )
        if chosen:
            self._set_shot_ref_video(pathlib.Path(chosen))

    def _on_insert_video_ref_prompt(self) -> None:
        if not self.script_data or self.selected_shot_idx is None:
            return
        detail_box = self.prompt_editors.get("detail")
        if detail_box is None:
            return
        cur = detail_box.get("1.0", tk.END).strip()
        hint = (
            "Follow the exact martial arts choreography, strike timing, body momentum, "
            "and dynamic camera tracking of <Video 1>, transferring the combat motion cleanly "
            "to the subjects while preserving all character identities and outfits from the picture references.\n\n"
        )
        if "<Video 1>" not in cur:
            detail_box.delete("1.0", tk.END)
            detail_box.insert("1.0", hint + cur)
            self._on_save_shot_edit()

    def set_shot_action_preset(self, idx: int, preset_key: str) -> None:
        if not self.script_data or not (0 <= idx < len(self.script_data["shots"])):
            return
        shot = self.script_data["shots"][idx]
        key = str(preset_key or "default").strip().lower()
        if key in SHOT_PRESET_LABEL_BY_KEY and key != "default":
            shot["action_preset"] = key
        else:
            key = "default"
            shot.pop("action_preset", None)
        if self.selected_shot_idx == idx:
            self.var_shot_preset.set(SHOT_PRESET_LABEL_BY_KEY[key])
        self.refresh_shots_tree()
        self.log(f"{shot['id']}: chế độ cảnh -> {SHOT_PRESET_LABEL_BY_KEY[key]}")

    def _on_shot_preset_changed(self, _event=None) -> None:
        if self.selected_shot_idx is None:
            return
        key = SHOT_PRESET_KEY_BY_LABEL.get(self.var_shot_preset.get(), "default")
        self.set_shot_action_preset(self.selected_shot_idx, key)

    def _on_save_shot_edit(self) -> None:
        if not self.script_data or self.selected_shot_idx is None:
            return
        shot = self.script_data["shots"][self.selected_shot_idx]
        try:
            dur = float(self.var_shot_duration.get())
            if dur <= 0:
                raise ValueError
            shot["duration"] = dur
        except ValueError:
            messagebox.showerror("Lỗi", "Thời lượng phải là số dương.")
            return

        shot["workflow"] = self.var_shot_workflow.get()
        preset_key = SHOT_PRESET_KEY_BY_LABEL.get(self.var_shot_preset.get(), "default")
        if preset_key != "default":
            shot["action_preset"] = preset_key
        else:
            shot.pop("action_preset", None)
        if shot.get("ref_videos"):
            shot["ref_video_audio"] = bool(self.var_shot_ref_video_audio.get())
        for key, widget in self.prompt_editors.items():
            shot["prompt"][key] = widget.get("1.0", tk.END).strip()

        seed_txt = self.var_shot_seed.get().strip()
        st = self._get_shot_state(shot["id"])
        if seed_txt:
            st["seed_override"] = seed_txt
        else:
            st.pop("seed_override", None)
        self._save_state()

        self.refresh_shots_tree()
        self.log(f"Đã lưu thay đổi cảnh {shot['id']} (nhớ bấm 'Lưu JSON' nếu muốn ghi ra file).")

    def _on_preview_full_prompt(self) -> None:
        if not self.script_data or self.selected_shot_idx is None:
            return
        self._on_save_shot_edit()
        shot = self.script_data["shots"][self.selected_shot_idx]
        full_text = compile_h3_prompt(shot, self.script_data["project"])
        win = tk.Toplevel(self.root)
        win.title(f"Prompt đầy đủ - {shot['id']}")
        win.geometry("760x620")
        txt = scrolledtext.ScrolledText(win, wrap=tk.WORD, font=("Consolas", 9))
        txt.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        txt.insert("1.0", full_text)
        txt.configure(state=tk.DISABLED)

    def _on_open_selected_video(self) -> None:
        if not self.script_data or self.selected_shot_idx is None:
            return
        shot = self.script_data["shots"][self.selected_shot_idx]
        st = self._get_shot_state(shot["id"])
        out_file = st.get("output_file")
        if not out_file or not pathlib.Path(out_file).is_file():
            messagebox.showinfo("Thông báo", f"Cảnh {shot['id']} chưa có file video.")
            return
        os.startfile(str(out_file))

    def _on_reset_shot_status(self) -> None:
        if not self.script_data or self.selected_shot_idx is None:
            return
        shot = self.script_data["shots"][self.selected_shot_idx]
        st = self._get_shot_state(shot["id"])
        st["status"] = "pending"
        st.pop("error", None)
        self._save_state()
        self.refresh_shots_tree()
        self.log(f"Đã đặt lại trạng thái {shot['id']} về 'Chờ render'.")

    # ------------------------------------------------------------------
    # Top-Bar File & Connection Actions
    # ------------------------------------------------------------------
    def _on_browse_script(self) -> None:
        chosen = filedialog.askopenfilename(
            title="Chọn file kịch bản JSON",
            initialdir=str(PROJECT_ROOT / "kich-ban"),
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )
        if chosen:
            self.load_script_file(pathlib.Path(chosen))

    def _on_save_script(self) -> None:
        if not self.script_data:
            return
        target = self.script_path
        if target is None:
            chosen = filedialog.asksaveasfilename(
                defaultextension=".json", filetypes=[("JSON files", "*.json")]
            )
            if not chosen:
                return
            target = pathlib.Path(chosen)
        save_script(target, self.script_data)
        self.script_path = target
        self.var_script.set(str(target))
        self.log(f"Đã lưu file kịch bản: {target}")

    def _on_browse_assets_dir(self) -> None:
        chosen = filedialog.askdirectory(title="Chọn thư mục chứa ảnh tham chiếu")
        if chosen:
            self.assets_dir = pathlib.Path(chosen)
            self.var_assets_dir.set(str(self.assets_dir))
            self.refresh_assets_tree()
            if self.selected_shot_idx is not None:
                self._show_shot_details(self.selected_shot_idx)
            if hasattr(self, "tree_batch_scripts"):
                self.refresh_batch_tab(keep_live_status=False)
            self.log(f"Đổi thư mục Assets -> {self.assets_dir}")

    def _on_validate(self) -> None:
        if not self.script_data:
            messagebox.showinfo("Thông báo", "Chưa mở file kịch bản JSON.")
            return
        with self._state_lock:
            state_snap = {k: dict(v) for k, v in self.render_state.items()}
        report = validate_project(
            self.script_data,
            self.assets_dir,
            outputs_dir=self.outputs_dir,
            shot_state_map=state_snap,
        )
        lines: list[str] = []
        if report["ok"]:
            lines.append("✓ Kịch bản hợp lệ, đủ toàn bộ file tham chiếu!")
        else:
            lines.append(f"✗ Phát hiện {len(report['errors'])} lỗi:")
            lines.extend("  - " + e for e in report["errors"])
        if report["warnings"]:
            lines.append("")
            lines.append(f"⚠ {len(report['warnings'])} cảnh báo:")
            lines.extend("  - " + w for w in report["warnings"])

        msg = "\n".join(lines)
        self.log(msg.replace("\n", " | "))
        if report["ok"]:
            messagebox.showinfo("Kiểm tra kịch bản", msg)
        else:
            messagebox.showwarning("Kiểm tra kịch bản", msg)

    # ------------------------------------------------------------------
    # Multi-Profile Connection & GPU Pool UI Actions
    # ------------------------------------------------------------------
    def _profile_display_label(self, p: ConnectionProfile) -> str:
        return f"{p.id} - {p.name}"

    def _quick_selected_profile_id(self) -> str | None:
        raw = self.var_quick_profile.get().strip()
        if raw:
            return raw.split(" - ", 1)[0].strip()
        return self.selected_profile_id

    def refresh_profiles_ui(self) -> None:
        profiles = self.profile_mgr.list_profiles()
        quick_opts = [self._profile_display_label(p) for p in profiles]
        self.cmb_quick_profile["values"] = quick_opts

        if not self.selected_profile_id or not self.profile_mgr.get_profile(self.selected_profile_id):
            self.selected_profile_id = profiles[0].id if profiles else None

        if self.selected_profile_id:
            sel_p = self.profile_mgr.get_profile(self.selected_profile_id)
            if sel_p:
                self.var_quick_profile.set(self._profile_display_label(sel_p))
                if self._last_synced_profile_id != self.selected_profile_id:
                    self._last_synced_profile_id = self.selected_profile_id
                    self.var_quick_gpu.set(sel_p.gpu_choice)
                    self.var_tab_gpu.set(sel_p.gpu_choice)

        for iid in self.tree_profiles.get_children():
            self.tree_profiles.delete(iid)

        status_map = {
            "offline": "⚪ Offline",
            "connecting": "🟡 Đang mở...",
            "ready": "🟢 Sẵn sàng",
            "busy": "🔵 Đang chạy",
            "stopping": "🟠 Đang tắt...",
            "error": "🔴 Lỗi",
        }
        merged_loras: list[str] = []
        for p in profiles:
            rt = self.profile_mgr.get_runtime(p.id)
            if p.kind == "custom_url":
                auth_txt = "URL trực tiếp"
            elif p.kind == "colab_default":
                auth_txt = "Colab mặc định"
            else:
                ok_auth = self.profile_mgr.is_authenticated(p.id)
                auth_txt = (p.email or "Đã đăng nhập") if ok_auth else "Chưa đăng nhập"

            gpu_real = f"{rt.gpu_name} ({rt.vram_gb}GB)" if rt.gpu_name else "-"
            task_txt = rt.current_task or (rt.last_error[:35] if rt.status == "error" else "-")
            cu_txt = self._format_profile_cu_cell(p, rt)
            self.tree_profiles.insert(
                "",
                tk.END,
                iid=p.id,
                values=(
                    p.id,
                    p.name,
                    auth_txt,
                    cu_txt,
                    p.gpu_choice,
                    status_map.get(rt.status, rt.status),
                    gpu_real,
                    rt.url or p.custom_url or "-",
                    task_txt,
                ),
            )
            if rt.caps and rt.caps.available_loras:
                for ln in rt.caps.available_loras:
                    if ln not in merged_loras:
                        merged_loras.append(ln)

        if self.selected_profile_id and self.tree_profiles.exists(self.selected_profile_id):
            self.tree_profiles.selection_set(self.selected_profile_id)

        if merged_loras:
            lora_opts = ["Không dùng", "Tự động (H3_COMBAT_V3)"]
            for ln in merged_loras:
                if ln not in lora_opts:
                    lora_opts.append(ln)
            self.cmb_action_lora["values"] = lora_opts

        sel_rt = (
            self.profile_mgr.get_runtime(self.selected_profile_id)
            if self.selected_profile_id
            else None
        )
        sel_connecting = bool(sel_rt and sel_rt.status == "connecting")
        self.btn_cancel_gpu.configure(state=tk.NORMAL if sel_connecting else tk.DISABLED)
        self.btn_quick_stop.configure(text="✖ Hủy chờ GPU" if sel_connecting else "⏹ Tắt GPU")

        counts = self.pool.summary_counts()
        active_n = counts["ready"] + counts["busy"]
        if active_n > 0:
            self.var_pool_summary.set(
                f"🟢 {active_n} GPU hoạt động ({counts['ready']} rảnh, {counts['busy']} bận)"
            )
            self.lbl_conn.configure(foreground="#15803d")
        elif counts["connecting"] > 0:
            conn_rts = [
                rt for rt in self.profile_mgr.list_runtimes() if rt.status == "connecting"
            ]
            if len(conn_rts) == 1 and conn_rts[0].current_task:
                self.var_pool_summary.set(f"🟡 {conn_rts[0].profile_id}: {conn_rts[0].current_task}")
            else:
                self.var_pool_summary.set(f"🟡 Đang mở/chờ {counts['connecting']} phiên GPU...")
            self.lbl_conn.configure(foreground="#b45309")
        else:
            self.var_pool_summary.set("⚪ Chưa có GPU kết nối")
            self.lbl_conn.configure(foreground="#4b5563")

        self._update_selected_profile_cu_labels()

    @staticmethod
    def _format_profile_cu_cell(p: ConnectionProfile, rt: ProfileRuntime) -> str:
        if p.kind == "custom_url":
            return "N/A"
        if rt.compute_units is None:
            return "--"
        if rt.usage_rate_hourly is not None and rt.usage_rate_hourly > 0.005:
            return f"{rt.compute_units:.2f} CU ({rt.usage_rate_hourly:.2f}/h)"
        return f"{rt.compute_units:.2f} CU"

    def _update_selected_profile_cu_labels(self) -> None:
        pid = self.selected_profile_id
        if not pid:
            self.var_quick_cu.set("⚡ CU: --")
            self.var_profile_cu_detail.set("⚡ Đơn vị điện toán: chưa chọn profile")
            return
        p = self.profile_mgr.get_profile(pid)
        rt = self.profile_mgr.get_runtime(pid)
        if not p:
            self.var_quick_cu.set("⚡ CU: --")
            self.var_profile_cu_detail.set("⚡ Đơn vị điện toán: --")
            return
        if p.kind == "custom_url":
            self.var_quick_cu.set("⚡ CU: N/A")
            self.var_profile_cu_detail.set(
                f"⚡ {p.id} ({p.name}): Kết nối URL trực tiếp (không dùng đơn vị điện toán Colab)"
            )
            return
        if rt.compute_units is None:
            self.var_quick_cu.set("⚡ CU: --")
            self.var_profile_cu_detail.set(
                f"⚡ {p.id} ({p.name}): Chưa kiểm tra đơn vị điện toán (bấm '⚡ Kiểm tra đơn vị ĐT (CU)')"
            )
            return

        rate = rt.usage_rate_hourly or 0.0
        active_n = rt.active_assignments if rt.active_assignments is not None else 0
        if rate > 0.005:
            self.var_quick_cu.set(f"⚡ {rt.compute_units:.2f} CU ({rate:.2f}/h)")
        else:
            self.var_quick_cu.set(f"⚡ {rt.compute_units:.2f} CU")

        ts_note = f" | Cập nhật: {rt.usage_updated_at}" if rt.usage_updated_at else ""
        self.var_profile_cu_detail.set(
            f"⚡ {p.id} ({p.name}): Còn lại {rt.compute_units:.2f} đơn vị điện toán chưa sử dụng "
            f"| Tốc độ tiêu thụ: {rate:.2f}/giờ | Phiên đang chạy: {active_n}{ts_note}"
        )

    def _refresh_usage_for_profiles_async(
        self, profile_ids: list[str], silent: bool = False
    ) -> None:
        def _worker() -> None:
            checked = 0
            for pid in profile_ids:
                p = self.profile_mgr.get_profile(pid)
                if not p or p.kind == "custom_url" or not self.profile_mgr.is_authenticated(pid):
                    continue
                try:
                    info = self.profile_mgr.fetch_usage(pid)
                    checked += 1
                    self._schedule_refresh_profiles()
                    if not silent and info.get("supported"):
                        cu = info["compute_units"]
                        rate = info.get("usage_rate_hourly") or 0.0
                        act = info.get("active_assignments") or 0
                        self.log(
                            f"[{pid}] Đơn vị điện toán còn lại: {cu:.2f} CU "
                            f"(tiêu thụ {rate:.2f}/giờ, {act} phiên đang chạy)."
                        )
                except Exception as exc:
                    if not silent:
                        self.log(f"[{pid}] Không lấy được đơn vị điện toán: {exc}")
            if not silent and checked == 0:
                self.log("Chưa có profile Colab đã đăng nhập nào để kiểm tra đơn vị điện toán.")

        threading.Thread(target=_worker, daemon=True).start()

    def _on_refresh_usage_all(self, silent: bool = False) -> None:
        pids = [p.id for p in self.profile_mgr.list_profiles()]
        if not silent:
            self.log("Đang kiểm tra số đơn vị điện toán Colab còn lại...")
        self._refresh_usage_for_profiles_async(pids, silent=silent)

    def _schedule_refresh_profiles(self) -> None:
        if threading.current_thread() is threading.main_thread():
            self.refresh_profiles_ui()
        else:
            self.root.after(0, self.refresh_profiles_ui)

    def _on_select_profile(self, _event=None) -> None:
        sel = self.tree_profiles.selection()
        if not sel:
            return
        pid = sel[0]
        self.selected_profile_id = pid
        self._last_synced_profile_id = pid
        p = self.profile_mgr.get_profile(pid)
        if p:
            self.var_quick_profile.set(self._profile_display_label(p))
            self.var_quick_gpu.set(p.gpu_choice)
            self.var_tab_gpu.set(p.gpu_choice)
        rt = self.profile_mgr.get_runtime(pid)
        is_conn = rt.status == "connecting"
        self.btn_cancel_gpu.configure(state=tk.NORMAL if is_conn else tk.DISABLED)
        self.btn_quick_stop.configure(text="✖ Hủy chờ GPU" if is_conn else "⏹ Tắt GPU")
        self._update_selected_profile_cu_labels()

    def _on_quick_profile_selected(self, _event=None) -> None:
        pid = self._quick_selected_profile_id()
        if not pid:
            return
        self.selected_profile_id = pid
        self._last_synced_profile_id = pid
        p = self.profile_mgr.get_profile(pid)
        if p:
            self.var_quick_gpu.set(p.gpu_choice)
            self.var_tab_gpu.set(p.gpu_choice)
            if self.tree_profiles.exists(pid):
                self.tree_profiles.selection_set(pid)
        rt = self.profile_mgr.get_runtime(pid)
        is_conn = rt.status == "connecting"
        self.btn_cancel_gpu.configure(state=tk.NORMAL if is_conn else tk.DISABLED)
        self.btn_quick_stop.configure(text="✖ Hủy chờ GPU" if is_conn else "⏹ Tắt GPU")
        self._update_selected_profile_cu_labels()

    def _on_open_create_profile_dialog(self, edit_profile_id: str | None = None) -> tk.Toplevel:
        existing = self.profile_mgr.get_profile(edit_profile_id) if edit_profile_id else None
        is_edit = existing is not None

        dlg = tk.Toplevel(self.root)
        dlg.title("Sửa Profile" if is_edit else "Tạo Profile kết nối mới")
        dlg.geometry("470x310")
        dlg.transient(self.root)
        dlg.grab_set()

        frm = ttk.Frame(dlg, padding=14)
        frm.pack(fill=tk.BOTH, expand=True)

        ttk.Label(frm, text="Tên hiển thị Profile:").pack(anchor=tk.W)
        var_name = tk.StringVar(value=existing.name if existing else "Tài khoản Colab mới")
        ttk.Entry(frm, textvariable=var_name, width=48).pack(fill=tk.X, pady=(2, 8))

        ttk.Label(frm, text="Loại kết nối:").pack(anchor=tk.W)
        kind_labels = {
            "colab_adc": "Google Colab riêng (OAuth độc lập)",
            "custom_url": "ComfyUI URL trực tiếp (Local / LAN / Tunnel có sẵn)",
            "colab_default": "Google Colab mặc định (colab-cli global)",
        }
        cur_kind_lbl = kind_labels.get(existing.kind if existing else "colab_adc", kind_labels["colab_adc"])
        var_kind = tk.StringVar(value=cur_kind_lbl)
        cmb_kind = ttk.Combobox(
            frm,
            textvariable=var_kind,
            values=[kind_labels["colab_adc"], kind_labels["custom_url"]],
            state="disabled" if is_edit else "readonly",
            width=46,
        )
        cmb_kind.pack(fill=tk.X, pady=(2, 8))

        row_g = ttk.Frame(frm)
        row_g.pack(fill=tk.X, pady=(0, 8))
        ttk.Label(row_g, text="GPU ưu tiên:").pack(side=tk.LEFT)
        var_gpu = tk.StringVar(value=existing.gpu_choice if existing else "AUTO")
        ttk.Combobox(
            row_g, textvariable=var_gpu, values=GPU_TIERS, state="readonly", width=10
        ).pack(side=tk.LEFT, padx=(6, 16))
        ttk.Label(row_g, text="Cổng SSH local:").pack(side=tk.LEFT)
        var_port = tk.StringVar(value=str(existing.preferred_port if existing else 8190))
        ttk.Entry(row_g, textvariable=var_port, width=8).pack(side=tk.LEFT, padx=6)

        ttk.Label(frm, text="Custom URL (chỉ dùng nếu chọn 'ComfyUI URL trực tiếp'):").pack(
            anchor=tk.W
        )
        var_curl = tk.StringVar(value=existing.custom_url if existing else "http://127.0.0.1:8188")
        ttk.Entry(frm, textvariable=var_curl, width=48).pack(fill=tk.X, pady=(2, 12))

        btns = ttk.Frame(frm)
        btns.pack(fill=tk.X)

        def _save() -> None:
            try:
                port_val = int(var_port.get().strip())
            except ValueError:
                messagebox.showerror("Lỗi", "Cổng phải là số nguyên.", parent=dlg)
                return

            kind_val = "colab_adc"
            for k, lbl in kind_labels.items():
                if lbl == var_kind.get():
                    kind_val = k
                    break

            if is_edit and existing:
                self.profile_mgr.update_profile(
                    existing.id,
                    name=var_name.get(),
                    gpu_choice=var_gpu.get(),
                    custom_url=var_curl.get(),
                    preferred_port=port_val,
                )
                self.log(f"Đã cập nhật profile '{existing.id}'.")
            else:
                created = self.profile_mgr.add_profile(
                    name=var_name.get(),
                    kind=kind_val,
                    gpu_choice=var_gpu.get(),
                    custom_url=var_curl.get(),
                    preferred_port=port_val,
                )
                self.selected_profile_id = created.id
                self.log(f"Đã tạo profile mới '{created.id}' ({created.name}).")

            dlg.destroy()
            self.refresh_profiles_ui()

        ttk.Button(btns, text="💾 Lưu Profile", command=_save).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(btns, text="Hủy", command=dlg.destroy).pack(side=tk.RIGHT)
        return dlg

    def _on_open_edit_profile_dialog(self) -> tk.Toplevel | None:
        if not self.selected_profile_id:
            messagebox.showinfo("Thông báo", "Hãy chọn 1 profile trong bảng trước.")
            return None
        return self._on_open_create_profile_dialog(edit_profile_id=self.selected_profile_id)

    def _on_delete_selected_profile(self) -> None:
        if not self.selected_profile_id:
            return
        if self.selected_profile_id == "acc1":
            messagebox.showwarning("Không thể xóa", "Không thể xóa Profile mặc định 'acc1'.")
            return
        p = self.profile_mgr.get_profile(self.selected_profile_id)
        if not p:
            return
        if messagebox.askyesno(
            "Xác nhận xóa Profile",
            f"Bạn có chắc muốn xóa profile '{p.id} - {p.name}' khỏi danh sách?",
        ):
            self.profile_mgr.delete_profile(p.id)
            self.selected_profile_id = "acc1"
            self.refresh_profiles_ui()
            self.log(f"Đã xóa profile '{p.id}'.")

    def _on_open_oauth_dialog(self) -> tk.Toplevel | None:
        pid = self.selected_profile_id
        if not pid:
            messagebox.showinfo("Thông báo", "Hãy chọn 1 profile trước.")
            return None
        p = self.profile_mgr.get_profile(pid)
        if not p:
            return None
        if p.kind != "colab_adc":
            messagebox.showinfo(
                "Thông báo",
                "Chỉ profile loại 'Google Colab riêng (OAuth độc lập)' mới dùng đăng nhập riêng tại đây.\n"
                "(Profile acc1 dùng đăng nhập mặc định từ Setup-FirstTime.bat).",
            )
            return None

        try:
            proc, _cred_path, email_path = self.profile_mgr.start_oauth_login_process(pid)
        except Exception as exc:
            messagebox.showerror("Lỗi khởi tạo đăng nhập", str(exc))
            return None

        dlg = tk.Toplevel(self.root)
        dlg.title(f"Đăng nhập Google cho {p.id} ({p.name})")
        dlg.geometry("660x320")
        dlg.transient(self.root)
        dlg.grab_set()

        frm = ttk.Frame(dlg, padding=12)
        frm.pack(fill=tk.BOTH, expand=True)

        ttk.Label(
            frm,
            text=(
                "1. Mở link xác thực Google bên dưới (nên dùng cửa sổ Ẩn danh hoặc đúng profile Chrome của tài khoản này).\n"
                "2. Đăng nhập & cấp quyền, rồi dán mã Authorization Code vào ô bên dưới."
            ),
            wraplength=630,
        ).pack(anchor=tk.W, pady=(0, 8))

        var_auth_url = tk.StringVar(value="Đang lấy link đăng nhập Google...")
        ttk.Entry(frm, textvariable=var_auth_url, state="readonly", width=82).pack(
            fill=tk.X, pady=(0, 6)
        )

        ubtn = ttk.Frame(frm)
        ubtn.pack(fill=tk.X, pady=(0, 10))
        ttk.Button(
            ubtn,
            text="🌐 Mở link trên trình duyệt",
            command=lambda: webbrowser.open(var_auth_url.get())
            if var_auth_url.get().startswith("http")
            else None,
        ).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(
            ubtn,
            text="📋 Copy link",
            command=lambda: (
                self.root.clipboard_clear(),
                self.root.clipboard_append(var_auth_url.get()),
            ),
        ).pack(side=tk.LEFT)

        ttk.Label(frm, text="Mã xác thực (Authorization Code):").pack(anchor=tk.W)
        var_code = tk.StringVar()
        ttk.Entry(frm, textvariable=var_code, width=82).pack(fill=tk.X, pady=(2, 8))
        var_oauth_st = tk.StringVar(value="Đang chờ link OAuth...")
        ttk.Label(frm, textvariable=var_oauth_st, foreground="#1d4ed8").pack(anchor=tk.W)

        def _cleanup_proc() -> None:
            if proc.poll() is None:
                try:
                    proc.terminate()
                except Exception:
                    pass

        def _close() -> None:
            _cleanup_proc()
            dlg.destroy()

        dlg.protocol("WM_DELETE_WINDOW", _close)

        def _read_stdout() -> None:
            assert proc.stdout is not None
            for line in proc.stdout:
                txt = line.strip()
                if txt.startswith("https://"):
                    self.root.after(
                        0,
                        lambda u=txt: (
                            var_auth_url.set(u),
                            var_oauth_st.set("Đã có link. Hãy mở link, đăng nhập và dán mã vào đây."),
                        ),
                    )
                elif "[OK]" in txt:
                    email = ""
                    if email_path.is_file():
                        email = email_path.read_text(encoding="utf-8", errors="ignore").strip()
                    self.profile_mgr.update_profile(pid, email=email)
                    self.root.after(
                        0,
                        lambda em=email: (
                            self.refresh_profiles_ui(),
                            self.log(f"[{pid}] Đăng nhập Google thành công ({em or 'OK'})."),
                            dlg.destroy(),
                            messagebox.showinfo("Đăng nhập thành công", f"Đã xác thực {pid}: {em or 'OK'}"),
                        ),
                    )
                    return
                elif "[LOI]" in txt:
                    self.root.after(0, lambda m=txt: var_oauth_st.set(m))

        threading.Thread(target=_read_stdout, daemon=True).start()

        def _submit_code() -> None:
            code = var_code.get().strip()
            if not code:
                messagebox.showwarning("Thiếu mã", "Hãy dán mã xác thực từ Google.", parent=dlg)
                return
            if proc.stdin and proc.poll() is None:
                var_oauth_st.set("Đang xác thực mã với Google...")
                proc.stdin.write(code + "\n")
                proc.stdin.flush()

        act = ttk.Frame(frm)
        act.pack(fill=tk.X, pady=(8, 0))
        ttk.Button(act, text="✓ Xác thực", command=_submit_code).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(act, text="Hủy", command=_close).pack(side=tk.RIGHT)
        return dlg

    def _start_profile_worker(self, pid: str, gpu_choice: str) -> None:
        rt = self.profile_mgr.get_runtime(pid)
        if rt.status == "connecting":
            self.log(f"[{pid}] Đang trong quá trình kết nối ({rt.current_task or '...'})...")
            return

        def _worker() -> None:
            try:
                res_rt = self.profile_mgr.start_and_connect(
                    pid,
                    gpu_choice=gpu_choice,
                    on_log=lambda msg: self.log(msg),
                    retry_on_no_gpu=True,
                    retry_interval_sec=10.0,
                    on_status_change=self._schedule_refresh_profiles,
                )
                self.pool.notify_change()
                self._schedule_refresh_profiles()
                self._refresh_usage_for_profiles_async([pid], silent=True)
                if res_rt.connect_attempts > 1:
                    self.notifier.notify_complete(
                        title=f"Đã xin & kết nối GPU thành công ({pid})",
                        details=(
                            f"GPU: {res_rt.gpu_name} ({res_rt.vram_gb} GB)\n"
                            f"URL: {res_rt.url}\n"
                            f"Số lần thử: {res_rt.connect_attempts}"
                        ),
                        project_name=self._project_display_name(),
                        on_log=self.log,
                    )
            except InterruptedError:
                self._schedule_refresh_profiles()
                self.log(f"[{pid}] Đã hủy chờ kết nối GPU theo yêu cầu.")
            except Exception as exc:
                self._schedule_refresh_profiles()
                self.log(f"[{pid}] Lỗi kết nối GPU: {exc}")
                self.notifier.notify_error(
                    title=f"Lỗi kết nối GPU ({pid})",
                    error_msg=str(exc),
                    details=f"Profile: {pid} | GPU chọn: {gpu_choice}",
                    project_name=self._project_display_name(),
                    on_log=self.log,
                )
                self.root.after(
                    0, lambda err=str(exc): messagebox.showerror(f"Lỗi kết nối {pid}", err)
                )

        self.refresh_profiles_ui()
        threading.Thread(target=_worker, daemon=True).start()
        self.root.after(100, self.refresh_profiles_ui)

    def _cancel_profile_connect(self, pid: str) -> None:
        if self.profile_mgr.cancel_connect(pid):
            rt = self.profile_mgr.get_runtime(pid)
            rt.current_task = "Đang hủy chờ GPU..."
            self.log(f"[{pid}] Đã gửi yêu cầu hủy chờ kết nối GPU.")
            self.refresh_profiles_ui()

    def _on_cancel_selected_profile_connect(self) -> None:
        if not self.selected_profile_id:
            return
        self._cancel_profile_connect(self.selected_profile_id)

    def _on_start_selected_profile(self) -> None:
        if not self.selected_profile_id:
            messagebox.showinfo("Thông báo", "Hãy chọn 1 profile trước.")
            return
        self._start_profile_worker(self.selected_profile_id, self.var_tab_gpu.get())

    def _on_quick_start_gpu(self) -> None:
        pid = self._quick_selected_profile_id()
        if not pid:
            messagebox.showinfo("Thông báo", "Hãy chọn 1 profile trước.")
            return
        self._start_profile_worker(pid, self.var_quick_gpu.get())

    def _on_quick_connect_all(self, silent: bool = False) -> None:
        if not self._quick_scan_lock.acquire(blocking=False):
            if not silent:
                self.log("Đang quét kết nối nhanh, vui lòng chờ...")
            return

        def _worker() -> None:
            try:
                ok_count = 0
                for p in self.profile_mgr.list_profiles():
                    rt = self.profile_mgr.get_runtime(p.id)
                    if rt.status in ("ready", "busy"):
                        ok_count += 1
                        continue
                    try:
                        self.profile_mgr.attach_existing(
                            p.id, on_log=lambda msg: self.log(msg)
                        )
                        ok_count += 1
                    except Exception:
                        pass
                self.pool.notify_change()
                self._schedule_refresh_profiles()
                if not silent:
                    if ok_count == 0:
                        self.log("Quét kết nối nhanh: chưa có phiên ComfyUI nào đang chạy sẵn.")
                    else:
                        self.log(f"Quét kết nối nhanh: đã kết nối {ok_count} phiên ComfyUI sẵn sàng.")
            finally:
                self._quick_scan_lock.release()

        threading.Thread(target=_worker, daemon=True).start()

    def _disconnect_profile_async(self, pid: str, stop_gpu: bool) -> None:
        p = self.profile_mgr.get_profile(pid)
        if not p:
            return
        rt = self.profile_mgr.get_runtime(pid)
        if rt.status == "connecting":
            self._cancel_profile_connect(pid)
            return
        if rt.status == "busy":
            messagebox.showwarning(
                "Profile đang bận",
                f"Profile '{pid}' đang chạy tác vụ ({rt.current_task}). Hãy bấm 'Dừng' trước khi tắt GPU.",
            )
            return
        if stop_gpu and p.kind != "custom_url":
            if not messagebox.askyesno(
                "Xác nhận TẮT GPU Colab",
                f"Bạn có chắc muốn ngắt kết nối và TẮT hẳn GPU Colab của '{p.id} - {p.name}'?\n"
                "(Phiên Colab sẽ dừng tính Compute Units.)",
            ):
                return

        def _worker() -> None:
            self.profile_mgr.disconnect(pid, stop_colab_gpu=stop_gpu, on_log=self.log)
            self.pool.notify_change()
            self._schedule_refresh_profiles()
            self._refresh_usage_for_profiles_async([pid], silent=True)

        threading.Thread(target=_worker, daemon=True).start()
        self.root.after(100, self.refresh_profiles_ui)

    def _on_disconnect_selected_profile(self, stop_gpu: bool) -> None:
        if not self.selected_profile_id:
            return
        self._disconnect_profile_async(self.selected_profile_id, stop_gpu=stop_gpu)

    def _on_quick_stop_gpu(self) -> None:
        pid = self._quick_selected_profile_id()
        if not pid:
            return
        rt = self.profile_mgr.get_runtime(pid)
        if rt.status == "connecting":
            self._cancel_profile_connect(pid)
            return
        self._disconnect_profile_async(pid, stop_gpu=True)

    def _on_open_profile_web(self) -> None:
        if not self.selected_profile_id:
            return
        rt = self.profile_mgr.get_runtime(self.selected_profile_id)
        if not rt.url:
            messagebox.showinfo("Thông báo", "Profile này chưa kết nối tới URL ComfyUI nào.")
            return
        webbrowser.open(rt.url)

    # ------------------------------------------------------------------
    # Worker Execution (Render Video / Generate Missing Assets)
    # ------------------------------------------------------------------
    def _on_stop(self) -> None:
        if not self.is_running:
            return
        self.cancel_event.set()
        self.log("Đang gửi lệnh dừng tới tất cả các GPU đang chạy...")
        for rt in self.profile_mgr.list_runtimes():
            if rt.status == "busy" and rt.client is not None:
                threading.Thread(target=rt.client.interrupt, daemon=True).start()

    def _on_run_all(self) -> None:
        if not self.script_data:
            messagebox.showinfo("Thông báo", "Chưa mở file kịch bản JSON.")
            return
        if self.is_running:
            return
        overwrite = self.var_overwrite_done.get()
        indices = []
        for idx, shot in enumerate(self.script_data["shots"]):
            st = self._get_shot_state(shot["id"])
            out_file = st.get("output_file") or ""
            is_done = st.get("status") == "done" and out_file and pathlib.Path(out_file).is_file()
            if overwrite or not is_done:
                indices.append(idx)

        if not indices:
            messagebox.showinfo(
                "Thông báo",
                "Tất cả các cảnh đều đã render xong. Bật 'Render lại cả các cảnh đã xong' nếu muốn chạy lại.",
            )
            return

        assets_map = self.script_data.get("assets") or {}
        proj_id = self._project_id()
        needed_ids = collect_needed_asset_ids(self.script_data, indices)
        auto_asset_ids: list[str] = []
        blocking_missing: list[tuple[str, str, str]] = []

        for aid in needed_ids:
            info = assets_map.get(aid)
            if not info or isinstance(info.get("from_video"), dict):
                continue
            dest_p = resolve_asset_dest_path(aid, info, self.assets_dir, proj_id)
            if dest_p.is_file():
                continue
            src_mode = str(info.get("source_mode") or "auto").strip().lower()
            gp = str(info.get("gen_prompt") or "").strip()
            fname = str(info.get("file") or dest_p.name)
            if src_mode == "local":
                blocking_missing.append((aid, fname, "ảnh chụp thật (local)"))
            elif not gp:
                blocking_missing.append((aid, fname, "thiếu gen_prompt"))
            else:
                auto_asset_ids.append(aid)

        auto_set = set(auto_asset_ids)
        changed = True
        while changed:
            changed = False
            for aid in list(auto_asset_ids):
                if aid not in auto_set:
                    continue
                info = assets_map.get(aid) or {}
                if not info.get("edit_refs_required"):
                    continue
                for er in info.get("edit_refs") or []:
                    cand_id, cand_path = self._parse_edit_ref_spec(
                        er, assets_map=assets_map, project_id=proj_id
                    )
                    if cand_path and cand_path.is_file():
                        continue
                    if cand_id in auto_set:
                        continue
                    auto_set.discard(aid)
                    blocking_missing.append(
                        (
                            aid,
                            str(info.get("file") or f"{aid}.png"),
                            f"chờ ảnh nguồn '{cand_id}'",
                        )
                    )
                    changed = True
                    break
        auto_asset_ids = [aid for aid in auto_asset_ids if aid in auto_set]

        if blocking_missing:
            lines = [f"• {aid} -> {fname} ({reason})" for aid, fname, reason in blocking_missing[:10]]
            if len(blocking_missing) > 10:
                lines.append(f"... và {len(blocking_missing) - 10} ảnh khác.")
            msg = (
                "Một số ảnh đầu vào bắt buộc đang thiếu file nên chưa thể chạy tự động:\n\n"
                + "\n".join(lines)
                + f"\n\nHãy chọn/đặt ảnh vào '{self.assets_dir}' (hoặc chuyển sang AI tự tạo ở Tab 2)."
            )
            self.log("[Chặn Chạy tất cả] " + " | ".join(lines))
            messagebox.showwarning("Thiếu ảnh nguồn bắt buộc", msg)
            return

        self._start_render_worker(indices, force_new_seed=False, auto_asset_ids=auto_asset_ids)

    def _on_run_selected_shot(self) -> None:
        if not self.script_data or self.selected_shot_idx is None:
            messagebox.showinfo("Thông báo", "Hãy chọn 1 cảnh trong Tab 3 trước.")
            return
        if self.is_running:
            return
        self._on_save_shot_edit()
        self._start_render_worker([self.selected_shot_idx], force_new_seed=False)

    def _on_rerender_new_seed(self) -> None:
        if not self.script_data or self.selected_shot_idx is None:
            return
        if self.is_running:
            return
        self.var_shot_seed.set("")
        self._on_save_shot_edit()
        self._start_render_worker([self.selected_shot_idx], force_new_seed=True)

    def _resolve_and_upload_refs(
        self,
        shot: dict[str, Any],
        shot_idx: int,
        client: ComfyClient,
        worker_tag: str = "",
        script_data: dict[str, Any] | None = None,
        render_state: dict[str, dict[str, Any]] | None = None,
        state_lock: threading.RLock | None = None,
        output_dir: pathlib.Path | None = None,
    ) -> list[dict[str, Any]]:
        data = script_data if script_data is not None else self.script_data
        assert data is not None
        project_id = str((data.get("project") or {}).get("id") or "h3_project")
        assets = data["assets"]
        shots = data["shots"]
        shot_ids = {str(s.get("id", "")) for s in shots if s.get("id")}
        eff_state = render_state if render_state is not None else self.render_state
        eff_lock = state_lock if state_lock is not None else self._state_lock
        eff_out_dir = output_dir if output_dir is not None else self._project_output_dir()
        eff_out_dir.mkdir(parents=True, exist_ok=True)
        subfolder = f"h3_batch/{project_id}"
        uploaded: list[dict[str, Any]] = []

        for r_pos, ref_id in enumerate(shot.get("refs") or [], start=1):
            if ref_id == "@PREV_LAST_FRAME":
                if shot_idx == 0:
                    raise RuntimeError(f"{shot['id']}: Không thể dùng @PREV_LAST_FRAME ở cảnh đầu tiên.")
                prev_shot = shots[shot_idx - 1]
                with eff_lock:
                    prev_out = (eff_state.get(prev_shot["id"]) or {}).get("output_file")
                if not prev_out or not pathlib.Path(prev_out).is_file():
                    raise RuntimeError(
                        f"{shot['id']}: Chưa có video của cảnh trước ({prev_shot['id']}) để lấy frame cuối."
                    )
                last_png = eff_out_dir / f"_lastframe_{prev_shot['id']}.png"
                with self._frame_extract_lock:
                    ok, msg = extract_last_frame(pathlib.Path(prev_out), last_png)
                if not ok:
                    raise RuntimeError(msg)
                remote_path = client.upload_image(last_png, subfolder=subfolder)
                uploaded.append(
                    {
                        "ref_id": ref_id,
                        "remote_path": remote_path,
                        "type": "start_frame",
                        "remove_bg": False,
                    }
                )
                continue

            parsed_fr = parse_frame_ref(ref_id)
            if parsed_fr is not None:
                if parsed_fr.get("error"):
                    raise RuntimeError(
                        f"{shot['id']} <Picture {r_pos}> ({ref_id}): {parsed_fr['error']}"
                    )
                digest8 = hashlib.md5(ref_id.encode("utf-8")).hexdigest()[:8]
                dest_png = (
                    eff_out_dir
                    / "_extracted_frames"
                    / f"{shot['id']}_p{r_pos}_{digest8}.png"
                )
                with eff_lock:
                    state_snap = {k: dict(v) for k, v in eff_state.items()}
                saved_png, frame_idx, v_path = self._extract_frame_for_spec(
                    parsed_fr,
                    dest_png,
                    context_label=f"{shot['id']} <Picture {r_pos}>",
                    project_id=project_id,
                    shot_ids=shot_ids,
                    state_snap=state_snap,
                )
                remote_path = client.upload_image(saved_png, subfolder=subfolder)
                uploaded.append(
                    {
                        "ref_id": ref_id,
                        "remote_path": remote_path,
                        "type": "start_frame",
                        "remove_bg": False,
                    }
                )
                self.log(
                    f"{worker_tag}  <Picture {r_pos}> {ref_id} -> frame {frame_idx} ({v_path.name}) -> {remote_path}"
                )
                continue

            info = assets.get(ref_id)
            if not info:
                raise RuntimeError(f"{shot['id']}: Không tìm thấy asset '{ref_id}'.")

            fv = info.get("from_video")
            if isinstance(fv, dict):
                dest_png = (
                    resolve_asset_path(info["file"], self.assets_dir, project_id)
                    if info.get("file")
                    else self._default_extracted_asset_path(ref_id, output_dir=eff_out_dir)
                )
                with eff_lock:
                    state_snap = {k: dict(v) for k, v in eff_state.items()}
                local_path, frame_idx, v_path = self._extract_frame_for_spec(
                    fv,
                    dest_png,
                    context_label=f"{shot['id']} <Picture {r_pos}> ({ref_id})",
                    project_id=project_id,
                    shot_ids=shot_ids,
                    state_snap=state_snap,
                )
                if data is self.script_data:
                    self.root.after(0, self.refresh_assets_tree)
                remote_path = client.upload_image(local_path, subfolder=subfolder)
                uploaded.append(
                    {
                        "ref_id": ref_id,
                        "remote_path": remote_path,
                        "type": info.get("type", "environment"),
                        "remove_bg": bool(info.get("remove_bg", False)),
                    }
                )
                self.log(
                    f"{worker_tag}  <Picture {r_pos}> {ref_id} (frame {frame_idx} từ {v_path.name}) -> {remote_path} "
                    f"({'Tách nền xám' if info.get('remove_bg') else 'Giữ nguyên nền'})"
                )
                continue

            local_path = resolve_asset_path(info.get("file", ""), self.assets_dir, project_id)
            if not local_path.is_file():
                raise FileNotFoundError(
                    f"Thiếu file tham chiếu cho <Picture {r_pos}> ({ref_id}): {local_path}"
                )
            proj_aspect_ratio = str((data.get("project") or {}).get("aspect_ratio") or "9:16")
            crop_ar = proj_aspect_ratio if bool(info.get("crop_to_aspect", False)) else None
            remote_path = _upload_image_compat(
                client, local_path, subfolder=subfolder, target_aspect_ratio=crop_ar
            )
            uploaded.append(
                {
                    "ref_id": ref_id,
                    "remote_path": remote_path,
                    "type": info.get("type", "environment"),
                    "remove_bg": bool(info.get("remove_bg", False)),
                }
            )
            self.log(
                f"{worker_tag}  <Picture {r_pos}> {ref_id} -> {remote_path} "
                f"({'Tách nền xám' if info.get('remove_bg') else 'Giữ nguyên nền'})"
            )
        return uploaded

    def _render_shot_on_worker(
        self,
        script_data: dict[str, Any],
        s_idx: int,
        render_state: dict[str, dict[str, Any]],
        state_lock: threading.RLock,
        output_dir: pathlib.Path,
        settings: RenderSettings,
        force_new_seed: bool,
        rt: ProfileRuntime,
        on_progress: Callable[[int, int, str], None] | None = None,
        save_state_fn: Callable[[], None] | None = None,
        on_running_ui: Callable[[], None] | None = None,
    ) -> pathlib.Path:
        assert rt.client is not None and rt.caps is not None
        client = rt.client
        caps = rt.caps
        shot = script_data["shots"][s_idx]
        sid = shot["id"]
        proj_id = str((script_data.get("project") or {}).get("id") or "h3_project")
        wtag = f"[{rt.profile_id}] "
        client_id = uuid.uuid4().hex
        output_dir.mkdir(parents=True, exist_ok=True)

        with state_lock:
            st = render_state.setdefault(sid, {"status": "pending"})
            st["status"] = "running"
            st["worker_id"] = rt.profile_id
            st.pop("error", None)
        if on_running_ui:
            on_running_ui()

        self.log(f"{wtag}Bắt đầu render {sid}: {shot['title']}")
        uploaded_refs = self._resolve_and_upload_refs(
            shot,
            s_idx,
            client,
            worker_tag=wtag,
            script_data=script_data,
            render_state=render_state,
            state_lock=state_lock,
            output_dir=output_dir,
        )

        uploaded_ref_videos: list[dict[str, Any]] = []
        include_vid_audio = bool(shot.get("ref_video_audio", False))
        for v_idx, v_str in enumerate(shot.get("ref_videos") or [], start=1):
            v_path = resolve_asset_path(v_str, self.assets_dir, proj_id)
            if not v_path.is_file():
                raise FileNotFoundError(
                    f"Thiếu video mẫu <Video {v_idx}> cho {sid}: {v_path}"
                )
            remote_vid = client.upload_video(v_path, prefix=f"h3_refvid_{proj_id}")
            uploaded_ref_videos.append(
                {"remote_file": remote_vid, "include_audio": include_vid_audio}
            )
            self.log(f"{wtag}  <Video {v_idx}> -> {remote_vid}")

        with state_lock:
            seed_override = st.get("seed_override")
        seed_val = None
        if not force_new_seed and seed_override:
            try:
                seed_val = int(seed_override)
            except ValueError:
                seed_val = None
        if seed_val is None:
            seed_val = random.randint(1, 2**48 - 1)

        shot_settings = resolve_shot_render_settings(settings, shot)
        preset_key = str(shot.get("action_preset") or "default").lower()
        if preset_key != "default":
            self.log(
                f"{wtag}  Chế độ riêng: {SHOT_PRESET_LABEL_BY_KEY.get(preset_key, preset_key)}"
            )

        if not caps.available_loras:
            try:
                caps = client.inspect_capabilities(timeout=20.0)
                rt.caps = caps
            except Exception:
                pass

        graph = build_shot_workflow(
            shot=shot,
            project=script_data["project"],
            uploaded_refs=uploaded_refs,
            caps=caps,
            settings=shot_settings,
            seed=seed_val,
            uploaded_ref_videos=uploaded_ref_videos,
        )

        w, h = compute_resolution(
            script_data["project"].get("aspect_ratio", "9:16"),
            shot_settings.megapixels,
        )
        frames = snap_h3_frames(shot["duration"])
        if graph.get("14", {}).get("class_type") == "ManualSigmas":
            mode_label = "Pika Flex 6 bước"
        else:
            sampler_lbl = graph.get("13", {}).get("inputs", {}).get("sampler_name", "euler")
            steps_lbl = graph.get("14", {}).get("inputs", {}).get("steps", 20)
            mode_label = f"{sampler_lbl} {steps_lbl} bước"
        self.log(
            f"{wtag}  Gửi workflow {shot['workflow']} ({w}x{h}, {frames} frames, {mode_label}, seed={seed_val})..."
        )
        prompt_id = client.queue_prompt(graph, client_id=client_id)

        outputs = client.wait_for_prompt(
            prompt_id=prompt_id,
            client_id=client_id,
            on_progress=on_progress,
            cancel_event=self.cancel_event,
        )
        video_out = next(
            (
                o
                for o in outputs
                if str(o.get("filename", "")).lower().endswith(
                    (".mp4", ".webm", ".mkv", ".mov")
                )
            ),
            outputs[0] if outputs else None,
        )
        if not video_out:
            raise RuntimeError(f"ComfyUI không trả về file video cho {sid}.")

        ext = pathlib.Path(video_out["filename"]).suffix or ".mp4"
        dest_video = output_dir / f"{sid}{ext}"
        client.download_file(video_out, dest_video)

        with state_lock:
            st["status"] = "done"
            st["output_file"] = str(dest_video)
            st["last_seed"] = seed_val
            st["worker_id"] = rt.profile_id
            st["updated_at"] = datetime.datetime.now().isoformat(timespec="seconds")
        if save_state_fn:
            save_state_fn()
        else:
            self._save_state()
        return dest_video

    def _start_render_worker(
        self,
        shot_indices: list[int],
        force_new_seed: bool,
        auto_asset_ids: list[str] | None = None,
    ) -> None:
        counts = self.pool.summary_counts()
        if counts["ready"] == 0 and counts["busy"] == 0 and counts["connecting"] == 0:
            messagebox.showwarning(
                "Chưa có kết nối GPU",
                "Chưa có phiên ComfyUI nào đang kết nối.\n"
                "Hãy mở GPU hoặc bấm 'Kết nối nhanh' ở thanh trên hoặc Tab 1 trước khi render.",
            )
            return

        settings = self._current_render_settings()
        self.cancel_event.clear()
        self._set_running_ui(True)

        shots_list = self.script_data["shots"]
        assets_map = self.script_data["assets"]
        batch_shot_ids = {shots_list[i]["id"] for i in shot_indices}
        jobs: list[PoolJob] = []
        for s_idx in shot_indices:
            sh = shots_list[s_idx]
            deps = get_shot_dependencies(sh, s_idx, shots_list, assets_map) & batch_shot_ids
            deps.discard(sh["id"])
            jobs.append(
                PoolJob(
                    job_id=sh["id"],
                    payload=s_idx,
                    depends_on=deps if deps else None,
                )
            )

        pending_assets = list(auto_asset_ids or [])
        total_assets = len(pending_assets)
        total = len(jobs)
        total_work = max(1, total_assets + total)
        done_counter = {"n": 0, "assets_done": 0}
        cnt_lock = threading.Lock()
        script_snapshot = self.script_data
        proj_id = str((script_snapshot.get("project") or {}).get("id") or "h3_project")
        proj_aspect_ratio = str((script_snapshot.get("project") or {}).get("aspect_ratio") or "9:16")
        output_dir = self._project_output_dir()

        def _run_shot_job(job: PoolJob, rt: ProfileRuntime) -> pathlib.Path:
            s_idx = int(job.payload)
            sid = script_snapshot["shots"][s_idx]["id"]

            def _on_prog(val: int, max_v: int, _node: str) -> None:
                if max_v > 0:
                    rt.current_task = f"{sid} ({val}/{max_v})"
                    with cnt_lock:
                        cur_shots = done_counter["n"]
                        cur_assets = done_counter["assets_done"]
                    cur_total = cur_assets + cur_shots
                    self._set_progress(
                        (cur_total / total_work) * 100.0,
                        f"Đang chạy ({cur_shots}/{total} xong) | {rt.profile_id}: {sid} {val}/{max_v}",
                    )

            return self._render_shot_on_worker(
                script_data=script_snapshot,
                s_idx=s_idx,
                render_state=self.render_state,
                state_lock=self._state_lock,
                output_dir=output_dir,
                settings=settings,
                force_new_seed=force_new_seed,
                rt=rt,
                on_progress=_on_prog,
                save_state_fn=self._save_state,
                on_running_ui=lambda: self.root.after(0, self.refresh_shots_tree),
            )

        def _on_done(job: PoolJob, rt: ProfileRuntime, dest_video: pathlib.Path) -> None:
            with cnt_lock:
                done_counter["n"] += 1
                cur_done = done_counter["n"]
                cur_total = done_counter["assets_done"] + cur_done
            self._set_progress((cur_total / total_work) * 100.0, f"Hoàn thành {cur_done}/{total} cảnh")
            self.root.after(0, self.refresh_shots_tree)
            self.root.after(0, self.refresh_assets_tree)
            self.log(f"[OK - {rt.profile_id}] Đã lưu video {job.job_id} -> {dest_video}")

        def _on_requeue(job: PoolJob, rt: ProfileRuntime, exc: Exception) -> None:
            with self._state_lock:
                st = self._get_shot_state(job.job_id)
                st["status"] = "pending"
                st.pop("worker_id", None)
                st.pop("error", None)
            self._save_state()
            self.root.after(0, self.refresh_shots_tree)
            self.log(
                f"[Cảnh báo - {rt.profile_id}] Mất kết nối khi render {job.job_id}: {exc} "
                f"-> Đã tự động đẩy lại cảnh sang GPU khác!"
            )

        def _on_err(job: PoolJob, rt: ProfileRuntime | None, exc: Exception) -> None:
            wname = rt.profile_id if rt else "pool"
            with self._state_lock:
                st = self._get_shot_state(job.job_id)
                st["status"] = "error"
                st["error"] = str(exc)
            self._save_state()
            self.root.after(0, self.refresh_shots_tree)
            self.log(f"[Lỗi - {wname}] {job.job_id}: {exc}")

        def _batch_coordinator() -> None:
            t0 = time.monotonic()
            try:
                if pending_assets:
                    self.log(
                        f"[1-Click] Bước 1/2: Tự động tạo {total_assets} ảnh tham chiếu còn thiếu theo thứ tự phụ thuộc..."
                    )
                    self._set_progress(0.0, f"Bước 1/2: Đang tạo {total_assets} ảnh tham chiếu...")
                    deps_map = build_asset_dependency_map(
                        pending_assets, assets_map, self.assets_dir, proj_id
                    )
                    asset_jobs = [
                        PoolJob(
                            job_id=rid,
                            payload=rid,
                            depends_on=deps_map.get(rid) or None,
                        )
                        for rid in pending_assets
                    ]

                    def _run_auto_asset(job: PoolJob, rt: ProfileRuntime) -> pathlib.Path | None:
                        rid = str(job.payload)
                        ainfo = assets_map[rid]
                        dest_p = resolve_asset_dest_path(rid, ainfo, self.assets_dir, proj_id)
                        return self._generate_asset_on_worker(
                            ref_id=rid,
                            info=ainfo,
                            aspect_ratio=proj_aspect_ratio,
                            project_id=proj_id,
                            assets_map=assets_map,
                            dest_path=dest_p,
                            rt=rt,
                            skip_if_exists=True,
                        )

                    def _on_asset_done(
                        job: PoolJob, rt: ProfileRuntime, dest: pathlib.Path | None
                    ) -> None:
                        with cnt_lock:
                            done_counter["assets_done"] += 1
                            ad = done_counter["assets_done"]
                        self._set_progress(
                            (ad / total_work) * 100.0,
                            f"Bước 1/2: Tạo ảnh {ad}/{total_assets} ({job.job_id})",
                        )
                        if dest is not None:
                            self.log(f"[OK - {rt.profile_id}] Đã lưu ảnh {job.job_id} -> {dest}")
                        self.root.after(0, self.refresh_assets_tree)

                    def _on_asset_err(
                        job: PoolJob, rt: ProfileRuntime | None, exc: Exception
                    ) -> None:
                        wname = rt.profile_id if rt else "pool"
                        self.log(f"[Lỗi tạo ảnh - {wname}] {job.job_id}: {exc}")

                    asset_summary = self.pool.run_batch_parallel(
                        jobs=asset_jobs,
                        run_fn=_run_auto_asset,
                        cancel_event=self.cancel_event,
                        on_job_done=_on_asset_done,
                        on_job_error=_on_asset_err,
                        on_worker_change=self._schedule_refresh_profiles,
                    )
                    if self.cancel_event.is_set():
                        self._mark_running_shots_pending()
                        self._set_progress(0.0, "Đã dừng")
                        self.log("Đã dừng ở bước tạo ảnh tham chiếu.")
                        return
                    if asset_summary["failed"]:
                        elapsed = self._format_elapsed(time.monotonic() - t0)
                        first_err = next(iter(asset_summary["failed"].values()))
                        err_lines = [
                            f"• {aid}: {err}"
                            for aid, err in list(asset_summary["failed"].items())[:5]
                        ]
                        self._set_progress(
                            100.0,
                            f"Lỗi tạo ảnh ({len(asset_summary['failed'])}/{total_assets})",
                        )
                        self.notifier.notify_error(
                            title=f"Lỗi tạo ảnh tham chiếu ({len(asset_summary['failed'])}/{total_assets})",
                            error_msg="\n".join(err_lines),
                            details=f"Thời gian chạy: {elapsed}",
                            project_name=self._project_display_name(),
                            on_log=self.log,
                        )
                        self.root.after(
                            0,
                            lambda err=first_err, n=len(asset_summary["failed"]): messagebox.showwarning(
                                "Lỗi tạo ảnh tham chiếu",
                                f"{n} ảnh bị lỗi nên chưa bắt đầu render video. Lỗi đầu tiên:\n{err}",
                            ),
                        )
                        return
                    self.root.after(0, self.refresh_assets_tree)

                phase_prefix = "Bước 2/2: " if pending_assets else ""
                self._set_progress(
                    (done_counter["assets_done"] / total_work) * 100.0,
                    f"{phase_prefix}Đang điều phối {total} cảnh tới các GPU rảnh...",
                )
                summary = self.pool.run_batch_parallel(
                    jobs=jobs,
                    run_fn=_run_shot_job,
                    cancel_event=self.cancel_event,
                    on_job_done=_on_done,
                    on_job_error=_on_err,
                    on_job_requeue=_on_requeue,
                    on_worker_change=self._schedule_refresh_profiles,
                )
                elapsed = self._format_elapsed(time.monotonic() - t0)
                if self.cancel_event.is_set():
                    self._mark_running_shots_pending()
                    self._set_progress(0.0, "Đã dừng")
                    self.log("Đã dừng hàng đợi render.")
                elif summary["failed"]:
                    self._set_progress(100.0, f"Xong {len(summary['completed'])}/{total} (có lỗi)")
                    first_err = next(iter(summary["failed"].values()))
                    err_lines = [
                        f"• {sid}: {err}"
                        for sid, err in list(summary["failed"].items())[:5]
                    ]
                    if len(summary["failed"]) > 5:
                        err_lines.append(f"... và {len(summary['failed']) - 5} cảnh khác.")
                    self.notifier.notify_error(
                        title=f"Render video gặp lỗi ({len(summary['failed'])}/{total} cảnh)",
                        error_msg="\n".join(err_lines),
                        details=(
                            f"Đã xong: {len(summary['completed'])}/{total} cảnh\n"
                            f"Thời gian chạy: {elapsed}"
                        ),
                        project_name=self._project_display_name(),
                        on_log=self.log,
                    )
                    self.root.after(
                        0,
                        lambda err=first_err, n=len(summary["failed"]): messagebox.showwarning(
                            "Hoàn tất có lỗi", f"{n} cảnh bị lỗi. Lỗi đầu tiên:\n{err}"
                        ),
                    )
                else:
                    self._set_progress(100.0, f"Hoàn thành {total}/{total} cảnh!")
                    self.log("Đã hoàn tất toàn bộ hàng đợi render.")
                    shot_list_str = ", ".join(summary["completed"]) if summary["completed"] else "-"
                    self.notifier.notify_complete(
                        title=f"Hoàn thành render {len(summary['completed'])}/{total} cảnh",
                        details=(
                            f"Danh sách cảnh: {shot_list_str}\n"
                            f"Thời gian chạy: {elapsed}\n"
                            f"Thư mục output: {self._project_output_dir()}"
                        ),
                        project_name=self._project_display_name(),
                        on_log=self.log,
                    )
            except Exception as exc:
                elapsed = self._format_elapsed(time.monotonic() - t0)
                self._mark_running_shots_error(str(exc))
                self._set_progress(0.0, "Gặp lỗi dừng batch")
                self.log(f"[Lỗi Batch Render] {exc}")
                self.notifier.notify_error(
                    title="Dừng Batch Render vì lỗi hệ thống",
                    error_msg=str(exc),
                    details=f"Thời gian chạy: {elapsed}",
                    project_name=self._project_display_name(),
                    on_log=self.log,
                )
                self.root.after(
                    0, lambda err=str(exc): messagebox.showerror("Lỗi Render Video", err)
                )
            finally:
                self._schedule_refresh_profiles()
                self.root.after(0, lambda: self._set_running_ui(False))

        threading.Thread(target=_batch_coordinator, daemon=True).start()

    def _mark_running_shots_pending(self) -> None:
        for st in self.render_state.values():
            if st.get("status") == "running":
                st["status"] = "pending"
        self._save_state()
        self.root.after(0, self.refresh_shots_tree)

    def _mark_running_shots_error(self, err: str) -> None:
        for st in self.render_state.values():
            if st.get("status") == "running":
                st["status"] = "error"
                st["error"] = err
        self._save_state()
        self.root.after(0, self.refresh_shots_tree)

    def _on_generate_selected_asset(self) -> None:
        if not self.script_data or not self.selected_asset_id:
            return
        self._on_save_asset_edit()
        self._start_asset_gen_worker([self.selected_asset_id])

    def _parse_edit_ref_spec(
        self,
        spec: str,
        assets_map: dict[str, dict[str, Any]] | None = None,
        project_id: str | None = None,
    ) -> tuple[str, pathlib.Path | None]:
        """Resolve an edit_refs entry ('ASSET_ID (file)', 'ASSET_ID', or path) to (stored_id, local_path)."""
        raw = str(spec or "").strip()
        if not raw:
            return "", None
        assets = assets_map if assets_map is not None else ((self.script_data or {}).get("assets") or {})
        pid = project_id if project_id is not None else self._project_id()

        cand_id = raw.split(" (", 1)[0].strip() if " (" in raw else raw
        if cand_id in assets:
            p = resolve_asset_path(assets[cand_id].get("file", ""), self.assets_dir, pid)
            return cand_id, p

        p = pathlib.Path(raw)
        if not p.is_absolute():
            p = resolve_asset_path(raw, self.assets_dir, pid)
        return raw, p

    def _on_open_edit_image_dialog(self) -> tk.Toplevel | None:
        if not self.script_data or not self.selected_asset_id:
            messagebox.showinfo("Thông báo", "Hãy chọn 1 asset trong danh sách bên trái trước.")
            return None
        if self.is_running:
            messagebox.showinfo("Thông báo", "Đang có tiến trình chạy, vui lòng đợi xong.")
            return None

        self._on_save_asset_edit()
        ref_id = self.selected_asset_id
        info = self.script_data["assets"][ref_id]
        pid = self._project_id()
        assets = self.script_data["assets"]

        asset_choices: list[str] = []
        for aid, ainfo in assets.items():
            if aid == ref_id:
                continue
            afile = ainfo.get("file", "")
            ap = resolve_asset_path(afile, self.assets_dir, pid)
            tag = "✓" if ap.is_file() else "✗"
            asset_choices.append(f"{aid} ({afile}) [{tag}]")

        dlg = tk.Toplevel(self.root)
        dlg.title(f"Tạo ảnh bằng Edit Image — {ref_id}")
        dlg.geometry("740x620")
        dlg.minsize(640, 520)
        dlg.transient(self.root)
        dlg.grab_set()

        body = ttk.Frame(dlg, padding=12)
        body.pack(fill=tk.BOTH, expand=True)

        ttk.Label(
            body,
            text=(
                f"Đích xuất: {ref_id} -> {info.get('file') or (ref_id + '.png')}\n"
                "Chọn ảnh nguồn (<Picture 1> bắt buộc, ví dụ ảnh nhân vật gốc để giữ khuôn mặt) "
                "và nhập lệnh chỉnh sửa (ví dụ đổi trang phục)."
            ),
            wraplength=700,
            foreground="#1f2937",
        ).pack(anchor=tk.W, pady=(0, 10))

        refs_frame = ttk.LabelFrame(body, text="Ảnh nguồn tham chiếu", padding=8)
        refs_frame.pack(fill=tk.X, pady=(0, 10))

        saved_refs = list(info.get("edit_refs") or [])
        slot_vars: list[tk.StringVar] = []
        slot_status_lbls: list[ttk.Label] = []

        def _refresh_slot_status(slot_idx: int) -> None:
            val = slot_vars[slot_idx].get().strip()
            if not val:
                slot_status_lbls[slot_idx].configure(text="Trống", foreground="#6b7280")
                return
            _, resolved = self._parse_edit_ref_spec(val)
            if resolved and resolved.is_file():
                slot_status_lbls[slot_idx].configure(text="✓ Có file", foreground="#15803d")
            else:
                slot_status_lbls[slot_idx].configure(text="✗ Thiếu file", foreground="#dc2626")

        def _browse_slot(slot_idx: int) -> None:
            chosen = filedialog.askopenfilename(
                parent=dlg,
                title=f"Chọn ảnh nguồn cho <Picture {slot_idx + 1}>",
                filetypes=[("Image files", "*.png *.jpg *.jpeg *.webp *.bmp"), ("All files", "*.*")],
            )
            if chosen:
                slot_vars[slot_idx].set(chosen)
                _refresh_slot_status(slot_idx)

        def _clear_slot(slot_idx: int) -> None:
            slot_vars[slot_idx].set("")
            _refresh_slot_status(slot_idx)

        for idx in range(3):
            row = ttk.Frame(refs_frame)
            row.pack(fill=tk.X, pady=3)
            label_txt = f"<Picture {idx + 1}>" + (" (*)" if idx == 0 else " (tùy chọn)")
            ttk.Label(row, text=label_txt, width=18).pack(side=tk.LEFT)

            initial_val = ""
            if idx < len(saved_refs):
                s_ref = saved_refs[idx]
                if s_ref in assets:
                    afile = assets[s_ref].get("file", "")
                    ap = resolve_asset_path(afile, self.assets_dir, pid)
                    initial_val = f"{s_ref} ({afile}) [{'✓' if ap.is_file() else '✗'}]"
                else:
                    initial_val = s_ref

            var = tk.StringVar(value=initial_val)
            slot_vars.append(var)

            cmb = ttk.Combobox(row, textvariable=var, values=asset_choices, width=44)
            cmb.pack(side=tk.LEFT, padx=4, fill=tk.X, expand=True)
            cmb.bind("<<ComboboxSelected>>", lambda _e, i=idx: _refresh_slot_status(i))
            var.trace_add("write", lambda *_a, i=idx: _refresh_slot_status(i))

            ttk.Button(row, text="Chọn file...", command=lambda i=idx: _browse_slot(i)).pack(
                side=tk.LEFT, padx=2
            )
            ttk.Button(row, text="Xóa", width=5, command=lambda i=idx: _clear_slot(i)).pack(
                side=tk.LEFT, padx=2
            )
            st_lbl = ttk.Label(row, text="Trống", width=11)
            st_lbl.pack(side=tk.LEFT, padx=(4, 0))
            slot_status_lbls.append(st_lbl)
            _refresh_slot_status(idx)

        prompt_hdr = ttk.Frame(body)
        prompt_hdr.pack(fill=tk.X, pady=(0, 4))
        ttk.Label(
            prompt_hdr,
            text="Prompt chỉnh sửa (nhắc <Picture 1>, <Picture 2>... theo đúng slot ở trên):",
        ).pack(side=tk.LEFT)

        txt_edit_prompt = scrolledtext.ScrolledText(
            body, height=10, wrap=tk.WORD, font=("Segoe UI", 9)
        )
        txt_edit_prompt.pack(fill=tk.BOTH, expand=True, pady=(0, 8))
        if info.get("gen_prompt"):
            txt_edit_prompt.insert("1.0", str(info["gen_prompt"]))

        def _insert_outfit_template() -> None:
            cur = txt_edit_prompt.get("1.0", tk.END).strip()
            prefix = (
                "Keep the exact face, identity, age, and hair of the person in <Picture 1>. "
                "Change their outfit to "
            )
            if "<Picture 1>" not in cur:
                txt_edit_prompt.delete("1.0", tk.END)
                txt_edit_prompt.insert("1.0", prefix + cur)

        ttk.Button(
            prompt_hdr, text="+ Chèn mẫu đổi trang phục", command=_insert_outfit_template
        ).pack(side=tk.RIGHT)

        opt_row = ttk.Frame(body)
        opt_row.pack(fill=tk.X, pady=(0, 10))
        ttk.Label(opt_row, text="Kích thước xuất:").pack(side=tk.LEFT)
        var_size_mode = tk.StringVar(value="match_source")
        cmb_size = ttk.Combobox(
            opt_row,
            textvariable=var_size_mode,
            values=("match_source", "project_ratio"),
            state="readonly",
            width=16,
        )
        cmb_size.pack(side=tk.LEFT, padx=(4, 10))
        ttk.Label(
            opt_row,
            text="(match_source = giữ tỷ lệ <Picture 1> | project_ratio = theo tỷ lệ dự án 4MP)",
            foreground="#4b5563",
        ).pack(side=tk.LEFT)

        opt_row2 = ttk.Frame(body)
        opt_row2.pack(fill=tk.X, pady=(0, 10))
        ttk.Label(opt_row2, text="Seed (trống = ngẫu nhiên):").pack(side=tk.LEFT)
        var_edit_seed = tk.StringVar(value="")
        ttk.Entry(opt_row2, textvariable=var_edit_seed, width=18).pack(side=tk.LEFT, padx=(4, 16))
        var_save_meta = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            opt_row2,
            text="Lưu prompt & ảnh nguồn (edit_refs) vào asset trong kịch bản",
            variable=var_save_meta,
        ).pack(side=tk.LEFT)

        btn_row = ttk.Frame(body)
        btn_row.pack(fill=tk.X)

        def _submit() -> None:
            source_paths: list[pathlib.Path] = []
            stored_refs: list[str] = []
            for idx, v in enumerate(slot_vars):
                raw = v.get().strip()
                if not raw:
                    if idx == 0:
                        messagebox.showwarning(
                            "Thiếu ảnh nguồn",
                            "Vui lòng chọn ít nhất ảnh nguồn <Picture 1>.",
                            parent=dlg,
                        )
                        return
                    continue
                stored_id, resolved = self._parse_edit_ref_spec(raw)
                if not resolved or not resolved.is_file():
                    messagebox.showerror(
                        "Không tìm thấy file",
                        f"Ảnh nguồn <Picture {idx + 1}> không tồn tại:\n{resolved or raw}",
                        parent=dlg,
                    )
                    return
                source_paths.append(resolved)
                stored_refs.append(stored_id)

            prompt_text = txt_edit_prompt.get("1.0", tk.END).strip()
            if not prompt_text:
                messagebox.showwarning(
                    "Thiếu prompt", "Vui lòng nhập prompt mô tả chỉnh sửa.", parent=dlg
                )
                return

            seed_val: int | None = None
            seed_raw = var_edit_seed.get().strip()
            if seed_raw:
                try:
                    seed_val = int(seed_raw)
                except ValueError:
                    messagebox.showerror("Seed không hợp lệ", "Seed phải là số nguyên.", parent=dlg)
                    return

            if var_save_meta.get():
                info["gen_prompt"] = prompt_text
                info["edit_refs"] = stored_refs
                self.txt_asset_gen_prompt.delete("1.0", tk.END)
                self.txt_asset_gen_prompt.insert("1.0", prompt_text)
                self.refresh_assets_tree()

            use_proj_ratio = var_size_mode.get() == "project_ratio"
            dlg.destroy()
            self._start_asset_edit_worker(
                ref_id=ref_id,
                source_paths=source_paths,
                prompt_text=prompt_text,
                use_project_ratio=use_proj_ratio,
                seed_override=seed_val,
            )

        ttk.Button(
            btn_row,
            text="▶ Bắt đầu tạo ảnh (Edit Image)",
            command=_submit,
        ).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(btn_row, text="Hủy", command=dlg.destroy).pack(side=tk.RIGHT)
        return dlg

    def _start_asset_edit_worker(
        self,
        ref_id: str,
        source_paths: list[pathlib.Path],
        prompt_text: str,
        use_project_ratio: bool,
        seed_override: int | None,
    ) -> None:
        if self.is_running:
            return
        self.cancel_event.clear()
        self._set_running_ui(True)

        def _worker() -> None:
            rt: ProfileRuntime | None = None
            try:
                rt = self.pool.acquire_idle_worker(
                    preferred_profile_id=self._quick_selected_profile_id(),
                    timeout=0.0,
                    cancel_event=self.cancel_event,
                    task_label=f"EditImage {ref_id}",
                )
                self._schedule_refresh_profiles()
                assert rt.client is not None and rt.caps is not None
                client, caps = rt.client, rt.caps
                client_id = uuid.uuid4().hex
                info = self.script_data["assets"][ref_id]
                proj_ar = self.script_data["project"].get("aspect_ratio", "9:16")
                aspect_ratio = proj_ar if use_project_ratio else None
                crop_ar = (
                    proj_ar
                    if (use_project_ratio or bool(info.get("crop_to_aspect", False)))
                    else None
                )
                subfolder = f"h3_edit_refs/{self._project_id()}"

                self.log(
                    f"[{rt.profile_id}] Đang tạo ảnh '{ref_id}' bằng MiniMax H3 Image Edit ({len(source_paths)} ảnh nguồn)..."
                )
                self._set_progress(10.0, f"Upload ảnh nguồn cho {ref_id}...")
                uploaded_paths: list[str] = []
                for idx, p in enumerate(source_paths, start=1):
                    if self.cancel_event.is_set():
                        raise InterruptedError("Đã dừng.")
                    rp = _upload_image_compat(
                        client, p, subfolder=subfolder, target_aspect_ratio=crop_ar
                    )
                    uploaded_paths.append(rp)
                    self.log(f"[{rt.profile_id}]   <Picture {idx}> -> {rp}")

                seed = seed_override if seed_override is not None else random.randint(1, 2**48 - 1)
                graph = build_image_edit_workflow(
                    prompt_text=prompt_text,
                    uploaded_image_paths=uploaded_paths,
                    caps=caps,
                    filename_prefix=f"h3_assets/{ref_id}_edit",
                    seed=seed,
                    aspect_ratio=aspect_ratio,
                    megapixels=4.0,
                )

                self._set_progress(35.0, f"[{rt.profile_id}] Đang chạy Edit Image cho {ref_id}...")
                pid = client.queue_prompt(graph, client_id=client_id)

                def _on_prog(val: int, max_v: int, node: str) -> None:
                    if max_v > 0:
                        self._set_progress(
                            35.0 + (val / max_v) * 60.0,
                            f"[{rt.profile_id}] Edit Image {ref_id}: bước {val}/{max_v}",
                        )

                outputs = client.wait_for_prompt(
                    prompt_id=pid,
                    client_id=client_id,
                    on_progress=_on_prog,
                    cancel_event=self.cancel_event,
                )
                img_out = outputs[0] if outputs else None
                if not img_out:
                    raise RuntimeError(f"Không nhận được ảnh cho {ref_id}.")

                dest = resolve_asset_dest_path(ref_id, info, self.assets_dir, self._project_id())
                client.download_file(img_out, dest)
                self.log(f"[OK - {rt.profile_id}] Đã lưu ảnh Edit Image -> {dest}")
                self._set_progress(100.0, f"Hoàn tất Edit Image: {ref_id}")
                self.notifier.notify_complete(
                    title=f"Edit Image xong: {ref_id}",
                    details=f"GPU: {rt.profile_id}\nFile: {dest}",
                    project_name=self._project_display_name(),
                    on_log=self.log,
                )

                self.root.after(0, self.refresh_assets_tree)
                if self.selected_asset_id:
                    self.root.after(0, lambda: self._show_asset_details(self.selected_asset_id))
                if self.selected_shot_idx is not None:
                    self.root.after(0, lambda: self._show_shot_details(self.selected_shot_idx))
            except InterruptedError as exc:
                self.log(f"[Đã dừng] {exc}")
                self._set_progress(0.0, "Đã dừng")
            except Exception as exc:
                self.log(f"[Lỗi Edit Image] {exc}")
                self._set_progress(0.0, "Gặp lỗi")
                self.notifier.notify_error(
                    title=f"Lỗi Edit Image: {ref_id}",
                    error_msg=str(exc),
                    project_name=self._project_display_name(),
                    on_log=self.log,
                )
                self.root.after(0, lambda err=str(exc): messagebox.showerror("Lỗi Edit Image", err))
            finally:
                if rt is not None:
                    self.pool.release_worker(rt.profile_id, new_status="ready")
                    self._schedule_refresh_profiles()
                self.root.after(0, lambda: self._set_running_ui(False))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_generate_all_missing_assets(self) -> None:
        if not self.script_data:
            return
        pid = self._project_id()
        assets_map = self.script_data["assets"]
        needed_asmr_ids: set[str] | None = None
        if self.script_data.get("template") == "asmr_cut_half":
            all_shot_idx = list(range(len(self.script_data.get("shots") or [])))
            needed_asmr_ids = set(collect_needed_asset_ids(self.script_data, all_shot_idx))
        skipped_local: list[str] = []
        candidates: list[str] = []
        for ref_id, info in assets_map.items():
            if needed_asmr_ids is not None and ref_id not in needed_asmr_ids:
                continue
            if isinstance(info.get("from_video"), dict):
                continue
            p = resolve_asset_path(info.get("file", ""), self.assets_dir, pid)
            if p.is_file():
                continue
            if str(info.get("source_mode") or "auto").strip().lower() == "local":
                skipped_local.append(ref_id)
                continue
            if info.get("gen_prompt"):
                candidates.append(ref_id)

        cand_set = set(candidates)
        blocked_local: list[str] = []
        changed = True
        while changed:
            changed = False
            for ref_id in list(candidates):
                if ref_id not in cand_set:
                    continue
                info = assets_map.get(ref_id) or {}
                if not info.get("edit_refs_required"):
                    continue
                for er in info.get("edit_refs") or []:
                    cand_id, ep = self._parse_edit_ref_spec(er, assets_map=assets_map, project_id=pid)
                    if (ep and ep.is_file()) or cand_id in cand_set:
                        continue
                    cand_set.discard(ref_id)
                    blocked_local.append(f"{ref_id} (chờ {cand_id})")
                    changed = True
                    break

        targets = [rid for rid in candidates if rid in cand_set]
        if skipped_local:
            self.log(
                f"[Bỏ qua ảnh thật local] Không tự tạo T2I cho: {', '.join(skipped_local)}"
            )
        if blocked_local:
            self.log(
                f"[Chờ ảnh nguồn] Chưa thể Edit Image cho: {', '.join(blocked_local)}"
            )

        if not targets:
            extra = ""
            if skipped_local or blocked_local:
                parts = []
                if skipped_local:
                    parts.append(f"• Ảnh chụp thật đang thiếu file: {', '.join(skipped_local)}")
                if blocked_local:
                    parts.append(f"• Ảnh Edit bị chặn do thiếu ảnh gốc: {', '.join(blocked_local)}")
                extra = "\n\n" + "\n".join(parts)
            messagebox.showinfo(
                "Thông báo",
                "Không có asset AI tự tạo nào bị thiếu file mà đủ điều kiện chạy." + extra,
            )
            return
        self._start_asset_gen_worker(targets)

    def _generate_asset_on_worker(
        self,
        ref_id: str,
        info: dict[str, Any],
        aspect_ratio: str,
        project_id: str,
        assets_map: dict[str, dict[str, Any]],
        dest_path: pathlib.Path,
        rt: ProfileRuntime,
        skip_if_exists: bool = False,
    ) -> pathlib.Path | None:
        if skip_if_exists and dest_path.is_file():
            self.log(f"[{rt.profile_id}] [Bỏ qua] {ref_id} đã có sẵn file -> {dest_path}")
            return dest_path

        source_mode = str(info.get("source_mode") or "auto").strip().lower()
        if source_mode == "local":
            if dest_path.is_file():
                self.log(f"[{rt.profile_id}] [Ảnh thật] Dùng ảnh có sẵn cho {ref_id} -> {dest_path}")
                return dest_path
            raise FileNotFoundError(
                f"Thiếu ảnh chụp thật (source_mode=local) cho {ref_id}: {dest_path}. "
                "Hãy chọn ảnh thật ở Tab 2 hoặc chép vào thư mục assets\\."
            )

        assert rt.client is not None and rt.caps is not None
        client, caps = rt.client, rt.caps
        gp = str(info.get("gen_prompt", "")).strip()
        if not gp:
            self.log(f"[{rt.profile_id}] [Bỏ qua] {ref_id} không có gen_prompt.")
            return None

        edit_refs = list(info.get("edit_refs") or [])
        resolved_edit_paths: list[pathlib.Path] = []
        missing_edit_specs: list[str] = []
        for er in edit_refs:
            _, ep = self._parse_edit_ref_spec(er, assets_map=assets_map, project_id=project_id)
            if ep and ep.is_file():
                resolved_edit_paths.append(ep)
            else:
                missing_edit_specs.append(str(er))

        if edit_refs and missing_edit_specs and bool(info.get("edit_refs_required")):
            raise FileNotFoundError(
                f"{ref_id}: Thiếu ảnh nguồn <Picture 1> ({', '.join(missing_edit_specs)}) "
                "để chạy Edit Image. Hãy chuẩn bị ảnh First Frame trước."
            )

        seed = random.randint(1, 2**48 - 1)
        client_id = uuid.uuid4().hex
        if edit_refs and len(resolved_edit_paths) == len(edit_refs):
            self.log(
                f"[{rt.profile_id}] Đang tạo ảnh '{ref_id}' bằng MiniMax H3 Image Edit..."
            )
            sub = f"h3_edit_refs/{project_id}"
            crop_ar = aspect_ratio if bool(info.get("crop_to_aspect", False)) else None
            uploaded_paths = [
                _upload_image_compat(client, ep, subfolder=sub, target_aspect_ratio=crop_ar)
                for ep in resolved_edit_paths
            ]
            graph = build_image_edit_workflow(
                prompt_text=gp,
                uploaded_image_paths=uploaded_paths,
                caps=caps,
                filename_prefix=f"h3_assets/{ref_id}_edit",
                seed=seed,
                aspect_ratio=None,
                megapixels=4.0,
            )
        else:
            if edit_refs and missing_edit_specs:
                self.log(
                    f"[{rt.profile_id}] [Cảnh báo] {ref_id} thiếu ảnh nguồn edit_refs ({', '.join(missing_edit_specs)}), chuyển sang tạo T2I."
                )
            self.log(
                f"[{rt.profile_id}] Đang tạo ảnh '{ref_id}' bằng MiniMax H3 Image (T2I)..."
            )
            graph = build_image_t2i_workflow(
                prompt_text=gp,
                aspect_ratio=aspect_ratio,
                caps=caps,
                filename_prefix=f"h3_assets/{ref_id}",
                seed=seed,
                megapixels=4.0,
            )

        pid = client.queue_prompt(graph, client_id=client_id)
        outputs = client.wait_for_prompt(
            prompt_id=pid,
            client_id=client_id,
            cancel_event=self.cancel_event,
        )
        img_out = outputs[0] if outputs else None
        if not img_out:
            raise RuntimeError(f"Không nhận được ảnh cho {ref_id}.")

        dest_path.parent.mkdir(parents=True, exist_ok=True)
        client.download_file(img_out, dest_path)
        return dest_path

    def _start_asset_gen_worker(self, ref_ids: list[str]) -> None:
        if self.is_running:
            return
        counts = self.pool.summary_counts()
        if counts["ready"] == 0 and counts["busy"] == 0 and counts["connecting"] == 0:
            messagebox.showwarning(
                "Chưa có kết nối GPU",
                "Chưa có phiên ComfyUI nào đang kết nối.\nHãy mở GPU hoặc bấm 'Kết nối nhanh' ở Tab 1 trước.",
            )
            return

        self.cancel_event.clear()
        self._set_running_ui(True)
        script_snapshot = self.script_data
        assert script_snapshot is not None
        project_id = str((script_snapshot.get("project") or {}).get("id") or "h3_project")
        aspect_ratio = script_snapshot["project"].get("aspect_ratio", "9:16")
        assets_map = script_snapshot["assets"]
        deps_map = build_asset_dependency_map(ref_ids, assets_map, self.assets_dir, project_id)
        jobs = [
            PoolJob(
                job_id=rid,
                payload=rid,
                depends_on=deps_map.get(rid) or None,
            )
            for rid in ref_ids
        ]
        total = len(jobs)
        done_cnt = {"n": 0}
        cnt_lock = threading.Lock()

        def _run_asset_job(job: PoolJob, rt: ProfileRuntime) -> pathlib.Path | None:
            ref_id = str(job.payload)
            info = assets_map[ref_id]
            dest = resolve_asset_dest_path(ref_id, info, self.assets_dir, project_id)
            return self._generate_asset_on_worker(
                ref_id=ref_id,
                info=info,
                aspect_ratio=aspect_ratio,
                project_id=project_id,
                assets_map=assets_map,
                dest_path=dest,
                rt=rt,
                skip_if_exists=False,
            )

        def _on_done(job: PoolJob, rt: ProfileRuntime, dest: pathlib.Path | None) -> None:
            with cnt_lock:
                done_cnt["n"] += 1
                cur = done_cnt["n"]
            self._set_progress((cur / total) * 100.0, f"Tạo ảnh {cur}/{total}")
            if dest is not None:
                self.log(f"[OK - {rt.profile_id}] Đã lưu ảnh {job.job_id} -> {dest}")
            self.root.after(0, self.refresh_assets_tree)

        def _on_err(job: PoolJob, rt: ProfileRuntime | None, exc: Exception) -> None:
            wname = rt.profile_id if rt else "pool"
            self.log(f"[Lỗi tạo ảnh - {wname}] {job.job_id}: {exc}")

        def _coordinator() -> None:
            try:
                self._set_progress(0.0, f"Đang tạo {total} ảnh...")
                summary = self.pool.run_batch_parallel(
                    jobs=jobs,
                    run_fn=_run_asset_job,
                    cancel_event=self.cancel_event,
                    on_job_done=_on_done,
                    on_job_error=_on_err,
                    on_worker_change=self._schedule_refresh_profiles,
                )
                if summary["failed"] and not self.cancel_event.is_set():
                    first_err = next(iter(summary["failed"].values()))
                    err_lines = [
                        f"• {aid}: {err}"
                        for aid, err in list(summary["failed"].items())[:5]
                    ]
                    self.notifier.notify_error(
                        title=f"Lỗi tạo ảnh tham chiếu ({len(summary['failed'])}/{total})",
                        error_msg="\n".join(err_lines),
                        details=f"Đã xong: {len(summary['completed'])}/{total} ảnh",
                        project_name=self._project_display_name(),
                        on_log=self.log,
                    )
                    self.root.after(
                        0, lambda err=first_err: messagebox.showerror("Lỗi tạo ảnh", err)
                    )
                elif not self.cancel_event.is_set():
                    self._set_progress(100.0, "Tạo ảnh hoàn tất!")
                    self.notifier.notify_complete(
                        title=f"Tạo xong {len(summary['completed'])}/{total} ảnh tham chiếu",
                        details=f"Assets: {', '.join(summary['completed']) if summary['completed'] else '-'}",
                        project_name=self._project_display_name(),
                        on_log=self.log,
                    )
                if self.selected_asset_id:
                    self.root.after(0, lambda: self._show_asset_details(self.selected_asset_id))
                if self.selected_shot_idx is not None:
                    self.root.after(0, lambda: self._show_shot_details(self.selected_shot_idx))
            except Exception as exc:
                self.log(f"[Lỗi tạo ảnh] {exc}")
                self._set_progress(0.0, "Gặp lỗi")
                self.notifier.notify_error(
                    title="Dừng tạo ảnh tham chiếu vì lỗi",
                    error_msg=str(exc),
                    project_name=self._project_display_name(),
                    on_log=self.log,
                )
                self.root.after(0, lambda err=str(exc): messagebox.showerror("Lỗi tạo ảnh", err))
            finally:
                self._schedule_refresh_profiles()
                self.root.after(0, lambda: self._set_running_ui(False))

        threading.Thread(target=_coordinator, daemon=True).start()

    # ------------------------------------------------------------------
    # Post-processing & VietSub Tab 5 Actions
    # ------------------------------------------------------------------
    def _default_post_output_path(self) -> pathlib.Path:
        pid = self._project_id()
        has_overlay = bool(self.var_post_burn_sub.get() or self.var_post_show_item_title.get())
        suffix = "_vietsub_full.mp4" if has_overlay else "_merged.mp4"
        return self._project_output_dir() / f"{pid}{suffix}"

    def _current_subtitle_style(self) -> SubtitleStyle:
        try:
            fsize = max(14, min(96, int(float(self.var_post_font_size.get()))))
        except ValueError:
            fsize = 34
        try:
            outline = max(0, min(12, int(float(self.var_post_outline.get()))))
        except ValueError:
            outline = 3
        try:
            margin_v = max(10, min(400, int(float(self.var_post_margin_v.get()))))
        except ValueError:
            margin_v = 110

        return SubtitleStyle(
            font_name=self.var_post_font.get() or "Segoe UI Bold",
            font_size=fsize,
            text_color=SUBTITLE_COLOR_PRESETS.get(self.var_post_color.get(), "#FFFFFF"),
            outline_color="#000000",
            outline_width=outline,
            bg_box=bool(self.var_post_bg_box.get()),
            bg_opacity=0.55,
            position=SUBTITLE_POSITION_PRESETS.get(self.var_post_position.get(), "bottom"),
            margin_v=margin_v,
        )

    def _current_post_crf(self) -> int:
        raw = str(self.var_post_crf.get() or "18").strip().split()[0]
        try:
            return max(12, min(32, int(raw)))
        except ValueError:
            return 18

    def _resolve_shot_output_file(self, shot_id: str) -> pathlib.Path:
        st = self._get_shot_state(shot_id)
        out_f = st.get("output_file")
        if out_f and pathlib.Path(out_f).is_file():
            return pathlib.Path(out_f)
        candidate = self._project_output_dir() / f"{shot_id}.mp4"
        if candidate.is_file():
            return candidate
        return pathlib.Path(out_f) if out_f else candidate

    def refresh_postprocess_tab(self, preserve_custom: bool = True) -> None:
        if not self.script_data:
            return

        shot_by_id = {sh["id"]: sh for sh in self.script_data.get("shots") or []}
        choice_hook = str((self.script_data.get("project") or {}).get("choice_hook") or "").strip()
        if preserve_custom and self._post_clips:
            updated: list[ClipSpec] = []
            seen_ids: set[str] = set()
            for clip in self._post_clips:
                if clip.clip_id in shot_by_id:
                    sh = shot_by_id[clip.clip_id]
                    updated.append(
                        ClipSpec(
                            clip_id=clip.clip_id,
                            title=sh.get("title", clip.title),
                            video_path=self._resolve_shot_output_file(clip.clip_id),
                            subs=list(sh.get("subs") or []),
                            nominal_duration=float(sh.get("duration", 0)),
                            include=clip.include,
                            header_text=choice_hook,
                        )
                    )
                    seen_ids.add(clip.clip_id)
                elif clip.video_path.is_file():
                    updated.append(clip)
            for sh in self.script_data.get("shots") or []:
                sid = sh["id"]
                if sid not in seen_ids:
                    updated.append(
                        ClipSpec(
                            clip_id=sid,
                            title=sh.get("title", sid),
                            video_path=self._resolve_shot_output_file(sid),
                            subs=list(sh.get("subs") or []),
                            nominal_duration=float(sh.get("duration", 0)),
                            include=True,
                            header_text=choice_hook,
                        )
                    )
            self._post_clips = updated
        else:
            self._post_clips = [
                ClipSpec(
                    clip_id=sh["id"],
                    title=sh.get("title", sh["id"]),
                    video_path=self._resolve_shot_output_file(sh["id"]),
                    subs=list(sh.get("subs") or []),
                    nominal_duration=float(sh.get("duration", 0)),
                    include=True,
                    header_text=choice_hook,
                )
                for sh in self.script_data.get("shots") or []
            ]

        self._post_clip_durations.clear()
        for clip in self._post_clips:
            dur = float(clip.nominal_duration or 0.0)
            if clip.video_path.is_file():
                try:
                    dur = float(probe_video_info(clip.video_path)["duration"])
                except Exception:
                    pass
            self._post_clip_durations[clip.clip_id] = dur

        cur_out = self.var_post_output_path.get().strip()
        if not cur_out or not preserve_custom:
            self.var_post_output_path.set(str(self._default_post_output_path()))

        self._render_post_clips_tree()
        if self.var_post_sub_source.get() == "script" or not self._post_subs:
            self._rebuild_post_subs_from_clips()
        else:
            self._render_post_subs_tree()
            self._update_post_summary()
        self._schedule_post_preview_update()

    def _render_post_clips_tree(self) -> None:
        sel = self.tree_post_clips.selection()
        sel_idx = int(sel[0]) if sel and sel[0].isdigit() else None
        for iid in self.tree_post_clips.get_children():
            self.tree_post_clips.delete(iid)

        for idx, clip in enumerate(self._post_clips):
            exists = clip.video_path.is_file()
            dur = self._post_clip_durations.get(clip.clip_id, clip.nominal_duration)
            status = "✓ Sẵn sàng" if exists else "⏳ Chưa có video"
            self.tree_post_clips.insert(
                "",
                tk.END,
                iid=str(idx),
                values=(
                    "☑" if clip.include else "☐",
                    idx + 1,
                    clip.clip_id,
                    clip.title,
                    f"{dur:.2f}s" if dur > 0 else "-",
                    len(clip.subs),
                    status,
                ),
            )
        if sel_idx is not None and self.tree_post_clips.exists(str(sel_idx)):
            self.tree_post_clips.selection_set(str(sel_idx))
        elif self._post_clips:
            self.tree_post_clips.selection_set("0")

    def _rebuild_post_subs_from_clips(self) -> None:
        if self.var_post_sub_source.get() == "srt":
            srt_p = pathlib.Path(self.var_post_srt_path.get().strip())
            if srt_p.is_file():
                self._post_subs = parse_srt(srt_p)
            else:
                self._post_subs = []
        else:
            entries, _ = build_timeline_subtitles(self._post_clips, use_actual_duration=True)
            self._post_subs = entries
        self._render_post_subs_tree()
        self._update_post_summary()

    def _render_post_subs_tree(self) -> None:
        sel = self.tree_post_subs.selection()
        sel_idx = int(sel[0]) if sel and sel[0].isdigit() else None
        for iid in self.tree_post_subs.get_children():
            self.tree_post_subs.delete(iid)

        for idx, entry in enumerate(self._post_subs):
            self.tree_post_subs.insert(
                "",
                tk.END,
                iid=str(idx),
                values=(
                    entry.shot_id or "-",
                    f"{entry.start_sec:.2f}",
                    f"{entry.end_sec:.2f}",
                    entry.text.replace("\n", " / "),
                    entry.text_en.replace("\n", " / "),
                ),
            )
        if sel_idx is not None and self.tree_post_subs.exists(str(sel_idx)):
            self.tree_post_subs.selection_set(str(sel_idx))
        elif self._post_subs:
            self.tree_post_subs.selection_set("0")
            self._on_post_sub_select()

    def _update_post_summary(self) -> None:
        ready_included = [
            c for c in self._post_clips if c.include and c.video_path.is_file()
        ]
        total_dur = sum(self._post_clip_durations.get(c.clip_id, 0.0) for c in ready_included)
        en_count = sum(1 for e in self._post_subs if str(e.text_en or "").strip())
        sub_txt = (
            f"{len(self._post_subs)} dòng VietSub / {en_count} EngSub"
            if en_count > 0
            else f"{len(self._post_subs)} dòng VietSub"
        )
        self.var_post_summary.set(
            f"Sẵn sàng ghép: {len(ready_included)}/{len(self._post_clips)} cảnh có video"
            f" | Tổng thời lượng: {total_dur:.1f}s | {sub_txt}"
        )

    def _on_post_clip_select(self, _event=None) -> None:
        self._schedule_post_preview_update()

    def _on_post_toggle_clip(self) -> None:
        sel = self.tree_post_clips.selection()
        if not sel:
            return
        idx = int(sel[0])
        if 0 <= idx < len(self._post_clips):
            self._post_clips[idx].include = not self._post_clips[idx].include
            self._render_post_clips_tree()
            if self.var_post_sub_source.get() == "script":
                self._rebuild_post_subs_from_clips()
            else:
                self._update_post_summary()
            self._schedule_post_preview_update()

    def _on_post_move_clip(self, delta: int) -> None:
        sel = self.tree_post_clips.selection()
        if not sel:
            return
        idx = int(sel[0])
        target = idx + delta
        if not (0 <= idx < len(self._post_clips) and 0 <= target < len(self._post_clips)):
            return
        self._post_clips[idx], self._post_clips[target] = (
            self._post_clips[target],
            self._post_clips[idx],
        )
        self._render_post_clips_tree()
        self.tree_post_clips.selection_set(str(target))
        if self.var_post_sub_source.get() == "script":
            self._rebuild_post_subs_from_clips()
        else:
            self._update_post_summary()

    def _on_post_add_external_video(self) -> None:
        paths = filedialog.askopenfilenames(
            title="Chọn video MP4/MOV thêm vào danh sách ghép",
            initialdir=str(self._project_output_dir()),
            filetypes=[("Video files", "*.mp4 *.mov *.mkv *.webm"), ("All files", "*.*")],
        )
        if not paths:
            return
        for raw in paths:
            vp = pathlib.Path(raw)
            if not vp.is_file():
                continue
            cid = make_unique_id(vp.stem, {c.clip_id for c in self._post_clips})
            try:
                dur = float(probe_video_info(vp)["duration"])
            except Exception:
                dur = 0.0
            self._post_clips.append(
                ClipSpec(
                    clip_id=cid,
                    title=vp.name,
                    video_path=vp,
                    subs=[],
                    nominal_duration=dur,
                    include=True,
                )
            )
            self._post_clip_durations[cid] = dur
        self._render_post_clips_tree()
        if self.var_post_sub_source.get() == "script":
            self._rebuild_post_subs_from_clips()
        else:
            self._update_post_summary()
        self._schedule_post_preview_update()

    def _on_post_remove_clip(self) -> None:
        sel = self.tree_post_clips.selection()
        if not sel:
            return
        idx = int(sel[0])
        if 0 <= idx < len(self._post_clips):
            self._post_clips.pop(idx)
            self._render_post_clips_tree()
            if self.var_post_sub_source.get() == "script":
                self._rebuild_post_subs_from_clips()
            else:
                self._update_post_summary()

    def _on_post_sub_source_changed(self) -> None:
        if self.var_post_sub_source.get() == "srt" and not self.var_post_srt_path.get().strip():
            self._on_post_browse_srt()
            return
        self._rebuild_post_subs_from_clips()
        self._schedule_post_preview_update()

    def _on_post_browse_srt(self) -> None:
        path = filedialog.askopenfilename(
            title="Chọn file phụ đề .SRT",
            initialdir=str(self._project_output_dir()),
            filetypes=[("Subtitle SRT", "*.srt"), ("All files", "*.*")],
        )
        if not path:
            if not self.var_post_srt_path.get().strip():
                self.var_post_sub_source.set("script")
            return
        self.var_post_srt_path.set(path)
        self.var_post_sub_source.set("srt")
        self._rebuild_post_subs_from_clips()
        self._schedule_post_preview_update()

    def _refresh_bgm_mood_presets(self) -> None:
        presets = list_bgm_mood_folders(self.bgm_dir)
        self._bgm_preset_paths = {label: str(p) for label, p in presets}
        labels = tuple(self._bgm_preset_paths.keys())
        if hasattr(self, "cmb_post_bgm_source"):
            self.cmb_post_bgm_source["values"] = labels
        if not self.var_post_bgm_source.get().strip() and labels:
            self.var_post_bgm_source.set(labels[0])

    def _refresh_outro_sfx_presets(self) -> None:
        presets = list_outro_sfx_presets(self.outro_dir)
        self._outro_preset_paths = {label: str(p) for label, p in presets}
        labels = tuple(self._outro_preset_paths.keys())
        if hasattr(self, "cmb_post_outro_source"):
            self.cmb_post_outro_source["values"] = labels
        if not self.var_post_outro_source.get().strip() and labels:
            self.var_post_outro_source.set(labels[0])

    def _on_post_browse_outro_file(self) -> None:
        init_dir = str(self.outro_dir if self.outro_dir.is_dir() else PROJECT_ROOT)
        path = filedialog.askopenfilename(
            title="Chọn 1 file audio kết video (tiếng cười khán giả / SFX)",
            initialdir=init_dir,
            filetypes=[
                ("Audio files", "*.wav *.mp3 *.ogg *.m4a *.flac"),
                ("All files", "*.*"),
            ],
        )
        if path:
            self.var_post_outro_source.set(path)
            self.var_post_outro_enabled.set(True)

    def _on_post_browse_outro_dir(self) -> None:
        init_dir = str(self.outro_dir if self.outro_dir.is_dir() else PROJECT_ROOT)
        path = filedialog.askdirectory(
            title="Chọn thư mục SFX kết video (tự bốc ngẫu nhiên mỗi tập 1 hiệu ứng)",
            initialdir=init_dir,
        )
        if path:
            self.var_post_outro_source.set(path)
            self.var_post_outro_enabled.set(True)

    def _on_post_preview_outro(self) -> None:
        raw_src = self.var_post_outro_source.get().strip()
        resolved_src = self._outro_preset_paths.get(raw_src, raw_src)
        chosen = pick_outro_track(resolved_src)
        if chosen is None or not chosen.is_file():
            messagebox.showwarning(
                "Chưa có file audio",
                "Không tìm thấy file hiệu ứng kết video hợp lệ để nghe thử.",
            )
            return
        try:
            vol = max(0.0, min(1.5, float(self.var_post_outro_volume.get() or 90.0) / 100.0))
        except (TypeError, ValueError):
            vol = 0.90

        self.log(f"[Outro] Đang phát thử: {chosen.name}")

        def _play() -> None:
            try:
                buf = load_outro_buffer(chosen, sample_rate=48000, max_sec=6.0)
                if buf.shape[1] <= 0:
                    return
                wav_bytes = encode_wav_bytes(buf * np.float32(vol), sample_rate=48000)
                import winsound

                winsound.PlaySound(wav_bytes, winsound.SND_MEMORY | winsound.SND_ASYNC)
            except Exception as exc:
                self.root.after(0, lambda e=exc: self.log(f"[Outro] Lỗi nghe thử: {e}"))

        threading.Thread(target=_play, daemon=True).start()

    def _current_outro_config(self) -> OutroConfig:
        raw_src = self.var_post_outro_source.get().strip()
        resolved_src = self._outro_preset_paths.get(raw_src, raw_src)
        try:
            vol = max(0.0, min(1.5, float(self.var_post_outro_volume.get() or 90.0) / 100.0))
        except (TypeError, ValueError):
            vol = 0.90
        try:
            fade_sec = max(0.0, min(6.0, float(self.var_post_outro_fade_sec.get() or 1.8)))
        except (TypeError, ValueError):
            fade_sec = 1.8
        return OutroConfig(
            enabled=bool(self.var_post_outro_enabled.get()),
            source_path=resolved_src,
            volume=vol,
            fade_to_black_sec=fade_sec,
            extend_black_tail=bool(self.var_post_outro_extend_black.get()),
        )

    def _on_post_tts_engine_changed(self, _event=None) -> None:
        engine = TTS_ENGINE_PRESETS.get(self.var_post_tts_engine.get(), "vieneu")
        if engine == "edge":
            vals = tuple(EDGE_VOICE_PRESETS.keys())
            pv_vals = (PV_VOICE_SAME_LABEL,) + vals
            if hasattr(self, "cmb_post_tts_voice"):
                self.cmb_post_tts_voice["values"] = vals
            if hasattr(self, "cmb_post_tts_pv_voice"):
                self.cmb_post_tts_pv_voice["values"] = pv_vals
            if self.var_post_tts_voice.get() not in EDGE_VOICE_PRESETS:
                self.var_post_tts_voice.set(vals[0])
            if self.var_post_tts_pv_voice.get() not in pv_vals:
                self.var_post_tts_pv_voice.set(PV_VOICE_SAME_LABEL)
        else:
            if len(self._vieneu_voice_map) <= 1:
                self._vieneu_voice_map = load_vieneu_preset_voice_map()
            vals = tuple(self._vieneu_voice_map.keys())
            pv_vals = (PV_VOICE_SAME_LABEL,) + tuple(k for k in vals if k != VIENEU_AUTO_VOICE_LABEL)
            if hasattr(self, "cmb_post_tts_voice"):
                self.cmb_post_tts_voice["values"] = vals
            if hasattr(self, "cmb_post_tts_pv_voice"):
                self.cmb_post_tts_pv_voice["values"] = pv_vals
            if self.var_post_tts_voice.get() not in self._vieneu_voice_map:
                self.var_post_tts_voice.set(vals[0])
            if self.var_post_tts_pv_voice.get() not in pv_vals:
                self.var_post_tts_pv_voice.set(PV_VOICE_SAME_LABEL)

    def _on_post_browse_tts_ref(self) -> None:
        path = filedialog.askopenfilename(
            title="Chọn file giọng mẫu (.wav/.mp3, dài 3–8 giây) để clone giọng",
            initialdir=str(PROJECT_ROOT),
            filetypes=[
                ("Audio files", "*.wav *.mp3 *.flac *.ogg *.m4a"),
                ("All files", "*.*"),
            ],
        )
        if path:
            self.var_post_tts_ref_audio.set(path)
            self.var_post_tts_enabled.set(True)
            self.var_post_tts_engine.set(TTS_ENGINE_LABEL_BY_KEY["vieneu"])
            self._on_post_tts_engine_changed()

    def _on_post_browse_bgm_file(self) -> None:
        init_dir = str(self.bgm_dir if self.bgm_dir.is_dir() else PROJECT_ROOT)
        path = filedialog.askopenfilename(
            title="Chọn 1 file nhạc nền liền mạch (BGM)",
            initialdir=init_dir,
            filetypes=[
                ("Audio files", "*.mp3 *.wav *.ogg *.m4a *.flac"),
                ("All files", "*.*"),
            ],
        )
        if path:
            self.var_post_bgm_source.set(path)
            self.var_post_bgm_enabled.set(True)

    def _on_post_browse_bgm_dir(self) -> None:
        init_dir = str(self.bgm_dir if self.bgm_dir.is_dir() else PROJECT_ROOT)
        path = filedialog.askdirectory(
            title="Chọn thư mục nhạc nền theo cảm xúc (tự bốc ngẫu nhiên mỗi tập 1 bài)",
            initialdir=init_dir,
        )
        if path:
            self.var_post_bgm_source.set(path)
            self.var_post_bgm_enabled.set(True)

    def _current_tts_dub_config(self) -> TtsDubConfig:
        engine = TTS_ENGINE_PRESETS.get(self.var_post_tts_engine.get(), "vieneu")
        voice_raw = self.var_post_tts_voice.get().strip()
        pv_raw = self.var_post_tts_pv_voice.get().strip()
        if engine == "edge":
            voice = EDGE_VOICE_PRESETS.get(voice_raw, voice_raw or "vi-VN-NamMinhNeural")
            pv_voice = (
                ""
                if (not pv_raw or pv_raw == PV_VOICE_SAME_LABEL)
                else EDGE_VOICE_PRESETS.get(pv_raw, pv_raw)
            )
        else:
            voice = self._vieneu_voice_map.get(voice_raw, voice_raw or "")
            pv_voice = (
                ""
                if (not pv_raw or pv_raw == PV_VOICE_SAME_LABEL)
                else self._vieneu_voice_map.get(pv_raw, pv_raw)
            )
        try:
            speed = max(0.75, min(1.4, float(self.var_post_tts_speed.get() or 1.0)))
        except (TypeError, ValueError):
            speed = 1.0
        try:
            sfx_duck = max(0.0, min(1.0, float(self.var_post_sfx_duck.get() or 42.0) / 100.0))
        except (TypeError, ValueError):
            sfx_duck = 0.42
        return TtsDubConfig(
            enabled=bool(self.var_post_tts_enabled.get()),
            engine=engine,
            voice=voice,
            pv_voice=pv_voice,
            ref_audio_path=self.var_post_tts_ref_audio.get().strip(),
            speed=speed,
            sfx_duck_level=sfx_duck,
            bgm_duck_level=0.40,
        )

    def _current_bgm_config(self) -> BgmConfig:
        raw_src = self.var_post_bgm_source.get().strip()
        resolved_src = self._bgm_preset_paths.get(raw_src, raw_src)
        try:
            vol = max(0.0, min(1.0, float(self.var_post_bgm_volume.get() or 22.0) / 100.0))
        except (TypeError, ValueError):
            vol = 0.22
        try:
            sfx_duck = max(0.0, min(1.0, float(self.var_post_sfx_duck.get() or 42.0) / 100.0))
        except (TypeError, ValueError):
            sfx_duck = 0.42
        return BgmConfig(
            enabled=bool(self.var_post_bgm_enabled.get()),
            source_path=resolved_src,
            volume=vol,
            sfx_duck_during_speech=sfx_duck,
            normalize_loudness=bool(self.var_post_normalize_audio.get()),
        )

    def _on_post_sub_select(self, _event=None) -> None:
        sel = self.tree_post_subs.selection()
        if not sel:
            return
        idx = int(sel[0])
        if 0 <= idx < len(self._post_subs):
            e = self._post_subs[idx]
            self.var_sub_edit_start.set(f"{e.start_sec:.2f}")
            self.var_sub_edit_end.set(f"{e.end_sec:.2f}")
            self.var_sub_edit_text.set(e.text.replace("\n", " | "))
            self.var_sub_edit_text_en.set(e.text_en.replace("\n", " | "))
            self._schedule_post_preview_update()

    def _on_post_save_sub_row(self) -> None:
        sel = self.tree_post_subs.selection()
        if not sel:
            return
        idx = int(sel[0])
        if not (0 <= idx < len(self._post_subs)):
            return
        try:
            start = max(0.0, float(self.var_sub_edit_start.get()))
            end = max(start + 0.2, float(self.var_sub_edit_end.get()))
        except ValueError:
            messagebox.showwarning("Sai định dạng", "Thời gian Từ(s) / Đến(s) phải là số.")
            return
        text = self.var_sub_edit_text.get().replace(" | ", "\n").strip()
        text_en = self.var_sub_edit_text_en.get().replace(" | ", "\n").strip()
        if not text and not text_en:
            messagebox.showwarning("Thiếu nội dung", "Nội dung VietSub/EngSub không được để trống.")
            return
        self._post_subs[idx].start_sec = round(start, 3)
        self._post_subs[idx].end_sec = round(end, 3)
        self._post_subs[idx].text = text
        self._post_subs[idx].text_en = text_en
        self._render_post_subs_tree()
        self.tree_post_subs.selection_set(str(idx))
        self._update_post_summary()
        self._schedule_post_preview_update()

    def _on_post_add_sub_row(self) -> None:
        try:
            start = max(0.0, float(self.var_sub_edit_start.get() or 0.0))
            end = max(start + 0.5, float(self.var_sub_edit_end.get() or (start + 2.5)))
        except ValueError:
            start, end = 0.0, 2.5
        text = (
            self.var_sub_edit_text.get().replace(" | ", "\n").strip()
            or "Phụ đề VietSub mới"
        )
        text_en = self.var_sub_edit_text_en.get().replace(" | ", "\n").strip()
        self._post_subs.append(
            SubtitleEntry(
                start_sec=round(start, 3),
                end_sec=round(end, 3),
                text=text,
                shot_id="CUSTOM",
                text_en=text_en,
            )
        )
        self._post_subs.sort(key=lambda e: (e.start_sec, e.end_sec))
        self._render_post_subs_tree()
        self._update_post_summary()
        self._schedule_post_preview_update()

    def _on_post_delete_sub_row(self) -> None:
        sel = self.tree_post_subs.selection()
        if not sel:
            return
        idx = int(sel[0])
        if 0 <= idx < len(self._post_subs):
            self._post_subs.pop(idx)
            self._render_post_subs_tree()
            self._update_post_summary()
            self._schedule_post_preview_update()

    def _schedule_post_preview_update(self) -> None:
        if hasattr(self, "lbl_sub_preview"):
            self._update_subtitle_preview()

    def _pick_preview_frame_and_text(self) -> tuple[Image.Image, str]:
        frame: Image.Image | None = None
        selected_clip: ClipSpec | None = None
        if hasattr(self, "tree_post_clips"):
            sel = self.tree_post_clips.selection()
            if sel and sel[0].isdigit():
                idx = int(sel[0])
                if 0 <= idx < len(self._post_clips):
                    selected_clip = self._post_clips[idx]

        candidates: list[ClipSpec] = []
        if selected_clip and selected_clip.video_path.is_file():
            candidates.append(selected_clip)
        for clip in self._post_clips:
            if clip.include and clip.video_path.is_file() and clip not in candidates:
                candidates.append(clip)

        for clip in candidates:
            try:
                with VideoFrameReader(clip.video_path) as reader:
                    info = reader.get_info()
                    frame = reader.read_frame_pil(max(0, info.frame_count // 2))
                    if frame is not None:
                        break
            except Exception:
                continue

        if frame is None:
            ar = (
                str((self.script_data or {}).get("project", {}).get("aspect_ratio", "9:16"))
                .strip()
            )
            w, h = (960, 540) if ar == "16:9" else (540, 960)
            frame = Image.new("RGB", (w, h), (22, 28, 38))

        preview_text = ""
        if hasattr(self, "tree_post_subs"):
            sel_s = self.tree_post_subs.selection()
            if sel_s and sel_s[0].isdigit():
                sidx = int(sel_s[0])
                if 0 <= sidx < len(self._post_subs):
                    preview_text = self._post_subs[sidx].text
        if not preview_text and self._post_subs:
            preview_text = self._post_subs[0].text
        if not preview_text:
            preview_text = "Khoan đã... cánh tay tôi đang mở khóa cánh cổng."
        return frame, preview_text

    def _update_subtitle_preview(self) -> None:
        if not hasattr(self, "lbl_sub_preview"):
            return
        frame, sub_text = self._pick_preview_frame_and_text()
        style = self._current_subtitle_style()
        rendered = frame.convert("RGB")

        show_title = bool(self.var_post_show_item_title.get())
        if show_title:
            item_title = ""
            item_header = ""
            if hasattr(self, "tree_post_clips"):
                sel = self.tree_post_clips.selection()
                if sel and sel[0].isdigit():
                    cidx = int(sel[0])
                    if 0 <= cidx < len(self._post_clips):
                        item_title = self._post_clips[cidx].title
                        item_header = self._post_clips[cidx].header_text
            if not item_title and self._post_clips:
                item_title = self._post_clips[0].title
                item_header = self._post_clips[0].header_text
            if not item_title:
                item_title = "Chai Nước Mắm Thủy Tinh"
            rendered = render_item_title_on_image(rendered, item_title, style, header_text=item_header)

        if self.var_post_burn_sub.get() and (self._post_subs or not show_title):
            rendered = render_subtitle_on_image(rendered, sub_text, style)

        rendered.thumbnail((240, 280), Image.Resampling.LANCZOS)
        tk_img = ImageTk.PhotoImage(rendered)
        self._post_preview_tk_img = tk_img
        self.lbl_sub_preview.configure(image=tk_img, text="")

    def _on_post_browse_output(self) -> None:
        cur = pathlib.Path(
            self.var_post_output_path.get().strip() or self._default_post_output_path()
        )
        path = filedialog.asksaveasfilename(
            title="Chọn đường dẫn lưu video hoàn chỉnh",
            initialdir=str(cur.parent),
            initialfile=cur.name,
            defaultextension=".mp4",
            filetypes=[("MP4 Video", "*.mp4"), ("All files", "*.*")],
        )
        if path:
            self.var_post_output_path.set(path)

    def _on_post_open_result(self) -> None:
        target = self._post_last_output
        if target is None or not target.is_file():
            raw = self.var_post_output_path.get().strip()
            if raw:
                target = pathlib.Path(raw)
        if target is None or not target.is_file():
            messagebox.showinfo(
                "Chưa có video kết quả",
                "Chưa tìm thấy file video hoàn chỉnh. Hãy bấm 'Ghép Video Hoàn Chỉnh' trước.",
            )
            return
        try:
            os.startfile(str(target))
        except Exception as exc:
            messagebox.showerror("Lỗi mở video", f"Không thể mở file:\n{exc}")

    def _on_post_cancel(self) -> None:
        self.post_cancel_event.set()
        self.log("[Hậu kỳ] Đang yêu cầu hủy quá trình ghép video...")

    def _set_post_running_ui(self, busy: bool) -> None:
        self._post_running = busy
        state = tk.DISABLED if busy else tk.NORMAL
        for btn_attr in (
            "btn_post_render",
            "btn_post_export_srt_only",
            "btn_post_export_voice",
            "btn_post_batch_add",
            "btn_post_batch_add_cur",
            "btn_post_batch_toggle",
            "btn_post_batch_up",
            "btn_post_batch_down",
            "btn_post_batch_remove",
            "btn_post_batch_clear",
            "btn_post_batch_rescan",
            "btn_post_batch_preview",
        ):
            btn = getattr(self, btn_attr, None)
            if btn is not None:
                btn.configure(state=state)
        if hasattr(self, "btn_post_cancel"):
            self.btn_post_cancel.configure(state=tk.NORMAL if busy else tk.DISABLED)

    @staticmethod
    def _norm_path_key(path: pathlib.Path) -> str:
        try:
            resolved = path.resolve()
        except Exception:
            resolved = path
        return os.path.normcase(str(resolved))

    def add_post_batch_script_paths(
        self,
        paths: list[pathlib.Path],
        *,
        reactivate_existing: bool = True,
    ) -> int:
        """Add script JSON paths to Tab 5 batch queue without duplicates; returns newly added count."""
        with self._post_batch_lock:
            idx_by_key: dict[str, int] = {
                self._norm_path_key(item.path): idx
                for idx, item in enumerate(self._post_batch_items)
            }
            added = 0
            for raw_p in paths:
                p = pathlib.Path(raw_p)
                if not p.is_file():
                    continue
                key = self._norm_path_key(p)
                if key in idx_by_key:
                    if reactivate_existing:
                        pos = idx_by_key[key]
                        self._post_batch_items[pos] = inspect_post_batch_item(
                            p, self.outputs_dir, include=True
                        )
                    continue
                idx_by_key[key] = len(self._post_batch_items)
                self._post_batch_items.append(
                    inspect_post_batch_item(p, self.outputs_dir, include=True)
                )
                added += 1
        self._render_post_batch_tree()
        return added

    def open_scripts_in_postprocess_tab(
        self,
        paths: list[pathlib.Path],
        *,
        replace_done: bool = True,
    ) -> int:
        """Send one or more script JSONs into Tab 5 queue, preview the first one, and switch to Tab 5."""
        valid_paths = [pathlib.Path(p) for p in paths if pathlib.Path(p).is_file()]
        if not valid_paths:
            return 0
        with self._post_batch_lock:
            if (
                replace_done
                and self._post_batch_items
                and all(
                    item.status in ("done", "skipped", "cancelled")
                    for item in self._post_batch_items
                )
            ):
                self._post_batch_items.clear()
        added = self.add_post_batch_script_paths(valid_paths, reactivate_existing=True)
        self.load_script_file(valid_paths[0])
        if hasattr(self, "tree_post_batch"):
            first_key = self._norm_path_key(valid_paths[0])
            with self._post_batch_lock:
                match_idx = next(
                    (
                        i
                        for i, it in enumerate(self._post_batch_items)
                        if self._norm_path_key(it.path) == first_key
                    ),
                    None,
                )
            if match_idx is not None and self.tree_post_batch.exists(str(match_idx)):
                self.tree_post_batch.selection_set(str(match_idx))
                self.tree_post_batch.see(str(match_idx))
        if hasattr(self, "tab_postprocess"):
            self.notebook.select(self.tab_postprocess)
        return added

    def refresh_post_batch_queue(self, preserve_status: bool = True) -> None:
        """Re-inspect Tab 5 queued scripts against `self.outputs_dir`."""
        with self._post_batch_lock:
            updated: list[PostProcessBatchItem] = []
            for old in self._post_batch_items:
                fresh = inspect_post_batch_item(old.path, self.outputs_dir, include=old.include)
                if preserve_status and old.status in (
                    "running",
                    "done",
                    "error",
                    "cancelled",
                    "skipped",
                ):
                    fresh.status = old.status
                    fresh.status_detail = old.status_detail
                    fresh.output_path = old.output_path
                    fresh.error = old.error
                updated.append(fresh)
            self._post_batch_items = updated
        self._render_post_batch_tree()

    def _render_post_batch_tree(self) -> None:
        with self._post_batch_lock:
            items = list(self._post_batch_items)
        if hasattr(self, "tree_post_batch"):
            prev_sel = list(self.tree_post_batch.selection())
            for iid in self.tree_post_batch.get_children():
                self.tree_post_batch.delete(iid)
            for idx, item in enumerate(items):
                tag = f"pb_{item.status}"
                self.tree_post_batch.insert(
                    "",
                    tk.END,
                    iid=str(idx),
                    values=(
                        "☑" if item.include else "☐",
                        idx + 1,
                        f"{item.path.name} — {item.project_title}",
                        f"{item.ready_shots}/{item.total_shots}",
                        item.status_detail,
                    ),
                    tags=(tag,),
                )
            keep = [s for s in prev_sel if self.tree_post_batch.exists(s)]
            if keep:
                self.tree_post_batch.selection_set(keep)

        total = len(items)
        checked = sum(1 for it in items if it.include)
        ready_checked = sum(
            1 for it in items if it.include and it.data is not None and it.ready_shots > 0
        )
        if total == 0:
            self.var_post_batch_summary.set(
                "Chưa chọn hàng đợi nhiều JSON (đang ở chế độ ghép 1 kịch bản hiện tại)."
            )
            if hasattr(self, "btn_post_render"):
                self.btn_post_render.configure(text="🎬 Ghép Video Hoàn Chỉnh (+ VietSub)")
            if hasattr(self, "btn_post_export_srt_only"):
                self.btn_post_export_srt_only.configure(text="📝 Chỉ xuất .SRT (VI+EN)")
        else:
            self.var_post_batch_summary.set(
                f"Hàng đợi: {checked}/{total} kịch bản chọn chạy ({ready_checked} có video sẵn sàng) "
                "— dùng cấu hình bên phải để ghép một lượt."
            )
            if hasattr(self, "btn_post_render"):
                self.btn_post_render.configure(text=f"🚀 Ghép Hàng Loạt ({checked} file JSON)")
            if hasattr(self, "btn_post_export_srt_only"):
                self.btn_post_export_srt_only.configure(text=f"📝 Chỉ xuất .SRT ({checked} file)")

        multi_mode = total > 1
        out_state = tk.DISABLED if multi_mode else tk.NORMAL
        if hasattr(self, "ent_post_output_path"):
            self.ent_post_output_path.configure(state=out_state)
        if hasattr(self, "btn_post_browse_output"):
            self.btn_post_browse_output.configure(state=out_state)

    def _schedule_render_post_batch(self) -> None:
        if not hasattr(self, "tree_post_batch"):
            return

        def _do() -> None:
            try:
                if self.root.winfo_exists():
                    self._render_post_batch_tree()
            except tk.TclError:
                pass

        try:
            self.root.after(0, _do)
        except tk.TclError:
            pass

    def _on_post_batch_add_files(self) -> int:
        if self._post_running:
            return 0
        init_dir = (
            self.catalog_root
            if self.catalog_root.is_dir()
            else (PROJECT_ROOT / "kich-ban")
        )
        chosen = filedialog.askopenfilenames(
            title="Chọn nhiều file kịch bản JSON để ghép video hậu kỳ",
            initialdir=str(init_dir),
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )
        if not chosen:
            return 0
        paths = [pathlib.Path(p) for p in chosen]
        was_empty = not self._post_batch_items
        added = self.add_post_batch_script_paths(paths, reactivate_existing=True)
        if was_empty and paths:
            self.load_script_file(paths[0])
        if added > 0:
            self.log(f"[Hậu kỳ hàng loạt] Đã thêm {added} kịch bản JSON vào hàng đợi Tab 5.")
        return added

    def _on_post_batch_add_current(self) -> None:
        if self._post_running:
            return
        if not self.script_path or not self.script_path.is_file():
            messagebox.showinfo(
                "Thông báo", "Kịch bản hiện tại chưa được lưu thành file JSON."
            )
            return
        added = self.add_post_batch_script_paths([self.script_path], reactivate_existing=True)
        if added == 0:
            self.log("[Hậu kỳ hàng loạt] Kịch bản hiện tại đã có trong hàng đợi Tab 5.")

    def _on_post_batch_toggle_selected(self) -> None:
        if self._post_running or not hasattr(self, "tree_post_batch"):
            return
        indices = sorted({int(i) for i in self.tree_post_batch.selection() if i.isdigit()})
        if not indices:
            return
        with self._post_batch_lock:
            valid = [i for i in indices if 0 <= i < len(self._post_batch_items)]
            if not valid:
                return
            target_state = not self._post_batch_items[valid[0]].include
            for i in valid:
                self._post_batch_items[i].include = target_state
        self._render_post_batch_tree()
        keep = [str(i) for i in indices if self.tree_post_batch.exists(str(i))]
        if keep:
            self.tree_post_batch.selection_set(keep)

    def _on_post_batch_move(self, delta: int) -> None:
        if self._post_running or not hasattr(self, "tree_post_batch"):
            return
        sel = [int(i) for i in self.tree_post_batch.selection() if i.isdigit()]
        if len(sel) != 1:
            return
        idx = sel[0]
        target = idx + delta
        with self._post_batch_lock:
            if not (0 <= idx < len(self._post_batch_items) and 0 <= target < len(self._post_batch_items)):
                return
            self._post_batch_items[idx], self._post_batch_items[target] = (
                self._post_batch_items[target],
                self._post_batch_items[idx],
            )
        self._render_post_batch_tree()
        if self.tree_post_batch.exists(str(target)):
            self.tree_post_batch.selection_set(str(target))

    def _on_post_batch_remove_selected(self) -> None:
        if self._post_running or not hasattr(self, "tree_post_batch"):
            return
        indices = sorted(
            {int(i) for i in self.tree_post_batch.selection() if i.isdigit()},
            reverse=True,
        )
        if not indices:
            return
        with self._post_batch_lock:
            for idx in indices:
                if 0 <= idx < len(self._post_batch_items):
                    self._post_batch_items.pop(idx)
        self._render_post_batch_tree()

    def _on_post_batch_clear(self) -> None:
        if self._post_running:
            return
        with self._post_batch_lock:
            self._post_batch_items.clear()
        self._render_post_batch_tree()

    def _on_post_batch_double_click(self, event: Any) -> None:
        if not hasattr(self, "tree_post_batch"):
            return
        row_id = self.tree_post_batch.identify_row(event.y)
        col_id = self.tree_post_batch.identify_column(event.x)
        if not row_id or not row_id.isdigit():
            return
        if col_id == "#1":
            if self._post_running:
                return
            idx = int(row_id)
            with self._post_batch_lock:
                if 0 <= idx < len(self._post_batch_items):
                    self._post_batch_items[idx].include = not self._post_batch_items[idx].include
            self._render_post_batch_tree()
            if self.tree_post_batch.exists(row_id):
                self.tree_post_batch.selection_set(row_id)
        else:
            self.tree_post_batch.selection_set(row_id)
            self._on_post_batch_load_selected()

    def _on_post_batch_load_selected(self) -> None:
        if not hasattr(self, "tree_post_batch"):
            return
        sel = [int(i) for i in self.tree_post_batch.selection() if i.isdigit()]
        if not sel:
            return
        idx = sel[0]
        with self._post_batch_lock:
            if not (0 <= idx < len(self._post_batch_items)):
                return
            path = self._post_batch_items[idx].path
        if path.is_file():
            self.load_script_file(path)

    def _on_post_export_srt(self) -> None:
        if self._post_running:
            return
        if self._post_batch_items:
            self.refresh_post_batch_queue(preserve_status=True)
            with self._post_batch_lock:
                selected = [
                    it for it in self._post_batch_items if it.include and it.data is not None
                ]
            if not selected:
                messagebox.showwarning(
                    "Chưa chọn kịch bản",
                    "Hãy tick chọn ít nhất 1 file JSON hợp lệ trong hàng đợi Tab 5 để xuất .SRT.",
                )
                return

            done_lines: list[str] = []
            errors: list[str] = []
            for item in selected:
                custom_entries: list[SubtitleEntry] | None = None
                if (
                    len(selected) == 1
                    and self.script_path is not None
                    and self._norm_path_key(self.script_path) == self._norm_path_key(item.path)
                    and self._post_subs
                ):
                    custom_entries = list(self._post_subs)

                ok, msg, res = export_script_srt_only(
                    item.data or {},
                    self.outputs_dir,
                    entries=custom_entries,
                    project_id=item.project_id,
                )
                self.log(f"[Hậu kỳ - Xuất SRT] {msg}")
                if ok:
                    done_lines.append(msg)
                    tag = "VI+EN" if res.get("en_path") is not None else "VI"
                    with self._post_batch_lock:
                        if item.status != "done" or not item.output_path:
                            item.status_detail = f"📝 Đã xuất SRT ({tag})"
                else:
                    errors.append(msg)
            self._render_post_batch_tree()
            summary = f"Đã xuất .SRT cho {len(done_lines)}/{len(selected)} kịch bản."
            if done_lines:
                preview = "\n".join(done_lines[:6])
                if len(done_lines) > 6:
                    preview += f"\n... (+{len(done_lines) - 6} kịch bản khác)"
                summary += f"\n\n{preview}"
            if errors:
                summary += "\n\nLỗi:\n" + "\n".join(errors[:4])
                messagebox.showwarning("Xuất phụ đề .SRT có cảnh báo", summary)
            else:
                messagebox.showinfo("Xuất phụ đề .SRT hoàn tất", summary)
            return

        if not self.script_data and not self._post_subs:
            messagebox.showwarning(
                "Chưa có kịch bản",
                "Chưa có kịch bản hoặc phụ đề nào để xuất file .SRT.",
            )
            return
        entries = list(self._post_subs)
        ok, msg, _res = export_script_srt_only(
            self.script_data or {},
            self.outputs_dir,
            clips=self._post_clips if self._post_clips else None,
            entries=entries if entries else None,
            project_id=self._project_id(),
        )
        self.log(f"[Hậu kỳ - Xuất SRT] {msg}")
        if ok:
            messagebox.showinfo("Xuất phụ đề .SRT", msg)
        else:
            messagebox.showwarning("Xuất phụ đề .SRT", msg)

    def _on_post_export_voice_only(self) -> None:
        if self._post_running:
            return
        entries = list(self._post_subs)
        if not entries and self._post_clips:
            entries, _ = build_timeline_subtitles(self._post_clips, use_actual_duration=True)
        if not entries:
            messagebox.showwarning(
                "Chưa có phụ đề",
                "Không có dòng VietSub/.SRT nào để tạo file giọng đọc.",
            )
            return

        ready = [c for c in self._post_clips if c.include and c.video_path.is_file()]
        total_dur = 0.0
        for c in ready:
            try:
                total_dur += float(probe_video_info(c.video_path).get("duration") or 0.0)
            except Exception:
                total_dur += float(c.nominal_duration or 0.0)

        out_raw = self.var_post_output_path.get().strip()
        base_mp4 = pathlib.Path(out_raw) if out_raw else self._default_post_output_path()
        default_wav = base_mp4.with_name(f"{base_mp4.stem}_voice.wav")
        path = filedialog.asksaveasfilename(
            title="Lưu file audio chỉ có giọng đọc (.wav)",
            initialdir=str(default_wav.parent),
            initialfile=default_wav.name,
            defaultextension=".wav",
            filetypes=[("WAV Audio (48kHz PCM)", "*.wav"), ("All files", "*.*")],
        )
        if not path:
            return

        out_wav = pathlib.Path(path)
        tts_cfg = self._current_tts_dub_config()
        self.post_cancel_event.clear()
        self._set_post_running_ui(True)
        self._set_progress(0.0, f"🎙️ Đang tạo file giọng đọc ({tts_cfg.engine})...")
        self.log(f"[Hậu kỳ] Bắt đầu xuất riêng file giọng đọc ({tts_cfg.engine}) -> {out_wav}")

        def _worker() -> None:
            ok, msg = export_voice_only_wav(
                entries,
                out_wav,
                tts_cfg,
                total_duration_sec=total_dur,
                cache_dir=out_wav.parent / "_tts_cache",
                on_progress=self._set_progress,
                cancel_event=self.post_cancel_event,
            )

            def _finish() -> None:
                self._set_post_running_ui(False)
                self.log(msg)
                if ok:
                    messagebox.showinfo("Đã xuất file giọng đọc", msg)
                else:
                    self._set_progress(0.0, "Xuất giọng dừng / lỗi")
                    if not self.post_cancel_event.is_set():
                        messagebox.showerror("Lỗi xuất file giọng đọc", msg)

            self.root.after(0, _finish)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_post_assemble_video(self) -> None:
        if self._post_running:
            messagebox.showwarning("Đang xử lý", "Quá trình ghép video hậu kỳ đang chạy.")
            return
        if self._post_batch_items:
            self._on_post_assemble_batch()
            return
        if not self._post_clips and self.script_data:
            self.refresh_postprocess_tab(preserve_custom=False)

        included = [c for c in self._post_clips if c.include]
        ready = [c for c in included if c.video_path.is_file()]
        missing = [c.clip_id for c in included if not c.video_path.is_file()]
        if not ready:
            messagebox.showwarning(
                "Chưa có video",
                "Chưa có phân cảnh nào đã render xong để ghép thành video dài.",
            )
            return
        if missing:
            cont = messagebox.askyesno(
                "Thiếu một số cảnh",
                f"Các cảnh sau chưa có video: {', '.join(missing)}.\n"
                f"Bạn có muốn ghép {len(ready)} cảnh hiện có (+ VietSub) không?",
            )
            if not cont:
                return

        burn_sub = bool(self.var_post_burn_sub.get())
        show_item_title = bool(self.var_post_show_item_title.get())
        try:
            fade_out_sec = max(0.0, float(self.var_post_audio_fade_out.get() or 0.0))
        except (TypeError, ValueError):
            fade_out_sec = 0.0
        proj_fade_in = 0.0
        if self.script_data:
            try:
                proj_fade_in = max(0.0, float((self.script_data.get("project") or {}).get("audio_fade_in_sec") or 0.0))
            except (TypeError, ValueError):
                proj_fade_in = 0.0
        fade_in_sec = proj_fade_in if proj_fade_in > 0.0 else (0.35 if fade_out_sec > 0.0 else 0.0)
        auto_srt = bool(self.var_post_auto_srt.get())
        out_raw = self.var_post_output_path.get().strip()
        out_mp4 = pathlib.Path(out_raw) if out_raw else self._default_post_output_path()
        srt_out = out_mp4.with_suffix(".srt") if auto_srt else None
        style = self._current_subtitle_style()
        title_style = build_item_title_style(style)
        crf = self._current_post_crf()
        tts_cfg = self._current_tts_dub_config()
        bgm_cfg = self._current_bgm_config()
        outro_cfg = self._current_outro_config()
        voice_wav_out = (
            out_mp4.with_name(f"{out_mp4.stem}_voice.wav")
            if (tts_cfg.enabled and bool(self.var_post_export_voice_wav.get()))
            else None
        )
        novoice_wav_out = (
            out_mp4.with_name(f"{out_mp4.stem}_novoice.wav")
            if bool(self.var_post_export_voice_wav.get())
            else None
        )

        if self.var_post_sub_source.get() == "srt" or missing:
            if self.var_post_sub_source.get() == "srt":
                entries = list(self._post_subs)
            else:
                entries, _ = build_timeline_subtitles(ready, use_actual_duration=True)
        else:
            entries = list(self._post_subs)

        self.post_cancel_event.clear()
        self._set_post_running_ui(True)
        self._set_progress(0.0, "Đang chuẩn bị ghép video hậu kỳ...")
        overlay_tags: list[str] = []
        if burn_sub and entries:
            overlay_tags.append("gắn cứng VietSub")
        if show_item_title:
            overlay_tags.append("hiện tên vật phẩm phía trên")
        if tts_cfg.enabled:
            overlay_tags.append(f"lồng tiếng {tts_cfg.engine}")
        if bgm_cfg.enabled and bgm_cfg.source_path:
            overlay_tags.append("nhạc nền liền mạch")
        if outro_cfg.enabled:
            overlay_tags.append(f"outro tắt đen {outro_cfg.fade_to_black_sec:g}s")
        if fade_out_sec > 0.0:
            overlay_tags.append(f"fade-out nhạc {fade_out_sec:g}s cuối mỗi cảnh")
        overlay_note = " + ".join(overlay_tags) if overlay_tags else "không gắn sub"
        self.log(f"[Hậu kỳ] Bắt đầu ghép {len(ready)} cảnh ({overlay_note}) -> {out_mp4}")

        def _worker() -> None:
            ok, msg = assemble_video_with_subtitles(
                ready,
                out_mp4,
                burn_subtitles=burn_sub,
                subtitle_entries=entries,
                subtitle_style=style,
                show_item_title=show_item_title,
                item_title_style=title_style,
                export_srt_path=srt_out,
                export_voice_wav_path=voice_wav_out,
                export_novoice_wav_path=novoice_wav_out,
                clip_audio_fade_out_sec=fade_out_sec,
                clip_audio_fade_in_sec=fade_in_sec,
                tts_config=tts_cfg,
                bgm_config=bgm_cfg,
                outro_config=outro_cfg,
                crf=crf,
                on_progress=self._set_progress,
                cancel_event=self.post_cancel_event,
            )

            def _finish() -> None:
                self._set_post_running_ui(False)
                self.log(msg)
                if ok:
                    actual_out = out_mp4
                    if " -> " in msg:
                        cand = pathlib.Path(msg.rsplit(" -> ", 1)[-1].strip())
                        if cand.is_file():
                            actual_out = cand
                    self._post_last_output = actual_out
                    self.notifier.notify_complete(
                        title="Ghép video & VietSub hoàn tất",
                        details=msg,
                        project_name=self._project_display_name(),
                        on_log=self.log,
                    )
                    messagebox.showinfo("Hậu kỳ hoàn tất", msg)
                else:
                    self._set_progress(0.0, "Hậu kỳ dừng / hủy")
                    if not self.post_cancel_event.is_set():
                        self.notifier.notify_error(
                            title="Lỗi ghép video hậu kỳ",
                            error_msg=msg,
                            project_name=self._project_display_name(),
                            on_log=self.log,
                        )
                        messagebox.showerror("Ghép video thất bại", msg)

            self.root.after(0, _finish)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_post_assemble_batch(self) -> None:
        self.refresh_post_batch_queue(preserve_status=False)
        with self._post_batch_lock:
            selected_items = [item for item in self._post_batch_items if item.include]
        if not selected_items:
            messagebox.showwarning(
                "Chưa chọn kịch bản",
                "Hãy tick chọn ít nhất 1 file JSON trong hàng đợi Tab 5 để ghép video.",
            )
            return

        runnable = [it for it in selected_items if it.data is not None and it.ready_shots > 0]
        unrunnable = [it for it in selected_items if it.data is None or it.ready_shots <= 0]
        partial = [it for it in runnable if it.missing_shot_ids]

        if not runnable:
            messagebox.showwarning(
                "Chưa có video",
                "Các kịch bản đã chọn chưa có phân cảnh nào render xong để ghép video.",
            )
            return

        if unrunnable or partial:
            lines: list[str] = []
            if unrunnable:
                skip_names = ", ".join(it.path.name for it in unrunnable[:5])
                if len(unrunnable) > 5:
                    skip_names += f" (+{len(unrunnable) - 5})"
                lines.append(f"• Bỏ qua {len(unrunnable)} kịch bản chưa có video/lỗi JSON: {skip_names}")
            if partial:
                part_names = ", ".join(
                    f"{it.path.name} ({it.ready_shots}/{it.total_shots})" for it in partial[:5]
                )
                if len(partial) > 5:
                    part_names += f" (+{len(partial) - 5})"
                lines.append(f"• {len(partial)} kịch bản thiếu một số cảnh sẽ ghép các cảnh hiện có: {part_names}")
            lines.append(f"\nBạn có muốn tiếp tục ghép {len(runnable)} kịch bản sẵn sàng không?")
            if not messagebox.askyesno("Xác nhận ghép hàng loạt", "\n".join(lines)):
                return

        burn_sub = bool(self.var_post_burn_sub.get())
        ui_show_item_title = bool(self.var_post_show_item_title.get())
        try:
            ui_fade_out_sec = max(0.0, float(self.var_post_audio_fade_out.get() or 0.0))
        except (TypeError, ValueError):
            ui_fade_out_sec = 0.0
        auto_srt = bool(self.var_post_auto_srt.get())
        style = self._current_subtitle_style()
        title_style = build_item_title_style(style)
        crf = self._current_post_crf()
        tts_cfg = self._current_tts_dub_config()
        bgm_cfg = self._current_bgm_config()
        outro_cfg = self._current_outro_config()
        export_voice_wav = bool(self.var_post_export_voice_wav.get())
        outputs_dir = self.outputs_dir

        # Preserve user's manual clip/sub edits when running a single queued script matching current editor
        custom_single_clips: list[ClipSpec] | None = None
        custom_single_subs: list[SubtitleEntry] | None = None
        custom_single_out: pathlib.Path | None = None
        if (
            len(runnable) == 1
            and self.script_path is not None
            and self._norm_path_key(self.script_path) == self._norm_path_key(runnable[0].path)
            and self._post_clips
        ):
            snap_clips = [c for c in self._post_clips if c.include and c.video_path.is_file()]
            if snap_clips:
                custom_single_clips = snap_clips
                if self.var_post_sub_source.get() == "srt" or runnable[0].missing_shot_ids:
                    if self.var_post_sub_source.get() == "srt":
                        custom_single_subs = list(self._post_subs)
                    else:
                        custom_single_subs, _ = build_timeline_subtitles(
                            snap_clips, use_actual_duration=True
                        )
                else:
                    custom_single_subs = list(self._post_subs)
                out_raw = self.var_post_output_path.get().strip()
                if out_raw:
                    custom_single_out = pathlib.Path(out_raw)

        with self._post_batch_lock:
            for it in unrunnable:
                if it.status != "error":
                    it.status = "skipped"
                    it.status_detail = "⏭ Bỏ qua (chưa có video)"
            for it in runnable:
                it.status = "pending"
                it.status_detail = "⏳ Chờ ghép..."
                it.error = ""
        self._render_post_batch_tree()

        self.post_cancel_event.clear()
        self._set_post_running_ui(True)
        self._set_progress(0.0, f"Đang chuẩn bị ghép hàng loạt {len(runnable)} kịch bản...")
        self.log(f"[Hậu kỳ hàng loạt] Bắt đầu ghép {len(runnable)} file JSON bằng cấu hình Tab 5.")

        def _worker() -> None:
            bgm_used_tracks: set[pathlib.Path] = set()
            outro_used_tracks: set[pathlib.Path] = set()
            done_count = 0
            failed_list: list[tuple[str, str]] = []
            last_ok_output: pathlib.Path | None = None
            total = len(runnable)

            for idx, item in enumerate(runnable):
                if self.post_cancel_event.is_set():
                    with self._post_batch_lock:
                        for rem in runnable[idx:]:
                            rem.status = "cancelled"
                            rem.status_detail = "⏹ Đã hủy"
                    self._schedule_render_post_batch()
                    break

                with self._post_batch_lock:
                    item.status = "running"
                    item.status_detail = f"🎬 Đang ghép ({idx + 1}/{total})..."
                self._schedule_render_post_batch()

                data = item.data or {}
                if custom_single_clips is not None:
                    ready_clips = list(custom_single_clips)
                    entries = list(custom_single_subs or [])
                else:
                    ready_clips, _ = build_script_post_clips(data, outputs_dir, item.project_id)
                    entries, _ = build_timeline_subtitles(ready_clips, use_actual_duration=True)

                if not ready_clips:
                    with self._post_batch_lock:
                        item.status = "skipped"
                        item.status_detail = "⏭ Bỏ qua (không còn file video)"
                    self._schedule_render_post_batch()
                    continue

                eff_show_title, eff_fade_out, eff_fade_in = resolve_post_script_audio_title_options(
                    data,
                    ui_show_item_title=ui_show_item_title,
                    ui_fade_out_sec=ui_fade_out_sec,
                )
                out_mp4 = (
                    custom_single_out
                    if custom_single_out is not None
                    else compute_post_output_path(
                        outputs_dir,
                        item.project_id,
                        burn_subtitles=burn_sub,
                        show_item_title=eff_show_title,
                        tts_enabled=bool(tts_cfg.enabled),
                    )
                )
                srt_out = out_mp4.with_suffix(".srt") if auto_srt else None
                voice_wav_out = (
                    out_mp4.with_name(f"{out_mp4.stem}_voice.wav")
                    if (tts_cfg.enabled and export_voice_wav)
                    else None
                )
                novoice_wav_out = (
                    out_mp4.with_name(f"{out_mp4.stem}_novoice.wav")
                    if export_voice_wav
                    else None
                )

                def _item_progress(pct: float, msg_p: str, _i: int = idx, _name: str = item.path.name) -> None:
                    overall = ((_i + max(0.0, min(100.0, float(pct))) / 100.0) / total) * 100.0
                    self._set_progress(overall, f"[{_i + 1}/{total}] {_name}: {msg_p}")

                self.log(
                    f"[Hậu kỳ hàng loạt {idx + 1}/{total}] Đang ghép {item.path.name} ({len(ready_clips)} cảnh) -> {out_mp4}"
                )
                ok, msg = assemble_video_with_subtitles(
                    ready_clips,
                    out_mp4,
                    burn_subtitles=burn_sub,
                    subtitle_entries=entries,
                    subtitle_style=style,
                    show_item_title=eff_show_title,
                    item_title_style=title_style,
                    export_srt_path=srt_out,
                    export_voice_wav_path=voice_wav_out,
                    export_novoice_wav_path=novoice_wav_out,
                    clip_audio_fade_out_sec=eff_fade_out,
                    clip_audio_fade_in_sec=eff_fade_in,
                    tts_config=tts_cfg,
                    bgm_config=bgm_cfg,
                    bgm_used_tracks=bgm_used_tracks,
                    outro_config=outro_cfg,
                    outro_used_tracks=outro_used_tracks,
                    crf=crf,
                    on_progress=_item_progress,
                    cancel_event=self.post_cancel_event,
                )

                if ok:
                    actual_out = out_mp4
                    if " -> " in msg:
                        cand = pathlib.Path(msg.rsplit(" -> ", 1)[-1].strip())
                        if cand.is_file():
                            actual_out = cand
                    with self._post_batch_lock:
                        item.status = "done"
                        item.output_path = actual_out
                        item.status_detail = f"✅ Xong: {actual_out.name}"
                    done_count += 1
                    last_ok_output = actual_out
                    self.log(f"[Hậu kỳ hàng loạt - {item.path.name}] {msg}")
                elif self.post_cancel_event.is_set():
                    with self._post_batch_lock:
                        item.status = "cancelled"
                        item.status_detail = "⏹ Đã hủy"
                        for rem in runnable[idx + 1 :]:
                            rem.status = "cancelled"
                            rem.status_detail = "⏹ Đã hủy"
                    self.log(f"[Hậu kỳ hàng loạt] Đã hủy tại {item.path.name}.")
                    self._schedule_render_post_batch()
                    break
                else:
                    with self._post_batch_lock:
                        item.status = "error"
                        item.error = msg
                        item.status_detail = f"❌ Lỗi: {msg[:80]}"
                    failed_list.append((item.path.name, msg))
                    self.log(f"[Lỗi hậu kỳ hàng loạt - {item.path.name}] {msg}")
                self._schedule_render_post_batch()

            def _finish() -> None:
                try:
                    if not self.root.winfo_exists():
                        return
                except tk.TclError:
                    return
                self._set_post_running_ui(False)
                self._render_post_batch_tree()
                if last_ok_output is not None:
                    self._post_last_output = last_ok_output
                if self.catalog_snapshot is not None and not self._catalog_scanning:
                    self.refresh_catalog_tab(async_scan=True)

                if self.post_cancel_event.is_set():
                    self._set_progress(0.0, f"Đã hủy (xong {done_count}/{total} kịch bản)")
                    return

                summary_msg = f"Đã ghép xong {done_count}/{total} kịch bản JSON."
                if failed_list:
                    err_lines = "\n".join(f"• {name}: {err}" for name, err in failed_list[:5])
                    if len(failed_list) > 5:
                        err_lines += f"\n... (+{len(failed_list) - 5} lỗi khác)"
                    full_msg = f"{summary_msg}\nLỗi ({len(failed_list)}):\n{err_lines}"
                    self._set_progress(100.0 if done_count > 0 else 0.0, summary_msg)
                    self.notifier.notify_error(
                        title=f"Hậu kỳ hàng loạt xong {done_count}/{total} (có {len(failed_list)} lỗi)",
                        error_msg=err_lines,
                        project_name=f"Batch {total} JSON",
                        on_log=self.log,
                    )
                    if done_count > 0:
                        messagebox.showwarning("Hậu kỳ hàng loạt có lỗi", full_msg)
                    else:
                        messagebox.showerror("Hậu kỳ hàng loạt thất bại", full_msg)
                else:
                    self._set_progress(100.0, summary_msg)
                    self.notifier.notify_complete(
                        title=f"Hậu kỳ hàng loạt hoàn tất ({done_count}/{total} JSON)",
                        details=summary_msg,
                        project_name=f"Batch {total} JSON",
                        on_log=self.log,
                    )
                    messagebox.showinfo("Hậu kỳ hàng loạt hoàn tất", summary_msg)

            try:
                self.root.after(0, _finish)
            except tk.TclError:
                pass

        threading.Thread(target=_worker, daemon=True).start()

    def _on_export_srt(self) -> None:
        self._on_post_export_srt()

    def _on_merge_videos(self) -> None:
        self._on_post_assemble_video()

    # ------------------------------------------------------------------
    # Multi-JSON Batch Production Tab 6 Actions
    # ------------------------------------------------------------------
    def _on_quick_pick_batch_scripts(self) -> None:
        added = self._on_batch_add_files()
        if added > 0 and hasattr(self, "tab_batch"):
            self.notebook.select(self.tab_batch)

    def add_batch_script_paths(self, paths: list[pathlib.Path]) -> int:
        """Add script JSON paths to the batch queue without duplicates and refresh Tab 6."""
        seen: set[pathlib.Path] = set()
        for existing in self.batch_script_paths:
            try:
                seen.add(existing.resolve())
            except Exception:
                seen.add(existing)

        added = 0
        for raw_p in paths:
            p = pathlib.Path(raw_p)
            if not p.is_file():
                continue
            try:
                rp = p.resolve()
            except Exception:
                rp = p
            if rp in seen:
                continue
            seen.add(rp)
            self.batch_script_paths.append(p)
            added += 1

        if hasattr(self, "tree_batch_scripts"):
            self.refresh_batch_tab(keep_live_status=False)
        if added > 0:
            self.log(f"[Sản xuất hàng loạt] Đã thêm {added} kịch bản JSON vào hàng đợi.")
        return added

    def _on_batch_add_files(self) -> int:
        if self.is_running:
            return 0
        chosen = filedialog.askopenfilenames(
            title="Chọn nhiều file kịch bản JSON cùng lúc",
            initialdir=str(PROJECT_ROOT / "kich-ban"),
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )
        if not chosen:
            return 0
        return self.add_batch_script_paths([pathlib.Path(p) for p in chosen])

    def _on_batch_add_current(self) -> None:
        if self.is_running:
            return
        if not self.script_path or not self.script_path.is_file():
            messagebox.showinfo("Thông báo", "Kịch bản hiện tại chưa được lưu thành file JSON.")
            return
        added = self.add_batch_script_paths([self.script_path])
        if added == 0:
            self.log("[Sản xuất hàng loạt] Kịch bản hiện tại đã có trong hàng đợi.")

    def _on_batch_move(self, delta: int) -> None:
        if self.is_running or not hasattr(self, "tree_batch_scripts"):
            return
        sel = [int(i) for i in self.tree_batch_scripts.selection() if i.isdigit()]
        if len(sel) != 1:
            return
        idx = sel[0]
        target = idx + delta
        if not (0 <= idx < len(self.batch_script_paths) and 0 <= target < len(self.batch_script_paths)):
            return
        self.batch_script_paths[idx], self.batch_script_paths[target] = (
            self.batch_script_paths[target],
            self.batch_script_paths[idx],
        )
        self.refresh_batch_tab(keep_live_status=False)
        if self.tree_batch_scripts.exists(str(target)):
            self.tree_batch_scripts.selection_set(str(target))

    def _on_batch_remove_selected(self) -> None:
        if self.is_running or not hasattr(self, "tree_batch_scripts"):
            return
        indices = sorted(
            {int(i) for i in self.tree_batch_scripts.selection() if i.isdigit()},
            reverse=True,
        )
        if not indices:
            return
        for idx in indices:
            if 0 <= idx < len(self.batch_script_paths):
                self.batch_script_paths.pop(idx)
        self.refresh_batch_tab(keep_live_status=False)

    def _on_batch_clear(self) -> None:
        if self.is_running:
            return
        self.batch_script_paths.clear()
        self.batch_plan = None
        if hasattr(self, "tree_batch_scripts"):
            self.refresh_batch_tab(keep_live_status=False)

    def _on_batch_open_selected_script(self) -> None:
        if not hasattr(self, "tree_batch_scripts"):
            return
        sel = [int(i) for i in self.tree_batch_scripts.selection() if i.isdigit()]
        if not sel:
            return
        idx = sel[0]
        if 0 <= idx < len(self.batch_script_paths):
            self.load_script_file(self.batch_script_paths[idx])
            self.notebook.select(self.tab_shots)

    def _schedule_refresh_batch_live(self) -> None:
        if not hasattr(self, "tree_batch_scripts"):
            return
        if threading.current_thread() is threading.main_thread():
            self.refresh_batch_tab(keep_live_status=True)
        else:
            self.root.after(0, lambda: self.refresh_batch_tab(keep_live_status=True))

    def refresh_batch_tab(self, keep_live_status: bool = False) -> None:
        """Rebuild or re-render the multi-JSON batch queue and missing reference image table."""
        if not hasattr(self, "tree_batch_scripts"):
            return

        sel_indices = [i for i in self.tree_batch_scripts.selection()]
        for iid in self.tree_batch_scripts.get_children():
            self.tree_batch_scripts.delete(iid)
        for iid in self.tree_batch_assets.get_children():
            self.tree_batch_assets.delete(iid)

        if not self.batch_script_paths:
            self.batch_plan = None
            self.var_batch_summary.set(
                "Chưa chọn kịch bản nào. Bấm '+ Chọn nhiều file JSON...' để thêm vào hàng đợi sản xuất."
            )
            return

        load_errors: list[tuple[pathlib.Path, str]] = []
        if not keep_live_status or self.batch_plan is None:
            force_last = True if bool(self.var_batch_asmr_last_frame.get()) else None
            rand_dur = (5.0, 10.0) if bool(self.var_batch_random_duration.get()) else None
            plan, load_errors = build_batch_plan(
                self.batch_script_paths,
                assets_dir=self.assets_dir,
                outputs_dir=self.outputs_dir,
                overwrite_done=bool(self.var_overwrite_done.get()),
                include_missing_assets=True,
                force_asmr_last_frame=force_last,
                randomize_duration_range=rand_dur,
            )
            self.batch_plan = plan
        else:
            plan = self.batch_plan

        phase_labels = {
            "pending": "⏳ Chờ sản xuất",
            "assets": "🎨 Đang tạo ảnh...",
            "rendering": "🎬 Đang render video...",
            "merging": "🎞 Đang ghép VietSub...",
            "done": "✓ Hoàn tất",
            "error": "✗ Có lỗi",
            "stopped": "⏹ Đã dừng",
        }
        for idx, item in enumerate(plan.scripts):
            miss_n = len(item.missing_asset_ids)
            if miss_n == 0:
                asset_col = f"✓ Đủ ({item.total_assets})"
            elif item.missing_prompt_asset_ids:
                asset_col = f"Thiếu {miss_n} ({len(item.missing_prompt_asset_ids)} thiếu prompt)"
            else:
                asset_col = f"Thiếu {miss_n} (sẵn sàng tạo)"

            shots_col = f"{item.done_shots}/{item.total_shots} xong"
            if item.pending_shot_indices:
                shots_col += f" ({len(item.pending_shot_indices)} chờ)"

            phase_txt = phase_labels.get(item.status, item.status)
            if item.status_detail:
                phase_txt = f"{phase_txt} • {item.status_detail}"

            self.tree_batch_scripts.insert(
                "",
                tk.END,
                iid=str(idx),
                values=(
                    idx + 1,
                    item.path.name,
                    f"{item.project_title} [{item.project_id}]",
                    asset_col,
                    shots_col,
                    phase_txt,
                ),
            )

        for iid in sel_indices:
            if self.tree_batch_scripts.exists(iid):
                self.tree_batch_scripts.selection_add(iid)

        auto_assets = bool(self.var_batch_auto_assets.get())
        asset_status_labels = {
            "pending": "⏳ Chờ tạo" if auto_assets else "⏭ Bỏ qua (tắt tự tạo)",
            "running": "🎨 Đang tạo...",
            "done": "✓ Đã tạo xong",
            "error": "✗ Lỗi",
            "missing_prompt": "⚠ Thiếu gen_prompt",
            "missing_local": "📷 Thiếu ảnh chụp thật",
            "waiting_local": "⏳ Chờ ảnh chụp thật",
            "skipped": "⏭ Bỏ qua",
        }
        for idx, task in enumerate(plan.asset_tasks):
            if task.source_mode == "local":
                method = "Ảnh chụp thật (local)"
            else:
                method = "Edit Image" if task.edit_refs else "T2I (Text-to-Image)"
            if task.depends_on:
                method += f" (sau {', '.join(task.depends_on[:2])})"
            st_lbl = asset_status_labels.get(task.status, task.status)
            if task.worker_id and task.status in ("running", "done"):
                st_lbl = f"{st_lbl} [{task.worker_id}]"
            elif task.error and task.status == "error":
                st_lbl = f"✗ {task.error[:38]}"

            self.tree_batch_assets.insert(
                "",
                tk.END,
                iid=str(idx),
                values=(
                    task.ref_id,
                    task.dest_path.name,
                    method,
                    ", ".join(task.script_names),
                    st_lbl,
                ),
            )

        summary_parts = [
            f"📚 {len(plan.scripts)} kịch bản",
            f"🎬 {plan.total_pending_shots}/{plan.total_shots} cảnh cần render ({plan.total_done_shots} đã xong)",
        ]
        if auto_assets:
            summary_parts.append(f"🖼 {plan.generatable_assets_count} ảnh cần tự tạo")
            if plan.unprompted_missing_assets_count > 0:
                summary_parts.append(f"⚠ {plan.unprompted_missing_assets_count} ảnh thiếu gen_prompt")
        else:
            summary_parts.append(f"🖼 Tắt tự tạo ảnh ({len(plan.asset_tasks)} ảnh thiếu)")
        if plan.duplicate_project_ids:
            summary_parts.append(
                f"⚠ Trùng project.id: {', '.join(plan.duplicate_project_ids.keys())}"
            )
        if load_errors:
            summary_parts.append(f"✗ {len(load_errors)} file lỗi đọc JSON")
        self.var_batch_summary.set("  |  ".join(summary_parts))

    def _on_toggle_batch_auto_merge(self) -> None:
        if self.var_batch_auto_merge.get():
            self.var_batch_auto_merge_dub_nosub.set(False)

    def _on_toggle_batch_auto_merge_dub_nosub(self) -> None:
        if self.var_batch_auto_merge_dub_nosub.get():
            self.var_batch_auto_merge.set(False)

    def _on_start_batch_production(self) -> None:
        if self.is_running:
            return
        if not self.batch_script_paths:
            messagebox.showinfo(
                "Chưa có kịch bản",
                "Hãy bấm '+ Chọn nhiều file JSON...' để chọn ít nhất 1 file kịch bản trước.",
            )
            return

        overwrite_done = bool(self.var_overwrite_done.get())
        auto_assets = bool(self.var_batch_auto_assets.get())
        continue_on_error = bool(self.var_batch_continue_on_error.get())
        auto_merge_sub = bool(self.var_batch_auto_merge.get())
        auto_merge_dub_nosub = bool(self.var_batch_auto_merge_dub_nosub.get())
        auto_merge = auto_merge_sub or auto_merge_dub_nosub

        force_last = True if bool(self.var_batch_asmr_last_frame.get()) else None
        rand_dur = (5.0, 10.0) if bool(self.var_batch_random_duration.get()) else None
        plan, load_errors = build_batch_plan(
            self.batch_script_paths,
            assets_dir=self.assets_dir,
            outputs_dir=self.outputs_dir,
            overwrite_done=overwrite_done,
            include_missing_assets=True,
            force_asmr_last_frame=force_last,
            randomize_duration_range=rand_dur,
        )
        if load_errors:
            err_msg = "\n".join(f"• {p.name}: {err}" for p, err in load_errors[:6])
            messagebox.showerror("Lỗi đọc file JSON", f"Không thể đọc các file sau:\n{err_msg}")
            return

        if not auto_assets:
            for t in plan.asset_tasks:
                if t.can_generate:
                    t.status = "skipped"

        self.batch_plan = plan
        self.refresh_batch_tab(keep_live_status=True)

        if plan.duplicate_project_ids:
            dup_lines = [
                f"• {pid}: {', '.join(files)}"
                for pid, files in plan.duplicate_project_ids.items()
            ]
            cont = messagebox.askyesno(
                "Cảnh báo trùng Project ID",
                "Các file JSON sau dùng chung 'project.id' (có thể ghi đè state.json và file video của nhau):\n\n"
                + "\n".join(dup_lines)
                + "\n\nBạn vẫn muốn tiếp tục sản xuất?",
            )
            if not cont:
                return

        assets_to_gen = [t for t in plan.asset_tasks if t.can_generate] if auto_assets else []
        unprompted = [t for t in plan.asset_tasks if not t.can_generate]
        if auto_assets and unprompted:
            miss_lines = []
            for t in unprompted[:8]:
                tag = (
                    "ảnh chụp thật"
                    if t.status == "missing_local"
                    else ("chờ ảnh chụp thật" if t.status == "waiting_local" else "thiếu gen_prompt")
                )
                miss_lines.append(f"• {t.ref_id} ({tag} — {', '.join(t.script_names)})")
            if len(unprompted) > 8:
                miss_lines.append(f"... và {len(unprompted) - 8} ảnh khác.")
            cont = messagebox.askyesno(
                "Thiếu ảnh nguồn / gen_prompt",
                "Các ảnh tham chiếu sau đang thiếu file đầu vào hoặc thiếu 'gen_prompt' để tự tạo:\n\n"
                + "\n".join(miss_lines)
                + "\n\nBạn vẫn muốn tiếp tục (các cảnh dùng ảnh thiếu sẽ báo lỗi nếu chưa có file)?",
            )
            if not cont:
                return

        if len(assets_to_gen) == 0 and plan.total_pending_shots == 0 and not auto_merge:
            messagebox.showinfo(
                "Thông báo",
                "Tất cả ảnh tham chiếu và cảnh video của các kịch bản đã hoàn thành từ trước.",
            )
            return

        if assets_to_gen or plan.total_pending_shots > 0:
            counts = self.pool.summary_counts()
            if counts["ready"] == 0 and counts["busy"] == 0 and counts["connecting"] == 0:
                messagebox.showwarning(
                    "Chưa có kết nối GPU",
                    "Chưa có phiên ComfyUI nào đang kết nối.\n"
                    "Hãy mở GPU hoặc bấm 'Kết nối nhanh' ở thanh trên hoặc Tab 1 trước khi sản xuất.",
                )
                return

        settings = self._current_render_settings()
        burn_sub = False if auto_merge_dub_nosub else bool(self.var_post_burn_sub.get())
        show_item_title = bool(self.var_batch_show_item_title.get())
        auto_srt = bool(self.var_post_auto_srt.get())
        sub_style = self._current_subtitle_style()
        post_crf = self._current_post_crf()
        tts_cfg = self._current_tts_dub_config()
        if auto_merge_dub_nosub:
            tts_cfg.enabled = True
        bgm_cfg = self._current_bgm_config()
        outro_cfg = self._current_outro_config()
        export_voice_wav = bool(self.var_post_export_voice_wav.get())

        self._start_batch_production_worker(
            plan=plan,
            assets_to_gen=assets_to_gen,
            settings=settings,
            overwrite_done=overwrite_done,
            continue_on_error=continue_on_error,
            auto_merge=auto_merge,
            burn_sub=burn_sub,
            show_item_title=show_item_title,
            auto_srt=auto_srt,
            sub_style=sub_style,
            post_crf=post_crf,
            tts_config=tts_cfg,
            bgm_config=bgm_cfg,
            outro_config=outro_cfg,
            export_voice_wav=export_voice_wav,
        )

    def _start_batch_production_worker(
        self,
        plan: BatchProductionPlan,
        assets_to_gen: list[BatchAssetTask],
        settings: RenderSettings,
        overwrite_done: bool,
        continue_on_error: bool,
        auto_merge: bool,
        burn_sub: bool,
        show_item_title: bool,
        auto_srt: bool,
        sub_style: SubtitleStyle,
        post_crf: int,
        tts_config: TtsDubConfig | None = None,
        bgm_config: BgmConfig | None = None,
        outro_config: OutroConfig | None = None,
        export_voice_wav: bool = True,
    ) -> None:
        self.cancel_event.clear()
        self._set_running_ui(True)

        total_assets = len(assets_to_gen)
        total_work = max(1, total_assets + plan.total_pending_shots)
        work_done = {"n": 0, "assets_done": 0}
        work_lock = threading.Lock()

        def _coordinator() -> None:
            t0 = time.monotonic()
            asset_errors: dict[str, str] = {}
            aborted_after_assets = False

            try:
                # ------------------------------------------------------
                # Phase 1: Auto-generate missing reference images
                # ------------------------------------------------------
                if assets_to_gen:
                    self.log(
                        f"[Sản xuất hàng loạt] Bước 1/2: Tự động tạo {total_assets} ảnh tham chiếu còn thiếu..."
                    )
                    for item in plan.scripts:
                        if item.missing_asset_ids and any(
                            t.ref_id in item.missing_asset_ids for t in assets_to_gen
                        ):
                            item.status = "assets"
                            item.status_detail = "Đang tạo ảnh tham chiếu..."
                    self._schedule_refresh_batch_live()
                    self._set_progress(0.0, f"Bước 1/2: Đang tạo {total_assets} ảnh tham chiếu...")

                    asset_jobs = build_asset_pool_jobs(assets_to_gen)

                    def _on_asset_start(job: PoolJob, rt: ProfileRuntime) -> None:
                        task: BatchAssetTask = job.payload
                        task.status = "running"
                        task.worker_id = rt.profile_id
                        self._schedule_refresh_batch_live()

                    def _run_asset(job: PoolJob, rt: ProfileRuntime) -> pathlib.Path | None:
                        task: BatchAssetTask = job.payload
                        info = {
                            "file": task.file_spec,
                            "gen_prompt": task.gen_prompt,
                            "edit_refs": list(task.edit_refs),
                            "source_mode": task.source_mode,
                            "crop_to_aspect": task.crop_to_aspect,
                            "edit_refs_required": task.edit_refs_required,
                        }
                        return self._generate_asset_on_worker(
                            ref_id=task.ref_id,
                            info=info,
                            aspect_ratio=task.aspect_ratio,
                            project_id=task.project_id,
                            assets_map=task.source_assets_map,
                            dest_path=task.dest_path,
                            rt=rt,
                            skip_if_exists=True,
                        )

                    def _on_asset_done(
                        job: PoolJob, rt: ProfileRuntime, dest: pathlib.Path | None
                    ) -> None:
                        task: BatchAssetTask = job.payload
                        task.status = "done"
                        task.worker_id = rt.profile_id
                        with work_lock:
                            work_done["n"] += 1
                            work_done["assets_done"] += 1
                            cur = work_done["n"]
                            ad = work_done["assets_done"]
                        self._set_progress(
                            (cur / total_work) * 100.0,
                            f"Bước 1/2: Tạo ảnh {ad}/{total_assets} ({task.ref_id})",
                        )
                        if dest is not None:
                            self.log(f"[OK - {rt.profile_id}] Đã tạo ảnh {task.ref_id} -> {dest}")
                        self._schedule_refresh_batch_live()
                        if self.script_data:
                            self.root.after(0, self.refresh_assets_tree)

                    def _on_asset_requeue(
                        job: PoolJob, rt: ProfileRuntime, exc: Exception
                    ) -> None:
                        task: BatchAssetTask = job.payload
                        task.status = "pending"
                        task.worker_id = ""
                        self.log(
                            f"[Cảnh báo - {rt.profile_id}] Mất kết nối khi tạo ảnh {task.ref_id}: {exc} -> Đẩy lại sang GPU khác!"
                        )
                        self._schedule_refresh_batch_live()

                    def _on_asset_err(
                        job: PoolJob, rt: ProfileRuntime | None, exc: Exception
                    ) -> None:
                        task: BatchAssetTask = job.payload
                        task.status = "error"
                        task.error = str(exc)
                        task.worker_id = rt.profile_id if rt else ""
                        wname = rt.profile_id if rt else "pool"
                        self.log(f"[Lỗi tạo ảnh - {wname}] {task.ref_id}: {exc}")
                        self._schedule_refresh_batch_live()

                    asset_summary = self.pool.run_batch_parallel(
                        jobs=asset_jobs,
                        run_fn=_run_asset,
                        cancel_event=self.cancel_event,
                        on_job_start=_on_asset_start,
                        on_job_done=_on_asset_done,
                        on_job_error=_on_asset_err,
                        on_job_requeue=_on_asset_requeue,
                        on_worker_change=self._schedule_refresh_profiles,
                    )
                    asset_errors = dict(asset_summary.get("failed") or {})

                    for item in plan.scripts:
                        if item.status == "assets":
                            item.status = "pending" if item.pending_shot_indices else "done"
                            item.status_detail = ""
                    self._schedule_refresh_batch_live()

                    if self.cancel_event.is_set():
                        for item in plan.scripts:
                            if item.status != "done":
                                item.status = "stopped"
                                item.status_detail = "Đã dừng"
                        self._schedule_refresh_batch_live()
                        self._set_progress(0.0, "Đã dừng sản xuất hàng loạt")
                        self.log("[Sản xuất hàng loạt] Đã dừng ở bước tạo ảnh tham chiếu.")
                        return

                    if asset_errors and not continue_on_error:
                        aborted_after_assets = True
                        for item in plan.scripts:
                            if item.status != "done":
                                item.status = "stopped"
                                item.status_detail = "Dừng do lỗi tạo ảnh"
                        self._schedule_refresh_batch_live()

                # ------------------------------------------------------
                # Phase 2: Cross-script global multi-GPU video rendering
                # (No per-script idle barrier: idle GPUs immediately pick
                # up shots from subsequent JSON files while earlier files
                # finish their tail shots; completed scripts auto-merge
                # immediately on a background CPU queue.)
                # ------------------------------------------------------
                if not aborted_after_assets:
                    total_scripts = len(plan.scripts)
                    if self.cancel_event.is_set():
                        for rem in plan.scripts:
                            if rem.status != "done":
                                rem.status = "stopped"
                                rem.status_detail = "Đã dừng"
                        self._schedule_refresh_batch_live()
                    else:
                        ctx_lock = threading.Lock()
                        state_by_pid: dict[
                            str, tuple[dict[str, dict[str, Any]], threading.RLock]
                        ] = {}
                        script_contexts: dict[int, dict[str, Any]] = {}
                        pending_by_script: dict[int, list[int]] = {}

                        for s_idx, item in enumerate(plan.scripts):
                            pid = item.project_id
                            if pid not in state_by_pid:
                                state_by_pid[pid] = (
                                    load_project_state(self.outputs_dir, pid),
                                    threading.RLock(),
                                )
                            script_state, script_lock = state_by_pid[pid]
                            pending_indices, done_cnt = compute_pending_shot_indices(
                                item.data, script_state, overwrite_done=overwrite_done
                            )
                            item.done_shots = done_cnt
                            item.pending_shot_indices = pending_indices
                            item.rendered_ok = 0
                            item.rendered_failed = 0
                            pending_by_script[s_idx] = pending_indices

                            output_dir = self.outputs_dir / pid
                            if pending_indices:
                                output_dir.mkdir(parents=True, exist_ok=True)
                                item.status = "pending"
                                item.status_detail = f"Chờ GPU (0/{len(pending_indices)} cảnh)"
                            else:
                                item.status = "done"
                                item.status_detail = "Đã xong từ trước"

                            def _save_item_state(
                                _st: dict[str, dict[str, Any]] = script_state,
                                _lk: threading.RLock = script_lock,
                                _pid: str = pid,
                            ) -> None:
                                with _lk:
                                    save_project_state(self.outputs_dir, _pid, _st)
                                    cur_pid = (
                                        str((self.script_data.get("project") or {}).get("id") or "")
                                        if self.script_data
                                        else ""
                                    )
                                    if cur_pid == _pid:
                                        with self._state_lock:
                                            self.render_state = {
                                                k: dict(v) for k, v in _st.items()
                                            }
                                        self.root.after(0, self.refresh_shots_tree)

                            script_contexts[s_idx] = {
                                "item": item,
                                "order": s_idx + 1,
                                "state": script_state,
                                "lock": script_lock,
                                "output_dir": output_dir,
                                "save_fn": _save_item_state,
                                "total_pending": len(pending_indices),
                                "completed": 0,
                                "failed": 0,
                                "started": False,
                                "merge_enqueued": False,
                            }

                        self._schedule_refresh_batch_live()

                        # Background sequential CPU merge worker so GPUs never stall for PyAV post-processing
                        merge_queue: queue.Queue[int | None] = queue.Queue()
                        merge_thread: threading.Thread | None = None
                        batch_bgm_used: set[pathlib.Path] = set()
                        batch_outro_used: set[pathlib.Path] = set()

                        def _merge_script_ctx(script_idx: int) -> None:
                            ctx = script_contexts[script_idx]
                            item: BatchScriptItem = ctx["item"]
                            if self.cancel_event.is_set():
                                return
                            ready_clips: list[ClipSpec] = []
                            item_choice_hook = str(
                                (item.data.get("project") or {}).get("choice_hook") or ""
                            ).strip()
                            with ctx["lock"]:
                                st_snapshot = {
                                    k: dict(v) for k, v in ctx["state"].items()
                                }
                            for sh in item.data.get("shots") or []:
                                sid = sh["id"]
                                out_f = str((st_snapshot.get(sid) or {}).get("output_file") or "")
                                vp = (
                                    pathlib.Path(out_f)
                                    if out_f and pathlib.Path(out_f).is_file()
                                    else (self.outputs_dir / item.project_id / f"{sid}.mp4")
                                )
                                if vp.is_file():
                                    ready_clips.append(
                                        ClipSpec(
                                            clip_id=sid,
                                            title=sh.get("title", sid),
                                            video_path=vp,
                                            subs=list(sh.get("subs") or []),
                                            nominal_duration=float(sh.get("duration", 0)),
                                            include=True,
                                            header_text=item_choice_hook,
                                        )
                                    )
                            if not ready_clips:
                                with ctx_lock:
                                    item.status = "done"
                                    item.status_detail = (
                                        "Đã xong từ trước"
                                        if ctx["total_pending"] == 0
                                        else f"Xong {ctx['completed']}/{ctx['total_pending']} cảnh"
                                    )
                                self._schedule_refresh_batch_live()
                                return

                            with ctx_lock:
                                item.status = "merging"
                                item.status_detail = f"Đang ghép {len(ready_clips)} cảnh..."
                            self._schedule_refresh_batch_live()

                            eff_show_title = bool(
                                show_item_title
                                or (item.data.get("project") or {}).get("show_item_title", False)
                            )
                            proj_meta = item.data.get("project") or {}
                            try:
                                eff_fade_out = max(
                                    0.0, float(proj_meta.get("audio_fade_out_sec") or 0.0)
                                )
                            except (TypeError, ValueError):
                                eff_fade_out = 0.0
                            try:
                                eff_fade_in = max(
                                    0.0, float(proj_meta.get("audio_fade_in_sec") or 0.0)
                                )
                            except (TypeError, ValueError):
                                eff_fade_in = 0.0
                            if eff_fade_out > 0.0 and eff_fade_in <= 0.0:
                                eff_fade_in = 0.35
                            if burn_sub or eff_show_title:
                                suffix = "_vietsub_full.mp4"
                            elif tts_config and tts_config.enabled:
                                suffix = "_dub_nosub.mp4"
                            else:
                                suffix = "_merged.mp4"
                            out_mp4 = (
                                self.outputs_dir
                                / item.project_id
                                / f"{item.project_id}{suffix}"
                            )
                            srt_out = out_mp4.with_suffix(".srt") if auto_srt else None
                            voice_wav_out = (
                                out_mp4.with_name(f"{out_mp4.stem}_voice.wav")
                                if (tts_config and tts_config.enabled and export_voice_wav)
                                else None
                            )
                            novoice_wav_out = (
                                out_mp4.with_name(f"{out_mp4.stem}_novoice.wav")
                                if export_voice_wav
                                else None
                            )
                            entries, _ = build_timeline_subtitles(
                                ready_clips, use_actual_duration=True
                            )
                            ok_m, msg_m = assemble_video_with_subtitles(
                                ready_clips,
                                out_mp4,
                                burn_subtitles=burn_sub,
                                subtitle_entries=entries,
                                subtitle_style=sub_style,
                                show_item_title=eff_show_title,
                                item_title_style=build_item_title_style(sub_style),
                                export_srt_path=srt_out,
                                export_voice_wav_path=voice_wav_out,
                                export_novoice_wav_path=novoice_wav_out,
                                clip_audio_fade_out_sec=eff_fade_out,
                                clip_audio_fade_in_sec=eff_fade_in,
                                tts_config=tts_config,
                                bgm_config=bgm_config,
                                bgm_used_tracks=batch_bgm_used,
                                outro_config=outro_config,
                                outro_used_tracks=batch_outro_used,
                                crf=post_crf,
                                cancel_event=self.cancel_event,
                            )
                            if ok_m:
                                with ctx_lock:
                                    item.merged_output = out_mp4
                                    item.status = "done"
                                    item.status_detail = f"Đã ghép: {out_mp4.name}"
                                self.log(f"[Hậu kỳ - {item.path.name}] {msg_m}")
                            elif not self.cancel_event.is_set():
                                with ctx_lock:
                                    item.status = "error"
                                    item.status_detail = f"Lỗi ghép: {msg_m}"
                                self.log(f"[Lỗi hậu kỳ - {item.path.name}] {msg_m}")
                            self._schedule_refresh_batch_live()

                        def _merge_worker() -> None:
                            while True:
                                s_idx_item = merge_queue.get()
                                try:
                                    if s_idx_item is None:
                                        return
                                    if self.cancel_event.is_set():
                                        continue
                                    _merge_script_ctx(s_idx_item)
                                finally:
                                    merge_queue.task_done()

                        if auto_merge:
                            merge_thread = threading.Thread(
                                target=_merge_worker, daemon=True
                            )
                            merge_thread.start()
                            for s_idx, ctx in script_contexts.items():
                                if ctx["total_pending"] == 0 and not self.cancel_event.is_set():
                                    with ctx_lock:
                                        ctx["merge_enqueued"] = True
                                        ctx["item"].status = "merging"
                                        ctx["item"].status_detail = "Chờ ghép video..."
                                    merge_queue.put(s_idx)

                        try:
                            all_shot_jobs = build_cross_script_shot_pool_jobs(
                                plan.scripts,
                                pending_by_script,
                                outputs_dir=self.outputs_dir,
                            )
                            if all_shot_jobs:
                                counts = self.pool.summary_counts()
                                if (
                                    counts["ready"] == 0
                                    and counts["busy"] == 0
                                    and counts["connecting"] == 0
                                ):
                                    no_gpu_msg = (
                                        "Không còn phiên GPU nào hoạt động để xử lý tiếp."
                                    )
                                    for ctx in script_contexts.values():
                                        if ctx["total_pending"] > 0:
                                            ctx["item"].status = "error"
                                            ctx["item"].status_detail = no_gpu_msg
                                            ctx["item"].rendered_failed += ctx["total_pending"]
                                            ctx["failed"] += ctx["total_pending"]
                                    self.log(f"[Lỗi Sản xuất hàng loạt] {no_gpu_msg}")
                                else:
                                    active_scripts = sum(
                                        1
                                        for c in script_contexts.values()
                                        if c["total_pending"] > 0
                                    )
                                    active_gpus = counts["ready"] + counts["busy"]
                                    self.log(
                                        f"[Sản xuất hàng loạt] Bước 2/2: Đẩy toàn bộ {len(all_shot_jobs)} cảnh của "
                                        f"{active_scripts}/{total_scripts} kịch bản vào hàng đợi đa GPU xuyên file "
                                        f"({active_gpus} GPU — không chờ hết file mới chạy file kế)..."
                                    )

                                    def _on_shot_start(
                                        job: PoolJob, rt: ProfileRuntime
                                    ) -> None:
                                        payload: BatchShotJob = job.payload
                                        ctx = script_contexts[payload.script_idx]
                                        item = ctx["item"]
                                        first_start = False
                                        with ctx_lock:
                                            if not ctx["started"]:
                                                ctx["started"] = True
                                                item.status = "rendering"
                                                item.status_detail = (
                                                    f"0/{ctx['total_pending']} cảnh"
                                                )
                                                first_start = True
                                        if first_start:
                                            self.log(
                                                f"[Sản xuất {ctx['order']}/{total_scripts}] "
                                                f"{item.path.name}: bắt đầu render "
                                                f"({ctx['total_pending']} cảnh) trên {rt.profile_id}..."
                                            )
                                        self._schedule_refresh_batch_live()

                                    def _run_batch_shot(
                                        job: PoolJob, rt: ProfileRuntime
                                    ) -> pathlib.Path:
                                        payload: BatchShotJob = job.payload
                                        ctx = script_contexts[payload.script_idx]
                                        item = ctx["item"]
                                        sid = payload.shot_id
                                        s_order = ctx["order"]

                                        def _on_prog(
                                            val: int, max_v: int, _node: str
                                        ) -> None:
                                            if max_v > 0:
                                                rt.current_task = (
                                                    f"{item.project_id}:{sid} ({val}/{max_v})"
                                                )
                                                with work_lock:
                                                    cur = work_done["n"]
                                                self._set_progress(
                                                    (cur / total_work) * 100.0,
                                                    f"[{s_order}/{total_scripts}] {item.path.name} | {rt.profile_id}: {sid} {val}/{max_v}",
                                                )

                                        return self._render_shot_on_worker(
                                            script_data=item.data,
                                            s_idx=payload.shot_idx,
                                            render_state=ctx["state"],
                                            state_lock=ctx["lock"],
                                            output_dir=ctx["output_dir"],
                                            settings=settings,
                                            force_new_seed=False,
                                            rt=rt,
                                            on_progress=_on_prog,
                                            save_state_fn=ctx["save_fn"],
                                            on_running_ui=None,
                                        )

                                    def _on_shot_done(
                                        job: PoolJob,
                                        rt: ProfileRuntime,
                                        dest_video: pathlib.Path,
                                    ) -> None:
                                        payload: BatchShotJob = job.payload
                                        ctx = script_contexts[payload.script_idx]
                                        item = ctx["item"]
                                        s_order = ctx["order"]
                                        st_tot = ctx["total_pending"]
                                        trigger_merge = False
                                        with ctx_lock:
                                            item.rendered_ok += 1
                                            item.done_shots += 1
                                            ctx["completed"] += 1
                                            ok_cnt = ctx["completed"]
                                            fail_cnt = ctx["failed"]
                                            if ok_cnt + fail_cnt >= st_tot:
                                                if fail_cnt > 0:
                                                    item.status = "error"
                                                    item.status_detail = (
                                                        f"Xong {ok_cnt}, lỗi {fail_cnt}"
                                                    )
                                                elif (
                                                    auto_merge
                                                    and not self.cancel_event.is_set()
                                                    and not ctx["merge_enqueued"]
                                                ):
                                                    ctx["merge_enqueued"] = True
                                                    item.status = "merging"
                                                    item.status_detail = "Chờ ghép video..."
                                                    trigger_merge = True
                                                else:
                                                    item.status = "done"
                                                    item.status_detail = (
                                                        f"Xong {ok_cnt}/{st_tot} cảnh"
                                                    )
                                            else:
                                                item.status_detail = (
                                                    f"{ok_cnt}/{st_tot} cảnh xong"
                                                )

                                        with work_lock:
                                            work_done["n"] += 1
                                            cur = work_done["n"]
                                        self._set_progress(
                                            (cur / total_work) * 100.0,
                                            f"[{s_order}/{total_scripts}] {item.path.name}: {ok_cnt}/{st_tot} cảnh",
                                        )
                                        self.log(
                                            f"[OK - {rt.profile_id}] {item.path.name} / {payload.shot_id} -> {dest_video}"
                                        )
                                        if trigger_merge:
                                            merge_queue.put(payload.script_idx)
                                        self._schedule_refresh_batch_live()

                                    def _on_shot_requeue(
                                        job: PoolJob,
                                        rt: ProfileRuntime,
                                        exc: Exception,
                                    ) -> None:
                                        payload: BatchShotJob = job.payload
                                        ctx = script_contexts[payload.script_idx]
                                        item = ctx["item"]
                                        with ctx["lock"]:
                                            s_entry = ctx["state"].setdefault(
                                                payload.shot_id, {"status": "pending"}
                                            )
                                            s_entry["status"] = "pending"
                                            s_entry.pop("worker_id", None)
                                            s_entry.pop("error", None)
                                        ctx["save_fn"]()
                                        self.log(
                                            f"[Cảnh báo - {rt.profile_id}] Mất kết nối khi render {item.path.name}/{payload.shot_id}: {exc} -> Đẩy lại sang GPU khác!"
                                        )

                                    def _on_shot_err(
                                        job: PoolJob,
                                        rt: ProfileRuntime | None,
                                        exc: Exception,
                                    ) -> None:
                                        payload: BatchShotJob = job.payload
                                        ctx = script_contexts[payload.script_idx]
                                        item = ctx["item"]
                                        wname = rt.profile_id if rt else "pool"
                                        with ctx["lock"]:
                                            s_entry = ctx["state"].setdefault(
                                                payload.shot_id, {"status": "pending"}
                                            )
                                            s_entry["status"] = "error"
                                            s_entry["error"] = str(exc)
                                        ctx["save_fn"]()
                                        with ctx_lock:
                                            item.rendered_failed += 1
                                            ctx["failed"] += 1
                                            if (
                                                ctx["completed"] + ctx["failed"]
                                                >= ctx["total_pending"]
                                            ):
                                                item.status = "error"
                                                item.status_detail = (
                                                    f"Xong {ctx['completed']}, lỗi {ctx['failed']}"
                                                )
                                        self.log(
                                            f"[Lỗi - {wname}] {item.path.name} / {payload.shot_id}: {exc}"
                                        )
                                        self._schedule_refresh_batch_live()

                                    self.pool.run_batch_parallel(
                                        jobs=all_shot_jobs,
                                        run_fn=_run_batch_shot,
                                        cancel_event=self.cancel_event,
                                        on_job_start=_on_shot_start,
                                        on_job_done=_on_shot_done,
                                        on_job_error=_on_shot_err,
                                        on_job_requeue=_on_shot_requeue,
                                        on_worker_change=self._schedule_refresh_profiles,
                                        stop_on_error=not continue_on_error,
                                    )
                            else:
                                self.log(
                                    f"[Sản xuất hàng loạt] Bước 2/2: Tất cả {total_scripts} kịch bản đã render xong từ trước."
                                )
                        finally:
                            if merge_thread is not None:
                                merge_queue.put(None)
                                merge_thread.join()

                        # Final status sweep after both GPU pool and background merge queue have drained
                        if self.cancel_event.is_set():
                            for ctx in script_contexts.values():
                                with ctx["lock"]:
                                    changed_st = False
                                    for s_entry in ctx["state"].values():
                                        if s_entry.get("status") == "running":
                                            s_entry["status"] = "pending"
                                            changed_st = True
                                if changed_st:
                                    ctx["save_fn"]()
                                if ctx["item"].status != "done":
                                    ctx["item"].status = "stopped"
                                    ctx["item"].status_detail = "Đã dừng"
                        else:
                            for ctx in script_contexts.values():
                                item = ctx["item"]
                                if ctx["failed"] > 0:
                                    item.status = "error"
                                    item.status_detail = (
                                        f"Xong {ctx['completed']}, lỗi {ctx['failed']}"
                                    )
                                elif (
                                    ctx["total_pending"] > 0
                                    and ctx["completed"] < ctx["total_pending"]
                                ):
                                    item.status = "stopped"
                                    item.status_detail = "Dừng do kịch bản trước lỗi"
                                elif item.status not in ("done", "error"):
                                    item.status = "done"
                                    item.status_detail = (
                                        "Đã xong từ trước"
                                        if ctx["total_pending"] == 0
                                        else f"Xong {ctx['completed']}/{ctx['total_pending']} cảnh"
                                    )
                        self._schedule_refresh_batch_live()

                # ------------------------------------------------------
                # Summary & Notifications
                # ------------------------------------------------------
                elapsed = self._format_elapsed(time.monotonic() - t0)
                if self.cancel_event.is_set():
                    self._set_progress(0.0, "Đã dừng sản xuất hàng loạt")
                    self.log("Đã dừng sản xuất hàng loạt.")
                    return

                assets_ok = sum(1 for t in assets_to_gen if t.status == "done")
                scripts_done = sum(1 for s in plan.scripts if s.status == "done")
                scripts_err = [s for s in plan.scripts if s.status == "error"]
                total_rendered = sum(s.rendered_ok for s in plan.scripts)

                if asset_errors or scripts_err:
                    self._set_progress(
                        100.0,
                        f"Hoàn tất có lỗi ({scripts_done}/{len(plan.scripts)} kịch bản xong)",
                    )
                    err_lines = [f"• Ảnh {aid}: {err}" for aid, err in list(asset_errors.items())[:4]]
                    err_lines.extend(
                        f"• {s.path.name}: {s.status_detail}" for s in scripts_err[:4]
                    )
                    summary_msg = (
                        f"Ảnh tạo xong: {assets_ok}/{total_assets}\n"
                        f"Kịch bản xong: {scripts_done}/{len(plan.scripts)} (đã render {total_rendered} cảnh)\n"
                        f"Thời gian: {elapsed}\n\n"
                        + "\n".join(err_lines)
                    )
                    self.notifier.notify_error(
                        title="Sản xuất hàng loạt hoàn tất có lỗi",
                        error_msg="\n".join(err_lines) or "Có lỗi trong quá trình sản xuất.",
                        details=f"Ảnh: {assets_ok}/{total_assets} | Kịch bản: {scripts_done}/{len(plan.scripts)} | Thời gian: {elapsed}",
                        project_name=f"Batch ({len(plan.scripts)} JSON)",
                        on_log=self.log,
                    )
                    self.root.after(
                        0,
                        lambda m=summary_msg: messagebox.showwarning(
                            "Sản xuất hàng loạt có lỗi", m
                        ),
                    )
                else:
                    self._set_progress(
                        100.0,
                        f"Hoàn tất sản xuất {len(plan.scripts)} kịch bản ({assets_ok} ảnh, {total_rendered} cảnh)!",
                    )
                    summary_msg = (
                        f"Đã tạo ảnh tham chiếu: {assets_ok}/{total_assets}\n"
                        f"Đã hoàn thành kịch bản: {scripts_done}/{len(plan.scripts)}\n"
                        f"Tổng cảnh mới render: {total_rendered}\n"
                        f"Thời gian chạy: {elapsed}"
                    )
                    self.log(
                        f"[Sản xuất hàng loạt] Hoàn tất: {assets_ok}/{total_assets} ảnh, "
                        f"{scripts_done}/{len(plan.scripts)} kịch bản, {total_rendered} cảnh trong {elapsed}."
                    )
                    self.notifier.notify_complete(
                        title=f"Sản xuất xong {scripts_done}/{len(plan.scripts)} kịch bản",
                        details=summary_msg,
                        project_name=f"Batch ({len(plan.scripts)} JSON)",
                        on_log=self.log,
                    )
                    self.root.after(
                        0,
                        lambda m=summary_msg: messagebox.showinfo(
                            "Hoàn tất sản xuất hàng loạt", m
                        ),
                    )
            except Exception as exc:
                elapsed = self._format_elapsed(time.monotonic() - t0)
                self._set_progress(0.0, "Lỗi sản xuất hàng loạt")
                self.log(f"[Lỗi Sản xuất hàng loạt] {exc}")
                self.notifier.notify_error(
                    title="Dừng Sản xuất hàng loạt vì lỗi hệ thống",
                    error_msg=str(exc),
                    details=f"Thời gian chạy: {elapsed}",
                    project_name=f"Batch ({len(plan.scripts)} JSON)",
                    on_log=self.log,
                )
                self.root.after(
                    0, lambda err=str(exc): messagebox.showerror("Lỗi Sản xuất hàng loạt", err)
                )
            finally:
                self._schedule_refresh_profiles()
                self._schedule_refresh_batch_live()
                if self.script_data:
                    self.root.after(
                        0,
                        lambda: (self.refresh_assets_tree(), self.refresh_shots_tree()),
                    )
                self.root.after(0, lambda: self._set_running_ui(False))

        threading.Thread(target=_coordinator, daemon=True).start()

    # ------------------------------------------------------------------
    # Tab 7: Script & Video Catalog (`kich-ban/`)
    # ------------------------------------------------------------------
    def _on_notebook_tab_changed(self, _event=None) -> None:
        try:
            selected = self.notebook.select()
        except Exception:
            return
        if selected == str(self.tab_catalog) and self.catalog_snapshot is None:
            self.refresh_catalog_tab(async_scan=True)
        elif selected == str(self.tab_pubmgr) and self.pubmgr_snapshot is None:
            self.refresh_publish_manager_tab(async_scan=True)

    def _on_browse_catalog_root(self) -> None:
        cur = pathlib.Path(self.var_catalog_root.get().strip() or self.catalog_root)
        init_dir = str(cur) if cur.is_dir() else str(PROJECT_ROOT)
        chosen = filedialog.askdirectory(title="Chọn thư mục chứa kịch bản JSON", initialdir=init_dir)
        if not chosen:
            return
        self.catalog_root = pathlib.Path(chosen)
        self.var_catalog_root.set(str(self.catalog_root))
        self.catalog_selected_folder = ""
        self.refresh_catalog_tab(async_scan=True)

    def refresh_catalog_tab(self, *, async_scan: bool = True) -> None:
        """Scan `kich-ban/` and `outputs/` metadata (optionally in background thread)."""
        root_str = self.var_catalog_root.get().strip()
        scripts_root = pathlib.Path(root_str) if root_str else self.catalog_root
        self.catalog_root = scripts_root
        outputs_dir = self.outputs_dir

        publish_dir = self.catalog_publish_dir

        if not async_scan:
            snap = scan_scripts_catalog(scripts_root, outputs_dir, publish_dir=publish_dir)
            self._apply_catalog_snapshot(snap)
            return

        if self._catalog_scanning:
            return
        self._catalog_scanning = True
        self.var_catalog_summary.set(f"⏳ Đang quét thư mục kịch bản {scripts_root} ...")
        try:
            self.btn_catalog_rescan.configure(state=tk.DISABLED)
        except Exception:
            pass

        def _worker() -> None:
            try:
                snap = scan_scripts_catalog(scripts_root, outputs_dir, publish_dir=publish_dir)
                self.root.after(0, lambda s=snap: self._on_catalog_scan_done(s, None))
            except Exception as exc:
                self.root.after(0, lambda e=exc: self._on_catalog_scan_done(None, e))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_catalog_scan_done(
        self, snapshot: ScriptCatalogSnapshot | None, error: Exception | None
    ) -> None:
        self._catalog_scanning = False
        try:
            self.btn_catalog_rescan.configure(state=tk.NORMAL)
        except Exception:
            pass
        if error is not None or snapshot is None:
            self.var_catalog_summary.set(f"⚠ Lỗi quét thư mục kịch bản: {error}")
            return
        self._apply_catalog_snapshot(snapshot)

    def _apply_catalog_snapshot(self, snapshot: ScriptCatalogSnapshot) -> None:
        self.catalog_snapshot = snapshot
        prev_folder = self.catalog_selected_folder
        if prev_folder not in snapshot.folders:
            prev_folder = ""
        self.catalog_selected_folder = prev_folder

        # Rebuild folder hierarchy tree
        for iid in self.tree_catalog_folders.get_children():
            self.tree_catalog_folders.delete(iid)

        iid_by_folder: dict[str, str] = {}
        for folder_rel, node in snapshot.folders.items():
            iid = "__ROOT__" if folder_rel == "" else f"dir::{folder_rel}"
            parent_iid = ""
            if node.parent_rel is not None:
                parent_iid = iid_by_folder.get(node.parent_rel, "__ROOT__")
            label = node.name if folder_rel == "" else f"📁 {node.name}"
            if node.total_scripts == 0:
                tag = "folder_empty"
            elif node.completed_scripts >= node.total_scripts:
                tag = "folder_all_done"
            elif node.completed_scripts > 0 or node.in_progress_scripts > 0:
                tag = "folder_partial"
            else:
                tag = "folder_empty"
            # Expand root and top-level topic folders by default
            is_open = folder_rel == "" or ("/" not in folder_rel)
            self.tree_catalog_folders.insert(
                parent_iid,
                tk.END,
                iid=iid,
                text=label,
                values=(node.summary_badge,),
                open=is_open,
                tags=(tag,),
            )
            iid_by_folder[folder_rel] = iid

        sel_iid = iid_by_folder.get(prev_folder, "__ROOT__")
        if self.tree_catalog_folders.exists(sel_iid):
            self.tree_catalog_folders.selection_set(sel_iid)
            self.tree_catalog_folders.see(sel_iid)

        self._apply_catalog_filters()

    def _on_catalog_folder_select(self, _event=None) -> None:
        sel = self.tree_catalog_folders.selection()
        if not sel:
            return
        iid = sel[0]
        self.catalog_selected_folder = "" if iid == "__ROOT__" else iid.removeprefix("dir::")
        self._apply_catalog_filters()

    def _apply_catalog_filters(self) -> None:
        snap = self.catalog_snapshot
        if snap is None:
            return

        status_key = CATALOG_STATUS_KEY_BY_LABEL.get(
            self.var_catalog_status_filter.get(), "all"
        )
        publish_key = CATALOG_PUBLISH_KEY_BY_LABEL.get(
            self.var_catalog_publish_filter.get(), "all"
        )
        query = self.var_catalog_search.get()
        filtered = filter_catalog_entries(
            snap.entries,
            folder_rel=self.catalog_selected_folder,
            status_filter=status_key,
            publish_filter=publish_key,
            search_query=query,
        )

        prev_path = (
            self.catalog_selected_entry.script_path
            if self.catalog_selected_entry is not None
            else None
        )
        for iid in self.tree_catalog_scripts.get_children():
            self.tree_catalog_scripts.delete(iid)
        self.catalog_entry_by_iid.clear()

        restored_iid: str | None = None
        for idx, entry in enumerate(filtered):
            iid = f"sc_{idx}"
            self.catalog_entry_by_iid[iid] = entry
            self.tree_catalog_scripts.insert(
                "",
                tk.END,
                iid=iid,
                values=(
                    entry.script_path.name,
                    entry.title,
                    entry.aspect_ratio or "—",
                    entry.progress_text,
                    entry.reached_scene_text,
                    entry.merged_text,
                    entry.publish.display_label,
                    entry.status_label,
                ),
                tags=(entry.status_key,),
            )
            if prev_path is not None and entry.script_path == prev_path:
                restored_iid = iid

        folder_node = snap.folders.get(self.catalog_selected_folder)
        folder_name = self.catalog_selected_folder or snap.scripts_root.name
        if folder_node is not None:
            self.var_catalog_summary.set(
                f"📂 {folder_name}  |  Hiển thị {len(filtered)}/{folder_node.total_scripts} kịch bản  •  "
                f"✅ {folder_node.merged_scripts} đã ghép dài  •  "
                f"🎬 {folder_node.shots_done_scripts} đủ cảnh  •  "
                f"⏳ {folder_node.in_progress_scripts} dở  •  "
                f"📣 {folder_node.published_scripts} đã đăng  •  "
                f"📤 {folder_node.queued_scripts} trong gói  "
                f"(Quét lúc {snap.scanned_at})"
            )

        if restored_iid is not None:
            self.tree_catalog_scripts.selection_set(restored_iid)
            self.tree_catalog_scripts.see(restored_iid)
            self._render_catalog_entry_detail(self.catalog_entry_by_iid[restored_iid])
        elif filtered:
            first_iid = "sc_0"
            self.tree_catalog_scripts.selection_set(first_iid)
            self._render_catalog_entry_detail(self.catalog_entry_by_iid[first_iid])
        else:
            self._render_catalog_entry_detail(None)

    def _get_selected_catalog_entries(self) -> list[ScriptCatalogEntry]:
        out: list[ScriptCatalogEntry] = []
        for iid in self.tree_catalog_scripts.selection():
            entry = self.catalog_entry_by_iid.get(iid)
            if entry is not None:
                out.append(entry)
        return out

    def _on_catalog_script_select(self, _event=None) -> None:
        selected = self._get_selected_catalog_entries()
        self._render_catalog_entry_detail(selected[0] if selected else None)
        if hasattr(self, "btn_catalog_send_postprocess"):
            label = (
                f"🎬 Mở ở Hậu kỳ (Tab 5) ({len(selected)})"
                if len(selected) > 1
                else "🎬 Mở ở Hậu kỳ (Tab 5)"
            )
            self.btn_catalog_send_postprocess.configure(text=label)

    def _render_catalog_entry_detail(self, entry: ScriptCatalogEntry | None) -> None:
        self.catalog_selected_entry = entry
        for iid in self.tree_catalog_shots.get_children():
            self.tree_catalog_shots.delete(iid)

        self.btn_catalog_open_shot.configure(state=tk.DISABLED)
        self.btn_catalog_play_shot.configure(state=tk.DISABLED)

        if entry is None:
            self.var_catalog_detail_info.set(
                "Chọn một kịch bản ở bảng trên để xem đã tạo đến phân cảnh nào và mở đường dẫn video."
            )
            for btn in (
                self.btn_catalog_open_path,
                self.btn_catalog_play_merged,
                self.btn_catalog_copy_path,
                self.btn_catalog_open_tab3,
                self.btn_catalog_send_postprocess,
                self.btn_catalog_send_batch,
                self.btn_catalog_open_json,
                self.btn_catalog_mark_pub_all,
                self.btn_catalog_edit_pub,
                self.btn_catalog_export_pub,
            ):
                btn.configure(state=tk.DISABLED)
            return

        has_target = entry.best_video_target() is not None
        has_merged = bool(entry.latest_merged_video and entry.latest_merged_video.is_file())
        self.btn_catalog_open_path.configure(state=tk.NORMAL if has_target else tk.DISABLED)
        self.btn_catalog_play_merged.configure(state=tk.NORMAL if has_merged else tk.DISABLED)
        self.btn_catalog_copy_path.configure(state=tk.NORMAL)
        self.btn_catalog_open_tab3.configure(state=tk.NORMAL)
        self.btn_catalog_send_postprocess.configure(state=tk.NORMAL)
        self.btn_catalog_send_batch.configure(state=tk.NORMAL)
        self.btn_catalog_open_json.configure(state=tk.NORMAL)
        self.btn_catalog_mark_pub_all.configure(state=tk.NORMAL)
        self.btn_catalog_edit_pub.configure(state=tk.NORMAL)
        self.btn_catalog_export_pub.configure(state=tk.NORMAL)

        if entry.merged_videos:
            mv_list = ", ".join(
                f"{mv.path.name} ({format_size_mb(mv.size_bytes)})"
                for mv in entry.merged_videos[:3]
            )
            if len(entry.merged_videos) > 3:
                mv_list += f" (+{len(entry.merged_videos) - 3} bản)"
            merged_line = f"Video hoàn chỉnh: {mv_list}"
        else:
            merged_line = "Video hoàn chỉnh: Chưa ghép"

        self.var_catalog_detail_info.set(
            f"Project ID: {entry.project_id}  |  {entry.reached_scene_text}  |  {merged_line}\n"
            f"Đăng đa kênh: {entry.publish.detail_summary}  |  Output: {entry.output_dir}"
        )

        for sh in entry.shots:
            if sh.exists and sh.video_path is not None:
                st_text = "✅ Đã có video"
                file_text = f"{sh.video_path.name} ({format_size_mb(sh.size_bytes)})"
                tag = "shot_done"
            elif sh.status == "error":
                st_text = "❌ Lỗi render"
                file_text = "—"
                tag = "shot_error"
            else:
                st_text = "⬜ Chưa tạo"
                file_text = "—"
                tag = "shot_pending"
            self.tree_catalog_shots.insert(
                "",
                tk.END,
                iid=f"sh_{sh.index}",
                values=(
                    sh.index,
                    sh.shot_id,
                    sh.title,
                    f"{sh.duration:g}s" if sh.duration > 0 else "—",
                    st_text,
                    file_text,
                    sh.updated_at or "—",
                ),
                tags=(tag,),
            )

    def _get_selected_catalog_shot(self):
        entry = self.catalog_selected_entry
        if entry is None:
            return None
        sel = self.tree_catalog_shots.selection()
        if not sel:
            return None
        try:
            idx = int(sel[0].removeprefix("sh_"))
        except ValueError:
            return None
        if 1 <= idx <= len(entry.shots):
            return entry.shots[idx - 1]
        return None

    def _on_catalog_shot_select(self, _event=None) -> None:
        sh = self._get_selected_catalog_shot()
        has_file = bool(sh and sh.exists and sh.video_path and sh.video_path.is_file())
        self.btn_catalog_open_shot.configure(state=tk.NORMAL if has_file else tk.DISABLED)
        self.btn_catalog_play_shot.configure(state=tk.NORMAL if has_file else tk.DISABLED)

    def _on_catalog_open_selected_folder(self) -> None:
        base = pathlib.Path(self.var_catalog_root.get().strip() or self.catalog_root)
        target = base / self.catalog_selected_folder if self.catalog_selected_folder else base
        self._open_path(target)

    def _on_catalog_open_video_path(self) -> None:
        entry = self.catalog_selected_entry
        if entry is None:
            return
        target = entry.best_video_target()
        if target is None:
            messagebox.showinfo(
                "Chưa có video",
                f"Kịch bản '{entry.script_path.name}' chưa tạo phân cảnh video nào.\n"
                f"Thư mục dự kiến sau khi render:\n{entry.output_dir}",
            )
            return
        self._reveal_in_explorer(target)

    def _on_catalog_play_merged_video(self) -> None:
        entry = self.catalog_selected_entry
        if entry is None or not entry.latest_merged_video or not entry.latest_merged_video.is_file():
            messagebox.showinfo("Chưa có video ghép", "Kịch bản này chưa có file video hoàn chỉnh.")
            return
        try:
            os.startfile(str(entry.latest_merged_video))
        except Exception as exc:
            messagebox.showerror("Lỗi mở video", f"Không thể phát file:\n{exc}")

    def _on_catalog_copy_video_path(self) -> None:
        entry = self.catalog_selected_entry
        if entry is None:
            return
        target = entry.best_video_target() or entry.output_dir
        self.root.clipboard_clear()
        self.root.clipboard_append(str(target))
        self.log(f"[Quản lý Kịch bản] Đã copy đường dẫn: {target}")

    def _on_catalog_open_shot_path(self) -> None:
        sh = self._get_selected_catalog_shot()
        if sh is None or not sh.exists or sh.video_path is None or not sh.video_path.is_file():
            messagebox.showinfo("Chưa có video", "Phân cảnh này chưa có file video đã render.")
            return
        self._reveal_in_explorer(sh.video_path)

    def _on_catalog_play_shot_video(self) -> None:
        sh = self._get_selected_catalog_shot()
        if sh is None or not sh.exists or sh.video_path is None or not sh.video_path.is_file():
            messagebox.showinfo("Chưa có video", "Phân cảnh này chưa có file video đã render.")
            return
        try:
            os.startfile(str(sh.video_path))
        except Exception as exc:
            messagebox.showerror("Lỗi mở video", f"Không thể phát file:\n{exc}")

    def _on_catalog_open_json_path(self) -> None:
        entry = self.catalog_selected_entry
        if entry is None:
            return
        self._reveal_in_explorer(entry.script_path)

    def _on_catalog_open_in_editor(self) -> None:
        entry = self.catalog_selected_entry
        if entry is None:
            return
        self.load_script_file(entry.script_path)
        self.notebook.select(self.tab_shots)

    def _on_catalog_send_to_postprocess(self) -> None:
        selected = self._get_selected_catalog_entries()
        if not selected:
            return
        paths = [e.script_path for e in selected if e.script_path.is_file()]
        if not paths:
            return
        if self._post_running:
            messagebox.showwarning(
                "Đang xử lý",
                "Tab 5 đang ghép video hậu kỳ. Vui lòng đợi hoàn tất hoặc bấm Hủy trước khi thêm kịch bản mới.",
            )
            return
        added = self.open_scripts_in_postprocess_tab(paths)
        self.log(
            f"[Quản lý Kịch bản] Đã mở {len(paths)} kịch bản (thêm mới {added}) sang Tab 5 Hậu kỳ & Ghép Video."
        )

    def _on_catalog_send_to_batch(self) -> None:
        selected = self._get_selected_catalog_entries()
        if not selected:
            return
        paths = [e.script_path for e in selected if e.script_path.is_file()]
        if not paths:
            return
        added = self.add_batch_script_paths(paths)
        self.notebook.select(self.tab_batch)
        self.log(
            f"[Quản lý Kịch bản] Đã đưa {len(paths)} kịch bản (thêm mới {added}) sang Tab 6 Sản xuất hàng loạt."
        )

    def _on_catalog_mark_published_all(self) -> None:
        selected = self._get_selected_catalog_entries()
        if not selected:
            return
        pids = [e.project_id for e in selected]
        update_publish_status(
            self.catalog_publish_dir,
            pids,
            tiktok=True,
            youtube=True,
            facebook=True,
        )
        self.log(
            f"[Đăng đa kênh] Đã đánh dấu ĐÃ ĐĂNG ĐỦ 3 KÊNH (TT·YT·FB) cho {len(pids)} kịch bản."
        )
        self.refresh_catalog_tab(async_scan=False)

    def _on_catalog_edit_publish_dialog(self) -> None:
        selected = self._get_selected_catalog_entries()
        if not selected:
            return
        first = selected[0]
        dlg = tk.Toplevel(self.root)
        dlg.title(f"Cập nhật trạng thái đăng đa kênh ({len(selected)} kịch bản)")
        dlg.transient(self.root)
        dlg.grab_set()
        dlg.resizable(False, False)

        frm = ttk.Frame(dlg, padding=14)
        frm.pack(fill=tk.BOTH, expand=True)

        header = (
            f"Kịch bản: {first.script_path.name} ({first.project_id})"
            if len(selected) == 1
            else f"Đang chọn {len(selected)} kịch bản cùng lúc"
        )
        ttk.Label(frm, text=header, font=("Segoe UI", 9, "bold")).pack(anchor=tk.W, pady=(0, 8))

        var_tt = tk.BooleanVar(value=first.publish.tiktok)
        var_yt = tk.BooleanVar(value=first.publish.youtube)
        var_fb = tk.BooleanVar(value=first.publish.facebook)
        var_note = tk.StringVar(value=first.publish.note if len(selected) == 1 else "")

        ttk.Checkbutton(frm, text="🎵 Đã đăng lên TikTok", variable=var_tt).pack(anchor=tk.W, pady=2)
        ttk.Checkbutton(frm, text="▶ Đã đăng lên YouTube Shorts", variable=var_yt).pack(anchor=tk.W, pady=2)
        ttk.Checkbutton(frm, text="📘 Đã đăng lên Facebook Reels", variable=var_fb).pack(anchor=tk.W, pady=2)

        ttk.Label(frm, text="Ghi chú (tùy chọn):").pack(anchor=tk.W, pady=(8, 2))
        ttk.Entry(frm, textvariable=var_note, width=42).pack(fill=tk.X, pady=(0, 10))

        btn_row = ttk.Frame(frm)
        btn_row.pack(fill=tk.X)

        def _save(clear_all: bool = False) -> None:
            pids = [e.project_id for e in selected]
            if clear_all:
                update_publish_status(
                    self.catalog_publish_dir,
                    pids,
                    tiktok=False,
                    youtube=False,
                    facebook=False,
                    note="",
                )
            else:
                update_publish_status(
                    self.catalog_publish_dir,
                    pids,
                    tiktok=bool(var_tt.get()),
                    youtube=bool(var_yt.get()),
                    facebook=bool(var_fb.get()),
                    note=var_note.get(),
                )
            dlg.destroy()
            self.refresh_catalog_tab(async_scan=False)

        ttk.Button(btn_row, text="💾 Lưu trạng thái", command=lambda: _save(False)).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        ttk.Button(btn_row, text="🧹 Bỏ đánh dấu", command=lambda: _save(True)).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        ttk.Button(btn_row, text="Hủy", command=dlg.destroy).pack(side=tk.RIGHT)

    def _on_catalog_export_publish_json(self) -> None:
        selected = self._get_selected_catalog_entries()
        if not selected:
            return
        self.catalog_publish_dir.mkdir(parents=True, exist_ok=True)
        folder_slug = re.sub(
            r"[^a-zA-Z0-9_-]+",
            "-",
            self.catalog_selected_folder or "da-kenh",
        ).strip("-").lower() or "da-kenh"
        default_name = f"{folder_slug}-{datetime.datetime.now().strftime('%Y%m%d-%H%M')}.json"
        save_path = filedialog.asksaveasfilename(
            title="Lưu file JSON Đăng đa kênh (TikTok · YouTube · Facebook)",
            initialdir=str(self.catalog_publish_dir),
            initialfile=default_name,
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )
        if not save_path:
            return
        out_p, included, skipped = build_multi_platform_publish_json(
            selected, pathlib.Path(save_path)
        )
        if not included:
            out_p.unlink(missing_ok=True)
            messagebox.showwarning(
                "Chưa có video hoàn chỉnh",
                "Các kịch bản đang chọn chưa có file video ghép hoàn chỉnh để xuất JSON đăng đa kênh.",
            )
            return
        self.refresh_catalog_tab(async_scan=False)
        if self.pubmgr_snapshot is not None:
            self.refresh_publish_manager_tab(async_scan=False)
        msg = f"Đã xuất {len(included)} video vào file:\n{out_p}"
        if skipped:
            msg += f"\n\nBỏ qua {len(skipped)} kịch bản chưa ghép video:\n• " + "\n• ".join(skipped[:8])
        self.log(f"[Đăng đa kênh] Đã xuất {len(included)} video -> {out_p}")
        messagebox.showinfo("Đã xuất file Đăng đa kênh", msg)

    # ------------------------------------------------------------------
    # Tab 8: Multi-Platform Publish Queue Manager (`DangDaKenh/`)
    # ------------------------------------------------------------------
    def _on_browse_pubmgr_dir(self) -> None:
        cur = pathlib.Path(self.var_pubmgr_dir.get().strip() or self.pubmgr_dir)
        init_dir = str(cur) if cur.is_dir() else str(PROJECT_ROOT)
        chosen = filedialog.askdirectory(
            title="Chọn thư mục chứa file JSON Đăng đa kênh (DangDaKenh)",
            initialdir=init_dir,
        )
        if not chosen:
            return
        self.pubmgr_dir = pathlib.Path(chosen)
        self.var_pubmgr_dir.set(str(self.pubmgr_dir))
        self.pubmgr_selected_file = None
        self.refresh_publish_manager_tab(async_scan=True)

    def refresh_publish_manager_tab(
        self,
        *,
        async_scan: bool = True,
        select_filename: str | None = None,
        select_video_index: int | None = None,
    ) -> None:
        """Scan `DangDaKenh/*.json` packages and publish history."""
        dir_str = self.var_pubmgr_dir.get().strip()
        pdir = pathlib.Path(dir_str) if dir_str else self.pubmgr_dir
        self.pubmgr_dir = pdir

        if not async_scan:
            snap = scan_publish_directory(pdir)
            self._apply_pubmgr_snapshot(
                snap,
                select_filename=select_filename,
                select_video_index=select_video_index,
            )
            return

        if self._pubmgr_scanning:
            return
        self._pubmgr_scanning = True
        self.var_pubmgr_summary.set(f"⏳ Đang quét thư mục {pdir} ...")
        try:
            self.btn_pubmgr_rescan.configure(state=tk.DISABLED)
        except Exception:
            pass

        def _worker() -> None:
            try:
                snap = scan_publish_directory(pdir)
                self.root.after(
                    0,
                    lambda s=snap: self._on_pubmgr_scan_done(
                        s, None, select_filename=select_filename, select_video_index=select_video_index
                    ),
                )
            except Exception as exc:
                self.root.after(0, lambda e=exc: self._on_pubmgr_scan_done(None, e))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_pubmgr_scan_done(
        self,
        snapshot: PublishManagerSnapshot | None,
        error: Exception | None,
        *,
        select_filename: str | None = None,
        select_video_index: int | None = None,
    ) -> None:
        self._pubmgr_scanning = False
        try:
            self.btn_pubmgr_rescan.configure(state=tk.NORMAL)
        except Exception:
            pass
        if error is not None or snapshot is None:
            self.var_pubmgr_summary.set(f"⚠ Lỗi quét thư mục DangDaKenh: {error}")
            return
        self._apply_pubmgr_snapshot(
            snapshot,
            select_filename=select_filename,
            select_video_index=select_video_index,
        )

    def _apply_pubmgr_snapshot(
        self,
        snapshot: PublishManagerSnapshot,
        *,
        select_filename: str | None = None,
        select_video_index: int | None = None,
    ) -> None:
        self.pubmgr_snapshot = snapshot
        prev_name = select_filename or (
            self.pubmgr_selected_file.filename if self.pubmgr_selected_file else ""
        )

        for iid in self.tree_pubmgr_files.get_children():
            self.tree_pubmgr_files.delete(iid)
        self.pubmgr_file_by_iid.clear()

        total_pkgs = len(snapshot.queue_files)
        total_vids = sum(q.total_videos for q in snapshot.queue_files)
        total_missing = sum(q.missing_videos for q in snapshot.queue_files)
        total_pub_all = sum(q.published_all_count for q in snapshot.queue_files)
        self.var_pubmgr_summary.set(
            f"📦 {total_pkgs} gói JSON trong DangDaKenh | 🎬 {total_vids} video "
            f"(✅ {total_pub_all} đã đăng đủ • ⬜ {total_vids - total_pub_all} chưa xong"
            + (f" • ❌ {total_missing} thiếu file" if total_missing else "")
            + f") • Quét lúc {snapshot.scanned_at}"
        )

        target_iid: str | None = None
        for idx, qf in enumerate(snapshot.queue_files, start=1):
            iid = f"pkg_{idx}"
            self.pubmgr_file_by_iid[iid] = qf
            if qf.error or qf.missing_videos > 0:
                tag = "pkg_error"
            elif qf.total_videos > 0 and qf.published_all_count >= qf.total_videos:
                tag = "pkg_done"
            elif qf.published_any_count > 0:
                tag = "pkg_partial"
            else:
                tag = "pkg_todo"
            self.tree_pubmgr_files.insert(
                "",
                tk.END,
                iid=iid,
                text=f"📄 {qf.filename}",
                values=(str(qf.total_videos), qf.progress_badge),
                tags=(tag,),
            )
            if prev_name and qf.filename == prev_name:
                target_iid = iid

        if target_iid is None and self.pubmgr_file_by_iid:
            target_iid = next(iter(self.pubmgr_file_by_iid.keys()))

        if target_iid and self.tree_pubmgr_files.exists(target_iid):
            self.tree_pubmgr_files.selection_set(target_iid)
            self.tree_pubmgr_files.see(target_iid)
            self._on_pubmgr_file_select(select_video_index=select_video_index)
        else:
            self.pubmgr_selected_file = None
            self.var_pubmgr_file_info.set(
                "Chưa có file JSON gói đăng nào trong DangDaKenh (có thể xuất từ Tab 7)."
            )
            self._apply_pubmgr_video_filters()

    def _on_pubmgr_file_select(
        self, _event=None, *, select_video_index: int | None = None
    ) -> None:
        sel = self.tree_pubmgr_files.selection()
        qf = self.pubmgr_file_by_iid.get(sel[0]) if sel else None
        self.pubmgr_selected_file = qf

        has_pkg = qf is not None
        st_pkg = tk.NORMAL if has_pkg else tk.DISABLED
        st_valid_pkg = tk.NORMAL if (qf is not None and not qf.error) else tk.DISABLED
        self.btn_pubmgr_open_json.configure(state=st_pkg)
        self.btn_pubmgr_validate.configure(state=st_pkg)
        self.btn_pubmgr_pkg_cfg.configure(state=st_valid_pkg)

        if qf is None:
            self.var_pubmgr_file_info.set("Chọn một file JSON bên trái để xem danh sách video.")
        elif qf.error:
            self.var_pubmgr_file_info.set(f"⚠ {qf.filename}: {qf.error}")
        else:
            fb_def = (qf.defaults.get("facebook") or {}) if isinstance(qf.defaults, dict) else {}
            fb_page = str(fb_def.get("pageName") or "—")
            prof_txt = " | ".join(
                f"{PUBLISH_PLATFORM_SHORT[k]}: {v}"
                for k in ("tiktok", "youtube", "facebook")
                if (v := qf.profiles.get(k))
            )
            self.var_pubmgr_file_info.set(
                f"📄 {qf.filename} • Kênh: {qf.platforms_label} • Lịch: {qf.schedule_summary} "
                f"• Page FB: {fb_page}"
                + (f"\n👤 {prof_txt}" if prof_txt else "")
            )

        self._apply_pubmgr_video_filters(select_video_index=select_video_index)

    def _apply_pubmgr_video_filters(self, *, select_video_index: int | None = None) -> None:
        for iid in self.tree_pubmgr_videos.get_children():
            self.tree_pubmgr_videos.delete(iid)
        self.pubmgr_video_by_iid.clear()
        self.pubmgr_selected_video = None

        qf = self.pubmgr_selected_file
        if qf is None or qf.error:
            self._populate_pubmgr_editor(None)
            self._update_pubmgr_video_action_buttons()
            return

        plat_key = PUBMGR_PLATFORM_KEY_BY_LABEL.get(self.var_pubmgr_platform_filter.get(), "all")
        state_key = PUBMGR_STATE_KEY_BY_LABEL.get(self.var_pubmgr_state_filter.get(), "all")
        query = self.var_pubmgr_search.get()

        filtered = filter_publish_videos(
            qf.videos,
            platform_filter=plat_key,
            state_filter=state_key,
            search_query=query,
        )

        target_iid: str | None = None
        for v in filtered:
            iid = f"vid_{v.index}"
            self.pubmgr_video_by_iid[iid] = v
            if not v.video_exists:
                tag = "vid_missing"
            elif v.is_fully_published:
                tag = "vid_pub_all"
            elif v.is_any_published:
                tag = "vid_pub_partial"
            else:
                tag = "vid_todo"
            self.tree_pubmgr_videos.insert(
                "",
                tk.END,
                iid=iid,
                values=(
                    str(v.index),
                    v.video_id,
                    v.title,
                    v.file_status_label,
                    v.platforms_label,
                    v.mode_schedule_label,
                    v.publish_status_label,
                ),
                tags=(tag,),
            )
            if select_video_index is not None and v.index == select_video_index:
                target_iid = iid

        if target_iid is None and filtered:
            target_iid = f"vid_{filtered[0].index}"
        if target_iid and self.tree_pubmgr_videos.exists(target_iid):
            self.tree_pubmgr_videos.selection_set(target_iid)
            self.tree_pubmgr_videos.see(target_iid)
            self._on_pubmgr_video_select()
        else:
            self._populate_pubmgr_editor(None)
            self._update_pubmgr_video_action_buttons()

    def _get_selected_pubmgr_videos(self) -> list[PublishVideoItem]:
        out: list[PublishVideoItem] = []
        for iid in self.tree_pubmgr_videos.selection():
            item = self.pubmgr_video_by_iid.get(iid)
            if item is not None:
                out.append(item)
        return out

    def _update_pubmgr_video_action_buttons(self) -> None:
        selected = self._get_selected_pubmgr_videos()
        has_any = bool(selected)
        has_one = len(selected) == 1
        first = selected[0] if selected else None
        has_file = bool(first and first.video_exists and first.video_path)

        self.btn_pubmgr_up.configure(state=tk.NORMAL if has_one else tk.DISABLED)
        self.btn_pubmgr_down.configure(state=tk.NORMAL if has_one else tk.DISABLED)
        self.btn_pubmgr_del.configure(state=tk.NORMAL if has_any else tk.DISABLED)
        self.btn_pubmgr_open_vid.configure(
            state=tk.NORMAL if (first and first.video_path is not None) else tk.DISABLED
        )
        self.btn_pubmgr_play_vid.configure(state=tk.NORMAL if has_file else tk.DISABLED)
        self.btn_pubmgr_mark_pub_all.configure(state=tk.NORMAL if has_any else tk.DISABLED)
        self.btn_pubmgr_edit_pub.configure(state=tk.NORMAL if has_any else tk.DISABLED)

        ed_state = tk.NORMAL if has_one else tk.DISABLED
        self.btn_pubmgr_save.configure(state=ed_state)
        self.btn_pubmgr_browse_vid.configure(state=ed_state)
        self.btn_pubmgr_copy_fb.configure(state=ed_state)
        self.btn_pubmgr_copy_tt.configure(state=ed_state)
        self.btn_pubmgr_copy_yt.configure(state=ed_state)

    def _on_pubmgr_video_select(self, _event=None) -> None:
        selected = self._get_selected_pubmgr_videos()
        self.pubmgr_selected_video = selected[0] if len(selected) == 1 else None
        self._populate_pubmgr_editor(self.pubmgr_selected_video)
        self._update_pubmgr_video_action_buttons()

    def _populate_pubmgr_editor(self, item: PublishVideoItem | None) -> None:
        self.txt_pubmgr_desc.delete("1.0", tk.END)
        if item is None:
            self.var_pubmgr_ed_id.set("")
            self.var_pubmgr_ed_title.set("")
            self.var_pubmgr_ed_hashtags.set("")
            self.var_pubmgr_ed_tags.set("")
            self.var_pubmgr_ed_vpath.set("")
            self.var_pubmgr_ed_mode.set("post")
            self.var_pubmgr_ed_vis.set("public")
            self.var_pubmgr_ed_sched.set("")
            self.var_pubmgr_ed_tt.set(False)
            self.var_pubmgr_ed_yt.set(False)
            self.var_pubmgr_ed_fb.set(False)
            return

        self.var_pubmgr_ed_id.set(item.video_id)
        self.var_pubmgr_ed_title.set(item.title)
        self.txt_pubmgr_desc.insert("1.0", item.description)
        self.var_pubmgr_ed_hashtags.set(" ".join(f"#{h}" for h in item.hashtags))
        merged_tags = list(dict.fromkeys(item.youtube_tags + item.facebook_tags))
        self.var_pubmgr_ed_tags.set(", ".join(merged_tags))
        self.var_pubmgr_ed_vpath.set(item.raw_video_path)
        self.var_pubmgr_ed_mode.set(
            item.publish_mode if item.publish_mode in VALID_PUBLISH_MODES else "post"
        )
        self.var_pubmgr_ed_vis.set(
            item.visibility if item.visibility in VALID_VISIBILITIES else "public"
        )
        self.var_pubmgr_ed_sched.set(item.schedule_at)
        self.var_pubmgr_ed_tt.set("tiktok" in item.platforms)
        self.var_pubmgr_ed_yt.set("youtube" in item.platforms)
        self.var_pubmgr_ed_fb.set("facebook" in item.platforms)
        self._update_pubmgr_title_counter()

    def _update_pubmgr_title_counter(self) -> None:
        title = self.var_pubmgr_ed_title.get()
        n = len(title)
        self.var_pubmgr_ed_title_len.set(f"{n}/100")
        try:
            self.lbl_pubmgr_title_len.configure(
                foreground="#b91c1c" if n > 92 else "#0f766e"
            )
        except Exception:
            pass

    def _on_pubmgr_browse_video_path(self) -> None:
        cur = self.var_pubmgr_ed_vpath.get().strip()
        init_dir = str(pathlib.Path(cur).parent) if cur and pathlib.Path(cur).parent.is_dir() else str(self.outputs_dir)
        chosen = filedialog.askopenfilename(
            title="Chọn file video MP4",
            initialdir=init_dir,
            filetypes=[("Video files", "*.mp4 *.mov *.mkv *.webm"), ("All files", "*.*")],
        )
        if chosen:
            self.var_pubmgr_ed_vpath.set(str(pathlib.Path(chosen)))

    def _on_pubmgr_save_video_edits(self) -> None:
        qf = self.pubmgr_selected_file
        item = self.pubmgr_selected_video
        if qf is None or item is None:
            return
        plats: list[str] = []
        if self.var_pubmgr_ed_tt.get():
            plats.append("tiktok")
        if self.var_pubmgr_ed_yt.get():
            plats.append("youtube")
        if self.var_pubmgr_ed_fb.get():
            plats.append("facebook")
        if not plats:
            messagebox.showwarning("Thiếu kênh đăng", "Vui lòng chọn ít nhất 1 nền tảng đăng.")
            return

        tags = parse_tags_text(self.var_pubmgr_ed_tags.get())
        try:
            save_publish_video_edits(
                qf.file_path,
                item.index,
                title=self.var_pubmgr_ed_title.get(),
                description=self.txt_pubmgr_desc.get("1.0", tk.END).strip(),
                hashtags=parse_hashtag_text(self.var_pubmgr_ed_hashtags.get()),
                platforms=plats,
                publish_mode=self.var_pubmgr_ed_mode.get(),
                visibility=self.var_pubmgr_ed_vis.get(),
                schedule_at=self.var_pubmgr_ed_sched.get(),
                video_path=self.var_pubmgr_ed_vpath.get(),
                youtube_tags=tags,
                facebook_tags=tags,
            )
        except Exception as exc:
            messagebox.showerror("Lỗi lưu JSON", f"Không thể lưu thay đổi:\n{exc}")
            return

        self.log(f"[DangDaKenh] Đã lưu video #{item.index} ({item.video_id}) trong {qf.filename}")
        self.refresh_publish_manager_tab(
            async_scan=False,
            select_filename=qf.filename,
            select_video_index=item.index,
        )
        if self.catalog_snapshot is not None:
            self.refresh_catalog_tab(async_scan=False)

    def _on_pubmgr_move_video(self, direction: int) -> None:
        qf = self.pubmgr_selected_file
        item = self.pubmgr_selected_video
        if qf is None or item is None:
            return
        new_idx = move_publish_video(qf.file_path, item.index, direction)
        if new_idx != item.index:
            self.refresh_publish_manager_tab(
                async_scan=False,
                select_filename=qf.filename,
                select_video_index=new_idx,
            )

    def _on_pubmgr_delete_videos(self) -> None:
        qf = self.pubmgr_selected_file
        selected = self._get_selected_pubmgr_videos()
        if qf is None or not selected:
            return
        if not messagebox.askyesno(
            "Xác nhận xóa video khỏi gói đăng",
            f"Bạn có chắc muốn xóa {len(selected)} video khỏi file '{qf.filename}'?\n"
            "(Chỉ xóa khỏi file JSON đăng đa kênh, không xóa file video MP4 gốc trên máy.)",
        ):
            return
        removed = delete_publish_videos(qf.file_path, [v.index for v in selected])
        if removed:
            self.log(f"[DangDaKenh] Đã xóa {removed} video khỏi {qf.filename}")
            self.refresh_publish_manager_tab(async_scan=False, select_filename=qf.filename)
            if self.catalog_snapshot is not None:
                self.refresh_catalog_tab(async_scan=False)

    def _on_pubmgr_open_json_file(self) -> None:
        if self.pubmgr_selected_file is not None:
            self._reveal_in_explorer(self.pubmgr_selected_file.file_path)

    def _on_pubmgr_open_video_path(self) -> None:
        selected = self._get_selected_pubmgr_videos()
        if not selected or selected[0].video_path is None:
            return
        vp = selected[0].video_path
        if vp.is_file():
            self._reveal_in_explorer(vp)
        elif vp.parent.is_dir():
            self._open_path(vp.parent)
        else:
            messagebox.showwarning("Không tìm thấy file", f"Đường dẫn chưa tồn tại:\n{vp}")

    def _on_pubmgr_play_video(self) -> None:
        selected = self._get_selected_pubmgr_videos()
        if not selected:
            return
        vp = selected[0].video_path
        if vp is None or not vp.is_file():
            messagebox.showwarning(
                "Không tìm thấy video",
                f"File video không tồn tại trên máy:\n{vp or selected[0].raw_video_path}",
            )
            return
        try:
            os.startfile(str(vp.resolve()))
        except Exception as exc:
            messagebox.showerror("Lỗi mở video", f"Không thể phát file:\n{vp}\n\n{exc}")

    def _on_pubmgr_mark_published_all(self) -> None:
        qf = self.pubmgr_selected_file
        selected = self._get_selected_pubmgr_videos()
        if qf is None or not selected:
            return
        pids = [v.project_id for v in selected]
        update_publish_status(
            self.pubmgr_dir,
            pids,
            tiktok=True,
            youtube=True,
            facebook=True,
        )
        self.log(f"[DangDaKenh] Đã đánh dấu đã đăng đủ 3 kênh (TT·YT·FB) cho {len(pids)} video.")
        self.refresh_publish_manager_tab(
            async_scan=False,
            select_filename=qf.filename,
            select_video_index=selected[0].index,
        )
        if self.catalog_snapshot is not None:
            self.refresh_catalog_tab(async_scan=False)

    def _on_pubmgr_edit_publish_dialog(self) -> None:
        qf = self.pubmgr_selected_file
        selected = self._get_selected_pubmgr_videos()
        if qf is None or not selected:
            return
        first = selected[0]
        dlg = tk.Toplevel(self.root)
        dlg.title("Cập nhật trạng thái đăng đa kênh")
        dlg.geometry("430x250")
        dlg.transient(self.root)
        dlg.grab_set()

        frm = ttk.Frame(dlg, padding=14)
        frm.pack(fill=tk.BOTH, expand=True)
        ttk.Label(
            frm,
            text=(
                f"Video: {first.video_id} ({first.project_id})"
                if len(selected) == 1
                else f"Áp dụng cho {len(selected)} video đang chọn"
            ),
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor=tk.W, pady=(0, 8))

        var_tt = tk.BooleanVar(value=first.published_tiktok)
        var_yt = tk.BooleanVar(value=first.published_youtube)
        var_fb = tk.BooleanVar(value=first.published_facebook)
        var_note = tk.StringVar(value=first.published_note if len(selected) == 1 else "")

        chk_row = ttk.Frame(frm)
        chk_row.pack(fill=tk.X, pady=(0, 10))
        ttk.Checkbutton(chk_row, text="TikTok (TT)", variable=var_tt).pack(side=tk.LEFT, padx=(0, 14))
        ttk.Checkbutton(chk_row, text="YouTube (YT)", variable=var_yt).pack(side=tk.LEFT, padx=(0, 14))
        ttk.Checkbutton(chk_row, text="Facebook (FB)", variable=var_fb).pack(side=tk.LEFT)

        ttk.Label(frm, text="Ghi chú (tuỳ chọn):").pack(anchor=tk.W)
        ttk.Entry(frm, textvariable=var_note).pack(fill=tk.X, pady=(2, 14))

        btn_row = ttk.Frame(frm)
        btn_row.pack(fill=tk.X)

        def _save(clear_all: bool = False) -> None:
            pids = [v.project_id for v in selected]
            if clear_all:
                update_publish_status(
                    self.pubmgr_dir, pids, tiktok=False, youtube=False, facebook=False, note=""
                )
            else:
                update_publish_status(
                    self.pubmgr_dir,
                    pids,
                    tiktok=bool(var_tt.get()),
                    youtube=bool(var_yt.get()),
                    facebook=bool(var_fb.get()),
                    note=var_note.get(),
                )
            dlg.destroy()
            self.refresh_publish_manager_tab(
                async_scan=False,
                select_filename=qf.filename,
                select_video_index=first.index,
            )
            if self.catalog_snapshot is not None:
                self.refresh_catalog_tab(async_scan=False)

        ttk.Button(btn_row, text="💾 Lưu trạng thái", command=lambda: _save(False)).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        ttk.Button(btn_row, text="🧹 Bỏ đánh dấu", command=lambda: _save(True)).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        ttk.Button(btn_row, text="Hủy", command=dlg.destroy).pack(side=tk.RIGHT)

    def _on_pubmgr_edit_package_settings(self) -> None:
        qf = self.pubmgr_selected_file
        if qf is None or qf.error:
            return
        dlg = tk.Toplevel(self.root)
        dlg.title(f"Cấu hình gói: {qf.filename}")
        dlg.geometry("540x430")
        dlg.transient(self.root)
        dlg.grab_set()

        frm = ttk.Frame(dlg, padding=14)
        frm.pack(fill=tk.BOTH, expand=True)

        var_tt = tk.BooleanVar(value="tiktok" in qf.platforms)
        var_yt = tk.BooleanVar(value="youtube" in qf.platforms)
        var_fb = tk.BooleanVar(value="facebook" in qf.platforms)
        var_sync = tk.BooleanVar(value=False)

        var_prof_tt = tk.StringVar(value=qf.profiles.get("tiktok", ""))
        var_prof_yt = tk.StringVar(value=qf.profiles.get("youtube", ""))
        var_prof_fb = tk.StringVar(value=qf.profiles.get("facebook", ""))

        fb_def = (qf.defaults.get("facebook") or {}) if isinstance(qf.defaults, dict) else {}
        var_fb_page = tk.StringVar(value=str(fb_def.get("pageName") or ""))
        var_fb_asset = tk.StringVar(value=str(fb_def.get("assetId") or ""))
        var_def_hash = tk.StringVar(
            value=" ".join(f"#{h}" for h in (qf.defaults.get("hashtags") or []))
        )

        var_sched_tt = tk.BooleanVar(value=bool(qf.tiktok_schedule.get("enabled")))
        var_sched_yt = tk.BooleanVar(value=bool(qf.youtube_schedule.get("enabled")))
        var_sched_fb = tk.BooleanVar(value=bool(qf.facebook_schedule.get("enabled")))

        ttk.Label(frm, text="Kênh mặc định của gói:", font=("Segoe UI", 9, "bold")).pack(anchor=tk.W)
        prow = ttk.Frame(frm)
        prow.pack(fill=tk.X, pady=(2, 6))
        ttk.Checkbutton(prow, text="TikTok", variable=var_tt).pack(side=tk.LEFT, padx=(0, 12))
        ttk.Checkbutton(prow, text="YouTube", variable=var_yt).pack(side=tk.LEFT, padx=(0, 12))
        ttk.Checkbutton(prow, text="Facebook", variable=var_fb).pack(side=tk.LEFT)
        ttk.Checkbutton(
            frm,
            text="Đồng bộ danh sách kênh trên xuống toàn bộ video trong gói",
            variable=var_sync,
        ).pack(anchor=tk.W, pady=(0, 8))

        def _row(label: str, var: tk.StringVar) -> None:
            r = ttk.Frame(frm)
            r.pack(fill=tk.X, pady=2)
            ttk.Label(r, text=label, width=18).pack(side=tk.LEFT)
            ttk.Entry(r, textvariable=var).pack(side=tk.LEFT, fill=tk.X, expand=True)

        _row("Profile TikTok:", var_prof_tt)
        _row("Profile YouTube:", var_prof_yt)
        _row("Profile Facebook:", var_prof_fb)
        _row("Tên Fanpage FB:", var_fb_page)
        _row("Facebook assetId:", var_fb_asset)
        _row("Hashtags mặc định:", var_def_hash)

        ttk.Label(frm, text="Tự động lên lịch (Auto-Schedule):", font=("Segoe UI", 9, "bold")).pack(
            anchor=tk.W, pady=(10, 2)
        )
        srow = ttk.Frame(frm)
        srow.pack(fill=tk.X, pady=(0, 14))
        ttk.Checkbutton(srow, text="Bật lịch TikTok", variable=var_sched_tt).pack(side=tk.LEFT, padx=(0, 12))
        ttk.Checkbutton(srow, text="Bật lịch YouTube", variable=var_sched_yt).pack(side=tk.LEFT, padx=(0, 12))
        ttk.Checkbutton(srow, text="Bật lịch Facebook", variable=var_sched_fb).pack(side=tk.LEFT)

        brow = ttk.Frame(frm)
        brow.pack(fill=tk.X)

        def _save_pkg() -> None:
            plats: list[str] = []
            if var_tt.get():
                plats.append("tiktok")
            if var_yt.get():
                plats.append("youtube")
            if var_fb.get():
                plats.append("facebook")
            if not plats:
                messagebox.showwarning("Thiếu kênh", "Phải chọn ít nhất 1 nền tảng.")
                return
            try:
                save_publish_queue_settings(
                    qf.file_path,
                    platforms=plats,
                    profiles={
                        "tiktok": var_prof_tt.get(),
                        "youtube": var_prof_yt.get(),
                        "facebook": var_prof_fb.get(),
                    },
                    page_name=var_fb_page.get(),
                    asset_id=var_fb_asset.get(),
                    default_hashtags=parse_hashtag_text(var_def_hash.get()),
                    tiktok_schedule_enabled=bool(var_sched_tt.get()),
                    youtube_schedule_enabled=bool(var_sched_yt.get()),
                    facebook_schedule_enabled=bool(var_sched_fb.get()),
                    sync_video_platforms=bool(var_sync.get()),
                )
            except Exception as exc:
                messagebox.showerror("Lỗi lưu cấu hình gói", str(exc))
                return
            dlg.destroy()
            self.log(f"[DangDaKenh] Đã cập nhật cấu hình gói {qf.filename}")
            self.refresh_publish_manager_tab(async_scan=False, select_filename=qf.filename)
            if self.catalog_snapshot is not None:
                self.refresh_catalog_tab(async_scan=False)

        ttk.Button(brow, text="💾 Lưu cấu hình gói", command=_save_pkg).pack(side=tk.LEFT)
        ttk.Button(brow, text="Hủy", command=dlg.destroy).pack(side=tk.RIGHT)

    def _on_pubmgr_validate_file(self) -> None:
        qf = self.pubmgr_selected_file
        if qf is None:
            return
        issues = validate_publish_queue_file(qf)
        if not issues:
            messagebox.showinfo(
                "Kiểm tra gói Đăng đa kênh",
                f"✅ File '{qf.filename}' hoàn toàn hợp lệ!\n"
                f"• Tổng số video: {qf.total_videos}/{qf.total_videos} có đủ file trên máy\n"
                f"• Kênh: {qf.platforms_label}\n"
                f"• Lịch đăng: {qf.schedule_summary}",
            )
            return
        preview = "\n".join(f"• {msg}" for msg in issues[:15])
        if len(issues) > 15:
            preview += f"\n... và {len(issues) - 15} cảnh báo khác."
        messagebox.showwarning(
            f"Phát hiện {len(issues)} vấn đề trong {qf.filename}",
            preview,
        )

    def _on_pubmgr_copy_content(self, platform: str) -> None:
        qf = self.pubmgr_selected_file
        item = self.pubmgr_selected_video
        if qf is None or item is None:
            return
        text = format_copy_content(item, qf.defaults, platform)
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            self.root.update_idletasks()
        except Exception:
            pass
        plat_name = {"facebook": "Facebook Reels", "tiktok": "TikTok", "youtube": "YouTube Shorts"}.get(
            platform, platform
        )
        self.log(f"[DangDaKenh] Đã copy content {plat_name} cho '{item.video_id}'.")
        messagebox.showinfo("Đã copy content", f"Đã copy nội dung chuẩn {plat_name} cho '{item.video_id}' vào clipboard!")


def main() -> None:
    root = tk.Tk()
    app = H3DirectorApp(root, auto_load=True)

    def _on_close() -> None:
        app.profile_mgr.shutdown_all_tunnels()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", _on_close)
    root.mainloop()


if __name__ == "__main__":
    main()

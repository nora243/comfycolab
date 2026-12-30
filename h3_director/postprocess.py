"""Post-processing engine: VietSub timeline generation, burn-in rendering, and PyAV/FFmpeg assembly."""

from __future__ import annotations

import dataclasses
import gc
import io
import json
import math
import pathlib
import random
import re
import shutil
import subprocess
import threading
import time
import wave
from fractions import Fraction
from typing import Any, Callable

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

from .schema import load_script
from .tts_dubbing import TtsDubConfig, synthesize_srt_voice_track

try:
    import av
except ImportError:  # pragma: no cover
    av = None  # type: ignore[assignment]

FONT_PRESETS: dict[str, list[str]] = {
    "Segoe UI Bold": ["segoeuib.ttf", "arialbd.ttf"],
    "Arial Bold": ["arialbd.ttf", "segoeuib.ttf"],
    "Tahoma Bold": ["tahomabd.ttf", "arialbd.ttf"],
    "Calibri Bold": ["calibrib.ttf", "segoeuib.ttf"],
    "Segoe UI": ["segoeui.ttf", "arial.ttf"],
    "Arial": ["arial.ttf", "segoeui.ttf"],
}

SUBTITLE_COLOR_PRESETS: dict[str, str] = {
    "Trắng (#FFFFFF)": "#FFFFFF",
    "Vàng (#FFE600)": "#FFE600",
    "Xanh Cyan (#00F0FF)": "#00F0FF",
}

SUBTITLE_POSITION_PRESETS: dict[str, str] = {
    "Dưới cùng (bottom)": "bottom",
    "1/3 dưới (lower_third)": "lower_third",
    "Giữa (center)": "center",
    "Trên cùng (top)": "top",
}

_SRT_TIME_RE = re.compile(
    r"^\s*(\d{1,3}):(\d{2}):(\d{2})[,.](\d{1,3})\s*-->\s*(\d{1,3}):(\d{2}):(\d{2})[,.](\d{1,3})"
)
_ITEM_TITLE_PREFIX_RE = re.compile(
    r"^(?:asmr\s+)?(?:cắt\s+đôi|bổ\s+đôi|xẻ\s+đôi|cut\s+in\s+half|"
    r"(?:bắn\s+)?laser\s+(?:tẩy\s+rỉ\s+sét|tẩy\s+rỉ|làm\s+sạch|phục\s+chế)|"
    r"tẩy\s+rỉ\s+sét|tẩy\s+rỉ|phục\s+chế\s+laser|làm\s+sạch\s+laser|laser\s+cleaning)"
    r"\s*[:\-–—]?\s*",
    flags=re.IGNORECASE,
)
_ITEM_TITLE_TAG_RE = re.compile(
    r"\s*\((?:ảnh\s+thật|ai\s+tự\s+tạo|local|auto)\)\s*$",
    flags=re.IGNORECASE,
)
_WINDOWS_FONTS_DIR = pathlib.Path(r"C:\Windows\Fonts")


def extract_item_display_name(title: str) -> str:
    """Clean a shot title into a concise item name for top-of-video display."""
    raw = str(title or "").strip()
    if not raw:
        return ""
    cleaned = _ITEM_TITLE_PREFIX_RE.sub("", raw).strip()
    cleaned = _ITEM_TITLE_TAG_RE.sub("", cleaned).strip()
    if not cleaned:
        cleaned = raw
    return cleaned[0].upper() + cleaned[1:] if len(cleaned) > 1 else cleaned.upper()


def format_item_title_for_display(title: str, header_text: str = "") -> str:
    """Format top-of-video overlay text, optionally prepending a 1-line choice hook question."""
    display = extract_item_display_name(title)
    hook = str(header_text or "").strip()
    if hook and display:
        if hook.lower() in display.lower():
            return display
        return f"{hook}\n{display}"
    return display or hook


def build_item_title_style(base_style: SubtitleStyle | None = None) -> SubtitleStyle:
    """Build a top-of-video SubtitleStyle for displaying the currently cut item's name."""
    if base_style is None:
        return SubtitleStyle(
            font_name="Segoe UI Bold",
            font_size=34,
            text_color="#FFFFFF",
            outline_color="#000000",
            outline_width=3,
            bg_box=True,
            bg_opacity=0.60,
            position="top",
            margin_v=80,
            max_width_ratio=0.90,
        )
    top_margin = max(40, min(180, int(base_style.margin_v)))
    return dataclasses.replace(
        base_style,
        position="top",
        margin_v=top_margin,
        max_width_ratio=max(0.88, float(base_style.max_width_ratio)),
    )


@dataclasses.dataclass
class SubtitleStyle:
    """Visual styling options for burned-in Vietnamese subtitles."""

    font_name: str = "Segoe UI Bold"
    font_size: int = 34
    text_color: str = "#FFFFFF"
    outline_color: str = "#000000"
    outline_width: int = 3
    bg_box: bool = True
    bg_opacity: float = 0.55
    position: str = "bottom"  # "bottom" | "lower_third" | "center" | "top"
    margin_v: int = 110
    max_width_ratio: float = 0.88


@dataclasses.dataclass
class SubtitleEntry:
    """Single subtitle cue on the assembled timeline (in seconds)."""

    start_sec: float
    end_sec: float
    text: str
    shot_id: str = ""
    text_en: str = ""


@dataclasses.dataclass
class ClipSpec:
    """One scene or external video clip in the post-processing assembly sequence."""

    clip_id: str
    title: str
    video_path: pathlib.Path
    subs: list[dict[str, Any]] = dataclasses.field(default_factory=list)
    nominal_duration: float = 0.0
    include: bool = True
    header_text: str = ""


@dataclasses.dataclass
class PostProcessBatchItem:
    """One script JSON queued in Tab 5 for batch post-processing & video merging."""

    path: pathlib.Path
    project_id: str
    project_title: str
    data: dict[str, Any] | None = None
    total_shots: int = 0
    ready_shots: int = 0
    missing_shot_ids: list[str] = dataclasses.field(default_factory=list)
    include: bool = True
    status: str = "ready"  # ready | partial | missing | pending | running | done | error | skipped | cancelled
    status_detail: str = ""
    output_path: pathlib.Path | None = None
    error: str = ""


def _load_project_state_dict(
    outputs_dir: pathlib.Path, project_id: str
) -> dict[str, dict[str, Any]]:
    """Safely load `outputs/<project_id>/state.json`, returning `{}` if absent or invalid."""
    if not project_id:
        return {}
    state_path = pathlib.Path(outputs_dir) / project_id / "state.json"
    if not state_path.is_file():
        return {}
    try:
        raw = json.loads(state_path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            return raw
    except Exception:
        pass
    return {}


def _resolve_shot_video_path(
    outputs_dir: pathlib.Path,
    project_id: str,
    shot_id: str,
    state_map: dict[str, dict[str, Any]],
) -> pathlib.Path:
    """Resolve existing shot MP4 via `state.json` or canonical `<outputs>/<project_id>/<shot_id>.mp4`."""
    st = state_map.get(shot_id) if isinstance(state_map, dict) else None
    out_f = str((st or {}).get("output_file") or "").strip()
    if out_f:
        cand = pathlib.Path(out_f)
        if cand.is_file():
            return cand
    fallback = pathlib.Path(outputs_dir) / project_id / f"{shot_id}.mp4"
    if fallback.is_file():
        return fallback
    return pathlib.Path(out_f) if out_f else fallback


def build_script_post_clips(
    data: dict[str, Any],
    outputs_dir: pathlib.Path,
    project_id: str | None = None,
) -> tuple[list[ClipSpec], list[str]]:
    """Build ready `ClipSpec` list and list of missing shot IDs for a loaded script."""
    proj = data.get("project") or {}
    pid = str(project_id or proj.get("id") or "").strip()
    choice_hook = str(proj.get("choice_hook") or "").strip()
    state_map = _load_project_state_dict(outputs_dir, pid)
    ready_clips: list[ClipSpec] = []
    missing_ids: list[str] = []
    for sh in data.get("shots") or []:
        sid = str(sh.get("id") or "").strip()
        if not sid:
            continue
        vp = _resolve_shot_video_path(outputs_dir, pid, sid, state_map)
        if vp.is_file():
            try:
                nom_dur = float(sh.get("duration", 0) or 0.0)
            except (TypeError, ValueError):
                nom_dur = 0.0
            ready_clips.append(
                ClipSpec(
                    clip_id=sid,
                    title=str(sh.get("title") or sid),
                    video_path=vp,
                    subs=list(sh.get("subs") or []),
                    nominal_duration=nom_dur,
                    include=True,
                    header_text=choice_hook,
                )
            )
        else:
            missing_ids.append(sid)
    return ready_clips, missing_ids


def inspect_post_batch_item(
    script_path: pathlib.Path,
    outputs_dir: pathlib.Path,
    *,
    include: bool = True,
) -> PostProcessBatchItem:
    """Inspect a script JSON file and its rendered shot videos without decoding media."""
    p = pathlib.Path(script_path)
    try:
        data = load_script(p)
    except Exception as exc:
        return PostProcessBatchItem(
            path=p,
            project_id=p.stem,
            project_title=p.stem,
            data=None,
            total_shots=0,
            ready_shots=0,
            missing_shot_ids=[],
            include=include,
            status="error",
            status_detail=f"Lỗi JSON: {exc}",
            error=str(exc),
        )

    proj = data.get("project") or {}
    pid = str(proj.get("id") or p.stem).strip() or p.stem
    title = str(proj.get("title") or pid).strip() or pid
    total_shots = len(data.get("shots") or [])
    ready_clips, missing_ids = build_script_post_clips(data, outputs_dir, pid)
    ready_count = len(ready_clips)

    if total_shots == 0 or ready_count == 0:
        status = "missing"
        status_detail = "Chưa có video cảnh nào"
    elif missing_ids:
        status = "partial"
        status_detail = f"Thiếu {len(missing_ids)} cảnh ({ready_count}/{total_shots})"
    else:
        status = "ready"
        status_detail = f"✓ Sẵn sàng ({ready_count}/{total_shots} cảnh)"

    return PostProcessBatchItem(
        path=p,
        project_id=pid,
        project_title=title,
        data=data,
        total_shots=total_shots,
        ready_shots=ready_count,
        missing_shot_ids=missing_ids,
        include=include,
        status=status,
        status_detail=status_detail,
    )


def compute_post_output_path(
    outputs_dir: pathlib.Path,
    project_id: str,
    *,
    burn_subtitles: bool,
    show_item_title: bool,
    tts_enabled: bool,
) -> pathlib.Path:
    """Compute canonical merged output MP4 path matching Tab 6 and Tab 7 conventions."""
    if burn_subtitles or show_item_title:
        suffix = "_vietsub_full.mp4"
    elif tts_enabled:
        suffix = "_dub_nosub.mp4"
    else:
        suffix = "_merged.mp4"
    return pathlib.Path(outputs_dir) / project_id / f"{project_id}{suffix}"


def resolve_post_script_audio_title_options(
    data: dict[str, Any],
    *,
    ui_show_item_title: bool,
    ui_fade_out_sec: float,
) -> tuple[bool, float, float]:
    """Resolve effective `(show_item_title, fade_out_sec, fade_in_sec)` for one script."""
    proj_meta = data.get("project") or {}
    eff_show_title = bool(ui_show_item_title or proj_meta.get("show_item_title", False))
    try:
        ui_fo = max(0.0, float(ui_fade_out_sec or 0.0))
    except (TypeError, ValueError):
        ui_fo = 0.0
    if ui_fo > 0.0:
        eff_fade_out = ui_fo
    else:
        try:
            eff_fade_out = max(0.0, float(proj_meta.get("audio_fade_out_sec") or 0.0))
        except (TypeError, ValueError):
            eff_fade_out = 0.0
    try:
        proj_fade_in = max(0.0, float(proj_meta.get("audio_fade_in_sec") or 0.0))
    except (TypeError, ValueError):
        proj_fade_in = 0.0
    eff_fade_in = proj_fade_in if proj_fade_in > 0.0 else (0.35 if eff_fade_out > 0.0 else 0.0)
    return eff_show_title, eff_fade_out, eff_fade_in


def _format_srt_time(seconds: float) -> str:
    ms_total = max(0, round(float(seconds) * 1000))
    hours, rem = divmod(ms_total, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def _parse_srt_timestamp(h: str, m: str, s: str, ms: str) -> float:
    ms_val = int(ms.ljust(3, "0")[:3])
    return int(h) * 3600.0 + int(m) * 60.0 + int(s) + ms_val / 1000.0


def probe_video_info(video_path: pathlib.Path) -> dict[str, Any]:
    """Probe duration, dimensions, fps, and audio presence of a video file."""
    path = pathlib.Path(video_path)
    if av is not None and path.is_file():
        try:
            with av.open(str(path)) as container:
                vs = container.streams.video[0] if container.streams.video else None
                aus = container.streams.audio[0] if container.streams.audio else None
                width = int(vs.width) if vs and vs.width else 0
                height = int(vs.height) if vs and vs.height else 0
                fps = float(vs.average_rate) if (vs and vs.average_rate) else 24.0
                if fps <= 0.0 or fps > 240.0:
                    fps = 24.0
                duration = 0.0
                if vs and vs.duration is not None and vs.time_base is not None:
                    duration = float(vs.duration * vs.time_base)
                elif container.duration:
                    duration = float(container.duration) / 1_000_000.0
                audio_rate = int(aus.rate) if (aus and aus.rate) else 0
                if duration > 0 and width > 0 and height > 0:
                    return {
                        "duration": duration,
                        "width": width,
                        "height": height,
                        "fps": fps,
                        "has_audio": aus is not None,
                        "audio_rate": audio_rate,
                    }
        except Exception:
            pass

    from .video_frames import VideoFrameReader

    with VideoFrameReader(path) as reader:
        info = reader.get_info()
        return {
            "duration": float(info.duration_sec),
            "width": int(info.width),
            "height": int(info.height),
            "fps": float(info.fps),
            "has_audio": False,
            "audio_rate": 0,
        }


def parse_srt(srt_path: pathlib.Path) -> list[SubtitleEntry]:
    """Parse a UTF-8 .srt file into sorted SubtitleEntry items."""
    raw = pathlib.Path(srt_path).read_text(encoding="utf-8-sig", errors="replace")
    entries: list[SubtitleEntry] = []
    blocks = re.split(r"\r?\n\s*\r?\n", raw.strip())
    for idx, block in enumerate(blocks, start=1):
        lines = [ln.rstrip("\r") for ln in block.splitlines() if ln.strip() != ""]
        if not lines:
            continue
        time_line_idx = 0
        if not _SRT_TIME_RE.match(lines[0]):
            if len(lines) >= 2 and _SRT_TIME_RE.match(lines[1]):
                time_line_idx = 1
            else:
                continue
        m = _SRT_TIME_RE.match(lines[time_line_idx])
        if not m:
            continue
        start_sec = _parse_srt_timestamp(*m.groups()[:4])
        end_sec = _parse_srt_timestamp(*m.groups()[4:8])
        if end_sec <= start_sec:
            end_sec = start_sec + 0.5
        text = "\n".join(lines[time_line_idx + 1 :]).strip()
        if not text:
            continue
        entries.append(
            SubtitleEntry(
                start_sec=round(start_sec, 3),
                end_sec=round(end_sec, 3),
                text=text,
                shot_id=f"SRT#{idx}",
            )
        )
    entries.sort(key=lambda e: (e.start_sec, e.end_sec))
    return entries


def derive_bilingual_srt_paths(base_path: pathlib.Path) -> tuple[pathlib.Path, pathlib.Path]:
    """Return `(vi_srt_path, en_srt_path)` derived from an `.mp4` or `.srt` base path."""
    bp = pathlib.Path(base_path)
    stem = bp.stem
    low = stem.lower()
    if low.endswith("_vi") or low.endswith("_en"):
        root_stem = stem[:-3]
    else:
        root_stem = stem
    return (
        bp.parent / f"{root_stem}_vi.srt",
        bp.parent / f"{root_stem}_en.srt",
    )


def write_srt(
    entries: list[SubtitleEntry],
    output_srt: pathlib.Path,
    *,
    lang: str = "vi",
) -> int:
    """Write SubtitleEntry items into an .srt file (`vi` or `en`) and return cue count."""
    use_en = str(lang or "vi").strip().lower() == "en"
    blocks: list[str] = []
    idx = 1
    for entry in entries:
        text = str(entry.text_en if use_en else entry.text).strip()
        if not text:
            continue
        start = max(0.0, float(entry.start_sec))
        end = max(start + 0.2, float(entry.end_sec))
        blocks.append(f"{idx}\n{_format_srt_time(start)} --> {_format_srt_time(end)}\n{text}\n")
        idx += 1

    output_srt.parent.mkdir(parents=True, exist_ok=True)
    output_srt.write_text("\n".join(blocks), encoding="utf-8")
    return len(blocks)


def export_bilingual_srt_files(
    entries: list[SubtitleEntry],
    base_path: pathlib.Path,
    *,
    also_write_default_srt: bool = False,
) -> dict[str, Any]:
    """Write `_vi.srt` and (if present) `_en.srt` from timeline `SubtitleEntry` items."""
    bp = pathlib.Path(base_path)
    vi_path, en_path = derive_bilingual_srt_paths(bp)
    has_vi = any(str(e.text or "").strip() for e in entries)
    has_en = any(str(e.text_en or "").strip() for e in entries)

    vi_count = 0
    if has_vi or not has_en:
        vi_count = write_srt(entries, vi_path, lang="vi")
    if also_write_default_srt and bp.suffix.lower() == ".srt" and bp != vi_path:
        write_srt(entries, bp, lang="vi")

    out_en_path: pathlib.Path | None = None
    en_count = 0
    if has_en:
        en_count = write_srt(entries, en_path, lang="en")
        out_en_path = en_path

    return {
        "vi_path": vi_path if (has_vi or not has_en) else None,
        "vi_count": vi_count,
        "en_path": out_en_path,
        "en_count": en_count,
    }


def export_script_srt_only(
    data: dict[str, Any],
    outputs_dir: pathlib.Path,
    *,
    clips: list[ClipSpec] | None = None,
    entries: list[SubtitleEntry] | None = None,
    project_id: str | None = None,
    output_base: pathlib.Path | None = None,
) -> tuple[bool, str, dict[str, Any]]:
    """Export standalone bilingual `.srt` files (`_vi.srt` + `_en.srt`) without encoding video."""
    proj = (data or {}).get("project") or {}
    pid = str(project_id or proj.get("id") or "project").strip() or "project"

    if entries is not None:
        eff_entries = list(entries)
    else:
        if clips is not None:
            eff_clips = [c for c in clips if c.include]
        else:
            state_map = _load_project_state_dict(outputs_dir, pid)
            choice_hook = str(proj.get("choice_hook") or "").strip()
            eff_clips = []
            for sh in (data or {}).get("shots") or []:
                sid = str(sh.get("id") or "").strip()
                if not sid:
                    continue
                vp = _resolve_shot_video_path(outputs_dir, pid, sid, state_map)
                try:
                    nom_dur = float(sh.get("duration", 0) or 0.0)
                except (TypeError, ValueError):
                    nom_dur = 0.0
                eff_clips.append(
                    ClipSpec(
                        clip_id=sid,
                        title=str(sh.get("title") or sid),
                        video_path=vp,
                        subs=list(sh.get("subs") or []),
                        nominal_duration=nom_dur,
                        include=True,
                        header_text=choice_hook,
                    )
                )
        eff_entries, _ = build_timeline_subtitles(eff_clips, use_actual_duration=True)

    if not eff_entries:
        return False, f"Kịch bản '{pid}' không có dòng phụ đề nào để xuất .SRT.", {}

    target_base = (
        pathlib.Path(output_base)
        if output_base is not None
        else (pathlib.Path(outputs_dir) / pid / f"{pid}.srt")
    )
    res = export_bilingual_srt_files(eff_entries, target_base, also_write_default_srt=False)
    parts: list[str] = []
    if res["vi_path"] is not None:
        parts.append(f"VI: {res['vi_count']} dòng -> {res['vi_path']}")
    if res["en_path"] is not None:
        parts.append(f"EN: {res['en_count']} dòng -> {res['en_path']}")
    return True, f"Đã xuất phụ đề .SRT ({pid}): " + " | ".join(parts), res


def build_timeline_subtitles(
    clips: list[ClipSpec], use_actual_duration: bool = True
) -> tuple[list[SubtitleEntry], list[float]]:
    """Build cumulative subtitle timeline aligned with each included clip's duration."""
    entries: list[SubtitleEntry] = []
    durations: list[float] = []
    offset = 0.0

    for clip in clips:
        if not clip.include:
            continue
        dur = float(clip.nominal_duration or 0.0)
        if use_actual_duration and clip.video_path.is_file():
            try:
                probed = float(probe_video_info(clip.video_path)["duration"])
                if probed > 0.0:
                    dur = probed
            except Exception:
                pass
        durations.append(dur)

        for sub in clip.subs or []:
            text = str(sub.get("vi", "") or sub.get("text", "")).strip()
            text_en = str(sub.get("en", "") or sub.get("subtitle_en", "")).strip()
            if not text and not text_en:
                continue
            local_start = max(0.0, float(sub.get("from", sub.get("start", 0.0))))
            local_end = float(sub.get("to", sub.get("end", local_start + 0.5)))
            if dur > 0.0:
                local_start = min(local_start, max(0.0, dur - 0.2))
                local_end = min(local_end, dur)
            if local_end <= local_start:
                local_end = local_start + 0.3
            entries.append(
                SubtitleEntry(
                    start_sec=round(offset + local_start, 3),
                    end_sec=round(offset + local_end, 3),
                    text=text,
                    shot_id=clip.clip_id,
                    text_en=text_en,
                )
            )
        offset += dur

    return entries, durations


def build_item_title_entries(
    clips: list[ClipSpec], use_actual_duration: bool = True
) -> list[SubtitleEntry]:
    """Build timeline subtitle entries showing each included clip's item name."""
    entries: list[SubtitleEntry] = []
    offset = 0.0
    for clip in clips:
        if not clip.include:
            continue
        dur = float(clip.nominal_duration or 0.0)
        if use_actual_duration and clip.video_path.is_file():
            try:
                probed = float(probe_video_info(clip.video_path)["duration"])
                if probed > 0.0:
                    dur = probed
            except Exception:
                pass
        label = format_item_title_for_display(clip.title, clip.header_text)
        if label and dur > 0.0:
            entries.append(
                SubtitleEntry(
                    start_sec=round(offset, 3),
                    end_sec=round(offset + dur, 3),
                    text=label,
                    shot_id=clip.clip_id,
                )
            )
        offset += dur
    return entries


def export_srt(
    data: dict[str, Any],
    output_srt: pathlib.Path,
    actual_video_paths: dict[str, pathlib.Path] | None = None,
    *,
    lang: str = "vi",
) -> int:
    """Export cumulative Vietnamese or English subtitles from all shots into an .srt file."""
    if actual_video_paths:
        clips: list[ClipSpec] = []
        for shot in data.get("shots") or []:
            sid = str(shot.get("id") or "")
            vid = actual_video_paths.get(sid) or pathlib.Path("__missing__")
            clips.append(
                ClipSpec(
                    clip_id=sid,
                    title=str(shot.get("title") or sid),
                    video_path=vid,
                    subs=list(shot.get("subs") or []),
                    nominal_duration=float(shot.get("duration", 0)),
                    include=True,
                )
            )
        entries, _ = build_timeline_subtitles(clips, use_actual_duration=True)
        return write_srt(entries, output_srt, lang=lang)

    use_en = str(lang or "vi").strip().lower() == "en"
    blocks: list[str] = []
    idx = 1
    offset = 0.0

    for shot in data.get("shots") or []:
        dur = float(shot.get("duration", 0))
        for sub in shot.get("subs") or []:
            text = str(
                (sub.get("en", "") or sub.get("subtitle_en", ""))
                if use_en
                else (sub.get("vi", "") or sub.get("text", ""))
            ).strip()
            if not text:
                continue
            start = offset + float(sub.get("from", sub.get("start", 0)))
            end = offset + float(sub.get("to", sub.get("end", 0)))
            if end <= start:
                end = start + 0.5
            blocks.append(f"{idx}\n{_format_srt_time(start)} --> {_format_srt_time(end)}\n{text}\n")
            idx += 1
        offset += dur

    output_srt.parent.mkdir(parents=True, exist_ok=True)
    output_srt.write_text("\n".join(blocks), encoding="utf-8")
    return len(blocks)


def resolve_font_path(font_name: str) -> pathlib.Path | None:
    """Resolve a preset or font path to an existing TrueType/OpenType font file."""
    direct = pathlib.Path(font_name)
    if direct.is_file():
        return direct

    candidates = list(FONT_PRESETS.get(font_name, []))
    for fallback in ("segoeuib.ttf", "arialbd.ttf", "tahomabd.ttf", "segoeui.ttf", "arial.ttf"):
        if fallback not in candidates:
            candidates.append(fallback)

    for fname in candidates:
        fp = _WINDOWS_FONTS_DIR / fname
        if fp.is_file():
            return fp
    return None


def _load_font(font_name: str, font_size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    size = max(10, int(font_size))
    fp = resolve_font_path(font_name)
    if fp is not None:
        try:
            return ImageFont.truetype(str(fp), size=size)
        except Exception:
            pass
    return ImageFont.load_default()


def _hex_to_rgba(color: str, alpha: int = 255) -> tuple[int, int, int, int]:
    s = str(color or "#FFFFFF").strip().lstrip("#")
    if len(s) == 6:
        try:
            return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), alpha)
        except ValueError:
            pass
    return (255, 255, 255, alpha)


def wrap_vietnamese_text(
    text: str,
    font: Any,
    max_width: int,
    draw: ImageDraw.ImageDraw,
    stroke_width: int = 0,
) -> list[str]:
    """Word-wrap Vietnamese subtitle text to fit comfortably inside max_width pixels."""
    wrapped: list[str] = []
    limit = max(60, int(max_width))
    for para in str(text or "").splitlines():
        words = para.split()
        if not words:
            continue
        cur = words[0]
        for w in words[1:]:
            candidate = f"{cur} {w}"
            bbox = draw.textbbox((0, 0), candidate, font=font, stroke_width=stroke_width)
            if (bbox[2] - bbox[0]) <= limit:
                cur = candidate
            else:
                wrapped.append(cur)
                cur = w
        wrapped.append(cur)
    return wrapped


def create_subtitle_overlay(
    width: int, height: int, text: str, style: SubtitleStyle
) -> tuple[Image.Image, int, int]:
    """Render an RGBA subtitle overlay and return (overlay_img, top_y, bottom_y)."""
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    clean_text = str(text or "").strip()
    if not clean_text:
        return overlay, 0, 0

    draw = ImageDraw.Draw(overlay)
    scaled_size = max(14, int(round(style.font_size * (height / 1312.0))))
    font = _load_font(style.font_name, scaled_size)
    stroke_w = max(0, int(round(style.outline_width * (height / 1312.0))))
    max_text_w = max(80, int(width * max(0.4, min(0.96, float(style.max_width_ratio)))))
    lines = wrap_vietnamese_text(clean_text, font, max_text_w, draw, stroke_width=stroke_w)
    if not lines:
        return overlay, 0, 0

    line_boxes = [draw.textbbox((0, 0), ln, font=font, stroke_width=stroke_w) for ln in lines]
    line_widths = [max(1, b[2] - b[0]) for b in line_boxes]
    line_heights = [max(scaled_size, b[3] - b[1]) for b in line_boxes]
    line_gap = max(6, int(round(scaled_size * 0.25)))

    block_w = max(line_widths)
    block_h = sum(line_heights) + line_gap * (len(lines) - 1)
    pad_x = max(14, int(round(scaled_size * 0.5)))
    pad_y = max(8, int(round(scaled_size * 0.32)))
    box_w = min(width - 16, block_w + 2 * pad_x)
    box_h = block_h + 2 * pad_y

    scaled_margin = max(8, int(round(style.margin_v * (height / 1312.0))))
    pos = str(style.position or "bottom")
    if pos == "top":
        box_top = scaled_margin
    elif pos == "center":
        box_top = (height - box_h) // 2
    elif pos == "lower_third":
        box_top = int(height * 0.72) - box_h // 2
    else:
        box_top = height - scaled_margin - box_h

    box_top = max(8, min(box_top, max(8, height - box_h - 8)))
    box_bottom = min(height - 4, box_top + box_h)
    box_left = max(8, (width - box_w) // 2)
    box_right = min(width - 8, box_left + box_w)

    if style.bg_box:
        bg_alpha = int(round(max(0.0, min(1.0, float(style.bg_opacity))) * 255))
        radius = min(14, max(4, box_h // 5))
        draw.rounded_rectangle(
            [box_left, box_top, box_right, box_bottom],
            radius=radius,
            fill=(0, 0, 0, bg_alpha),
        )

    text_rgba = _hex_to_rgba(style.text_color, 255)
    outline_rgba = _hex_to_rgba(style.outline_color, 255)

    cur_y = box_top + pad_y
    for ln, b, lw, lh in zip(lines, line_boxes, line_widths, line_heights):
        draw_x = (width - lw) // 2 - b[0]
        draw_y = cur_y - b[1]
        draw.text(
            (draw_x, draw_y),
            ln,
            font=font,
            fill=text_rgba,
            stroke_width=stroke_w,
            stroke_fill=outline_rgba,
        )
        cur_y += lh + line_gap

    y0 = max(0, box_top - 4)
    y1 = min(height, box_bottom + 4)
    return overlay, y0, y1


def render_subtitle_on_image(
    img: Image.Image, text: str, style: SubtitleStyle
) -> Image.Image:
    """Composite a Vietnamese subtitle cue onto an RGB PIL Image."""
    base = img.convert("RGB")
    if not str(text or "").strip():
        return base
    overlay, y0, y1 = create_subtitle_overlay(base.width, base.height, text, style)
    if y1 <= y0:
        return base
    return Image.alpha_composite(base.convert("RGBA"), overlay).convert("RGB")


def render_item_title_on_image(
    img: Image.Image,
    title: str,
    base_style: SubtitleStyle | None = None,
    header_text: str = "",
) -> Image.Image:
    """Composite a top-of-video item name (and optional choice hook) onto an RGB PIL Image."""
    display = format_item_title_for_display(title, header_text)
    if not display:
        return img.convert("RGB")
    return render_subtitle_on_image(img, display, build_item_title_style(base_style))


def apply_audio_fade_envelope(
    audio_buf: np.ndarray,
    sample_rate: int,
    fade_in_sec: float = 0.0,
    fade_out_sec: float = 0.0,
) -> np.ndarray:
    """Apply smooth raised-cosine fade-in and fade-out ramps to a (channels, samples) float32 buffer."""
    total_samples = int(audio_buf.shape[1]) if getattr(audio_buf, "ndim", 0) == 2 else 0
    if total_samples <= 0 or sample_rate <= 0:
        return audio_buf
    fi = max(0.0, float(fade_in_sec or 0.0))
    fo = max(0.0, float(fade_out_sec or 0.0))
    if fi <= 0.0 and fo <= 0.0:
        return audio_buf

    out = audio_buf.astype(np.float32, copy=True)
    fi_n = min(total_samples, int(round(fi * sample_rate)))
    fo_n = min(total_samples, int(round(fo * sample_rate)))
    if fi_n + fo_n > total_samples and (fi_n + fo_n) > 0:
        scale = total_samples / float(fi_n + fo_n)
        fi_n = int(round(fi_n * scale))
        fo_n = max(0, total_samples - fi_n)

    if fi_n > 1:
        t_in = np.linspace(0.0, np.pi, fi_n, dtype=np.float32)
        out[:, :fi_n] *= 0.5 * (1.0 - np.cos(t_in))
    elif fi_n == 1:
        out[:, 0] = 0.0

    if fo_n > 1:
        t_out = np.linspace(0.0, np.pi, fo_n, dtype=np.float32)
        out[:, total_samples - fo_n :] *= 0.5 * (1.0 + np.cos(t_out))
    elif fo_n == 1:
        out[:, -1] = 0.0

    return out


BGM_AUDIO_EXTS = (".mp3", ".wav", ".ogg", ".m4a", ".flac", ".aac")


@dataclasses.dataclass
class BgmConfig:
    """Configuration for continuous seamless background music & 3-bus audio mixing."""

    enabled: bool = False
    source_path: str = ""  # Path to single audio file OR mood folder (e.g. bgm/01_bi_an_kinh_di)
    volume: float = 0.22  # Nominal BGM volume (0.0 .. 1.0)
    fade_in_sec: float = 0.8
    fade_out_sec: float = 1.8
    duck_during_speech: float = 0.42  # Multiplier for BGM while TTS speaks
    sfx_duck_during_speech: float = 0.45  # Multiplier for H3 SFX/ambient while TTS speaks
    clip_crossfade_sec: float = 0.16  # Subtle boundary smoothing between stitched H3 clips
    normalize_loudness: bool = True  # Normalize integrated loudness + soft peak limiter (-1 dBFS)


def list_bgm_mood_folders(bgm_root: pathlib.Path) -> list[tuple[str, pathlib.Path]]:
    """Return available BGM mood folders inside bgm_root for UI dropdowns."""
    items: list[tuple[str, pathlib.Path]] = []
    if not bgm_root.is_dir():
        return items
    has_any = any(
        p.is_file() and p.suffix.lower() in BGM_AUDIO_EXTS for p in bgm_root.rglob("*")
    )
    if has_any:
        items.append(("🎲 Toàn bộ kho nhạc (bgm/)", bgm_root))
    for sub in sorted(bgm_root.iterdir()):
        if not sub.is_dir():
            continue
        count = sum(1 for p in sub.iterdir() if p.is_file() and p.suffix.lower() in BGM_AUDIO_EXTS)
        if count > 0:
            items.append((f"📁 {sub.name} ({count} bài)", sub))
    return items


@dataclasses.dataclass
class OutroConfig:
    """Configuration for end-of-video fade-to-black with outro SFX (e.g. audience laugh)."""

    enabled: bool = False
    source_path: str = ""  # Single audio file OR folder (e.g. sfx_outro/ or sfx_outro/01_khan_gia_cuoi_o)
    volume: float = 0.90  # Nominal outro SFX gain (0.0 .. 1.5)
    fade_to_black_sec: float = 1.8  # Duration at end of main video fading smoothly to black
    extend_black_tail: bool = True  # Append pure black frames if outro audio outlasts fade_to_black_sec
    max_outro_sec: float = 6.0  # Safety cap on outro clip length


def list_outro_sfx_presets(outro_root: pathlib.Path) -> list[tuple[str, pathlib.Path]]:
    """Return random pool, category folders, and individual files from `sfx_outro/` for UI dropdowns."""
    items: list[tuple[str, pathlib.Path]] = []
    if not outro_root.is_dir():
        return items
    all_files = sorted(
        p for p in outro_root.rglob("*") if p.is_file() and p.suffix.lower() in BGM_AUDIO_EXTS
    )
    if not all_files:
        return items
    items.append((f"🎲 Ngẫu nhiên toàn bộ kho ({len(all_files)} hiệu ứng)", outro_root))
    for sub in sorted(outro_root.iterdir()):
        if not sub.is_dir():
            continue
        count = sum(1 for p in sub.iterdir() if p.is_file() and p.suffix.lower() in BGM_AUDIO_EXTS)
        if count > 0:
            items.append((f"📁 {sub.name} ({count} hiệu ứng)", sub))
    for f in all_files:
        try:
            rel = f.relative_to(outro_root).as_posix()
        except ValueError:
            rel = f.name
        items.append((f"🔊 {rel}", f))
    return items


def pick_outro_track(
    source_path: str | pathlib.Path,
    used_tracks: set[pathlib.Path] | None = None,
) -> pathlib.Path | None:
    """Resolve one outro SFX file from a file path or folder (avoiding repeats across batch)."""
    raw = str(source_path or "").strip()
    if not raw:
        return None
    p = pathlib.Path(raw)
    if p.is_file() and p.suffix.lower() in BGM_AUDIO_EXTS:
        return p
    if not p.is_dir():
        return None
    candidates = sorted(
        f for f in p.rglob("*") if f.is_file() and f.suffix.lower() in BGM_AUDIO_EXTS
    )
    if not candidates:
        return None
    pool = [c for c in candidates if used_tracks is None or c.resolve() not in used_tracks]
    if not pool:
        if used_tracks is not None:
            used_tracks.clear()
        pool = candidates
    chosen = random.choice(pool)
    if used_tracks is not None:
        used_tracks.add(chosen.resolve())
    return chosen


def load_outro_buffer(
    outro_path: pathlib.Path,
    sample_rate: int = 48000,
    max_sec: float = 6.0,
) -> np.ndarray:
    """Decode an outro SFX file via PyAV to stereo (2, N) float32 with clean RMS balance and fades."""
    if av is None or not outro_path.is_file():
        return np.zeros((2, 0), dtype=np.float32)

    chunks: list[np.ndarray] = []
    resamp = av.AudioResampler(format="fltp", layout="stereo", rate=sample_rate)
    with av.open(str(outro_path)) as ic:
        if not ic.streams.audio:
            return np.zeros((2, 0), dtype=np.float32)
        ia = ic.streams.audio[0]
        for af in ic.decode(ia):
            for rf in resamp.resample(af):
                arr = rf.to_ndarray()
                if arr.shape[0] == 1:
                    arr = np.repeat(arr, 2, axis=0)
                chunks.append(arr[:2].astype(np.float32, copy=False))
        for rf in resamp.resample(None):
            arr = rf.to_ndarray()
            if arr.shape[0] == 1:
                arr = np.repeat(arr, 2, axis=0)
            chunks.append(arr[:2].astype(np.float32, copy=False))

    if not chunks:
        return np.zeros((2, 0), dtype=np.float32)

    out = np.concatenate(chunks, axis=1)
    max_samples = int(round(max(0.5, float(max_sec or 6.0)) * sample_rate))
    if out.shape[1] > max_samples:
        out = out[:, :max_samples].copy()

    if out.shape[1] <= 0:
        return out

    mag = np.max(np.abs(out), axis=0)
    active = out[:, mag > 0.008]
    ref = active if active.shape[1] >= 512 else out
    rms = float(np.sqrt(np.mean(np.square(ref, dtype=np.float64))))
    if rms > 1e-5:
        out = out * np.float32(min(0.20 / rms, 3.0))

    peak = float(np.max(np.abs(out)))
    if peak > 0.92:
        out = out * np.float32(0.92 / peak)

    out = apply_audio_fade_envelope(out, sample_rate, fade_in_sec=0.04, fade_out_sec=0.30)
    return out


def encode_wav_bytes(stereo_buf: np.ndarray, sample_rate: int = 48000) -> bytes:
    """Encode a (2, N) or (N,) float32 audio buffer to in-memory 16-bit PCM WAV bytes."""
    arr = np.asarray(stereo_buf, dtype=np.float32)
    if arr.ndim == 1:
        arr = np.vstack([arr, arr])
    elif arr.shape[0] == 1:
        arr = np.repeat(arr, 2, axis=0)
    else:
        arr = arr[:2]
    pcm16 = (np.clip(arr, -1.0, 1.0).T * 32767.0).astype("<i2")
    bio = io.BytesIO()
    with wave.open(bio, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(int(sample_rate))
        wf.writeframes(pcm16.tobytes())
    return bio.getvalue()


def count_video_frames_fast(video_path: pathlib.Path) -> int:
    """Return video frame count quickly using stream metadata or demuxed packet count."""
    path = pathlib.Path(video_path)
    if av is not None and path.is_file():
        try:
            with av.open(str(path)) as ic:
                if ic.streams.video:
                    vs = ic.streams.video[0]
                    if vs.frames and int(vs.frames) > 0:
                        return int(vs.frames)
                    cnt = 0
                    for pkt in ic.demux(vs):
                        if pkt.dts is not None or pkt.pts is not None:
                            cnt += 1
                    if cnt > 0:
                        return cnt
        except Exception:
            pass
    info = probe_video_info(path)
    return max(1, int(round(float(info["duration"]) * max(1.0, float(info["fps"])))))


def pick_bgm_track(
    source_path: str | pathlib.Path,
    used_tracks: set[pathlib.Path] | None = None,
) -> pathlib.Path | None:
    """Resolve a single audio track from a file path or mood directory (avoiding repeats in batch)."""
    raw = str(source_path or "").strip()
    if not raw:
        return None
    p = pathlib.Path(raw)
    if p.is_file() and p.suffix.lower() in BGM_AUDIO_EXTS:
        return p
    if not p.is_dir():
        return None
    candidates = sorted(
        f for f in p.rglob("*") if f.is_file() and f.suffix.lower() in BGM_AUDIO_EXTS
    )
    if not candidates:
        return None
    pool = [c for c in candidates if used_tracks is None or c.resolve() not in used_tracks]
    if not pool:
        if used_tracks is not None:
            used_tracks.clear()
        pool = candidates
    chosen = random.choice(pool)
    if used_tracks is not None:
        used_tracks.add(chosen.resolve())
    return chosen


def load_bgm_buffer(
    bgm_path: pathlib.Path,
    total_samples: int,
    sample_rate: int = 48000,
    fade_in_sec: float = 0.8,
    fade_out_sec: float = 1.8,
) -> np.ndarray:
    """Decode BGM file via PyAV to stereo (2, total_samples) float32 with seamless loop & fades."""
    if av is None or total_samples <= 0 or not bgm_path.is_file():
        return np.zeros((2, max(0, total_samples)), dtype=np.float32)

    chunks: list[np.ndarray] = []
    resamp = av.AudioResampler(format="fltp", layout="stereo", rate=sample_rate)
    with av.open(str(bgm_path)) as ic:
        if not ic.streams.audio:
            return np.zeros((2, total_samples), dtype=np.float32)
        ia = ic.streams.audio[0]
        for af in ic.decode(ia):
            for rf in resamp.resample(af):
                arr = rf.to_ndarray()
                if arr.shape[0] == 1:
                    arr = np.repeat(arr, 2, axis=0)
                chunks.append(arr[:2].astype(np.float32, copy=False))
        for rf in resamp.resample(None):
            arr = rf.to_ndarray()
            if arr.shape[0] == 1:
                arr = np.repeat(arr, 2, axis=0)
            chunks.append(arr[:2].astype(np.float32, copy=False))

    if not chunks:
        return np.zeros((2, total_samples), dtype=np.float32)

    raw = np.concatenate(chunks, axis=1)
    n_src = raw.shape[1]
    if n_src <= 0:
        return np.zeros((2, total_samples), dtype=np.float32)

    # Normalize BGM source RMS gently so all library tracks have balanced volume
    rms = float(np.sqrt(np.mean(np.square(raw, dtype=np.float64))))
    if rms > 1e-5:
        raw = raw * np.float32(min(0.16 / rms, 3.0))

    # Build continuous buffer of exact length total_samples with smooth loop crossfade if needed
    if n_src >= total_samples:
        out = raw[:, :total_samples].copy()
    else:
        out = np.zeros((2, total_samples), dtype=np.float32)
        xfade = min(int(round(1.5 * sample_rate)), n_src // 4)
        step = max(1, n_src - xfade)
        pos = 0
        first = True
        while pos < total_samples:
            seg_len = min(n_src, total_samples - pos)
            seg = raw[:, :seg_len].copy()
            if not first and xfade > 1 and seg_len > xfade:
                t = np.linspace(0.0, np.pi, xfade, dtype=np.float32)
                fade_in = 0.5 * (1.0 - np.cos(t))
                fade_out = 0.5 * (1.0 + np.cos(t))
                out[:, pos : pos + xfade] = out[:, pos : pos + xfade] * fade_out + seg[:, :xfade] * fade_in
                out[:, pos + xfade : pos + seg_len] = seg[:, xfade:]
            else:
                out[:, pos : pos + seg_len] = seg
            first = False
            pos += step

    out = apply_audio_fade_envelope(
        out,
        sample_rate,
        fade_in_sec=max(0.0, float(fade_in_sec)),
        fade_out_sec=max(0.0, float(fade_out_sec)),
    )
    return out


def compute_smooth_ducking_envelope(
    speech_mask: np.ndarray,
    sample_rate: int,
    duck_gain: float,
    attack_sec: float = 0.14,
    release_sec: float = 0.55,
) -> np.ndarray:
    """Compute a smooth per-sample gain envelope that ducks cleanly when speech_mask > 0."""
    n = speech_mask.size
    if n <= 0 or duck_gain >= 0.999 or not np.any(speech_mask > 0.01):
        return np.ones(n, dtype=np.float32)

    duck_gain = max(0.0, min(1.0, float(duck_gain)))
    # Expand speech regions slightly (lookahead + release tail) before smoothing
    pre_n = max(1, int(round(attack_sec * sample_rate)))
    post_n = max(1, int(round(release_sec * sample_rate)))
    # Downsample mask to ~100 Hz control rate for ultra-fast smooth filtering
    hop = max(1, int(round(sample_rate / 100.0)))
    ctrl_len = (n + hop - 1) // hop
    padded = np.zeros(ctrl_len * hop, dtype=np.float32)
    padded[:n] = speech_mask
    ctrl = np.max(padded.reshape(ctrl_len, hop), axis=1)

    pre_c = max(1, int(round(pre_n / hop)))
    post_c = max(1, int(round(post_n / hop)))
    # Dilate active regions so ducking leads slightly and holds smoothly across short pauses
    active = ctrl > 0.05
    dilated = active.copy()
    for shift in range(1, pre_c + 1):
        dilated[:-shift] |= active[shift:]
    for shift in range(1, post_c + 1):
        dilated[shift:] |= active[:-shift]

    win = max(3, int(round(0.28 * (sample_rate / hop))))
    if win % 2 == 0:
        win += 1
    kernel = np.hanning(win + 2)[1:-1].astype(np.float32)
    kernel /= float(np.sum(kernel))
    smooth_ctrl = np.convolve(dilated.astype(np.float32), kernel, mode="same")
    smooth_ctrl = np.clip(smooth_ctrl, 0.0, 1.0)

    gain_ctrl = 1.0 - smooth_ctrl * (1.0 - duck_gain)
    x_ctrl = np.linspace(0.0, 1.0, ctrl_len, dtype=np.float32)
    x_full = np.linspace(0.0, 1.0, n, dtype=np.float32)
    return np.interp(x_full, x_ctrl, gain_ctrl).astype(np.float32)


def apply_loudness_normalize_and_limit(
    stereo_buf: np.ndarray,
    target_rms: float = 0.165,
    peak_ceiling: float = 0.89,
) -> np.ndarray:
    """Normalize integrated loudness (~-14 LUFS) with transparent soft-clip limiting (-1 dBFS)."""
    if stereo_buf.size == 0:
        return stereo_buf
    out = stereo_buf.astype(np.float32, copy=True)
    # Measure RMS over active (non-silent) samples so quiet intros don't over-boost
    mag = np.max(np.abs(out), axis=0)
    active = out[:, mag > 0.008]
    ref = active if active.shape[1] >= 1024 else out
    rms = float(np.sqrt(np.mean(np.square(ref, dtype=np.float64))))
    if rms > 1e-5:
        gain = max(0.35, min(target_rms / rms, 3.2))
        out *= np.float32(gain)

    peak = float(np.max(np.abs(out)))
    if peak > peak_ceiling:
        # Gentle soft-knee tanh saturation above 0.78 to preserve punch without harsh clipping
        knee = 0.78
        abs_x = np.abs(out)
        over = abs_x > knee
        if np.any(over):
            headroom = peak_ceiling - knee
            sign = np.sign(out[over])
            compressed = knee + headroom * np.tanh((abs_x[over] - knee) / max(1e-4, headroom))
            out[over] = sign * compressed
        out = np.clip(out, -peak_ceiling, peak_ceiling)
    return out


def mix_three_bus_audio(
    sfx_buf: np.ndarray,
    tts_buf: np.ndarray | None,
    speech_mask: np.ndarray | None,
    bgm_buf: np.ndarray | None,
    sample_rate: int = 48000,
    *,
    sfx_volume: float = 1.0,
    voice_volume: float = 1.05,
    bgm_volume: float = 0.22,
    sfx_duck_during_speech: float = 0.45,
    bgm_duck_during_speech: float = 0.42,
    normalize_loudness: bool = True,
) -> np.ndarray:
    """Mix H3 SFX/ambient + synchronized TTS voiceover + seamless BGM with smooth auto-ducking."""
    n = int(sfx_buf.shape[1]) if sfx_buf.ndim == 2 else 0
    if n <= 0:
        return sfx_buf

    has_speech = (
        tts_buf is not None
        and speech_mask is not None
        and speech_mask.size == n
        and bool(np.any(speech_mask > 0.01))
    )

    mixed = sfx_buf.astype(np.float32, copy=True) * np.float32(max(0.0, sfx_volume))
    if has_speech and speech_mask is not None:
        sfx_env = compute_smooth_ducking_envelope(
            speech_mask, sample_rate, duck_gain=sfx_duck_during_speech
        )
        mixed *= sfx_env[np.newaxis, :]

    if bgm_buf is not None and bgm_buf.shape == (2, n) and bgm_volume > 0.0:
        bgm_part = bgm_buf.astype(np.float32, copy=True) * np.float32(bgm_volume)
        if has_speech and speech_mask is not None:
            bgm_env = compute_smooth_ducking_envelope(
                speech_mask, sample_rate, duck_gain=bgm_duck_during_speech
            )
            bgm_part *= bgm_env[np.newaxis, :]
        mixed += bgm_part

    if has_speech and tts_buf is not None and tts_buf.shape == (2, n):
        mixed += tts_buf.astype(np.float32, copy=False) * np.float32(max(0.0, voice_volume))

    if normalize_loudness:
        mixed = apply_loudness_normalize_and_limit(mixed)
    else:
        mixed = np.clip(mixed, -0.95, 0.95)
    return mixed


def _safe_replace_mp4(
    temp_mp4: pathlib.Path, output_mp4: pathlib.Path
) -> tuple[pathlib.Path, bool]:
    """Safely move temp_mp4 to output_mp4 on Windows, retrying transient locks and falling back to _v2 if target is open."""
    gc.collect()
    last_exc: Exception | None = None
    for delay in (0.0, 0.25, 0.5, 0.8, 1.2):
        if delay > 0:
            time.sleep(delay)
        try:
            temp_mp4.replace(output_mp4)
            return output_mp4, False
        except PermissionError as exc:
            last_exc = exc

    # Target MP4 is locked (e.g., currently open in a media player or Explorer preview).
    # Save to a fresh versioned filename so the completed render is never lost!
    stem = output_mp4.stem
    suffix = output_mp4.suffix or ".mp4"
    for idx in range(2, 100):
        alt = output_mp4.with_name(f"{stem}_v{idx}{suffix}")
        if alt.exists():
            continue
        try:
            temp_mp4.replace(alt)
            return alt, True
        except PermissionError as exc:
            last_exc = exc

    if last_exc is not None:
        raise last_exc
    return output_mp4, False


def save_stereo_wav(
    stereo_buf: np.ndarray,
    out_wav: pathlib.Path,
    sample_rate: int = 48000,
) -> pathlib.Path:
    """Save a (2, N) or (N,) float32 audio buffer to 16-bit PCM WAV with Windows lock-safe replace."""
    out_wav = pathlib.Path(out_wav)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    arr = np.asarray(stereo_buf, dtype=np.float32)
    if arr.ndim == 1:
        arr = np.vstack([arr, arr])
    elif arr.shape[0] == 1:
        arr = np.repeat(arr, 2, axis=0)
    else:
        arr = arr[:2]
    clipped = np.clip(arr, -1.0, 1.0)
    pcm16 = (clipped.T * 32767.0).astype("<i2")  # (N, 2) interleaved little-endian int16
    temp_wav = out_wav.with_suffix(".writing.wav")
    temp_wav.unlink(missing_ok=True)
    try:
        with wave.open(str(temp_wav), "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(int(sample_rate))
            wf.writeframes(pcm16.tobytes())
        saved, _ = _safe_replace_mp4(temp_wav, out_wav)
        return saved
    finally:
        temp_wav.unlink(missing_ok=True)


def export_voice_only_wav(
    entries: list[SubtitleEntry],
    output_wav: pathlib.Path,
    tts_config: TtsDubConfig,
    *,
    total_duration_sec: float = 0.0,
    sample_rate: int = 48000,
    cache_dir: pathlib.Path | None = None,
    on_progress: Callable[[float, str], None] | None = None,
    cancel_event: threading.Event | None = None,
) -> tuple[bool, str]:
    """Generate and save a pure voiceover-only WAV synced to the exact SRT/VietSub timeline."""
    if not entries:
        return False, "Chưa có dòng phụ đề VietSub/.SRT nào để tạo giọng đọc."
    max_sub_end = max((float(e.end_sec) for e in entries), default=0.0)
    dur_sec = max(float(total_duration_sec or 0.0), max_sub_end + 0.5, 1.0)
    total_samples = max(1, int(round(dur_sec * sample_rate)))

    cfg = dataclasses.replace(tts_config, enabled=True)
    try:
        voice_buf, _, spoken_count, note = synthesize_srt_voice_track(
            entries,
            total_samples,
            sample_rate,
            cfg,
            cache_dir=cache_dir or (pathlib.Path(output_wav).parent / "_tts_cache"),
            on_progress=on_progress,
            cancel_event=cancel_event,
        )
        if cancel_event and cancel_event.is_set():
            return False, "Đã hủy xuất file giọng đọc."
        if spoken_count <= 0:
            return False, "Không có câu thoại hợp lệ nào (các dòng chỉ có hiệu ứng/emoji đã được bỏ qua)."
        saved_wav = save_stereo_wav(voice_buf, pathlib.Path(output_wav), sample_rate=sample_rate)
        if on_progress:
            on_progress(100.0, "Hoàn tất xuất file giọng đọc!")
        return True, f"Đã xuất file audio giọng đọc ({dur_sec:.1f}s, {note}) -> {saved_wav}"
    except Exception as exc:
        return False, f"Lỗi tạo file giọng đọc: {exc}"


def assemble_video_with_subtitles(
    clips: list[ClipSpec],
    output_mp4: pathlib.Path,
    *,
    burn_subtitles: bool = True,
    subtitle_entries: list[SubtitleEntry] | None = None,
    subtitle_style: SubtitleStyle | None = None,
    show_item_title: bool = False,
    item_title_style: SubtitleStyle | None = None,
    export_srt_path: pathlib.Path | None = None,
    export_voice_wav_path: pathlib.Path | None = None,
    export_novoice_wav_path: pathlib.Path | None = None,
    clip_audio_fade_out_sec: float = 0.0,
    clip_audio_fade_in_sec: float = 0.0,
    tts_config: TtsDubConfig | None = None,
    bgm_config: BgmConfig | None = None,
    bgm_used_tracks: set[pathlib.Path] | None = None,
    outro_config: OutroConfig | None = None,
    outro_used_tracks: set[pathlib.Path] | None = None,
    tts_cache_dir: pathlib.Path | None = None,
    target_fps: int = 24,
    crf: int = 18,
    on_progress: Callable[[float, str], None] | None = None,
    cancel_event: threading.Event | None = None,
) -> tuple[bool, str]:
    """Concatenate clips into a single H.264/AAC MP4 with optional VietSub, TTS dubbing & seamless BGM."""
    if av is None:
        return False, "Thiếu thư viện PyAV (`av`) để ghép video và chèn VietSub."

    active_clips = [c for c in clips if c.include and c.video_path.is_file()]
    if not active_clips:
        return False, "Không tìm thấy file video cảnh nào để ghép."

    output_mp4 = pathlib.Path(output_mp4)
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    fps = max(1, int(target_fps))

    infos = [probe_video_info(c.video_path) for c in active_clips]
    out_w = max(max(64, int(info["width"])) for info in infos)
    out_h = max(max(64, int(info["height"])) for info in infos)
    out_w += out_w % 2
    out_h += out_h % 2
    use_tts = bool(tts_config and tts_config.enabled)
    use_bgm = bool(bgm_config and bgm_config.enabled and str(bgm_config.source_path or "").strip())
    use_3bus = use_tts or use_bgm
    use_outro = bool(outro_config and outro_config.enabled)
    use_buffered_audio = use_3bus or use_outro
    has_any_audio = any(bool(info["has_audio"]) for info in infos) or use_buffered_audio
    total_est_frames = max(
        1, sum(max(1, int(round(float(info["duration"]) * fps))) for info in infos)
    )
    target_audio_rate = 48000
    outro_buf: np.ndarray | None = None
    outro_chosen_name = ""
    outro_fade_sec = 0.0
    outro_fade_frames = 0
    outro_fade_start_frame = 0
    exact_main_frames = 0
    if use_outro and outro_config is not None:
        outro_fade_sec = max(0.0, float(outro_config.fade_to_black_sec or 0.0))
        exact_main_frames = sum(count_video_frames_fast(c.video_path) for c in active_clips)
        outro_fade_frames = min(
            exact_main_frames, max(0, int(round(outro_fade_sec * fps)))
        )
        outro_fade_start_frame = max(0, exact_main_frames - outro_fade_frames)
        chosen_outro = pick_outro_track(outro_config.source_path, used_tracks=outro_used_tracks)
        if chosen_outro is not None:
            outro_buf = load_outro_buffer(
                chosen_outro,
                sample_rate=target_audio_rate,
                max_sec=float(outro_config.max_outro_sec or 6.0),
            )
            if outro_buf.shape[1] > 0:
                outro_chosen_name = chosen_outro.name
            else:
                outro_buf = None

    if subtitle_entries is not None:
        entries = list(subtitle_entries)
    else:
        entries, _ = build_timeline_subtitles(active_clips, use_actual_duration=True)

    saved_srt_note = ""
    if export_srt_path is not None:
        srt_entries = entries
        if not srt_entries and show_item_title:
            srt_entries = build_item_title_entries(active_clips, use_actual_duration=True)
        exp_p = pathlib.Path(export_srt_path)
        write_srt(srt_entries, exp_p, lang="vi")
        if any(str(e.text_en or "").strip() for e in srt_entries):
            biling = export_bilingual_srt_files(
                srt_entries, exp_p, also_write_default_srt=False
            )
            if biling["vi_path"] is not None and biling["en_path"] is not None:
                saved_srt_note = f"SRT: {biling['vi_path'].name} + {biling['en_path'].name}"

    style = subtitle_style or SubtitleStyle()
    title_style = item_title_style or build_item_title_style(style)
    overlay_cache: dict[str, tuple[np.ndarray, np.ndarray, int, int]] = {}
    title_overlay_cache: dict[str, tuple[np.ndarray, np.ndarray, int, int]] = {}

    def _blend_overlay(
        rgb_arr: np.ndarray,
        text: str,
        st: SubtitleStyle,
        cache: dict[str, tuple[np.ndarray, np.ndarray, int, int]],
    ) -> np.ndarray:
        cached = cache.get(text)
        if cached is None:
            ov_img, y0, y1 = create_subtitle_overlay(out_w, out_h, text, st)
            if y1 <= y0:
                cached = (
                    np.empty((0, out_w, 3), dtype=np.float32),
                    np.empty((0, out_w, 1), dtype=np.float32),
                    0,
                    0,
                )
            else:
                ov_np = np.asarray(ov_img)[y0:y1]
                alpha = (ov_np[:, :, 3:4].astype(np.float32)) / 255.0
                ov_rgb = ov_np[:, :, :3].astype(np.float32) * alpha
                cached = (ov_rgb, 1.0 - alpha, y0, y1)
            cache[text] = cached

        ov_rgb, inv_alpha, y0, y1 = cached
        if y1 <= y0:
            return rgb_arr
        if not rgb_arr.flags.writeable:
            rgb_arr = rgb_arr.copy()
        band = rgb_arr[y0:y1].astype(np.float32)
        rgb_arr[y0:y1] = np.clip(band * inv_alpha + ov_rgb, 0.0, 255.0).astype(np.uint8)
        return rgb_arr

    temp_mp4 = output_mp4.with_suffix(".assembling.mp4")
    temp_mp4.unlink(missing_ok=True)
    global_frame_idx = 0
    global_audio_samples = 0
    clip_offset_sec = 0.0
    sfx_clip_buffers: list[np.ndarray] = []
    tts_note = ""
    bgm_chosen_name = ""
    saved_voice_wav: pathlib.Path | None = None
    saved_novoice_wav: pathlib.Path | None = None

    oc = None
    try:
        oc = av.open(str(temp_mp4), mode="w", format="mp4", options={"movflags": "faststart"})
        vs = oc.add_stream("libx264", rate=fps)
        vs.width = out_w
        vs.height = out_h
        vs.pix_fmt = "yuv420p"
        vs.options = {"crf": str(max(12, min(32, int(crf)))), "preset": "medium"}

        aus = None
        if has_any_audio:
            aus = oc.add_stream("aac", rate=target_audio_rate)
            aus.layout = "stereo"
            aus.bit_rate = 192000

        vid_prog_max = 68.0 if use_3bus else 95.0
        for clip_idx, (clip, info) in enumerate(zip(active_clips, infos)):
            if cancel_event and cancel_event.is_set():
                return False, "Đã hủy quá trình ghép video."

            if on_progress:
                on_progress(
                    min(vid_prog_max, (global_frame_idx / total_est_frames) * vid_prog_max),
                    f"Đang ghép cảnh {clip_idx + 1}/{len(active_clips)}: {clip.clip_id}...",
                )

            clip_frames = 0
            clip_title_text = (
                format_item_title_for_display(clip.title, clip.header_text) if show_item_title else ""
            )
            src_fps = max(1.0, float(info.get("fps") or 24.0))
            with av.open(str(clip.video_path)) as ic:
                if not ic.streams.video:
                    continue
                iv = ic.streams.video[0]
                for frame in ic.decode(iv):
                    if cancel_event and cancel_event.is_set():
                        return False, "Đã hủy quá trình ghép video."

                    t_local = float(frame.time) if frame.time is not None else (clip_frames / src_fps)
                    t_global = clip_offset_sec + t_local
                    active_text = ""
                    if burn_subtitles and entries:
                        matched = [e.text for e in entries if e.start_sec <= t_global < e.end_sec]
                        if matched:
                            active_text = "\n".join(matched)

                    in_fade_black = bool(
                        use_outro
                        and outro_fade_frames > 0
                        and global_frame_idx >= outro_fade_start_frame
                    )
                    if (
                        not active_text
                        and not clip_title_text
                        and not in_fade_black
                        and frame.width == out_w
                        and frame.height == out_h
                    ):
                        out_vf = frame.reformat(width=out_w, height=out_h, format="yuv420p")
                    else:
                        if frame.width != out_w or frame.height != out_h:
                            pil_img = ImageOps.pad(
                                frame.to_image(),
                                (out_w, out_h),
                                method=Image.Resampling.LANCZOS,
                                color=(0, 0, 0),
                            )
                            rgb_arr = np.asarray(pil_img, dtype=np.uint8).copy()
                        else:
                            rgb_arr = frame.to_ndarray(format="rgb24").copy()

                        if clip_title_text:
                            rgb_arr = _blend_overlay(
                                rgb_arr, clip_title_text, title_style, title_overlay_cache
                            )
                        if active_text:
                            rgb_arr = _blend_overlay(rgb_arr, active_text, style, overlay_cache)
                        if in_fade_black:
                            progress = min(
                                1.0,
                                max(
                                    0.0,
                                    (global_frame_idx - outro_fade_start_frame + 1)
                                    / float(max(1, outro_fade_frames)),
                                ),
                            )
                            brightness = 0.5 * (1.0 + math.cos(progress * math.pi))
                            rgb_arr = np.clip(
                                np.round(rgb_arr.astype(np.float32) * brightness), 0, 255
                            ).astype(np.uint8)
                        out_vf = av.VideoFrame.from_ndarray(rgb_arr, format="rgb24").reformat(
                            format="yuv420p"
                        )

                    out_vf.pts = global_frame_idx
                    out_vf.time_base = Fraction(1, fps)
                    for pkt in vs.encode(out_vf):
                        oc.mux(pkt)

                    clip_frames += 1
                    global_frame_idx += 1
                    if on_progress and (clip_frames % 6 == 0 or clip_frames == 1):
                        on_progress(
                            min(vid_prog_max, (global_frame_idx / total_est_frames) * vid_prog_max),
                            f"Đang ghép cảnh {clip_idx + 1}/{len(active_clips)}: {clip.clip_id} ({clip_frames}f)",
                        )

            if aus is not None and clip_frames > 0:
                expected_total_samples = int(round(global_frame_idx * target_audio_rate / fps))
                clip_target_samples = max(0, expected_total_samples - global_audio_samples)
                chunks: list[np.ndarray] = []

                if info.get("has_audio"):
                    resamp = av.AudioResampler(
                        format="fltp", layout="stereo", rate=target_audio_rate
                    )
                    with av.open(str(clip.video_path)) as ic_aud:
                        if ic_aud.streams.audio:
                            ia = ic_aud.streams.audio[0]
                            for af in ic_aud.decode(ia):
                                for rf in resamp.resample(af):
                                    arr = rf.to_ndarray()
                                    if arr.shape[0] == 1:
                                        arr = np.repeat(arr, 2, axis=0)
                                    chunks.append(arr[:2].astype(np.float32, copy=False))
                            for rf in resamp.resample(None):
                                arr = rf.to_ndarray()
                                if arr.shape[0] == 1:
                                    arr = np.repeat(arr, 2, axis=0)
                                chunks.append(arr[:2].astype(np.float32, copy=False))

                if chunks:
                    audio_buf = np.concatenate(chunks, axis=1)
                else:
                    audio_buf = np.zeros((2, 0), dtype=np.float32)

                got_samples = audio_buf.shape[1]
                if got_samples > clip_target_samples:
                    audio_buf = audio_buf[:, :clip_target_samples]
                elif got_samples < clip_target_samples:
                    pad = np.zeros((2, clip_target_samples - got_samples), dtype=np.float32)
                    audio_buf = np.concatenate([audio_buf, pad], axis=1)

                if clip_audio_fade_out_sec > 0.0 or clip_audio_fade_in_sec > 0.0:
                    eff_fade_in = (
                        float(clip_audio_fade_in_sec)
                        if clip_audio_fade_in_sec > 0.0
                        else (0.35 if clip_audio_fade_out_sec > 0.0 else 0.0)
                    )
                    audio_buf = apply_audio_fade_envelope(
                        audio_buf,
                        target_audio_rate,
                        fade_in_sec=eff_fade_in,
                        fade_out_sec=float(clip_audio_fade_out_sec),
                    )
                elif use_3bus and bgm_config and bgm_config.clip_crossfade_sec > 0.0:
                    # Smooth micro-fades at clip boundaries to eliminate ambient clicks
                    edge = min(float(bgm_config.clip_crossfade_sec) * 0.5, 0.25)
                    audio_buf = apply_audio_fade_envelope(
                        audio_buf,
                        target_audio_rate,
                        fade_in_sec=edge if clip_idx > 0 else 0.04,
                        fade_out_sec=edge if clip_idx < len(active_clips) - 1 else 0.08,
                    )

                if use_buffered_audio:
                    sfx_clip_buffers.append(audio_buf)
                    global_audio_samples += clip_target_samples
                else:
                    if export_novoice_wav_path is not None:
                        sfx_clip_buffers.append(audio_buf)
                    for pos in range(0, clip_target_samples, 1024):
                        piece = np.ascontiguousarray(audio_buf[:, pos : pos + 1024])
                        if piece.shape[1] == 0:
                            continue
                        af_out = av.AudioFrame.from_ndarray(piece, format="fltp", layout="stereo")
                        af_out.sample_rate = target_audio_rate
                        af_out.pts = global_audio_samples
                        af_out.time_base = Fraction(1, target_audio_rate)
                        global_audio_samples += piece.shape[1]
                        for pkt in aus.encode(af_out):
                            oc.mux(pkt)

            clip_offset_sec = global_frame_idx / float(fps)

        main_video_frames = global_frame_idx
        eff_outro_fade_frames = min(main_video_frames, outro_fade_frames) if use_outro else 0
        outro_start_frame = max(0, main_video_frames - eff_outro_fade_frames)
        outro_start_sample = int(round(outro_start_frame * target_audio_rate / fps))
        outro_tail_frames = 0
        if (
            use_outro
            and outro_config is not None
            and outro_buf is not None
            and outro_buf.shape[1] > 0
            and outro_config.extend_black_tail
        ):
            needed_total_frames = int(
                math.ceil((outro_start_sample + outro_buf.shape[1]) * fps / float(target_audio_rate))
            )
            outro_tail_frames = max(0, needed_total_frames - main_video_frames)
            if outro_tail_frames > 0:
                black_rgb = np.zeros((out_h, out_w, 3), dtype=np.uint8)
                for _ in range(outro_tail_frames):
                    if cancel_event and cancel_event.is_set():
                        return False, "Đã hủy quá trình ghép video."
                    bf = av.VideoFrame.from_ndarray(black_rgb, format="rgb24").reformat(
                        format="yuv420p"
                    )
                    bf.pts = global_frame_idx
                    bf.time_base = Fraction(1, fps)
                    for pkt in vs.encode(bf):
                        oc.mux(pkt)
                    global_frame_idx += 1

        if aus is not None and use_buffered_audio and global_frame_idx > 0:
            if cancel_event and cancel_event.is_set():
                return False, "Đã hủy quá trình ghép video."

            sfx_full = (
                np.concatenate(sfx_clip_buffers, axis=1)
                if sfx_clip_buffers
                else np.zeros((2, global_audio_samples), dtype=np.float32)
            )
            main_aud_samples = sfx_full.shape[1]
            total_aud_samples = (
                int(round(global_frame_idx * target_audio_rate / fps))
                if use_outro
                else main_aud_samples
            )
            if use_outro and main_aud_samples > 0:
                f_start = max(0, min(outro_start_sample, main_aud_samples))
                f_len = main_aud_samples - f_start
                if f_len > 1:
                    t_out = np.linspace(0.0, np.pi, f_len, dtype=np.float32)
                    sfx_full[:, f_start:main_aud_samples] *= 0.5 * (1.0 + np.cos(t_out))
                elif f_len == 1:
                    sfx_full[:, f_start] = 0.0
            if main_aud_samples < total_aud_samples:
                sfx_full = np.concatenate(
                    [sfx_full, np.zeros((2, total_aud_samples - main_aud_samples), dtype=np.float32)],
                    axis=1,
                )
            elif main_aud_samples > total_aud_samples:
                sfx_full = sfx_full[:, :total_aud_samples]

            tts_buf: np.ndarray | None = None
            speech_mask: np.ndarray | None = None
            if use_tts and tts_config is not None:
                def _tts_prog(p: float, m: str) -> None:
                    if on_progress:
                        on_progress(68.0 + (p / 100.0) * 20.0, m)

                tts_buf, speech_mask, spoken_n, tts_note = synthesize_srt_voice_track(
                    entries,
                    total_aud_samples,
                    target_audio_rate,
                    tts_config,
                    cache_dir=tts_cache_dir or (output_mp4.parent / "_tts_cache"),
                    on_progress=_tts_prog,
                    cancel_event=cancel_event,
                )
                if cancel_event and cancel_event.is_set():
                    return False, "Đã hủy quá trình ghép video."
                if export_voice_wav_path is not None and spoken_n > 0 and tts_buf is not None:
                    saved_voice_wav = save_stereo_wav(
                        tts_buf, pathlib.Path(export_voice_wav_path), sample_rate=target_audio_rate
                    )

            bgm_buf: np.ndarray | None = None
            bgm_vol = 0.0
            if use_bgm and bgm_config is not None:
                chosen_bgm = pick_bgm_track(bgm_config.source_path, used_tracks=bgm_used_tracks)
                if chosen_bgm is not None:
                    if on_progress:
                        on_progress(90.0, f"🎵 Đang phủ nhạc nền liền mạch: {chosen_bgm.name}...")
                    bgm_main_len = min(main_aud_samples, total_aud_samples) if use_outro else total_aud_samples
                    eff_bgm_fo = (
                        max(float(bgm_config.fade_out_sec), outro_fade_sec)
                        if use_outro
                        else float(bgm_config.fade_out_sec)
                    )
                    bgm_core = load_bgm_buffer(
                        chosen_bgm,
                        bgm_main_len,
                        sample_rate=target_audio_rate,
                        fade_in_sec=bgm_config.fade_in_sec,
                        fade_out_sec=eff_bgm_fo,
                    )
                    if bgm_main_len < total_aud_samples:
                        bgm_buf = np.concatenate(
                            [
                                bgm_core,
                                np.zeros((2, total_aud_samples - bgm_main_len), dtype=np.float32),
                            ],
                            axis=1,
                        )
                    else:
                        bgm_buf = bgm_core
                    bgm_vol = float(bgm_config.volume)
                    bgm_chosen_name = chosen_bgm.name

            if on_progress:
                on_progress(93.0, "🔊 Đang trộn âm thanh & chuẩn hóa...")

            eff_sfx_duck = (
                float(tts_config.sfx_duck_level)
                if (tts_config and tts_config.enabled)
                else (float(bgm_config.sfx_duck_during_speech) if bgm_config else 0.45)
            )
            eff_bgm_duck = (
                float(tts_config.bgm_duck_level)
                if (tts_config and tts_config.enabled)
                else (float(bgm_config.duck_during_speech) if bgm_config else 0.42)
            )
            eff_voice_vol = float(tts_config.voice_volume) if tts_config else 1.05
            eff_norm = bool(bgm_config.normalize_loudness) if bgm_config else True

            def _overlay_outro(buf: np.ndarray) -> np.ndarray:
                if not (use_outro and outro_config is not None and outro_buf is not None and outro_buf.shape[1] > 0):
                    return buf
                res = buf.copy()
                st = max(0, min(outro_start_sample, total_aud_samples))
                seg_len = min(outro_buf.shape[1], total_aud_samples - st)
                if seg_len > 0:
                    gain = np.float32(max(0.0, float(outro_config.volume)))
                    res[:, st : st + seg_len] += outro_buf[:, :seg_len] * gain
                return np.clip(res, -0.95, 0.95)

            if export_novoice_wav_path is not None:
                if use_3bus:
                    novoice_audio = mix_three_bus_audio(
                        sfx_full,
                        None,
                        None,
                        bgm_buf,
                        sample_rate=target_audio_rate,
                        sfx_volume=1.0,
                        voice_volume=0.0,
                        bgm_volume=bgm_vol,
                        normalize_loudness=eff_norm if bgm_buf is not None else False,
                    )
                else:
                    novoice_audio = sfx_full.copy()
                novoice_audio = _overlay_outro(novoice_audio)
                saved_novoice_wav = save_stereo_wav(
                    novoice_audio,
                    pathlib.Path(export_novoice_wav_path),
                    sample_rate=target_audio_rate,
                )

            if use_3bus:
                final_audio = mix_three_bus_audio(
                    sfx_full,
                    tts_buf,
                    speech_mask,
                    bgm_buf,
                    sample_rate=target_audio_rate,
                    sfx_volume=1.0,
                    voice_volume=eff_voice_vol,
                    bgm_volume=bgm_vol,
                    sfx_duck_during_speech=eff_sfx_duck,
                    bgm_duck_during_speech=eff_bgm_duck,
                    normalize_loudness=eff_norm,
                )
            else:
                final_audio = sfx_full.copy()
            final_audio = _overlay_outro(final_audio)

            enc_pts = 0
            for pos in range(0, total_aud_samples, 1024):
                piece = np.ascontiguousarray(final_audio[:, pos : pos + 1024])
                if piece.shape[1] == 0:
                    continue
                af_out = av.AudioFrame.from_ndarray(piece, format="fltp", layout="stereo")
                af_out.sample_rate = target_audio_rate
                af_out.pts = enc_pts
                af_out.time_base = Fraction(1, target_audio_rate)
                enc_pts += piece.shape[1]
                for pkt in aus.encode(af_out):
                    oc.mux(pkt)
        elif export_novoice_wav_path is not None and sfx_clip_buffers:
            saved_novoice_wav = save_stereo_wav(
                np.concatenate(sfx_clip_buffers, axis=1),
                pathlib.Path(export_novoice_wav_path),
                sample_rate=target_audio_rate,
            )

        for pkt in vs.encode(None):
            oc.mux(pkt)
        if aus is not None:
            for pkt in aus.encode(None):
                oc.mux(pkt)

        oc.close()
        oc = None
        saved_mp4, used_alt = _safe_replace_mp4(temp_mp4, output_mp4)
        total_sec = global_frame_idx / float(fps)
        note_parts: list[str] = []
        if burn_subtitles and entries:
            note_parts.append(f"{len(entries)} dòng VietSub")
        if show_item_title:
            note_parts.append("tên vật phẩm phía trên")
        if tts_note:
            note_parts.append(f"🎙️ {tts_note}")
        if saved_voice_wav is not None:
            note_parts.append(f"file giọng riêng: {saved_voice_wav.name}")
        if saved_novoice_wav is not None:
            note_parts.append(f"file nền không giọng: {saved_novoice_wav.name}")
        if bgm_chosen_name:
            note_parts.append(f"🎵 BGM: {bgm_chosen_name}")
        if use_outro:
            if outro_chosen_name:
                note_parts.append(f"😂 Outro: {outro_chosen_name} (tắt đen {outro_fade_sec:g}s)")
            else:
                note_parts.append(f"tắt đen cuối {outro_fade_sec:g}s")
        if saved_srt_note:
            note_parts.append(saved_srt_note)
        if clip_audio_fade_out_sec > 0.0:
            note_parts.append(f"fade-out nhạc {float(clip_audio_fade_out_sec):g}s cuối mỗi cảnh")
        if used_alt:
            note_parts.append("file cũ đang bị mở nên tự lưu bản mới")
        sub_note = f"kèm {' + '.join(note_parts)}" if note_parts else "không gắn sub"
        if on_progress:
            on_progress(100.0, "Hoàn tất ghép video!")
        return (
            True,
            f"Đã ghép {len(active_clips)} cảnh ({total_sec:.1f}s, {sub_note}) -> {saved_mp4}",
        )
    except Exception as exc:
        return False, f"Lỗi ghép video / VietSub: {exc}"
    finally:
        if oc is not None:
            try:
                oc.close()
            except Exception:
                pass
        temp_mp4.unlink(missing_ok=True)


def merge_videos_ffmpeg(
    video_paths: list[pathlib.Path], output_mp4: pathlib.Path
) -> tuple[bool, str]:
    """Merge shot MP4 files in sequence using FFmpeg concat demuxer or built-in PyAV fallback."""
    existing = [p for p in video_paths if p.is_file()]
    if not existing:
        return False, "Không tìm thấy file video cảnh nào để ghép."

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        clips = [ClipSpec(clip_id=p.stem, title=p.stem, video_path=p) for p in existing]
        return assemble_video_with_subtitles(clips, output_mp4, burn_subtitles=False)

    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    list_file = output_mp4.with_suffix(".concat.txt")
    lines = [
        "file '" + str(p.resolve()).replace("'", "'\\''") + "'"
        for p in existing
    ]
    list_file.write_text("\n".join(lines) + "\n", encoding="utf-8")

    try:
        proc = subprocess.run(
            [
                ffmpeg,
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(list_file),
                "-c",
                "copy",
                str(output_mp4),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore",
            check=False,
        )
        if proc.returncode != 0:
            # Fallback re-encode in case resolution/audio parameters differ across shots
            proc2 = subprocess.run(
                [
                    ffmpeg,
                    "-y",
                    "-f",
                    "concat",
                    "-safe",
                    "0",
                    "-i",
                    str(list_file),
                    "-c:v",
                    "libx264",
                    "-pix_fmt",
                    "yuv420p",
                    "-c:a",
                    "aac",
                    str(output_mp4),
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="ignore",
                check=False,
            )
            if proc2.returncode != 0:
                return False, f"FFmpeg lỗi: {proc2.stderr[-400:]}"
        return True, f"Đã ghép {len(existing)} cảnh thành {output_mp4}"
    finally:
        list_file.unlink(missing_ok=True)


def extract_last_frame(video_path: pathlib.Path, dest_png: pathlib.Path) -> tuple[bool, str]:
    """Extract the final frame of a video file as PNG using OpenCV (or FFmpeg fallback)."""
    if not video_path.is_file():
        return False, f"Không tìm thấy video: {video_path}"

    try:
        from .video_frames import VideoFrameReader

        with VideoFrameReader(video_path) as reader:
            info = reader.get_info()
            reader.save_frame_png(max(0, info.frame_count - 1), dest_png)
        return True, str(dest_png)
    except Exception as cv_exc:
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            return False, f"Không trích xuất được frame cuối ({cv_exc})."

    dest_png.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        [
            ffmpeg,
            "-y",
            "-sseof",
            "-0.1",
            "-i",
            str(video_path),
            "-frames:v",
            "1",
            "-update",
            "1",
            str(dest_png),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="ignore",
        check=False,
    )
    if proc.returncode != 0 or not dest_png.is_file():
        return False, f"Không trích xuất được frame cuối: {proc.stderr[-300:]}"
    return True, str(dest_png)

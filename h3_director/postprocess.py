"""Post-processing engine: VietSub timeline generation, burn-in rendering, and PyAV/FFmpeg assembly."""

from __future__ import annotations

import dataclasses
import pathlib
import re
import shutil
import subprocess
import threading
from fractions import Fraction
from typing import Any, Callable

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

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


def write_srt(entries: list[SubtitleEntry], output_srt: pathlib.Path) -> int:
    """Write SubtitleEntry items into an .srt file and return cue count."""
    blocks: list[str] = []
    idx = 1
    for entry in entries:
        text = str(entry.text).strip()
        if not text:
            continue
        start = max(0.0, float(entry.start_sec))
        end = max(start + 0.2, float(entry.end_sec))
        blocks.append(f"{idx}\n{_format_srt_time(start)} --> {_format_srt_time(end)}\n{text}\n")
        idx += 1

    output_srt.parent.mkdir(parents=True, exist_ok=True)
    output_srt.write_text("\n".join(blocks), encoding="utf-8")
    return len(blocks)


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
            text = str(sub.get("vi", "")).strip()
            if not text:
                continue
            local_start = max(0.0, float(sub.get("from", 0.0)))
            local_end = float(sub.get("to", local_start + 0.5))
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
) -> int:
    """Export cumulative Vietnamese subtitles from all shots into an .srt file."""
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
        return write_srt(entries, output_srt)

    blocks: list[str] = []
    idx = 1
    offset = 0.0

    for shot in data.get("shots") or []:
        dur = float(shot.get("duration", 0))
        for sub in shot.get("subs") or []:
            text = str(sub.get("vi", "")).strip()
            if not text:
                continue
            start = offset + float(sub.get("from", 0))
            end = offset + float(sub.get("to", 0))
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
    clip_audio_fade_out_sec: float = 0.0,
    clip_audio_fade_in_sec: float = 0.0,
    target_fps: int = 24,
    crf: int = 18,
    on_progress: Callable[[float, str], None] | None = None,
    cancel_event: threading.Event | None = None,
) -> tuple[bool, str]:
    """Concatenate clips into a single H.264/AAC MP4 with optional burned-in VietSub & top item title."""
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
    has_any_audio = any(bool(info["has_audio"]) for info in infos)
    total_est_frames = max(
        1, sum(max(1, int(round(float(info["duration"]) * fps))) for info in infos)
    )

    if subtitle_entries is not None:
        entries = list(subtitle_entries)
    else:
        entries, _ = build_timeline_subtitles(active_clips, use_actual_duration=True)

    if export_srt_path is not None:
        srt_entries = entries
        if not srt_entries and show_item_title:
            srt_entries = build_item_title_entries(active_clips, use_actual_duration=True)
        write_srt(srt_entries, pathlib.Path(export_srt_path))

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
    target_audio_rate = 48000
    global_frame_idx = 0
    global_audio_samples = 0
    clip_offset_sec = 0.0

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

        for clip_idx, (clip, info) in enumerate(zip(active_clips, infos)):
            if cancel_event and cancel_event.is_set():
                return False, "Đã hủy quá trình ghép video."

            if on_progress:
                on_progress(
                    min(96.0, (global_frame_idx / total_est_frames) * 95.0),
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

                    if not active_text and not clip_title_text and frame.width == out_w and frame.height == out_h:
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
                            min(96.0, (global_frame_idx / total_est_frames) * 95.0),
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

        for pkt in vs.encode(None):
            oc.mux(pkt)
        if aus is not None:
            for pkt in aus.encode(None):
                oc.mux(pkt)

        oc.close()
        oc = None
        temp_mp4.replace(output_mp4)
        total_sec = global_frame_idx / float(fps)
        note_parts: list[str] = []
        if burn_subtitles and entries:
            note_parts.append(f"{len(entries)} dòng VietSub")
        if show_item_title:
            note_parts.append("tên vật phẩm phía trên")
        if clip_audio_fade_out_sec > 0.0:
            note_parts.append(f"fade-out nhạc {float(clip_audio_fade_out_sec):g}s cuối mỗi cảnh")
        sub_note = f"kèm {' + '.join(note_parts)}" if note_parts else "không gắn sub"
        if on_progress:
            on_progress(100.0, "Hoàn tất ghép video!")
        return (
            True,
            f"Đã ghép {len(active_clips)} cảnh ({total_sec:.1f}s, {sub_note}) -> {output_mp4}",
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

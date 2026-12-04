"""Post-processing helpers: cumulative SRT subtitle export and FFmpeg video assembly."""

from __future__ import annotations

import pathlib
import shutil
import subprocess
from typing import Any


def _format_srt_time(seconds: float) -> str:
    ms_total = max(0, round(float(seconds) * 1000))
    hours, rem = divmod(ms_total, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def export_srt(data: dict[str, Any], output_srt: pathlib.Path) -> int:
    """Export cumulative Vietnamese subtitles from all shots into an .srt file."""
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


def merge_videos_ffmpeg(
    video_paths: list[pathlib.Path], output_mp4: pathlib.Path
) -> tuple[bool, str]:
    """Merge shot MP4 files in sequence using FFmpeg concat demuxer."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return (
            False,
            "Chưa cài đặt FFmpeg trên máy. Hãy cài bằng lệnh: winget install Gyan.FFmpeg",
        )

    existing = [p for p in video_paths if p.is_file()]
    if not existing:
        return False, "Không tìm thấy file video cảnh nào để ghép."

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

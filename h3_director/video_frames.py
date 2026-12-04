"""OpenCV-based video inspection and frame extraction for MiniMax H3 Director."""

from __future__ import annotations

import dataclasses
import pathlib

import cv2
from PIL import Image


@dataclasses.dataclass
class VideoInfo:
    """Metadata for an opened video file."""

    path: pathlib.Path
    frame_count: int
    fps: float
    width: int
    height: int
    duration_sec: float


class VideoFrameReader:
    """Random-access video frame reader using OpenCV without requiring external ffmpeg."""

    def __init__(self, video_path: pathlib.Path | str) -> None:
        self.path = pathlib.Path(video_path)
        self._cap = cv2.VideoCapture(str(self.path))
        if not self._cap.isOpened():
            raise RuntimeError(f"Không thể mở file video: {self.path}")
        self._info = self._probe_info()

    def _probe_info(self) -> VideoInfo:
        fps = float(self._cap.get(cv2.CAP_PROP_FPS) or 0.0)
        if fps <= 0.0 or fps > 240.0:
            fps = 24.0
        width = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        frame_count = int(self._cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)

        if frame_count <= 0:
            count = 0
            self._cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            while True:
                ok, frame = self._cap.read()
                if not ok:
                    break
                if count == 0 and (width <= 0 or height <= 0):
                    height, width = frame.shape[:2]
                count += 1
                if count >= 10000:
                    break
            frame_count = max(1, count)

        duration_sec = frame_count / fps if fps > 0 else 0.0
        return VideoInfo(
            path=self.path,
            frame_count=frame_count,
            fps=fps,
            width=width,
            height=height,
            duration_sec=duration_sec,
        )

    def get_info(self) -> VideoInfo:
        return self._info

    def read_frame_pil(self, frame_idx: int) -> Image.Image | None:
        """Read a frame by 0-based index and return it as an RGB PIL Image."""
        if not self._cap or not self._cap.isOpened():
            return None
        max_idx = max(0, self._info.frame_count - 1)
        target = max(0, min(int(frame_idx), max_idx))

        # Retry slightly earlier frames if near EOF (handles off-by-1 container metadata)
        for back in range(6):
            pos = max(0, target - back)
            self._cap.set(cv2.CAP_PROP_POS_FRAMES, pos)
            ok, frame = self._cap.read()
            if ok and frame is not None:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                return Image.fromarray(rgb)
            if pos == 0:
                break
        return None

    def save_frame_png(self, frame_idx: int, dest_png: pathlib.Path) -> pathlib.Path:
        """Extract frame `frame_idx` and save as an RGB PNG file."""
        img = self.read_frame_pil(frame_idx)
        if img is None:
            raise RuntimeError(
                f"Không đọc được khung hình {frame_idx} từ video: {self.path}"
            )
        dest_png.parent.mkdir(parents=True, exist_ok=True)
        img.save(dest_png, format="PNG")
        return dest_png

    def close(self) -> None:
        if getattr(self, "_cap", None) is not None:
            try:
                self._cap.release()
            except Exception:
                pass
            self._cap = None

    def __enter__(self) -> "VideoFrameReader":
        return self

    def __exit__(self, *_args) -> None:
        self.close()

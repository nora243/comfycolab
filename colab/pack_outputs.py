#!/usr/bin/env python3
"""Archive generated media files in /content/ComfyUI/output for download."""

import pathlib
import tarfile

OUTPUT_DIR = pathlib.Path("/content/ComfyUI/output")
ARCHIVE_PATH = pathlib.Path("/content/comfy_outputs_sync.tar.gz")
MEDIA_EXTS = {".mp4", ".webm", ".mkv", ".gif", ".png", ".jpg", ".jpeg", ".webp", ".wav", ".flac", ".mp3"}


def main() -> None:
    if not OUTPUT_DIR.exists():
        print("PACKED_COUNT=0", flush=True)
        return

    files = [
        p for p in OUTPUT_DIR.rglob("*")
        if p.is_file() and p.suffix.lower() in MEDIA_EXTS
    ]
    if not files:
        print("PACKED_COUNT=0", flush=True)
        return

    with tarfile.open(ARCHIVE_PATH, "w:gz") as tar:
        for file_path in files:
            tar.add(file_path, arcname=str(file_path.relative_to(OUTPUT_DIR)))

    print(f"PACKED_COUNT={len(files)}", flush=True)


if __name__ == "__main__":
    main()

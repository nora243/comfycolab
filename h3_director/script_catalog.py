"""Lightweight catalog scanner for `kich-ban/` scripts and rendered video progress.

Reads script JSON metadata, `outputs/<project_id>/state.json`, and checks video file
existence/size on disk WITHOUT opening or decoding any video frames so scanning hundreds
of scripts stays instantaneous and memory-light.
"""

from __future__ import annotations

import dataclasses
import datetime
import json
import pathlib
import re
from typing import Any

from .batch_production import load_project_state
from .schema import load_script

VIDEO_EXTS = (".mp4", ".mkv", ".mov", ".webm")
PUBLISH_PLATFORMS = ("tiktok", "youtube", "facebook")
PUBLISH_PLATFORM_SHORT = {"tiktok": "TT", "youtube": "YT", "facebook": "FB"}
PUBLISH_HISTORY_FILENAME = "publish_history.json"


@dataclasses.dataclass
class ShotVideoStatus:
    """Render status for one shot in a script (filesystem metadata only)."""

    index: int  # 1-based
    shot_id: str
    title: str
    duration: float
    exists: bool
    status: str  # "done" | "error" | "pending"
    video_path: pathlib.Path | None
    size_bytes: int = 0
    updated_at: str = ""


@dataclasses.dataclass
class MergedVideoInfo:
    """Metadata for a merged final video found inside `outputs/<project_id>/`."""

    path: pathlib.Path
    kind_label: str
    size_bytes: int
    mtime: float


@dataclasses.dataclass
class PublishStatusInfo:
    """Multi-platform publication tracking for one script (`TikTok`, `YouTube`, `Facebook`)."""

    tiktok: bool = False
    youtube: bool = False
    facebook: bool = False
    queued_files: list[str] = dataclasses.field(default_factory=list)
    queued_platforms: list[str] = dataclasses.field(default_factory=list)
    updated_at: str = ""
    note: str = ""

    @property
    def published_platforms(self) -> list[str]:
        out: list[str] = []
        if self.tiktok:
            out.append("tiktok")
        if self.youtube:
            out.append("youtube")
        if self.facebook:
            out.append("facebook")
        return out

    @property
    def is_any_published(self) -> bool:
        return self.tiktok or self.youtube or self.facebook

    @property
    def is_fully_published(self) -> bool:
        return self.tiktok and self.youtube and self.facebook

    @property
    def is_queued(self) -> bool:
        return bool(self.queued_files)

    @property
    def state_key(self) -> str:
        if self.is_fully_published:
            return "published_all"
        if self.is_any_published:
            return "published_partial"
        if self.is_queued:
            return "queued"
        return "unpublished"

    @property
    def display_label(self) -> str:
        if self.is_any_published:
            codes = "·".join(PUBLISH_PLATFORM_SHORT[p] for p in self.published_platforms)
            icon = "✅" if self.is_fully_published else "🟡"
            return f"{icon} Đã đăng ({codes})"
        if self.is_queued:
            q_codes = "·".join(
                PUBLISH_PLATFORM_SHORT[p]
                for p in PUBLISH_PLATFORMS
                if p in self.queued_platforms
            )
            return f"📤 Trong gói ({q_codes})" if q_codes else "📤 Trong gói đăng"
        return "— Chưa đăng"

    @property
    def detail_summary(self) -> str:
        parts: list[str] = [self.display_label]
        if self.queued_files:
            files_txt = ", ".join(self.queued_files[:2])
            if len(self.queued_files) > 2:
                files_txt += f" (+{len(self.queued_files) - 2})"
            parts.append(f"Gói JSON: {files_txt}")
        if self.updated_at:
            parts.append(f"Cập nhật: {self.updated_at}")
        if self.note:
            parts.append(f"Ghi chú: {self.note}")
        return " | ".join(parts)


@dataclasses.dataclass
class ScriptCatalogEntry:
    """Aggregated progress for one JSON script under `kich-ban/`."""

    script_path: pathlib.Path
    rel_path: pathlib.Path
    folder_rel: str  # POSIX relative folder under scripts_root ("" for root)
    project_id: str
    title: str
    aspect_ratio: str
    output_dir: pathlib.Path
    shots: list[ShotVideoStatus]
    total_shots: int
    done_shots: int
    last_done_index: int
    last_done_shot_id: str
    contiguous_done_index: int
    merged_videos: list[MergedVideoInfo]
    latest_merged_video: pathlib.Path | None
    status_key: str  # "merged" | "shots_done" | "in_progress" | "not_started" | "error"
    error: str = ""
    publish: PublishStatusInfo = dataclasses.field(default_factory=PublishStatusInfo)

    @property
    def episode_number(self) -> int | None:
        return extract_episode_number(self.script_path, self.title)

    @property
    def progress_text(self) -> str:
        if self.status_key == "error":
            return "—"
        return f"{self.done_shots}/{self.total_shots} cảnh"

    @property
    def reached_scene_text(self) -> str:
        if self.status_key == "error":
            return f"Lỗi: {self.error}"
        if self.total_shots == 0:
            return "Không có cảnh"
        if self.done_shots == 0:
            return "Chưa tạo cảnh nào"
        if self.done_shots >= self.total_shots:
            return f"Xong hết {self.total_shots}/{self.total_shots} ({self.last_done_shot_id})"
        if self.contiguous_done_index == self.last_done_index:
            return f"Đến cảnh {self.last_done_index}/{self.total_shots} ({self.last_done_shot_id})"
        return (
            f"Tới cảnh {self.last_done_index}/{self.total_shots} "
            f"(xong {self.done_shots}, liền mạch đến {self.contiguous_done_index})"
        )

    @property
    def merged_text(self) -> str:
        if not self.merged_videos:
            return "— Chưa ghép"
        if len(self.merged_videos) == 1:
            mv = self.merged_videos[0]
            return f"✅ {mv.kind_label} ({format_size_mb(mv.size_bytes)})"
        labels: list[str] = []
        for mv in self.merged_videos:
            if mv.kind_label not in labels:
                labels.append(mv.kind_label)
        return f"✅ {len(self.merged_videos)} bản ({', '.join(labels[:2])})"

    @property
    def status_label(self) -> str:
        mapping = {
            "merged": "✅ Đã có video dài",
            "shots_done": "🎬 Đủ cảnh (chưa ghép)",
            "in_progress": "⏳ Đang làm dở",
            "not_started": "⬜ Chưa tạo video",
            "error": "⚠ Lỗi đọc JSON",
        }
        return mapping.get(self.status_key, self.status_key)

    def best_video_target(self) -> pathlib.Path | None:
        """Return latest merged video, else last rendered shot video, else existing output dir."""
        if self.latest_merged_video and self.latest_merged_video.is_file():
            return self.latest_merged_video
        for sh in reversed(self.shots):
            if sh.exists and sh.video_path and sh.video_path.is_file():
                return sh.video_path
        if self.output_dir.is_dir():
            return self.output_dir
        return None


@dataclasses.dataclass
class FolderNodeStats:
    """Aggregated counts for one folder (including all nested subfolders)."""

    folder_rel: str
    name: str
    parent_rel: str | None
    total_scripts: int = 0
    merged_scripts: int = 0
    shots_done_scripts: int = 0
    in_progress_scripts: int = 0
    not_started_scripts: int = 0
    error_scripts: int = 0
    published_scripts: int = 0
    queued_scripts: int = 0

    @property
    def completed_scripts(self) -> int:
        return self.merged_scripts + self.shots_done_scripts

    @property
    def summary_badge(self) -> str:
        parts = [f"{self.completed_scripts}/{self.total_scripts} xong"]
        if self.published_scripts > 0:
            parts.append(f"{self.published_scripts} đăng")
        elif self.queued_scripts > 0:
            parts.append(f"{self.queued_scripts} gói")
        if self.in_progress_scripts > 0:
            parts.append(f"{self.in_progress_scripts} dở")
        return " • ".join(parts)


@dataclasses.dataclass
class ScriptCatalogSnapshot:
    """Full snapshot of `kich-ban/` scripts grouped by folder hierarchy."""

    scripts_root: pathlib.Path
    outputs_dir: pathlib.Path
    publish_dir: pathlib.Path
    entries: list[ScriptCatalogEntry]
    folders: dict[str, FolderNodeStats]
    scanned_at: str


def format_size_mb(size_bytes: int) -> str:
    """Format byte size cleanly for UI display."""
    if size_bytes <= 0:
        return "0 MB"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024.0:.0f} KB"
    return f"{size_bytes / (1024.0 * 1024.0):.1f} MB"


def _classify_merged_video_label(filename: str) -> str:
    low = filename.lower()
    if "dub_nosub" in low:
        return "Lồng tiếng (0 sub)"
    if "vietsub" in low:
        return "VietSub"
    if "merged" in low:
        return "Ghép thường"
    return "Video ghép"


def _format_mtime(ts: float) -> str:
    try:
        return datetime.datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")
    except Exception:
        return ""


def _resolve_shot_video_file(
    shot_id: str,
    output_dir: pathlib.Path,
    state_entry: dict[str, Any] | None,
) -> tuple[pathlib.Path | None, int, str]:
    """Locate an existing shot video file via state.json or canonical `<output_dir>/<shot_id>.mp4`."""
    candidates: list[pathlib.Path] = []
    if isinstance(state_entry, dict):
        raw_out = str(state_entry.get("output_file") or "").strip()
        if raw_out:
            candidates.append(pathlib.Path(raw_out))
    for ext in VIDEO_EXTS:
        candidates.append(output_dir / f"{shot_id}{ext}")

    seen: set[str] = set()
    for cand in candidates:
        key = str(cand).lower()
        if key in seen:
            continue
        seen.add(key)
        try:
            if cand.is_file():
                st = cand.stat()
                if st.st_size > 0:
                    updated = str((state_entry or {}).get("updated_at") or "").strip()
                    if updated:
                        updated = updated.replace("T", " ")[:16]
                    else:
                        updated = _format_mtime(st.st_mtime)
                    return cand, int(st.st_size), updated
        except OSError:
            continue
    return None, 0, ""


def _scan_merged_videos(
    output_dir: pathlib.Path,
    project_id: str,
    shot_file_names_lower: set[str],
) -> list[MergedVideoInfo]:
    """Find merged output videos in `output_dir` (excluding individual shot files and temp files)."""
    if not output_dir.is_dir():
        return []
    found: list[MergedVideoInfo] = []
    pid_low = project_id.lower()
    try:
        for child in output_dir.iterdir():
            if not child.is_file():
                continue
            name_low = child.name.lower()
            if not name_low.endswith(VIDEO_EXTS):
                continue
            if ".assembling." in name_low or name_low.endswith(".tmp.mp4"):
                continue
            if name_low in shot_file_names_lower:
                continue
            # Identify merged videos: starts with project_id or contains common merge tags
            is_merged_name = (
                (pid_low and name_low.startswith(pid_low))
                or any(tag in name_low for tag in ("_vietsub", "_merged", "_dub_nosub", "_full"))
            )
            if not is_merged_name:
                continue
            try:
                st = child.stat()
            except OSError:
                continue
            if st.st_size <= 0:
                continue
            found.append(
                MergedVideoInfo(
                    path=child,
                    kind_label=_classify_merged_video_label(child.name),
                    size_bytes=int(st.st_size),
                    mtime=float(st.st_mtime),
                )
            )
    except OSError:
        return []

    found.sort(key=lambda m: (m.mtime, m.path.name.lower()), reverse=True)
    return found


def inspect_script_entry(
    script_path: pathlib.Path,
    scripts_root: pathlib.Path,
    outputs_dir: pathlib.Path,
) -> ScriptCatalogEntry:
    """Inspect a single JSON script and its corresponding outputs folder."""
    try:
        rel_path = script_path.relative_to(scripts_root)
    except ValueError:
        rel_path = pathlib.Path(script_path.name)

    parent_rel = rel_path.parent.as_posix()
    folder_rel = "" if parent_rel in (".", "") else parent_rel

    fallback_id = re.sub(r"[^a-zA-Z0-9_-]+", "_", script_path.stem).strip("_") or "h3_project"
    try:
        data = load_script(script_path)
    except Exception as exc:
        return ScriptCatalogEntry(
            script_path=script_path,
            rel_path=rel_path,
            folder_rel=folder_rel,
            project_id=fallback_id,
            title=script_path.stem,
            aspect_ratio="",
            output_dir=outputs_dir / fallback_id,
            shots=[],
            total_shots=0,
            done_shots=0,
            last_done_index=0,
            last_done_shot_id="",
            contiguous_done_index=0,
            merged_videos=[],
            latest_merged_video=None,
            status_key="error",
            error=str(exc),
        )

    proj = data.get("project") or {}
    project_id = str(proj.get("id") or fallback_id).strip() or fallback_id
    title = str(proj.get("title") or script_path.stem).strip() or script_path.stem
    aspect_ratio = str(proj.get("aspect_ratio") or "9:16").strip() or "9:16"
    output_dir = outputs_dir / project_id
    state = load_project_state(outputs_dir, project_id)

    raw_shots = list(data.get("shots") or [])
    shot_statuses: list[ShotVideoStatus] = []
    shot_file_names_lower: set[str] = set()
    done_shots = 0
    last_done_index = 0
    last_done_shot_id = ""

    for idx, sh in enumerate(raw_shots, start=1):
        sid = str(sh.get("id") or f"SHOT_{idx:02d}")
        stitle = str(sh.get("title") or sid)
        try:
            dur = float(sh.get("duration") or 0.0)
        except (TypeError, ValueError):
            dur = 0.0
        st_entry = state.get(sid) if isinstance(state, dict) else None
        vpath, vsize, vupdated = _resolve_shot_video_file(sid, output_dir, st_entry)
        exists = vpath is not None
        if exists and vpath is not None:
            shot_file_names_lower.add(vpath.name.lower())
            for ext in VIDEO_EXTS:
                shot_file_names_lower.add(f"{sid}{ext}".lower())
            done_shots += 1
            last_done_index = idx
            last_done_shot_id = sid
            st_status = "done"
        else:
            for ext in VIDEO_EXTS:
                shot_file_names_lower.add(f"{sid}{ext}".lower())
            raw_st = str((st_entry or {}).get("status") or "").strip().lower()
            st_status = "error" if raw_st == "error" else "pending"

        shot_statuses.append(
            ShotVideoStatus(
                index=idx,
                shot_id=sid,
                title=stitle,
                duration=dur,
                exists=exists,
                status=st_status,
                video_path=vpath,
                size_bytes=vsize,
                updated_at=vupdated,
            )
        )

    contiguous_done = 0
    for sh in shot_statuses:
        if sh.exists:
            contiguous_done = sh.index
        else:
            break

    merged_videos = _scan_merged_videos(output_dir, project_id, shot_file_names_lower)
    latest_merged = merged_videos[0].path if merged_videos else None
    total_shots = len(shot_statuses)

    if merged_videos:
        status_key = "merged"
    elif total_shots > 0 and done_shots >= total_shots:
        status_key = "shots_done"
    elif done_shots > 0:
        status_key = "in_progress"
    else:
        status_key = "not_started"

    return ScriptCatalogEntry(
        script_path=script_path,
        rel_path=rel_path,
        folder_rel=folder_rel,
        project_id=project_id,
        title=title,
        aspect_ratio=aspect_ratio,
        output_dir=output_dir,
        shots=shot_statuses,
        total_shots=total_shots,
        done_shots=done_shots,
        last_done_index=last_done_index,
        last_done_shot_id=last_done_shot_id,
        contiguous_done_index=contiguous_done,
        merged_videos=merged_videos,
        latest_merged_video=latest_merged,
        status_key=status_key,
    )


def _natural_sort_key(text: str) -> list[Any]:
    return [int(tok) if tok.isdigit() else tok.lower() for tok in re.split(r"(\d+)", text)]


_EPISODE_LEADING_SINGLE_RE = re.compile(r"^(?:[a-zA-Z]{1,12}[_\-]?)?(\d+)(?:$|[_\-.\s])")
_EPISODE_EXPLICIT_STEM_RE = re.compile(
    r"(?:^|[_\-\s])(?:tập|tap|ep|episode)[_\-\s]?(\d+)(?:$|[_\-.\s])",
    re.IGNORECASE,
)
_EPISODE_LEADING_MULTI_RE = re.compile(
    r"^[a-zA-Z]+(?:[_\-][a-zA-Z]+)+[_\-]?(\d+)(?:$|[_\-.\s])"
)
_EPISODE_EXPLICIT_TITLE_RE = re.compile(
    r"(?:^|[\s\-–—:|(\[])(?:tập|tap|ep(?:isode)?)\.?\s*(\d+)(?:$|[\s\-–—:.,)\]])",
    re.IGNORECASE,
)


def extract_episode_number(script_path: pathlib.Path, title: str = "") -> int | None:
    """Extract episode number from script filename or explicit episode tag in title."""
    stem = script_path.stem

    m = _EPISODE_LEADING_SINGLE_RE.match(stem)
    if m:
        return int(m.group(1))

    m = _EPISODE_EXPLICIT_STEM_RE.search(stem)
    if m:
        return int(m.group(1))

    m = _EPISODE_LEADING_MULTI_RE.match(stem)
    if m:
        return int(m.group(1))

    if title:
        m = _EPISODE_EXPLICIT_TITLE_RE.search(title)
        if m:
            return int(m.group(1))

    return None


def sort_catalog_entries(
    entries: list[ScriptCatalogEntry], *, descending: bool = True
) -> list[ScriptCatalogEntry]:
    """Sort catalog entries by folder ascending and episode number within each folder."""
    ordered = list(entries)
    if descending:
        ordered.sort(key=lambda e: _natural_sort_key(e.script_path.name), reverse=True)
        ordered.sort(
            key=lambda e: (
                0 if e.episode_number is not None else 1,
                -(e.episode_number or 0),
            )
        )
        ordered.sort(key=lambda e: _natural_sort_key(e.folder_rel))
    else:
        ordered.sort(key=lambda e: _natural_sort_key(e.script_path.name))
        ordered.sort(
            key=lambda e: (
                0 if e.episode_number is not None else 1,
                e.episode_number or 0,
            )
        )
        ordered.sort(key=lambda e: _natural_sort_key(e.folder_rel))
    return ordered


def load_publish_history(publish_dir: pathlib.Path) -> dict[str, dict[str, Any]]:
    """Load persisted manual/confirmed multi-platform publish history (`publish_history.json`)."""
    hpath = pathlib.Path(publish_dir) / PUBLISH_HISTORY_FILENAME
    if not hpath.is_file():
        return {}
    try:
        raw = json.loads(hpath.read_text(encoding="utf-8"))
    except Exception:
        return {}
    if isinstance(raw, dict) and isinstance(raw.get("records"), dict):
        return {
            str(k): v
            for k, v in raw["records"].items()
            if isinstance(v, dict)
        }
    return {}


def save_publish_history(
    publish_dir: pathlib.Path, records: dict[str, dict[str, Any]]
) -> pathlib.Path:
    """Persist `DangDaKenh/publish_history.json` as formatted UTF-8 JSON."""
    pdir = pathlib.Path(publish_dir)
    pdir.mkdir(parents=True, exist_ok=True)
    hpath = pdir / PUBLISH_HISTORY_FILENAME
    payload = {
        "version": 1,
        "records": dict(sorted(records.items(), key=lambda kv: kv[0].lower())),
    }
    hpath.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return hpath


def update_publish_status(
    publish_dir: pathlib.Path,
    project_ids: list[str],
    *,
    tiktok: bool,
    youtube: bool,
    facebook: bool,
    note: str | None = None,
) -> dict[str, dict[str, Any]]:
    """Update publication flags for one or more project_ids and persist to disk."""
    records = load_publish_history(publish_dir)
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    for pid in project_ids:
        key = str(pid).strip()
        if not key:
            continue
        if not tiktok and not youtube and not facebook and not (note or "").strip():
            records.pop(key, None)
        else:
            prev_note = str((records.get(key) or {}).get("note") or "")
            eff_note = prev_note if note is None else str(note).strip()
            records[key] = {
                "tiktok": bool(tiktok),
                "youtube": bool(youtube),
                "facebook": bool(facebook),
                "updated_at": now_str,
                "note": eff_note,
            }
    save_publish_history(publish_dir, records)
    return records


def scan_publish_queues(
    publish_dir: pathlib.Path,
) -> tuple[dict[str, tuple[list[str], list[str]]], dict[str, tuple[list[str], list[str]]]]:
    """Scan all multi-platform publish JSON files in `DangDaKenh/`.

    Returns `(by_project_id_lower, by_video_path_lower)` mapping to `(json_filenames, platforms)`.
    """
    by_pid: dict[str, tuple[list[str], list[str]]] = {}
    by_path: dict[str, tuple[list[str], list[str]]] = {}
    pdir = pathlib.Path(publish_dir)
    if not pdir.is_dir():
        return by_pid, by_path

    def _add(
        target: dict[str, tuple[list[str], list[str]]],
        key: str,
        fname: str,
        plats: list[str],
    ) -> None:
        if not key:
            return
        files, seen_plats = target.setdefault(key, ([], []))
        if fname not in files:
            files.append(fname)
        for pl in plats:
            if pl in PUBLISH_PLATFORMS and pl not in seen_plats:
                seen_plats.append(pl)

    for jf in sorted(pdir.glob("*.json"), key=lambda p: p.name.lower()):
        if jf.name.lower() == PUBLISH_HISTORY_FILENAME:
            continue
        try:
            raw = json.loads(jf.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(raw, dict) or not isinstance(raw.get("videos"), list):
            continue
        default_plats = [
            str(x).strip().lower()
            for x in (raw.get("platforms") or PUBLISH_PLATFORMS)
            if str(x).strip().lower() in PUBLISH_PLATFORMS
        ]
        for item in raw["videos"]:
            if not isinstance(item, dict):
                continue
            vraw = str(
                item.get("videoPath") or item.get("path") or item.get("file") or ""
            ).strip()
            if not vraw:
                continue
            vp = pathlib.Path(vraw)
            if not vp.is_absolute():
                vp = (jf.parent / vp).resolve()
            item_plats = [
                str(x).strip().lower()
                for x in (item.get("platforms") or default_plats)
                if str(x).strip().lower() in PUBLISH_PLATFORMS
            ] or list(default_plats)
            _add(by_path, str(vp).lower(), jf.name, item_plats)
            # Also match by parent directory name (`outputs/<project_id>/...mp4`)
            if vp.parent and vp.parent.name:
                _add(by_pid, vp.parent.name.lower(), jf.name, item_plats)
    return by_pid, by_path


def build_multi_platform_publish_json(
    entries: list[ScriptCatalogEntry],
    out_path: pathlib.Path,
    *,
    platforms: list[str] | None = None,
    profiles: dict[str, str] | None = None,
    page_name: str = "Xưởng Gấu Bông",
    asset_id: str = "392477331111007",
) -> tuple[pathlib.Path, list[str], list[str]]:
    """Export selected catalog entries with merged videos into a multi-platform publish JSON."""
    eff_platforms = [
        p for p in (platforms or list(PUBLISH_PLATFORMS)) if p in PUBLISH_PLATFORMS
    ] or list(PUBLISH_PLATFORMS)
    eff_profiles = profiles or {
        "tiktok": "hunterhearshort@gmail.com",
        "youtube": "hoangson.hut@gmail.com",
        "facebook": "hoangson.hut@gmail.com",
    }

    videos: list[dict[str, Any]] = []
    included_ids: list[str] = []
    skipped_names: list[str] = []
    used_ids: set[str] = set()

    for entry in entries:
        vfile = entry.latest_merged_video
        if vfile is None or not vfile.is_file():
            skipped_names.append(entry.script_path.name)
            continue
        base_id = re.sub(r"[^a-zA-Z0-9_-]+", "-", entry.project_id).strip("-")[:72] or "video"
        vid_id = base_id
        n = 2
        while vid_id in used_ids:
            vid_id = f"{base_id}-{n}"
            n += 1
        used_ids.add(vid_id)

        title = entry.title.strip()
        if len(title) > 90:
            title = title[:87].rstrip() + "..."
        desc = f"{entry.title.strip()} — Xem hết video và bình luận ý kiến của bạn bên dưới nhé!"

        videos.append(
            {
                "id": vid_id,
                "videoPath": str(vfile.resolve()),
                "title": title,
                "description": desc,
                "hashtags": [],
                "platforms": list(eff_platforms),
                "publishMode": "post",
                "visibility": "public",
                "aiGenerated": True,
                "tiktok": {},
                "youtube": {"tags": []},
                "facebook": {"reel": True, "tags": []},
            }
        )
        included_ids.append(entry.project_id)

    payload = {
        "version": 1,
        "platforms": eff_platforms,
        "profiles": eff_profiles,
        "pacing": {
            "preset": "natural",
            "delayBetweenVideosSec": [180, 420],
            "typingDelayMs": [45, 130],
            "actionDelayMs": [900, 2600],
            "reviewBeforePostSec": [4, 10],
            "longBreakEvery": 4,
            "longBreakSec": [600, 1200],
            "activeWindow": {"enabled": False, "start": "08:00", "end": "23:00"},
        },
        "tiktokSchedule": {
            "enabled": True,
            "maxPerDay": 4,
            "slots": ["08:00", "12:00", "16:00", "20:00"],
            "startDate": None,
        },
        "youtubeSchedule": {
            "enabled": True,
            "maxPerDay": 6,
            "slots": ["08:00", "11:00", "14:00", "17:00", "20:00", "23:00"],
            "startDate": None,
        },
        "facebookSchedule": {
            "enabled": True,
            "maxPerDay": 6,
            "slots": ["08:00", "11:00", "14:00", "17:00", "20:00", "23:00"],
            "startDate": None,
        },
        "defaults": {
            "publishMode": "post",
            "visibility": "public",
            "allowComment": True,
            "allowReuse": True,
            "aiGenerated": True,
            "discloseContent": False,
            "waitForChecks": True,
            "maxChecksWaitSec": 90,
            "hashtags": ["xuhuong", "giaitri", "shorts"],
            "youtube": {
                "madeForKids": False,
                "alteredContent": True,
                "autoAddShortsTag": True,
                "tags": ["shorts việt nam", "video ai", "giải trí"],
            },
            "facebook": {
                "reel": True,
                "pageName": page_name,
                "assetId": asset_id,
            },
        },
        "videos": videos,
    }

    out_path = pathlib.Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out_path, included_ids, skipped_names


def scan_scripts_catalog(
    scripts_root: pathlib.Path,
    outputs_dir: pathlib.Path,
    publish_dir: pathlib.Path | None = None,
) -> ScriptCatalogSnapshot:
    """Recursively scan all `.json` scripts under `scripts_root` and group stats by folder."""
    scripts_root = pathlib.Path(scripts_root)
    outputs_dir = pathlib.Path(outputs_dir)
    eff_publish_dir = (
        pathlib.Path(publish_dir)
        if publish_dir is not None
        else (scripts_root.parent / "DangDaKenh")
    )
    pub_history = load_publish_history(eff_publish_dir)
    pub_history_lower = {k.lower(): v for k, v in pub_history.items()}
    queued_by_pid, queued_by_path = scan_publish_queues(eff_publish_dir)

    folders: dict[str, FolderNodeStats] = {
        "": FolderNodeStats(
            folder_rel="",
            name=f"📚 Tất cả ({scripts_root.name})",
            parent_rel=None,
        )
    }

    def _ensure_folder_chain(folder_rel: str) -> None:
        if not folder_rel or folder_rel in folders:
            return
        parts = folder_rel.split("/")
        acc = ""
        for part in parts:
            parent = acc
            acc = f"{acc}/{part}" if acc else part
            if acc not in folders:
                folders[acc] = FolderNodeStats(
                    folder_rel=acc,
                    name=part,
                    parent_rel=parent,
                )

    entries: list[ScriptCatalogEntry] = []
    if scripts_root.is_dir():
        # Include empty topic subfolders too so the tree matches disk hierarchy
        all_dirs = sorted(
            (p for p in scripts_root.rglob("*") if p.is_dir()),
            key=lambda p: _natural_sort_key(p.relative_to(scripts_root).as_posix()),
        )
        for d in all_dirs:
            rel_d = d.relative_to(scripts_root).as_posix()
            if rel_d and rel_d != ".":
                _ensure_folder_chain(rel_d)

        json_files = sorted(
            (p for p in scripts_root.rglob("*.json") if p.is_file()),
            key=lambda p: _natural_sort_key(p.relative_to(scripts_root).as_posix()),
        )
        for jf in json_files:
            entry = inspect_script_entry(jf, scripts_root, outputs_dir)
            # Attach multi-platform publish tracking (history + DangDaKenh/*.json queues)
            pid_low = entry.project_id.lower()
            hist = pub_history_lower.get(pid_low) or {}
            q_files: list[str] = []
            q_plats: list[str] = []
            for src_files, src_plats in (
                [queued_by_pid.get(pid_low, ([], []))]
                + [
                    queued_by_path.get(str(mv.path.resolve()).lower(), ([], []))
                    for mv in entry.merged_videos
                ]
            ):
                for fn in src_files:
                    if fn not in q_files:
                        q_files.append(fn)
                for pl in src_plats:
                    if pl not in q_plats:
                        q_plats.append(pl)
            entry.publish = PublishStatusInfo(
                tiktok=bool(hist.get("tiktok", False)),
                youtube=bool(hist.get("youtube", False)),
                facebook=bool(hist.get("facebook", False)),
                queued_files=q_files,
                queued_platforms=q_plats,
                updated_at=str(hist.get("updated_at") or ""),
                note=str(hist.get("note") or ""),
            )
            entries.append(entry)
            _ensure_folder_chain(entry.folder_rel)

            # Accumulate counts up the folder ancestry chain (including root "")
            chain: list[str] = [""]
            if entry.folder_rel:
                acc = ""
                for part in entry.folder_rel.split("/"):
                    acc = f"{acc}/{part}" if acc else part
                    chain.append(acc)
            for key in chain:
                node = folders[key]
                node.total_scripts += 1
                if entry.status_key == "merged":
                    node.merged_scripts += 1
                elif entry.status_key == "shots_done":
                    node.shots_done_scripts += 1
                elif entry.status_key == "in_progress":
                    node.in_progress_scripts += 1
                elif entry.status_key == "error":
                    node.error_scripts += 1
                else:
                    node.not_started_scripts += 1
                if entry.publish.is_any_published:
                    node.published_scripts += 1
                elif entry.publish.is_queued:
                    node.queued_scripts += 1

    entries = sort_catalog_entries(entries, descending=True)

    # Re-order folders parent-first and naturally sorted within each depth
    ordered_keys = sorted(
        folders.keys(),
        key=lambda k: (0 if k == "" else k.count("/") + 1, _natural_sort_key(k)),
    )
    ordered_folders = {k: folders[k] for k in ordered_keys}

    return ScriptCatalogSnapshot(
        scripts_root=scripts_root,
        outputs_dir=outputs_dir,
        publish_dir=eff_publish_dir,
        entries=entries,
        folders=ordered_folders,
        scanned_at=datetime.datetime.now().strftime("%H:%M:%S"),
    )


def filter_catalog_entries(
    entries: list[ScriptCatalogEntry],
    *,
    folder_rel: str = "",
    status_filter: str = "all",
    publish_filter: str = "all",
    search_query: str = "",
) -> list[ScriptCatalogEntry]:
    """Filter catalog entries by folder subtree, render status, publish status, and text query."""
    q = (search_query or "").strip().lower()
    folder_prefix = f"{folder_rel}/" if folder_rel else ""
    out: list[ScriptCatalogEntry] = []
    for e in entries:
        if folder_rel:
            if e.folder_rel != folder_rel and not e.folder_rel.startswith(folder_prefix):
                continue
        if status_filter and status_filter != "all":
            if status_filter == "has_video":
                if e.status_key not in ("merged", "shots_done", "in_progress"):
                    continue
            elif e.status_key != status_filter:
                continue
        if publish_filter and publish_filter != "all":
            p_state = e.publish.state_key
            if publish_filter == "unpublished":
                if p_state != "unpublished":
                    continue
            elif publish_filter == "ready_to_publish":
                if e.status_key != "merged" or p_state != "unpublished":
                    continue
            elif publish_filter == "queued":
                if p_state != "queued":
                    continue
            elif publish_filter == "published_any":
                if not e.publish.is_any_published:
                    continue
            elif publish_filter == "published_all":
                if not e.publish.is_fully_published:
                    continue
        if q:
            hay = (
                f"{e.script_path.name} {e.title} {e.project_id} {e.folder_rel} "
                f"{' '.join(e.publish.queued_files)} {e.publish.note}"
            ).lower()
            if q not in hay:
                continue
        out.append(e)
    return out

"""Manager for multi-platform publishing JSON packages inside `DangDaKenh/`.

Provides metadata scanning, validation against `HUONG_DAN_DANG_DA_KENH.md`, filtering,
inline video/package editing, queue reordering, and 1-click platform copy formatting
without decoding video frames.
"""

from __future__ import annotations

import dataclasses
import datetime
import json
import pathlib
import re
from typing import Any

from .script_catalog import (
    PUBLISH_HISTORY_FILENAME,
    PUBLISH_PLATFORM_SHORT,
    PUBLISH_PLATFORMS,
    format_size_mb,
    load_publish_history,
)

VALID_PUBLISH_MODES = ("post", "schedule", "draft", "dry_run")
VALID_VISIBILITIES = ("public", "unlisted", "friends", "private")


@dataclasses.dataclass
class PublishVideoItem:
    """One video item inside a `DangDaKenh/*.json` multi-platform publishing package."""

    index: int  # 1-based index inside `videos[]`
    video_id: str
    raw_video_path: str
    video_path: pathlib.Path | None
    video_exists: bool
    video_size_bytes: int
    title: str
    description: str
    hashtags: list[str]
    platforms: list[str]
    publish_mode: str
    visibility: str
    schedule_at: str
    ai_generated: bool
    youtube_tags: list[str]
    facebook_tags: list[str]
    project_id: str
    published_tiktok: bool = False
    published_youtube: bool = False
    published_facebook: bool = False
    published_updated_at: str = ""
    published_note: str = ""

    @property
    def platforms_label(self) -> str:
        return "·".join(
            PUBLISH_PLATFORM_SHORT[p] for p in PUBLISH_PLATFORMS if p in self.platforms
        ) or "—"

    @property
    def published_platforms(self) -> list[str]:
        out: list[str] = []
        if self.published_tiktok:
            out.append("tiktok")
        if self.published_youtube:
            out.append("youtube")
        if self.published_facebook:
            out.append("facebook")
        return out

    @property
    def is_any_published(self) -> bool:
        return self.published_tiktok or self.published_youtube or self.published_facebook

    @property
    def is_fully_published(self) -> bool:
        target = self.platforms or list(PUBLISH_PLATFORMS)
        return all(
            (p == "tiktok" and self.published_tiktok)
            or (p == "youtube" and self.published_youtube)
            or (p == "facebook" and self.published_facebook)
            for p in target
        )

    @property
    def publish_state_key(self) -> str:
        if self.is_fully_published:
            return "published_all"
        if self.is_any_published:
            return "published_partial"
        return "unpublished"

    @property
    def publish_status_label(self) -> str:
        if self.is_any_published:
            codes = "·".join(PUBLISH_PLATFORM_SHORT[p] for p in self.published_platforms)
            icon = "✅" if self.is_fully_published else "🟡"
            return f"{icon} Đã đăng ({codes})"
        return "⬜ Chưa đăng"

    @property
    def file_status_label(self) -> str:
        if not self.raw_video_path:
            return "⚠ Chưa có đường dẫn"
        if self.video_exists and self.video_path is not None:
            return f"🎬 {self.video_path.name} ({format_size_mb(self.video_size_bytes)})"
        name = self.video_path.name if self.video_path is not None else self.raw_video_path
        return f"❌ Thiếu: {name}"

    @property
    def mode_schedule_label(self) -> str:
        if self.schedule_at:
            return f"⏰ {self.schedule_at}"
        mode_map = {
            "post": "Đăng / Theo lịch gói",
            "schedule": "Hẹn giờ",
            "draft": "Lưu nháp",
            "dry_run": "Chạy thử",
        }
        return mode_map.get(self.publish_mode, self.publish_mode or "post")


@dataclasses.dataclass
class PublishQueueFile:
    """Metadata and parsed videos for one multi-platform publish JSON in `DangDaKenh/`."""

    file_path: pathlib.Path
    filename: str
    mtime_str: str
    platforms: list[str]
    profiles: dict[str, str]
    defaults: dict[str, Any]
    tiktok_schedule: dict[str, Any]
    youtube_schedule: dict[str, Any]
    facebook_schedule: dict[str, Any]
    pacing: dict[str, Any]
    videos: list[PublishVideoItem]
    error: str = ""

    @property
    def total_videos(self) -> int:
        return len(self.videos)

    @property
    def existing_videos(self) -> int:
        return sum(1 for v in self.videos if v.video_exists)

    @property
    def missing_videos(self) -> int:
        return sum(1 for v in self.videos if not v.video_exists)

    @property
    def published_all_count(self) -> int:
        return sum(1 for v in self.videos if v.is_fully_published)

    @property
    def published_any_count(self) -> int:
        return sum(1 for v in self.videos if v.is_any_published)

    @property
    def unpublished_count(self) -> int:
        return sum(1 for v in self.videos if not v.is_any_published)

    @property
    def platforms_label(self) -> str:
        return "·".join(
            PUBLISH_PLATFORM_SHORT[p] for p in PUBLISH_PLATFORMS if p in self.platforms
        ) or "—"

    @property
    def schedule_summary(self) -> str:
        parts: list[str] = []
        for code, cfg in (
            ("TT", self.tiktok_schedule),
            ("YT", self.youtube_schedule),
            ("FB", self.facebook_schedule),
        ):
            if isinstance(cfg, dict) and cfg.get("enabled"):
                mpd = cfg.get("maxPerDay") or len(cfg.get("slots") or [])
                parts.append(f"{code}:{mpd}/ngày")
        return " | ".join(parts) if parts else "Đăng thủ công"

    @property
    def progress_badge(self) -> str:
        if self.error:
            return "⚠ Lỗi JSON"
        base = f"{self.published_all_count}/{self.total_videos} đăng"
        if self.missing_videos > 0:
            base += f" • ⚠ {self.missing_videos} thiếu file"
        return base


@dataclasses.dataclass
class PublishManagerSnapshot:
    """Snapshot of all multi-platform publish JSON packages inside `DangDaKenh/`."""

    publish_dir: pathlib.Path
    queue_files: list[PublishQueueFile]
    history_records: dict[str, dict[str, Any]]
    scanned_at: str


def _normalize_platform_list(raw: Any, fallback: list[str] | None = None) -> list[str]:
    if isinstance(raw, list):
        out = [
            str(x).strip().lower()
            for x in raw
            if str(x).strip().lower() in PUBLISH_PLATFORMS
        ]
        if out:
            return list(dict.fromkeys(out))
    return list(fallback or PUBLISH_PLATFORMS)


def _normalize_str_list(raw: Any, *, strip_hash: bool = False) -> list[str]:
    if not isinstance(raw, list):
        return []
    out: list[str] = []
    seen: set[str] = set()
    for x in raw:
        s = str(x or "").strip()
        if strip_hash:
            s = s.lstrip("#").strip()
        if not s:
            continue
        k = s.lower()
        if k not in seen:
            seen.add(k)
            out.append(s)
    return out


def parse_hashtag_text(text: str) -> list[str]:
    """Parse comma/whitespace/hash-separated hashtags into clean unique tokens."""
    tokens = re.split(r"[\s,;]+", str(text or "").strip())
    out: list[str] = []
    seen: set[str] = set()
    for tok in tokens:
        clean = tok.lstrip("#").strip()
        if not clean:
            continue
        low = clean.lower()
        if low not in seen:
            seen.add(low)
            out.append(clean)
    return out


def parse_tags_text(text: str) -> list[str]:
    """Parse comma/newline-separated tags (keeping spaces inside multi-word Vietnamese tags)."""
    tokens = re.split(r"[,;\n]+", str(text or "").strip())
    out: list[str] = []
    seen: set[str] = set()
    for tok in tokens:
        clean = tok.strip()
        if not clean:
            continue
        low = clean.lower()
        if low not in seen:
            seen.add(low)
            out.append(clean)
    return out


def _derive_project_id(video_path: pathlib.Path | None, video_id: str) -> str:
    """Derive canonical project_id matching `outputs/<project_id>/...mp4` and `publish_history.json`."""
    if video_path is not None and video_path.parent and video_path.parent.name:
        parent_name = video_path.parent.name.strip()
        if parent_name and parent_name.lower() not in ("outputs", "videos", "dangdakenh"):
            return parent_name
    return video_id


def _format_mtime(path: pathlib.Path) -> str:
    try:
        return datetime.datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
    except OSError:
        return ""


def inspect_publish_queue_file(
    json_path: pathlib.Path,
    history_lower: dict[str, dict[str, Any]] | None = None,
) -> PublishQueueFile:
    """Inspect a single multi-platform publishing JSON file."""
    jp = pathlib.Path(json_path)
    mtime_str = _format_mtime(jp)
    hist_map = history_lower or {}

    try:
        raw = json.loads(jp.read_text(encoding="utf-8"))
    except Exception as exc:
        return PublishQueueFile(
            file_path=jp,
            filename=jp.name,
            mtime_str=mtime_str,
            platforms=[],
            profiles={},
            defaults={},
            tiktok_schedule={},
            youtube_schedule={},
            facebook_schedule={},
            pacing={},
            videos=[],
            error=f"Lỗi đọc JSON: {exc}",
        )

    if not isinstance(raw, dict) or not isinstance(raw.get("videos"), list):
        return PublishQueueFile(
            file_path=jp,
            filename=jp.name,
            mtime_str=mtime_str,
            platforms=[],
            profiles={},
            defaults={},
            tiktok_schedule={},
            youtube_schedule={},
            facebook_schedule={},
            pacing={},
            videos=[],
            error="Không phải file gói đăng đa kênh (thiếu mảng 'videos').",
        )

    pkg_platforms = _normalize_platform_list(raw.get("platforms"))
    profiles = {
        str(k).strip().lower(): str(v or "").strip()
        for k, v in (raw.get("profiles") or {}).items()
        if isinstance(raw.get("profiles"), dict)
    }
    defaults = raw.get("defaults") if isinstance(raw.get("defaults"), dict) else {}
    tt_sched = raw.get("tiktokSchedule") if isinstance(raw.get("tiktokSchedule"), dict) else {}
    yt_sched = raw.get("youtubeSchedule") if isinstance(raw.get("youtubeSchedule"), dict) else {}
    fb_sched = raw.get("facebookSchedule") if isinstance(raw.get("facebookSchedule"), dict) else {}
    pacing = raw.get("pacing") if isinstance(raw.get("pacing"), dict) else {}

    default_mode = str(defaults.get("publishMode") or "post").strip() or "post"
    default_vis = str(defaults.get("visibility") or "public").strip() or "public"
    default_ai = bool(defaults.get("aiGenerated", True))

    videos: list[PublishVideoItem] = []
    for idx, item in enumerate(raw["videos"], start=1):
        if not isinstance(item, dict):
            continue
        vid_id = str(item.get("id") or f"video-{idx:03d}").strip()
        raw_vp = str(item.get("videoPath") or item.get("path") or item.get("file") or "").strip()
        resolved_vp: pathlib.Path | None = None
        exists = False
        size_bytes = 0
        if raw_vp:
            cand = pathlib.Path(raw_vp)
            if not cand.is_absolute():
                cand = (jp.parent / cand).resolve()
            resolved_vp = cand
            try:
                if cand.is_file():
                    st = cand.stat()
                    size_bytes = int(st.st_size)
                    exists = size_bytes > 0
            except OSError:
                exists = False

        title = str(item.get("title") or (resolved_vp.stem if resolved_vp else vid_id)).strip()
        desc = str(item.get("description") or item.get("caption") or "").strip()
        hashtags = _normalize_str_list(item.get("hashtags"), strip_hash=True)
        item_plats = _normalize_platform_list(item.get("platforms"), fallback=pkg_platforms)
        pub_mode = str(item.get("publishMode") or default_mode).strip() or default_mode
        vis = str(item.get("visibility") or default_vis).strip() or default_vis
        sched_at = str(item.get("scheduleAt") or "").strip()
        ai_gen = bool(item.get("aiGenerated", default_ai))
        yt_obj = item.get("youtube") if isinstance(item.get("youtube"), dict) else {}
        fb_obj = item.get("facebook") if isinstance(item.get("facebook"), dict) else {}
        yt_tags = _normalize_str_list(yt_obj.get("tags"))
        fb_tags = _normalize_str_list(fb_obj.get("tags"))

        pid = _derive_project_id(resolved_vp, vid_id)
        hrec = hist_map.get(pid.lower()) or hist_map.get(vid_id.lower()) or {}

        videos.append(
            PublishVideoItem(
                index=idx,
                video_id=vid_id,
                raw_video_path=raw_vp,
                video_path=resolved_vp,
                video_exists=exists,
                video_size_bytes=size_bytes,
                title=title,
                description=desc,
                hashtags=hashtags,
                platforms=item_plats,
                publish_mode=pub_mode,
                visibility=vis,
                schedule_at=sched_at,
                ai_generated=ai_gen,
                youtube_tags=yt_tags,
                facebook_tags=fb_tags,
                project_id=pid,
                published_tiktok=bool(hrec.get("tiktok", False)),
                published_youtube=bool(hrec.get("youtube", False)),
                published_facebook=bool(hrec.get("facebook", False)),
                published_updated_at=str(hrec.get("updated_at") or ""),
                published_note=str(hrec.get("note") or ""),
            )
        )

    return PublishQueueFile(
        file_path=jp,
        filename=jp.name,
        mtime_str=mtime_str,
        platforms=pkg_platforms,
        profiles=profiles,
        defaults=defaults,
        tiktok_schedule=tt_sched,
        youtube_schedule=yt_sched,
        facebook_schedule=fb_sched,
        pacing=pacing,
        videos=videos,
    )


def scan_publish_directory(publish_dir: pathlib.Path) -> PublishManagerSnapshot:
    """Scan all multi-platform publish JSON packages inside `DangDaKenh/`."""
    pdir = pathlib.Path(publish_dir)
    history = load_publish_history(pdir)
    history_lower = {k.lower(): v for k, v in history.items()}

    queue_files: list[PublishQueueFile] = []
    if pdir.is_dir():
        for jf in sorted(pdir.glob("*.json"), key=lambda p: p.name.lower()):
            if jf.name.lower() == PUBLISH_HISTORY_FILENAME:
                continue
            queue_files.append(inspect_publish_queue_file(jf, history_lower))

    return PublishManagerSnapshot(
        publish_dir=pdir,
        queue_files=queue_files,
        history_records=history,
        scanned_at=datetime.datetime.now().strftime("%H:%M:%S"),
    )


def filter_publish_videos(
    videos: list[PublishVideoItem],
    *,
    platform_filter: str = "all",
    state_filter: str = "all",
    search_query: str = "",
) -> list[PublishVideoItem]:
    """Filter videos inside a publish package by platform, publish/file state, and text query."""
    q = (search_query or "").strip().lower()
    out: list[PublishVideoItem] = []
    for v in videos:
        if platform_filter and platform_filter != "all":
            if platform_filter not in v.platforms:
                continue
        if state_filter and state_filter != "all":
            if state_filter == "published_all" and not v.is_fully_published:
                continue
            elif state_filter == "published_partial" and v.publish_state_key != "published_partial":
                continue
            elif state_filter == "unpublished" and v.is_any_published:
                continue
            elif state_filter == "missing_file" and v.video_exists:
                continue
            elif state_filter == "valid_file" and not v.video_exists:
                continue
        if q:
            hay = (
                f"{v.video_id} {v.project_id} {v.title} {v.description} "
                f"{' '.join(v.hashtags)} {' '.join(v.youtube_tags)} "
                f"{' '.join(v.facebook_tags)} {v.raw_video_path}"
            ).lower()
            if q not in hay:
                continue
        out.append(v)
    return out


def validate_publish_queue_file(qfile: PublishQueueFile) -> list[str]:
    """Validate a publish package against `HUONG_DAN_DANG_DA_KENH.md` rules."""
    issues: list[str] = []
    if qfile.error:
        return [qfile.error]
    if not qfile.videos:
        issues.append("Danh sách 'videos' đang trống.")
        return issues

    seen_ids: set[str] = set()
    missing_count = 0
    for v in qfile.videos:
        if not v.video_id:
            issues.append(f"Video #{v.index}: thiếu trường 'id'.")
        elif v.video_id.lower() in seen_ids:
            issues.append(f"Video #{v.index}: trùng id '{v.video_id}'.")
        else:
            seen_ids.add(v.video_id.lower())

        if not v.video_exists:
            missing_count += 1
            issues.append(f"Video #{v.index} ({v.video_id}): không tìm thấy file '{v.raw_video_path}'.")

        yt_auto_shorts = bool((qfile.defaults.get("youtube") or {}).get("autoAddShortsTag", True))
        eff_title_len = len(v.title) + (8 if yt_auto_shorts and "#shorts" not in v.title.lower() else 0)
        if "youtube" in v.platforms and eff_title_len > 100:
            issues.append(
                f"Video #{v.index} ({v.video_id}): tiêu đề YouTube ({len(v.title)} ký tự + #Shorts) vượt quá 100 ký tự."
            )

        if not v.description:
            issues.append(f"Video #{v.index} ({v.video_id}): mô tả đang để trống.")

        if v.publish_mode == "schedule" and not v.schedule_at:
            any_auto = any(
                bool(s.get("enabled"))
                for s in (qfile.tiktok_schedule, qfile.youtube_schedule, qfile.facebook_schedule)
                if isinstance(s, dict)
            )
            if not any_auto:
                issues.append(f"Video #{v.index} ({v.video_id}): chế độ 'schedule' nhưng thiếu 'scheduleAt'.")

    # Check TikTok 10-day limit when auto-schedule enabled
    if "tiktok" in qfile.platforms and bool(qfile.tiktok_schedule.get("enabled")):
        tt_max = int(qfile.tiktok_schedule.get("maxPerDay") or 4)
        tt_count = sum(1 for v in qfile.videos if "tiktok" in v.platforms)
        if tt_max > 0 and tt_count > tt_max * 10:
            issues.append(
                f"TikTok tự động lên lịch chỉ hỗ trợ tối đa 10 ngày (~{tt_max * 10} video với {tt_max}/ngày), "
                f"nhưng gói hiện có {tt_count} video TikTok — nên tách làm 2 file JSON."
            )

    if missing_count > 5:
        # Keep report concise while noting exact total
        issues.append(f"Tổng cộng có {missing_count}/{len(qfile.videos)} video bị thiếu file trên ổ cứng.")
    return issues


def _load_raw_queue_json(json_path: pathlib.Path) -> dict[str, Any]:
    data = json.loads(pathlib.Path(json_path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("videos"), list):
        raise ValueError("File JSON không hợp lệ (thiếu mảng 'videos').")
    return data


def _write_raw_queue_json(json_path: pathlib.Path, data: dict[str, Any]) -> pathlib.Path:
    jp = pathlib.Path(json_path)
    jp.parent.mkdir(parents=True, exist_ok=True)
    jp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return jp


def save_publish_video_edits(
    json_path: pathlib.Path,
    video_index: int,
    *,
    title: str,
    description: str,
    hashtags: list[str],
    platforms: list[str],
    publish_mode: str,
    visibility: str,
    schedule_at: str,
    video_path: str,
    youtube_tags: list[str],
    facebook_tags: list[str],
) -> dict[str, Any]:
    """Update a single video entry (1-based `video_index`) inside a `DangDaKenh/*.json` file."""
    data = _load_raw_queue_json(json_path)
    videos = data["videos"]
    if video_index < 1 or video_index > len(videos):
        raise IndexError(f"Chỉ số video không hợp lệ: {video_index}")

    item = videos[video_index - 1]
    if not isinstance(item, dict):
        raise ValueError("Mục video không phải JSON object.")

    item["videoPath"] = str(video_path or "").strip()
    item["title"] = str(title or "").strip()
    item["description"] = str(description or "").strip()
    item["hashtags"] = _normalize_str_list(hashtags, strip_hash=True)
    item["platforms"] = _normalize_platform_list(platforms)
    item["publishMode"] = publish_mode if publish_mode in VALID_PUBLISH_MODES else "post"
    item["visibility"] = visibility if visibility in VALID_VISIBILITIES else "public"
    sched = str(schedule_at or "").strip()
    if sched:
        item["scheduleAt"] = sched
    else:
        item.pop("scheduleAt", None)

    yt_obj = item.get("youtube") if isinstance(item.get("youtube"), dict) else {}
    yt_obj["tags"] = _normalize_str_list(youtube_tags)
    item["youtube"] = yt_obj

    fb_obj = item.get("facebook") if isinstance(item.get("facebook"), dict) else {}
    fb_obj.setdefault("reel", True)
    fb_obj["tags"] = _normalize_str_list(facebook_tags)
    item["facebook"] = fb_obj

    _write_raw_queue_json(json_path, data)
    return data


def save_publish_queue_settings(
    json_path: pathlib.Path,
    *,
    platforms: list[str],
    profiles: dict[str, str],
    page_name: str,
    asset_id: str,
    default_hashtags: list[str],
    tiktok_schedule_enabled: bool,
    youtube_schedule_enabled: bool,
    facebook_schedule_enabled: bool,
    sync_video_platforms: bool = False,
) -> dict[str, Any]:
    """Update top-level profiles, platforms, Facebook page, default hashtags, and schedule toggles."""
    data = _load_raw_queue_json(json_path)
    eff_plats = _normalize_platform_list(platforms)
    data["platforms"] = eff_plats

    prof = data.get("profiles") if isinstance(data.get("profiles"), dict) else {}
    for k in PUBLISH_PLATFORMS:
        val = str(profiles.get(k) or "").strip()
        if val:
            prof[k] = val
    data["profiles"] = prof

    defaults = data.get("defaults") if isinstance(data.get("defaults"), dict) else {}
    defaults["hashtags"] = _normalize_str_list(default_hashtags, strip_hash=True)
    fb_def = defaults.get("facebook") if isinstance(defaults.get("facebook"), dict) else {}
    fb_def.setdefault("reel", True)
    fb_def["pageName"] = str(page_name or "").strip()
    fb_def["assetId"] = str(asset_id or "").strip()
    defaults["facebook"] = fb_def
    data["defaults"] = defaults

    for key, enabled in (
        ("tiktokSchedule", tiktok_schedule_enabled),
        ("youtubeSchedule", youtube_schedule_enabled),
        ("facebookSchedule", facebook_schedule_enabled),
    ):
        sched = data.get(key) if isinstance(data.get(key), dict) else {}
        sched["enabled"] = bool(enabled)
        data[key] = sched

    if sync_video_platforms:
        for item in data["videos"]:
            if isinstance(item, dict):
                item["platforms"] = list(eff_plats)

    _write_raw_queue_json(json_path, data)
    return data


def delete_publish_videos(json_path: pathlib.Path, video_indices: list[int]) -> int:
    """Remove 1-based video indices from a `DangDaKenh/*.json` file. Returns deleted count."""
    data = _load_raw_queue_json(json_path)
    to_remove = {i for i in video_indices if 1 <= i <= len(data["videos"])}
    if not to_remove:
        return 0
    data["videos"] = [v for idx, v in enumerate(data["videos"], start=1) if idx not in to_remove]
    _write_raw_queue_json(json_path, data)
    return len(to_remove)


def move_publish_video(json_path: pathlib.Path, video_index: int, direction: int) -> int:
    """Move a 1-based video entry up (`direction=-1`) or down (`direction=+1`). Returns new 1-based index."""
    data = _load_raw_queue_json(json_path)
    videos = data["videos"]
    cur = video_index - 1
    nxt = cur + (-1 if direction < 0 else 1)
    if cur < 0 or cur >= len(videos) or nxt < 0 or nxt >= len(videos):
        return video_index
    videos[cur], videos[nxt] = videos[nxt], videos[cur]
    _write_raw_queue_json(json_path, data)
    return nxt + 1


def format_copy_content(
    item: PublishVideoItem,
    defaults: dict[str, Any],
    platform: str,
) -> str:
    """Build ready-to-paste post content for Facebook Reels, TikTok, or YouTube Shorts."""
    def_hashes = _normalize_str_list(defaults.get("hashtags"), strip_hash=True)
    merged_hashes: list[str] = []
    seen: set[str] = set()
    for h in list(item.hashtags) + def_hashes:
        low = h.lower()
        if low not in seen:
            seen.add(low)
            merged_hashes.append(h)

    plat = (platform or "").strip().lower()
    if plat == "youtube":
        yt_def = defaults.get("youtube") if isinstance(defaults.get("youtube"), dict) else {}
        auto_shorts = bool(yt_def.get("autoAddShortsTag", True))
        title = item.title
        if auto_shorts and "#shorts" not in title.lower() and len(title) + 8 <= 100:
            title = f"{title} #Shorts"
        hash_line = " ".join(f"#{h}" for h in merged_hashes)
        if auto_shorts and "#shorts" not in hash_line.lower():
            hash_line = f"#Shorts {hash_line}".strip()
        all_tags = _normalize_str_list(list(item.youtube_tags) + _normalize_str_list(yt_def.get("tags")))
        parts = [f"TIÊU ĐỀ:\n{title}", f"MÔ TẢ:\n{item.description}\n\n{hash_line}".strip()]
        if all_tags:
            parts.append(f"TAGS:\n{', '.join(all_tags)}")
        return "\n\n".join(parts)

    hash_line = " ".join(f"#{h}" for h in merged_hashes)
    if plat == "tiktok":
        return f"{item.description} {hash_line}".strip()

    # Facebook Reels
    return f"{item.title}\n\n{item.description}\n\n{hash_line}".strip()

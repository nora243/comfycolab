"""Schema loading, normalization, validation, and prompt compilation for MiniMax H3 scripts."""

from __future__ import annotations

import json
import math
import pathlib
import re
from typing import Any

LEGACY_TYPE_MAP: dict[str, tuple[str, bool]] = {
    "start_frame_and_environment": ("start_frame", False),
    "character": ("character", True),
    "environment": ("environment", False),
    "environment_new": ("environment", False),
}

REQUIRED_PROMPT_KEYS = ("subjects", "summary", "retention", "detail", "sound")
RETENTION_NO_AUDIO_LINE = "No audio reference is used in this generation."
PICTURE_TAG_RE = re.compile(r"<Picture\s+(\d+)>")
VIDEO_TAG_RE = re.compile(r"<Video\s+(\d+)>")
VALID_ACTION_PRESETS = (
    "default",
    "dialogue_fast",
    "combat",
    "combat_intense",
    "weapon",
    "gunfu",
)


def snap_h3_frames(duration_sec: float, fps: int = 24) -> int:
    """Snap duration in seconds to MiniMax H3's valid 17k+5 frame grid at 24 fps."""
    raw = max(5, round(float(duration_sec) * fps))
    return raw + (5 - (raw % 17)) % 17


def compute_resolution(
    aspect_ratio: str, megapixels: float = 0.5, multiple: int = 32
) -> tuple[int, int]:
    """Compute (width, height) divisible by `multiple` for an aspect ratio and megapixel budget."""
    parts = str(aspect_ratio or "9:16").strip().split(":")
    try:
        rw = float(parts[0])
        rh = float(parts[1]) if len(parts) > 1 else 1.0
        if rw <= 0 or rh <= 0:
            rw, rh = 9.0, 16.0
    except Exception:
        rw, rh = 9.0, 16.0

    target_area = max(0.1, float(megapixels)) * 1_000_000.0
    h = math.sqrt(target_area * rh / rw)
    w = h * rw / rh

    w_snap = max(256, int(round(w / multiple)) * multiple)
    h_snap = max(256, int(round(h / multiple)) * multiple)
    return w_snap, h_snap


def normalize_asset_v1(raw_asset: dict[str, Any]) -> dict[str, Any]:
    """Normalize a single v1.0 asset dictionary."""
    asset = dict(raw_asset)
    atype = asset.get("type", "environment")
    if atype not in ("start_frame", "environment", "character"):
        atype = "environment"
    asset["type"] = atype
    asset["file"] = str(asset.get("file", ""))
    if "remove_bg" not in asset:
        asset["remove_bg"] = atype == "character"
    else:
        asset["remove_bg"] = bool(asset["remove_bg"])
    if "edit_refs" in asset and isinstance(asset["edit_refs"], list):
        asset["edit_refs"] = [str(x) for x in asset["edit_refs"] if str(x).strip()]
    return asset


def normalize_shot_v1(raw_shot: dict[str, Any], idx: int = 1) -> dict[str, Any]:
    """Normalize a single v1.0 shot dictionary."""
    shot = dict(raw_shot)
    shot.setdefault("id", f"SHOT_{idx:02d}")
    shot.setdefault("title", shot["id"])
    shot["duration"] = float(shot.get("duration", 5))
    wf = str(shot.get("workflow") or "ref2va").lower()
    if wf not in ("ref2va", "i2v", "t2v"):
        wf = "ref2va"
    shot["workflow"] = wf
    shot["refs"] = list(shot.get("refs") or [])
    if "ref_videos" in raw_shot and isinstance(raw_shot["ref_videos"], list):
        shot["ref_videos"] = [str(x).strip() for x in raw_shot["ref_videos"] if str(x).strip()]
    if "ref_video_audio" in raw_shot:
        shot["ref_video_audio"] = bool(raw_shot["ref_video_audio"])
    ap = str(raw_shot.get("action_preset") or "default").strip().lower()
    if ap in VALID_ACTION_PRESETS and ap != "default":
        shot["action_preset"] = ap
    else:
        shot.pop("action_preset", None)
    prompt_in = dict(shot.get("prompt") or {})
    prompt_out = {k: str(prompt_in.get(k, "")) for k in REQUIRED_PROMPT_KEYS}
    if "music" in prompt_in and prompt_in["music"]:
        prompt_out["music"] = str(prompt_in["music"])
    shot["prompt"] = prompt_out
    shot["subs"] = list(shot.get("subs") or [])
    return shot


def convert_legacy_shot(s: dict[str, Any]) -> dict[str, Any]:
    """Convert a legacy shot object (shot_id / video_prompt_structured) into v1.0 format."""
    suffix = "\n" + RETENTION_NO_AUDIO_LINE
    refs_sorted = sorted(
        s.get("reference_images") or [],
        key=lambda x: int(re.search(r"\d+", str(x.get("slot", "0"))).group()),
    )
    refs = [r["ref_id"] for r in refs_sorted]
    vp = s.get("video_prompt_structured") or {}
    retention = str(vp.get("retention_analysis", ""))
    if retention.endswith(suffix):
        retention = retention[: -len(suffix)]

    subs = [
        {
            "from": d.get("start_sec", 0),
            "to": d.get("end_sec", 0),
            "vi": d.get("subtitle_vi", ""),
        }
        for d in (s.get("dialogue") or [])
    ]

    return {
        "id": s.get("shot_id", "SHOT_01"),
        "title": s.get("title_vi") or s.get("title_en") or s.get("shot_id", "SHOT_01"),
        "duration": float(s.get("duration_seconds", 5)),
        "workflow": "ref2va",
        "refs": refs,
        "prompt": {
            "subjects": str(vp.get("subject_definitions", "")),
            "summary": str(vp.get("summary", "")),
            "retention": retention,
            "detail": str(vp.get("detailed_description", "")),
            "sound": str(vp.get("overall_soundscape", "")),
        },
        "subs": subs,
    }


def _convert_legacy_assets(raw_list: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    assets: dict[str, dict[str, Any]] = {}
    for item in raw_list:
        atype, remove_bg = LEGACY_TYPE_MAP.get(item.get("type", "environment"), ("environment", False))
        entry: dict[str, Any] = {
            "type": atype,
            "file": str(item.get("source_file", "")),
            "remove_bg": remove_bg,
        }
        if item.get("image_gen_prompt") is not None:
            entry["gen_prompt"] = str(item["image_gen_prompt"])
        assets[item["ref_id"]] = entry
    return assets


def _normalize_v1(data: dict[str, Any], fallback_id: str) -> dict[str, Any]:
    project = dict(data.get("project") or {})
    project.setdefault("id", fallback_id)
    project.setdefault("title", fallback_id)
    project.setdefault("aspect_ratio", "9:16")
    project.setdefault("style", "")
    project.setdefault(
        "non_diegetic_music",
        "None. Strictly diegetic dialogue and sound effects only; no background music.",
    )

    assets = {
        ref_id: normalize_asset_v1(raw_asset)
        for ref_id, raw_asset in (data.get("assets") or {}).items()
    }
    shots = [
        normalize_shot_v1(raw_shot, idx=idx)
        for idx, raw_shot in enumerate(data.get("shots") or [], start=1)
    ]

    return {
        "schema_version": "1.0",
        "project": project,
        "assets": assets,
        "shots": shots,
    }


def _convert_legacy(raw: dict[str, Any], fallback_id: str) -> dict[str, Any]:
    meta = raw.get("project_metadata") or {}
    ep_num = meta.get("episode_number", 1)
    series = meta.get("series_title_vi") or meta.get("series_title_en") or fallback_id
    ep_title = meta.get("episode_title_vi") or meta.get("episode_title_en") or ""
    title = f"{series} - Tập {ep_num}: {ep_title}".strip(" :-")

    assets = _convert_legacy_assets(raw.get("reference_assets") or [])
    shots = [convert_legacy_shot(s) for s in (raw.get("shots") or [])]

    return {
        "schema_version": "1.0",
        "project": {
            "id": fallback_id,
            "title": title,
            "aspect_ratio": meta.get("aspect_ratio", "9:16"),
            "style": meta.get("style_anchor", ""),
            "non_diegetic_music": "None. Strictly diegetic dialogue and sound effects only; no background music.",
        },
        "assets": assets,
        "shots": shots,
    }


def make_unique_id(base_id: str, existing_ids: set[str]) -> str:
    """Return `base_id` if unused, otherwise append `_2`, `_3`, ... until unique."""
    clean = str(base_id or "SHOT").strip() or "SHOT"
    if clean not in existing_ids:
        return clean
    n = 2
    while f"{clean}_{n}" in existing_ids:
        n += 1
    return f"{clean}_{n}"


def _strip_json_fences(raw_text: str) -> str:
    text = str(raw_text or "").strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].lstrip().startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


def _normalize_any_shot(item: dict[str, Any], idx: int = 1) -> dict[str, Any]:
    if "shot_id" in item or "video_prompt_structured" in item:
        return convert_legacy_shot(item)
    if "prompt" in item or "id" in item:
        return normalize_shot_v1(item, idx=idx)
    raise ValueError(f"Đối tượng cảnh thứ {idx} không có trường 'prompt'/'id' hoặc 'shot_id'.")


def parse_imported_shots(
    raw_json_text: str,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    """Parse pasted JSON snippet or file content into normalized (shots, assets)."""
    cleaned = _strip_json_fences(raw_json_text)
    if not cleaned:
        raise ValueError("Nội dung JSON đang trống.")

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise ValueError(f"JSON không hợp lệ: {exc}") from exc

    imported_assets: dict[str, dict[str, Any]] = {}
    imported_shots: list[dict[str, Any]] = []

    if isinstance(parsed, list):
        if not parsed:
            raise ValueError("Mảng JSON không có cảnh nào.")
        for idx, item in enumerate(parsed, start=1):
            if not isinstance(item, dict):
                raise ValueError(f"Phần tử thứ {idx} không phải object JSON.")
            imported_shots.append(_normalize_any_shot(item, idx=idx))
    elif isinstance(parsed, dict):
        if "shots" in parsed and isinstance(parsed["shots"], list):
            if isinstance(parsed.get("assets"), dict):
                for ref_id, ainfo in parsed["assets"].items():
                    if isinstance(ainfo, dict):
                        imported_assets[str(ref_id)] = normalize_asset_v1(ainfo)
            if isinstance(parsed.get("reference_assets"), list):
                imported_assets.update(_convert_legacy_assets(parsed["reference_assets"]))
            for idx, item in enumerate(parsed["shots"], start=1):
                if not isinstance(item, dict):
                    raise ValueError(f"Cảnh thứ {idx} không phải object JSON.")
                imported_shots.append(_normalize_any_shot(item, idx=idx))
        else:
            imported_shots.append(_normalize_any_shot(parsed, idx=1))
    else:
        raise ValueError("JSON gốc phải là một object cảnh, mảng cảnh, hoặc gói {assets, shots}.")

    if not imported_shots:
        raise ValueError("Không tìm thấy cảnh nào trong JSON.")
    return imported_shots, imported_assets


def load_script(path: pathlib.Path | str) -> dict[str, Any]:
    """Load a standardized (v1.0) or legacy MiniMax H3 script JSON file."""
    p = pathlib.Path(path)
    raw = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Script JSON root must be an object.")

    fallback_id = re.sub(r"[^a-zA-Z0-9_-]+", "_", p.stem).strip("_") or "h3_project"
    if "project_metadata" in raw and "reference_assets" in raw:
        return _convert_legacy(raw, fallback_id)
    if "project" in raw and "shots" in raw:
        return _normalize_v1(raw, fallback_id)
    raise ValueError("Không nhận diện được định dạng JSON kịch bản (thiếu 'project'/'shots').")


def save_script(path: pathlib.Path | str, data: dict[str, Any]) -> None:
    """Save script dictionary as formatted UTF-8 JSON."""
    p = pathlib.Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def compile_h3_prompt(shot: dict[str, Any], project: dict[str, Any]) -> str:
    """Compile the structured shot prompt into MiniMax H3's 6-section raw prompt text."""
    p = shot.get("prompt") or {}
    subjects = str(p.get("subjects", "")).strip()
    summary = str(p.get("summary", "")).strip()
    retention = str(p.get("retention", "")).strip()
    detail = str(p.get("detail", "")).strip()
    sound = str(p.get("sound", "")).strip()
    music = str(p.get("music") or project.get("non_diegetic_music") or "None.").strip()

    if not shot.get("ref_audios") and RETENTION_NO_AUDIO_LINE not in retention:
        retention = f"{retention}\n{RETENTION_NO_AUDIO_LINE}" if retention else RETENTION_NO_AUDIO_LINE

    sections = [
        f"subject_definitions:\n{subjects}",
        f"summary:\n{summary}",
        f"retention_analysis:\n{retention}",
        f"detailed_description:\n{detail}",
        f"overall_soundscape:\n{sound}",
        f"non_diegetic_music:\n{music}",
    ]
    return "\n\n".join(sections)


def resolve_asset_path(
    asset_file: str, assets_dir: pathlib.Path, project_id: str | None = None
) -> pathlib.Path:
    """Resolve local file path for an asset inside project subfolder, assets_dir, or absolute path."""
    raw = str(asset_file or "").strip()
    if not raw:
        return assets_dir
    candidate = pathlib.Path(raw)
    if candidate.is_absolute():
        return candidate

    if project_id:
        proj_path = assets_dir / project_id / candidate
        if proj_path.exists():
            return proj_path

    root_path = assets_dir / candidate
    return root_path


def extract_picture_indices(prompt_dict: dict[str, Any]) -> set[int]:
    """Extract all 1-based <Picture N> indices referenced in a shot's prompt sections."""
    combined = "\n".join(str(prompt_dict.get(k, "")) for k in REQUIRED_PROMPT_KEYS)
    return {int(m) for m in PICTURE_TAG_RE.findall(combined)}


def validate_project(
    data: dict[str, Any], assets_dir: pathlib.Path
) -> dict[str, Any]:
    """Validate script consistency, <Picture N> bindings, and local reference file existence."""
    errors: list[str] = []
    warnings: list[str] = []
    missing_assets: list[str] = []
    shot_issues: dict[str, list[str]] = {}

    project = data.get("project") or {}
    project_id = str(project.get("id", "")).strip() or None
    assets = data.get("assets") or {}
    shots = data.get("shots") or []

    asset_exists_cache: dict[str, bool] = {}
    for ref_id, info in assets.items():
        path = resolve_asset_path(info.get("file", ""), assets_dir, project_id)
        exists = bool(info.get("file")) and path.is_file()
        asset_exists_cache[ref_id] = exists
        if not exists:
            missing_assets.append(ref_id)

    for shot in shots:
        sid = str(shot.get("id", "?"))
        issues: list[str] = []

        duration = float(shot.get("duration", 0))
        if duration <= 0:
            issues.append("Thời lượng phải lớn hơn 0 giây.")

        prompt = shot.get("prompt") or {}
        for k in REQUIRED_PROMPT_KEYS:
            if not str(prompt.get(k, "")).strip():
                issues.append(f"Thiếu nội dung prompt.{k}.")

        refs = list(shot.get("refs") or [])
        for r_idx, ref_id in enumerate(refs, start=1):
            if ref_id == "@PREV_LAST_FRAME":
                continue
            if ref_id not in assets:
                issues.append(f"<Picture {r_idx}> trỏ tới asset không tồn tại: '{ref_id}'.")
            elif not asset_exists_cache.get(ref_id, False):
                issues.append(f"<Picture {r_idx}> ({ref_id}): thiếu file '{assets[ref_id].get('file')}'.")

        pic_indices = extract_picture_indices(prompt)
        for p_num in sorted(pic_indices):
            if p_num < 1 or p_num > len(refs):
                issues.append(
                    f"Prompt dùng thẻ <Picture {p_num}> nhưng cảnh chỉ có {len(refs)} ảnh trong refs."
                )

        if shot.get("workflow", "ref2va") == "ref2va" and refs:
            for r_idx in range(1, len(refs) + 1):
                if r_idx not in pic_indices:
                    warnings.append(
                        f"{sid}: Asset thứ {r_idx} ({refs[r_idx - 1]}) không được nhắc bằng <Picture {r_idx}> trong prompt."
                    )

        ref_videos = list(shot.get("ref_videos") or [])
        for v_idx, v_str in enumerate(ref_videos, start=1):
            v_path = resolve_asset_path(v_str, assets_dir, project_id)
            if not v_path.is_file():
                issues.append(f"<Video {v_idx}>: không tìm thấy file video '{v_str}'.")

        combined_prompt = "\n".join(str(prompt.get(k, "")) for k in REQUIRED_PROMPT_KEYS)
        vid_indices = {int(m) for m in VIDEO_TAG_RE.findall(combined_prompt)}
        for v_num in sorted(vid_indices):
            if v_num < 1 or v_num > len(ref_videos):
                warnings.append(
                    f"{sid}: Prompt dùng <Video {v_num}> nhưng chưa gắn video mẫu thứ {v_num}."
                )

        if issues:
            shot_issues[sid] = issues
            for msg in issues:
                errors.append(f"{sid}: {msg}")

    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "missing_assets": missing_assets,
        "shot_issues": shot_issues,
    }

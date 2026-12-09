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
FRAME_REF_PREFIX = "@FRAME:"
VIDEO_SEARCH_EXTENSIONS = (".mp4", ".mkv", ".mov", ".webm")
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


def validate_frame_selector(value: Any) -> tuple[str, Any]:
    """Validate a frame selector (frame index, time_sec, percentage, or keyword) and normalize it."""
    if isinstance(value, bool) or value is None:
        raise ValueError(f"Mốc frame không hợp lệ: '{value}'")
    if isinstance(value, int):
        return ("frame", int(value))
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"Mốc thời gian không hợp lệ: '{value}'")
        return ("time_sec", float(value))
    if isinstance(value, str):
        text = value.strip().lower()
        if not text:
            raise ValueError("Mốc frame không được để trống.")
        if text in ("first", "start", "middle", "mid", "last", "end"):
            return ("position", text)
        if text.endswith("%"):
            num_str = text[:-1].strip()
            try:
                pct = float(num_str)
            except ValueError as exc:
                raise ValueError(f"Mốc phần trăm không hợp lệ: '{value}'") from exc
            if not math.isfinite(pct):
                raise ValueError(f"Mốc phần trăm không hợp lệ: '{value}'")
            return ("position", text)
        if text.endswith("s"):
            num_str = text[:-1].strip()
            try:
                sec = float(num_str)
            except ValueError as exc:
                raise ValueError(f"Mốc giây không hợp lệ: '{value}'") from exc
            if not math.isfinite(sec):
                raise ValueError(f"Mốc giây không hợp lệ: '{value}'")
            return ("time_sec", float(sec))
        if text.endswith("f"):
            num_str = text[:-1].strip()
            try:
                return ("frame", int(num_str))
            except ValueError as exc:
                raise ValueError(f"Mốc frame không hợp lệ: '{value}'") from exc
        try:
            return ("frame", int(text))
        except ValueError as exc:
            raise ValueError(f"Mốc frame không hợp lệ: '{value}'") from exc
    raise ValueError(f"Mốc frame không hợp lệ: '{value}'")


def parse_frame_ref(ref_id: str) -> dict[str, Any] | None:
    """Parse `@FRAME:<source>[:<selector>]` into a normalized dict, or return None if not a frame ref."""
    if not isinstance(ref_id, str):
        return None
    stripped = ref_id.strip()
    if not stripped.upper().startswith(FRAME_REF_PREFIX):
        return None

    rest = stripped[len(FRAME_REF_PREFIX) :].strip()
    explicit_shot = False
    if rest.lower().startswith("shot:"):
        explicit_shot = True
        rest = rest[5:].strip()

    idx = rest.rfind(":")
    if idx > 1:
        source = rest[:idx].strip()
        selector = rest[idx + 1 :].strip()
    else:
        source = rest
        selector = "last"

    result: dict[str, Any] = {
        "source": source,
        "explicit_shot": explicit_shot,
        "selector_raw": selector,
        "error": None,
    }
    if not source:
        result["error"] = "Thiếu nguồn video trong thẻ @FRAME."
        return result

    try:
        kind, norm_val = validate_frame_selector(selector)
        result[kind] = norm_val
    except ValueError as exc:
        result["error"] = str(exc)
    return result


def normalize_from_video(raw: Any) -> dict[str, Any] | None:
    """Normalize an asset's `from_video` specification (dict or string) without failing on bad selectors."""
    if raw is None:
        return None
    if isinstance(raw, str):
        parsed = parse_frame_ref(raw)
        if parsed is not None:
            out: dict[str, Any] = {
                "source": (
                    f"shot:{parsed['source']}"
                    if parsed.get("explicit_shot") and parsed.get("source")
                    else parsed.get("source", "")
                ),
            }
            for k in ("frame", "time_sec", "position"):
                if k in parsed:
                    out[k] = parsed[k]
            if "frame" not in out and "time_sec" not in out and "position" not in out:
                out["position"] = parsed.get("selector_raw") or "last"
            return out
        return {"source": raw.strip(), "position": "last"}

    if not isinstance(raw, dict):
        return None

    out = dict(raw)
    source = str(out.get("source") or "").strip()
    if not source and out.get("shot") is not None:
        shot_val = str(out.pop("shot")).strip()
        source = f"shot:{shot_val}" if shot_val else ""
    elif not source and out.get("video") is not None:
        source = str(out.pop("video")).strip()
    else:
        out.pop("shot", None)
        out.pop("video", None)
    out["source"] = source

    raw_key: str | None = None
    raw_val: Any = None
    if out.get("frame") is not None:
        raw_key, raw_val = "frame", out["frame"]
    elif out.get("time_sec") is not None:
        raw_key, raw_val = "time_sec", out["time_sec"]
    elif out.get("time") is not None:
        raw_key, raw_val = "time", out.pop("time")
    elif out.get("position") is not None:
        raw_key, raw_val = "position", out["position"]
    elif out.get("at") is not None:
        raw_key, raw_val = "at", out.pop("at")

    if raw_key is None:
        out["position"] = "last"
        return out

    try:
        kind, norm_val = validate_frame_selector(raw_val)
        for k in ("frame", "time_sec", "position"):
            out.pop(k, None)
        out[kind] = norm_val
    except ValueError:
        target_key = "time_sec" if raw_key == "time" else ("position" if raw_key == "at" else raw_key)
        out[target_key] = raw_val
    return out


def format_from_video_label(spec: dict[str, Any]) -> str:
    """Format a concise human-readable label for a `from_video` or parsed `@FRAME` spec."""
    src = str(spec.get("source") or "").strip()
    if src.lower().startswith("shot:"):
        src = src[5:].strip()
    elif src and ("/" in src or "\\" in src):
        src = pathlib.Path(src).name

    if spec.get("frame") is not None:
        sel = f"f{spec['frame']}"
    elif spec.get("time_sec") is not None:
        sel = f"{spec['time_sec']}s"
    elif spec.get("time") is not None:
        sel = f"{spec['time']}s"
    elif spec.get("position") is not None:
        sel = str(spec["position"])
    elif spec.get("at") is not None:
        sel = str(spec["at"])
    elif spec.get("selector_raw") is not None:
        sel = str(spec["selector_raw"])
    else:
        sel = "last"

    return f"{src} @ {sel}" if src else sel


def extract_source_shot_id(
    source: str, shot_ids: set[str], explicit_shot: bool = False
) -> str | None:
    """Return the referenced project shot_id if `source` targets a shot, otherwise None."""
    src = str(source or "").strip()
    if not src:
        return None
    if src.lower().startswith("shot:"):
        return src[5:].strip()
    if explicit_shot:
        return src
    if src in shot_ids:
        return src
    return None


def resolve_video_source_path(
    source: str,
    assets_dir: pathlib.Path,
    outputs_dir: pathlib.Path | None = None,
    project_id: str | None = None,
    shot_state_map: dict[str, dict[str, Any]] | None = None,
    project_shot_ids: set[str] | None = None,
    explicit_shot: bool = False,
) -> tuple[pathlib.Path | None, str | None]:
    """Resolve a `from_video` / `@FRAME` source into `(video_path_or_none, source_shot_id_or_none)`."""
    shot_ids = project_shot_ids or set()
    src_shot_id = extract_source_shot_id(source, shot_ids, explicit_shot=explicit_shot)
    eff_outputs = outputs_dir if outputs_dir is not None else (assets_dir.parent / "outputs")

    if src_shot_id is not None:
        if shot_state_map and src_shot_id in shot_state_map:
            out_file = str(shot_state_map[src_shot_id].get("output_file") or "").strip()
            if out_file:
                p = pathlib.Path(out_file)
                if p.is_file():
                    return p, src_shot_id
        if project_id:
            proj_out_dir = eff_outputs / project_id
            for ext in VIDEO_SEARCH_EXTENSIONS:
                cand = proj_out_dir / f"{src_shot_id}{ext}"
                if cand.is_file():
                    return cand, src_shot_id
        return None, src_shot_id

    raw = str(source or "").strip()
    if not raw:
        return None, None
    cand = pathlib.Path(raw)
    if cand.is_absolute():
        return cand, None

    search_roots: list[pathlib.Path] = []
    if project_id:
        search_roots.append(eff_outputs / project_id)
    search_roots.append(eff_outputs)
    search_roots.append(eff_outputs.parent)
    if project_id:
        search_roots.append(assets_dir / project_id)
    search_roots.append(assets_dir)

    for root in search_roots:
        p = root / cand
        if p.is_file():
            return p, None

    return (eff_outputs / cand), None


def get_shot_dependencies(
    shot: dict[str, Any],
    shot_idx: int,
    shots: list[dict[str, Any]],
    assets: dict[str, dict[str, Any]],
) -> set[str]:
    """Return all internal project shot IDs that `shot` depends on for frame extraction."""
    shot_ids = {str(s.get("id", "")) for s in shots if s.get("id")}
    deps: set[str] = set()
    for ref_id in shot.get("refs") or []:
        if ref_id == "@PREV_LAST_FRAME":
            if shot_idx > 0 and shots[shot_idx - 1].get("id"):
                deps.add(str(shots[shot_idx - 1]["id"]))
            continue
        parsed = parse_frame_ref(ref_id)
        if parsed is not None:
            src_sid = extract_source_shot_id(
                parsed.get("source", ""),
                shot_ids,
                explicit_shot=bool(parsed.get("explicit_shot")),
            )
            if src_sid:
                deps.add(src_sid)
            continue
        info = assets.get(ref_id)
        if info and isinstance(info.get("from_video"), dict):
            fv = info["from_video"]
            src_sid = extract_source_shot_id(str(fv.get("source", "")), shot_ids)
            if src_sid:
                deps.add(src_sid)
    return deps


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
    if "from_video" in raw_asset:
        fv = normalize_from_video(raw_asset.get("from_video"))
        if fv is not None:
            asset["from_video"] = fv
        else:
            asset.pop("from_video", None)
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


def _validate_from_video_spec(
    spec: dict[str, Any],
    assets_dir: pathlib.Path,
    outputs_dir: pathlib.Path,
    project_id: str | None,
    shot_ids: set[str],
    shot_state_map: dict[str, dict[str, Any]] | None,
    explicit_shot: bool = False,
) -> tuple[str | None, str | None]:
    """Validate a `from_video` or parsed `@FRAME` spec. Returns `(error_msg_or_none, source_shot_id_or_none)`."""
    if spec.get("error"):
        return str(spec["error"]), None

    source = str(spec.get("source") or "").strip()
    if not source:
        return "Thiếu trường 'source' trong khai báo from_video.", None

    raw_sel: Any = None
    if spec.get("frame") is not None:
        raw_sel = spec["frame"]
    elif spec.get("time_sec") is not None:
        raw_sel = spec["time_sec"]
    elif spec.get("time") is not None:
        raw_sel = spec["time"]
    elif spec.get("position") is not None:
        raw_sel = spec["position"]
    elif spec.get("at") is not None:
        raw_sel = spec["at"]

    if raw_sel is not None:
        try:
            validate_frame_selector(raw_sel)
        except ValueError as exc:
            return str(exc), None

    v_path, src_shot_id = resolve_video_source_path(
        source=source,
        assets_dir=assets_dir,
        outputs_dir=outputs_dir,
        project_id=project_id,
        shot_state_map=shot_state_map,
        project_shot_ids=shot_ids,
        explicit_shot=explicit_shot,
    )
    if src_shot_id is not None:
        if src_shot_id not in shot_ids:
            return f"Nguồn video trỏ tới cảnh không tồn tại trong kịch bản: '{src_shot_id}'.", src_shot_id
        return None, src_shot_id

    if v_path is None or not v_path.is_file():
        return f"Không tìm thấy file video nguồn '{source}'.", None
    return None, None


def validate_project(
    data: dict[str, Any],
    assets_dir: pathlib.Path,
    outputs_dir: pathlib.Path | None = None,
    shot_state_map: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Validate script consistency, <Picture N> bindings, dynamic frame refs, and reference files."""
    errors: list[str] = []
    warnings: list[str] = []
    missing_assets: list[str] = []
    shot_issues: dict[str, list[str]] = {}

    project = data.get("project") or {}
    project_id = str(project.get("id", "")).strip() or None
    assets = data.get("assets") or {}
    shots = data.get("shots") or []
    eff_outputs = outputs_dir if outputs_dir is not None else (assets_dir.parent / "outputs")
    shot_ids = {str(s.get("id", "")) for s in shots if s.get("id")}

    asset_exists_cache: dict[str, bool] = {}
    asset_fv_errors: dict[str, str] = {}
    asset_fv_shot: dict[str, str | None] = {}

    for ref_id, info in assets.items():
        fv = info.get("from_video")
        if isinstance(fv, dict):
            fv_err, fv_sid = _validate_from_video_spec(
                fv,
                assets_dir=assets_dir,
                outputs_dir=eff_outputs,
                project_id=project_id,
                shot_ids=shot_ids,
                shot_state_map=shot_state_map,
            )
            asset_fv_shot[ref_id] = fv_sid
            if fv_err:
                asset_fv_errors[ref_id] = fv_err
                errors.append(f"Asset {ref_id}: {fv_err}")
                asset_exists_cache[ref_id] = False
            else:
                asset_exists_cache[ref_id] = True
        else:
            path = resolve_asset_path(info.get("file", ""), assets_dir, project_id)
            exists = bool(info.get("file")) and path.is_file()
            asset_exists_cache[ref_id] = exists
            if not exists:
                missing_assets.append(ref_id)

    dep_graph: dict[str, set[str]] = {}
    for s_idx, shot in enumerate(shots):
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
                if s_idx == 0:
                    issues.append(f"<Picture {r_idx}>: Không thể dùng @PREV_LAST_FRAME ở cảnh đầu tiên.")
                continue

            parsed_fr = parse_frame_ref(ref_id)
            if parsed_fr is not None:
                fr_err, fr_sid = _validate_from_video_spec(
                    parsed_fr,
                    assets_dir=assets_dir,
                    outputs_dir=eff_outputs,
                    project_id=project_id,
                    shot_ids=shot_ids,
                    shot_state_map=shot_state_map,
                    explicit_shot=bool(parsed_fr.get("explicit_shot")),
                )
                if fr_err:
                    issues.append(f"<Picture {r_idx}> ({ref_id}): {fr_err}")
                elif fr_sid == sid:
                    issues.append(f"<Picture {r_idx}> ({ref_id}): Không thể tự trích frame từ chính cảnh {sid}.")
                continue

            if ref_id not in assets:
                issues.append(f"<Picture {r_idx}> trỏ tới asset không tồn tại: '{ref_id}'.")
            elif isinstance(assets[ref_id].get("from_video"), dict):
                if ref_id in asset_fv_errors:
                    issues.append(f"<Picture {r_idx}> ({ref_id}): {asset_fv_errors[ref_id]}")
                elif asset_fv_shot.get(ref_id) == sid:
                    issues.append(f"<Picture {r_idx}> ({ref_id}): Asset trích frame từ chính cảnh {sid}.")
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

        dep_graph[sid] = get_shot_dependencies(shot, s_idx, shots, assets)

        if issues:
            shot_issues[sid] = issues
            for msg in issues:
                errors.append(f"{sid}: {msg}")

    # Detect dependency cycles (DFS 3-color: 0=unvisited, 1=visiting, 2=done)
    color: dict[str, int] = {}
    stack: list[str] = []
    reported_cycles: set[tuple[str, ...]] = set()

    def _dfs(node: str) -> None:
        color[node] = 1
        stack.append(node)
        for dep in sorted(dep_graph.get(node) or ()):
            if dep not in dep_graph:
                continue
            c = color.get(dep, 0)
            if c == 1:
                idx_start = stack.index(dep)
                cycle = stack[idx_start:] + [dep]
                key = tuple(sorted(set(cycle[:-1])))
                if key not in reported_cycles:
                    reported_cycles.add(key)
                    errors.append(f"Phát hiện phụ thuộc vòng lặp khi trích frame: {' -> '.join(cycle)}.")
            elif c == 0:
                _dfs(dep)
        stack.pop()
        color[node] = 2

    for s_node in dep_graph:
        if color.get(s_node, 0) == 0:
            _dfs(s_node)

    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "missing_assets": missing_assets,
        "shot_issues": shot_issues,
    }

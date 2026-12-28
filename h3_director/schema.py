"""Schema loading, normalization, validation, and prompt compilation for MiniMax H3 scripts."""

from __future__ import annotations

import json
import math
import pathlib
import random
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
    "asmr_realistic",
    "asmr_fast",
)
ASMR_TEMPLATE_NAMES = ("asmr_cut_half", "asmr_cut", "cut_in_half")
LASER_TEMPLATE_NAMES = ("laser_cleaning", "laser_rust_removal", "laser_restore")
CHOICE_TEMPLATE_NAMES = ("choice_showcase", "choose_your_pick", "choose_one", "pick_one", "chon_lua")
ITEM_PIPELINE_TEMPLATES = ("asmr_cut_half", "laser_cleaning", "choice_showcase")
DEFAULT_RANDOM_DURATION_RANGE: tuple[float, float] = (5.0, 10.0)
TIMESTAMP_SEC_RE = re.compile(r"\b(\d+\.\d+)s\b")


def snap_h3_frames(duration_sec: float, fps: int = 24) -> int:
    """Snap duration in seconds to MiniMax H3's valid 17k+5 frame grid at 24 fps."""
    raw = max(5, round(float(duration_sec) * fps))
    return raw + (5 - (raw % 17)) % 17


def parse_duration_range(raw: Any) -> tuple[float, float] | None:
    """Parse a duration range specification (`[5, 10]`, `{'min': 5, 'max': 10}`, or `'5-10'`) into `(min_sec, max_sec)`."""
    if raw is None or isinstance(raw, bool):
        return None
    lo: float | None = None
    hi: float | None = None
    if isinstance(raw, (list, tuple)) and len(raw) == 2:
        try:
            lo, hi = float(raw[0]), float(raw[1])
        except (TypeError, ValueError):
            return None
    elif isinstance(raw, dict):
        r_min = raw.get("min") if raw.get("min") is not None else raw.get("min_sec")
        r_max = raw.get("max") if raw.get("max") is not None else raw.get("max_sec")
        if r_min is None or r_max is None:
            return None
        try:
            lo, hi = float(r_min), float(r_max)
        except (TypeError, ValueError):
            return None
    elif isinstance(raw, str):
        m = re.fullmatch(
            r"\s*(\d+(?:\.\d+)?)\s*(?:s)?\s*(?:-|–|\.\.|to)\s*(\d+(?:\.\d+)?)\s*(?:s)?\s*",
            raw.strip(),
            flags=re.IGNORECASE,
        )
        if not m:
            return None
        lo, hi = float(m.group(1)), float(m.group(2))
    else:
        return None

    if lo is None or hi is None or not (math.isfinite(lo) and math.isfinite(hi)):
        return None
    lo = max(1.0, lo)
    hi = max(1.0, hi)
    if lo > hi:
        lo, hi = hi, lo
    return (lo, hi)


def _pick_random_duration(
    lo: float,
    hi: float,
    rng: random.Random | None = None,
    prev_duration: float | None = None,
) -> float:
    gen = rng if rng is not None else random
    if float(lo).is_integer() and float(hi).is_integer():
        ilo, ihi = int(lo), int(hi)
        if ilo >= ihi:
            return float(ilo)
        choices = [float(x) for x in range(ilo, ihi + 1)]
        if prev_duration is not None and len(choices) > 1:
            filtered = [c for c in choices if abs(c - prev_duration) > 1e-6]
            if filtered:
                choices = filtered
        return float(gen.choice(choices))
    val = round(gen.uniform(lo, hi), 1)
    if prev_duration is not None and abs(val - prev_duration) < 0.1 and (hi - lo) >= 0.5:
        val = round(gen.uniform(lo, hi), 1)
    return float(val)


def resolve_duration_value(
    raw_duration: Any,
    default_duration: float = 6.0,
    duration_range: tuple[float, float] | None = None,
    rng: random.Random | None = None,
    prev_duration: float | None = None,
) -> float:
    """Resolve a shot duration: fixed number, `'random'`, explicit range `[min, max]`, or fallback range/default."""
    if isinstance(raw_duration, (int, float)) and not isinstance(raw_duration, bool):
        val = float(raw_duration)
        if math.isfinite(val) and val > 0:
            return val
    if isinstance(raw_duration, str):
        text = raw_duration.strip().lower()
        if text in ("random", "rand", "auto"):
            lo, hi = duration_range or DEFAULT_RANDOM_DURATION_RANGE
            return _pick_random_duration(lo, hi, rng=rng, prev_duration=prev_duration)
        parsed_r = parse_duration_range(text)
        if parsed_r is not None:
            return _pick_random_duration(parsed_r[0], parsed_r[1], rng=rng, prev_duration=prev_duration)
        try:
            val = float(text.rstrip("s").strip())
            if math.isfinite(val) and val > 0:
                return val
        except ValueError:
            pass
    elif isinstance(raw_duration, (list, tuple, dict)):
        parsed_r = parse_duration_range(raw_duration)
        if parsed_r is not None:
            return _pick_random_duration(parsed_r[0], parsed_r[1], rng=rng, prev_duration=prev_duration)

    if duration_range is not None:
        return _pick_random_duration(
            duration_range[0], duration_range[1], rng=rng, prev_duration=prev_duration
        )
    return float(default_duration)


def randomize_script_durations(
    data: dict[str, Any],
    min_sec: float = 5.0,
    max_sec: float = 10.0,
    rng: random.Random | None = None,
) -> int:
    """Randomize every shot's duration in `data` within `[min_sec, max_sec]` (avoiding consecutive repeats)."""
    parsed = parse_duration_range((min_sec, max_sec)) or DEFAULT_RANDOM_DURATION_RANGE
    lo, hi = parsed
    shots = data.get("shots") or []
    prev: float | None = None
    updated = 0
    for shot in shots:
        if not isinstance(shot, dict):
            continue
        dur = _pick_random_duration(lo, hi, rng=rng, prev_duration=prev)
        shot["duration"] = dur
        prev = dur
        updated += 1
    proj = data.setdefault("project", {})
    proj["duration_range"] = [int(lo) if lo.is_integer() else lo, int(hi) if hi.is_integer() else hi]
    return updated


def _rescale_timeline_timestamps(detail: str, sound: str, target_sec: float) -> tuple[str, str]:
    """Proportionally rescale `0.00s..X.XXs` timeline cues in detail/sound when shot duration changes."""
    if not detail or target_sec <= 0:
        return detail, sound
    if "0.00s" not in detail.lower():
        return detail, sound

    detail_matches = [float(m) for m in TIMESTAMP_SEC_RE.findall(detail)]
    if len(detail_matches) < 2:
        return detail, sound

    source_end = max(detail_matches)
    if source_end < 2.0 or abs(source_end - target_sec) <= 0.25:
        return detail, sound

    scale = target_sec / source_end

    def _scale_text(txt: str) -> str:
        if not txt:
            return txt

        def _repl(match: re.Match[str]) -> str:
            raw_num = match.group(1)
            val = float(raw_num)
            if val <= 0.0:
                return match.group(0)
            decimals = len(raw_num.split(".", 1)[1]) if "." in raw_num else 1
            if abs(val - source_end) < 1e-6:
                scaled = target_sec
            else:
                scaled = min(target_sec, val * scale)
            return f"{scaled:.{decimals}f}s"

        return TIMESTAMP_SEC_RE.sub(_repl, txt)

    return _scale_text(detail), _scale_text(sound)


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


def _normalize_source_mode(raw: Any, default: str = "auto") -> str:
    val = str(raw or "").strip().lower()
    if val in ("local", "real", "photo", "file", "manual"):
        return "local"
    if val in ("auto", "ai", "t2i", "generate"):
        return "auto"
    return default


def is_laser_cleaning_script(raw: Any) -> bool:
    """Return True if `raw` uses the fixed `laser_cleaning` JSON template (`items[]`)."""
    if not isinstance(raw, dict):
        return False
    items = raw.get("items")
    if not isinstance(items, list):
        return False
    tmpl = str(raw.get("template") or "").strip().lower()
    if tmpl in LASER_TEMPLATE_NAMES:
        return True
    return any(isinstance(item, dict) and "cleaning_spec" in item for item in items)


def is_choice_showcase_script(raw: Any) -> bool:
    """Return True if `raw` uses the fixed `choice_showcase` JSON template (`items[]` or `choices[]`)."""
    if not isinstance(raw, dict):
        return False
    items = raw.get("items") if isinstance(raw.get("items"), list) else raw.get("choices")
    if not isinstance(items, list):
        return False
    tmpl = str(raw.get("template") or "").strip().lower()
    if tmpl in CHOICE_TEMPLATE_NAMES:
        return True
    return any(isinstance(item, dict) and "choice_spec" in item for item in items)


def is_asmr_cut_half_script(raw: Any) -> bool:
    """Return True if `raw` uses `asmr_cut_half`, `laser_cleaning`, or `choice_showcase` JSON template."""
    if not isinstance(raw, dict):
        return False
    if is_choice_showcase_script(raw):
        return True
    items = raw.get("items")
    if not isinstance(items, list):
        return False
    tmpl = str(raw.get("template") or "").strip().lower()
    if tmpl in ASMR_TEMPLATE_NAMES or tmpl in LASER_TEMPLATE_NAMES:
        return True
    return any(
        isinstance(item, dict)
        and (
            "first_frame" in item
            or "last_frame" in item
            or "cutting_spec" in item
            or "cleaning_spec" in item
            or "choice_spec" in item
        )
        for item in items
    )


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
    if "source_mode" in raw_asset:
        asset["source_mode"] = _normalize_source_mode(raw_asset.get("source_mode"), default="auto")
    if "crop_to_aspect" in raw_asset:
        asset["crop_to_aspect"] = bool(raw_asset["crop_to_aspect"])
    if "edit_refs_required" in raw_asset:
        asset["edit_refs_required"] = bool(raw_asset["edit_refs_required"])
    if "from_video" in raw_asset:
        fv = normalize_from_video(raw_asset.get("from_video"))
        if fv is not None:
            asset["from_video"] = fv
        else:
            asset.pop("from_video", None)
    return asset


def normalize_shot_v1(
    raw_shot: dict[str, Any],
    idx: int = 1,
    duration_range: tuple[float, float] | None = None,
    prev_duration: float | None = None,
) -> dict[str, Any]:
    """Normalize a single v1.0 shot dictionary."""
    shot = dict(raw_shot)
    shot.setdefault("id", f"SHOT_{idx:02d}")
    shot.setdefault("title", shot["id"])
    shot["duration"] = resolve_duration_value(
        shot.get("duration"),
        default_duration=5.0,
        duration_range=duration_range,
        prev_duration=prev_duration,
    )
    wf = str(shot.get("workflow") or "ref2va").strip().lower()
    if wf == "fl2va":
        wf = "i2v"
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
    if "asmr_last_ref" in shot and str(shot.get("asmr_last_ref") or "").strip():
        shot["asmr_last_ref"] = str(shot["asmr_last_ref"]).strip()
    else:
        shot.pop("asmr_last_ref", None)
    if "use_last_frame" in shot and shot.get("use_last_frame") is not None:
        shot["use_last_frame"] = bool(shot["use_last_frame"])
    else:
        shot.pop("use_last_frame", None)
    tk = str(shot.get("template_kind") or "").strip().lower()
    if tk in ITEM_PIPELINE_TEMPLATES:
        shot["template_kind"] = tk
    else:
        shot.pop("template_kind", None)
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

    subs = []
    for d in s.get("dialogue") or []:
        cue: dict[str, Any] = {
            "from": d.get("start_sec", 0),
            "to": d.get("end_sec", 0),
            "vi": d.get("subtitle_vi", ""),
        }
        en_val = str(d.get("subtitle_en", "") or "").strip()
        if en_val:
            cue["en"] = en_val
        subs.append(cue)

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

    duration_range = parse_duration_range(project.get("duration_range"))
    if duration_range is not None:
        lo, hi = duration_range
        project["duration_range"] = [int(lo) if lo.is_integer() else lo, int(hi) if hi.is_integer() else hi]

    assets = {
        ref_id: normalize_asset_v1(raw_asset)
        for ref_id, raw_asset in (data.get("assets") or {}).items()
    }
    shots: list[dict[str, Any]] = []
    prev_dur: float | None = None
    for idx, raw_shot in enumerate(data.get("shots") or [], start=1):
        norm_shot = normalize_shot_v1(
            raw_shot, idx=idx, duration_range=duration_range, prev_duration=prev_dur
        )
        prev_dur = float(norm_shot.get("duration") or 5.0)
        shots.append(norm_shot)

    out: dict[str, Any] = {
        "schema_version": "1.0",
        "project": project,
        "assets": assets,
        "shots": shots,
    }
    if data.get("template"):
        out["template"] = str(data["template"]).strip()
    return out


def _synthesize_asmr_edit_prompt(spec: dict[str, Any]) -> str:
    obj = str(spec.get("object_name") or "the object").strip()
    mat = str(spec.get("material") or "").strip()
    interior = str(spec.get("interior") or "detailed realistic solid cross-section interior").strip()
    tool = str(spec.get("tool") or "a sharp stainless steel chef's knife blade").strip()
    physics = str(spec.get("physics") or "").strip()

    mat_part = f" ({mat})" if mat else ""
    phys_part = f" {physics}" if physics else ""
    return (
        f"Edit the photograph in <Picture 1>. Keep ONLY the exact camera angle, lighting direction, "
        f"surface texture, background, and ambient shadows from <Picture 1> identical. "
        f"Slice the SINGLE intact {obj}{mat_part} from <Picture 1> vertically straight down the exact "
        f"front-to-back center plane into two open cut halves shifted slightly apart left and right in "
        f"their natural original orientation, with their freshly cut vertical cross-sections facing "
        f"obliquely INWARD toward each other across a narrow center V-gap (showing the interior in "
        f"realistic 3/4 oblique perspective—STRICTLY NEVER rotated 90 degrees flat toward the camera "
        f"like an open textbook diagram, and STRICTLY ONE total object cut clean through, NEVER "
        f"duplicated into two smaller intact objects or two intact round caps/lids/nozzles). Every part "
        f"along the cut plane (including any top cap, lid, nozzle, neck, walls, and base) must show an "
        f"uninterrupted planar vertical cut edge exposing realistic {interior}.{phys_part} Entering "
        f"diagonally from the bottom-right corner, ONLY the narrow angled steel tip of {tool} rests flat "
        f"on the surface pointing straight back INTO the center cut gap along the front-to-back cut "
        f"axis—NEVER lying broadside horizontally across the foreground—coated with realistic matching "
        f"cutting residue. Natural real-world lighting, realistic contact shadows, photorealistic macro "
        f"photograph, no text, no watermarks."
    )


def _synthesize_asmr_motion_prompt(spec: dict[str, Any], duration: float) -> str:
    obj = str(spec.get("object_name") or "the object").strip()
    mat = str(spec.get("material") or "").strip()
    interior = str(spec.get("interior") or "the detailed interior cross-section").strip()
    tool = str(spec.get("tool") or "a sharp stainless steel chef's knife").strip()
    physics = str(spec.get("physics") or "natural material resistance, subtle debris falling along the cut, and realistic weight as the halves part").strip()

    mat_part = f" ({mat})" if mat else ""
    t_mid = max(1.5, round(duration * 0.45, 1))
    t_split = max(t_mid + 1.0, round(duration * 0.78, 1))
    return (
        f"[Shot 1] Hyper-realistic close-up ASMR live-action footage transitioning smoothly from "
        f"Picture 1 at 0.00s to Picture 2 at the final frame, with static camera framing, natural "
        f"real-world lighting, and crisp macro focus. From 0.00s to 1.00s, {obj}{mat_part} rests "
        f"motionless as in Picture 1 while {tool} enters cleanly from above held strictly EDGE-ON "
        f"aligned front-to-back along the vertical center split plane (camera sees the narrow vertical "
        f"spine of the blade running straight away from the camera dividing left from right—STRICTLY "
        f"NEVER held broadside horizontally left-to-right across the frame) and touches the exact top "
        f"center seam. From 1.00s to {t_mid:.2f}s, steady downward pressure drives the edge-on blade "
        f"straight vertically along that exact front-to-back plane through the {obj}, showing {physics}. "
        f"From {t_mid:.2f}s to {t_split:.2f}s, the vertical blade reaches the base and wedges the left "
        f"half slightly left and the right half slightly right into a natural narrow V-gap while keeping "
        f"both halves in their original forward-facing orientation with cut faces facing obliquely inward "
        f"toward each other (NO impossible 90-degree rotation toward the camera), exposing {interior}. "
        f"From {t_split:.2f}s to the end frame, the blade pulls straight back along the same front-to-back "
        f"cut axis so only its narrow angled tip rests diagonally from the bottom-right corner pointing "
        f"into the center gap, settling precisely into the composition, crumbs/residue, lighting, and "
        f"shadows of Picture 2."
    )


def _is_laser_shot(shot: dict[str, Any], template_kind: str | None = None) -> bool:
    """Return True if a shot belongs to the `laser_cleaning` template."""
    tk = str(template_kind or shot.get("template_kind") or "").strip().lower()
    if tk in LASER_TEMPLATE_NAMES:
        return True
    sid = str(shot.get("id") or "").strip().upper()
    if sid.startswith("CLEAN_"):
        return True
    detail = str((shot.get("prompt") or {}).get("detail") or "").lower()
    if "laser" in detail and ("rust" in detail or "corrosion" in detail or "laser-cleaning" in detail or "vaporiz" in detail):
        return True
    return False


def _is_choice_shot(shot: dict[str, Any], template_kind: str | None = None) -> bool:
    """Return True if a shot belongs to the `choice_showcase` template."""
    tk = str(template_kind or shot.get("template_kind") or "").strip().lower()
    if tk in CHOICE_TEMPLATE_NAMES:
        return True
    sid = str(shot.get("id") or "").strip().upper()
    return sid.startswith("PICK_")


def _adapt_motion_for_single_frame_i2v(
    detail: str, is_laser: bool = False, is_choice: bool = False
) -> str:
    """Adapt a 2-frame FL2VA motion description cleanly for single-frame (First Frame only) I2V."""
    text = str(detail or "").strip()
    if not text:
        return text
    if is_choice:
        return text
    laser_mode = bool(is_laser) or (
        "laser" in text.lower()
        and ("rust" in text.lower() or "corrosion" in text.lower() or "laser-cleaning" in text.lower())
    )
    physics_phrase = (
        "authentic industrial laser-cleaning vaporization physics"
        if laser_mode
        else "authentic real-world cutting physics"
    )
    final_state_phrase = (
        "the completely laser-cleaned restored state"
        if laser_mode
        else "the cleanly bisected resting state"
    )
    text = re.sub(
        r"transitioning\s+smoothly\s+from\s+Picture\s+1\s+at\s+0\.00s\s+to\s+Picture\s+2\s+at\s+the\s+final\s+frame",
        f"starting seamlessly from Picture 1 at 0.00s and progressing naturally to the final frame with {physics_phrase}",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(
        r"transitioning\s+smoothly\s+from\s+Picture\s+1\s+to\s+Picture\s+2",
        f"starting seamlessly from Picture 1 and progressing naturally with {physics_phrase}",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(
        r"from\s+Picture\s+1\s+to\s+Picture\s+2",
        "starting from Picture 1",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(
        r",\s*matching\s+Picture\s+2(?:'s|’s)\s+exact\s+",
        ", naturally revealing ",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(
        r"matching\s+Picture\s+2(?:'s|’s)\s+",
        "naturally revealing ",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(
        r"\b(?:of|in|to)\s+Picture\s+2\b",
        "at the final resting state",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(
        r"<?Picture\s+2>?",
        final_state_phrase,
        text,
        flags=re.IGNORECASE,
    )
    return text


def get_shot_asmr_last_ref(
    shot: dict[str, Any], assets: dict[str, Any] | None = None
) -> str | None:
    """Return the associated `_LAST` asset ID for an ASMR shot if available."""
    explicit = str(shot.get("asmr_last_ref") or "").strip()
    if explicit and (assets is None or explicit in assets):
        return explicit
    sid = str(shot.get("id") or "").strip()
    if sid and assets and f"{sid}_LAST" in assets:
        return f"{sid}_LAST"
    return None


def is_shot_using_asmr_last_frame(
    shot: dict[str, Any], assets: dict[str, Any] | None = None
) -> bool:
    """Return True if the shot currently includes its ASMR last-frame asset in `refs`."""
    last_ref = get_shot_asmr_last_ref(shot, assets)
    if not last_ref:
        return False
    return last_ref in (shot.get("refs") or [])


def set_shot_asmr_last_frame(
    shot: dict[str, Any],
    enabled: bool,
    assets: dict[str, Any] | None = None,
    template_kind: str | None = None,
) -> bool:
    """Enable or disable the ASMR/Laser last frame for a single shot.

    Preserves the `_LAST` asset definition in `assets` and keeps `shot['prompt']['detail']`
    lossless so toggling Last Frame OFF <-> ON never loses prompts or edit references.
    Returns True if the shot supports a last-frame asset and was updated.
    """
    last_ref = get_shot_asmr_last_ref(shot, assets)
    if not last_ref:
        return False
    shot["asmr_last_ref"] = last_ref
    shot["use_last_frame"] = bool(enabled)

    refs = [str(r) for r in (shot.get("refs") or []) if str(r) != last_ref]
    if enabled:
        if len(refs) >= 1:
            refs.insert(1, last_ref)
        else:
            refs.append(last_ref)
    shot["refs"] = refs

    prompt = shot.setdefault("prompt", {})
    obj_label = str(shot.get("title") or shot.get("id") or "the object").strip()
    is_laser = _is_laser_shot(shot, template_kind=template_kind)
    if is_laser:
        shot["template_kind"] = "laser_cleaning"
        if enabled:
            prompt["subjects"] = (
                f"<Picture 1> is the corroded starting state of {obj_label} at 0.00s.\n"
                f"<Picture 2> is the completely laser-cleaned restored final state at the end frame."
            )
            prompt["summary"] = (
                f"ASMR industrial laser cleaning of {obj_label} smoothly bridging <Picture 1> to <Picture 2> "
                f"with realistic vaporization sparks, thin smoke wisps, and close-mic pulsed laser sound."
            )
            prompt["retention"] = (
                "Preserve exact camera framing, locked motionless object silhouette and position, workbench texture, "
                "background, and workshop lighting from <Picture 1> to <Picture 2> with zero hands, zero tools, "
                "and no text, subtitles, or watermarks."
            )
        else:
            prompt["subjects"] = (
                f"<Picture 1> is the corroded starting state of {obj_label} at 0.00s."
            )
            prompt["summary"] = (
                f"ASMR industrial laser cleaning of {obj_label} starting from <Picture 1> "
                f"with realistic vaporization sparks, thin smoke wisps, and close-mic pulsed laser sound."
            )
            prompt["retention"] = (
                "Preserve exact camera framing, locked motionless object silhouette and position, workbench texture, "
                "background, and workshop lighting from <Picture 1> with zero hands, zero tools, "
                "and no text, subtitles, or watermarks."
            )
    elif enabled:
        prompt["subjects"] = (
            f"<Picture 1> is the intact starting state of {obj_label} at 0.00s.\n"
            f"<Picture 2> is the cleanly bisected final state at the end frame."
        )
        prompt["summary"] = (
            f"ASMR cutting of {obj_label} smoothly bridging <Picture 1> to <Picture 2> "
            f"with realistic material physics and close-mic sound."
        )
        prompt["retention"] = (
            "Preserve exact camera framing, surface texture, background, lighting, and "
            "object proportions from <Picture 1> to <Picture 2> with no text, subtitles, or watermarks."
        )
    else:
        prompt["subjects"] = (
            f"<Picture 1> is the intact starting state of {obj_label} at 0.00s."
        )
        prompt["summary"] = (
            f"ASMR cutting of {obj_label} starting from <Picture 1> "
            f"with natural unforced real-world material physics and close-mic sound."
        )
        prompt["retention"] = (
            "Preserve exact camera framing, surface texture, background, lighting, and "
            "object proportions from <Picture 1> with no text, subtitles, or watermarks."
        )
    return True


def set_project_asmr_last_frame(data: dict[str, Any], enabled: bool) -> int:
    """Toggle ASMR/Laser last-frame usage for every eligible shot in `data`. Returns count updated."""
    assets = data.get("assets") or {}
    shots = data.get("shots") or []
    tmpl = str(data.get("template") or "").strip().lower() or None
    updated = 0
    for shot in shots:
        if set_shot_asmr_last_frame(shot, enabled, assets=assets, template_kind=tmpl):
            updated += 1
    proj = data.setdefault("project", {})
    proj["use_last_frame"] = bool(enabled)
    return updated


def _synthesize_laser_edit_prompt(spec: dict[str, Any]) -> str:
    obj = str(spec.get("object_name") or "the corroded metal object").strip()
    contam = str(spec.get("contamination") or "heavy flaky rust, oxidation, and dark grime").strip()
    clean_surf = str(
        spec.get("clean_surface") or "gleaming freshly restored bare satin metal with crisp original details"
    ).strip()
    return (
        f"Edit the exact photograph in <Picture 1>. Keep the exact camera angle, lens perspective, "
        f"object position, silhouette, proportions, surface engraving geometry, workbench texture, "
        f"background, and workshop lighting from <Picture 1> 100% locked and motionless—STRICTLY NO "
        f"rotation, NO shifting, NO resizing, NO hands, and NO tools in frame. Remove 100 percent of "
        f"the {contam} across the entire visible surface of {obj} so it is completely laser-cleaned "
        f"down to {clean_surf}. Maintain subtle realistic microscopic bare-metal grain and authentic "
        f"workshop contact shadows on the untouched bench beneath. Photorealistic real-life restoration "
        f"photograph, no text, no watermarks."
    )


def _synthesize_laser_motion_prompt(spec: dict[str, Any], duration: float) -> str:
    obj = str(spec.get("object_name") or "the heavily rusted object").strip()
    contam = str(spec.get("contamination") or "thick flaky rust and dark corrosion").strip()
    clean_surf = str(
        spec.get("clean_surface") or "gleaming freshly stripped bare metal"
    ).strip()
    beam = str(
        spec.get("laser_beam") or "a razor-thin horizontal pulsating bright white-cyan industrial cleaning laser scan line"
    ).strip()
    effects = str(
        spec.get("physics")
        or "intense pinpoint orange-white vaporization sparks and thin wisps of pale smoke rising upward as corrosion vaporizes instantaneously"
    ).strip()

    actual_sec = snap_h3_frames(duration) / 24.0
    t1 = round(actual_sec * 0.12, 2)
    t2 = round(actual_sec * 0.52, 2)
    t3 = round(actual_sec * 0.86, 2)
    return (
        f"[Shot 1] Hyper-realistic close-up macro industrial laser-cleaning ASMR live-action video "
        f"transitioning smoothly from Picture 1 at 0.00s to Picture 2 at the final frame, filmed on a "
        f"locked-off static tripod camera with crisp workshop lighting, zero human hands and zero handheld "
        f"tools in frame, no cuts. From 0.00s to {t1:.2f}s, the corroded {obj} covered in {contam} rests "
        f"completely motionless on the workbench exactly as in Picture 1 while {beam} enters from above "
        f"out of frame and locks cleanly onto the top edge. From {t1:.2f}s to {t2:.2f}s, the intense narrow "
        f"horizontal laser line sweeps smoothly and steadily downward pass by pass across the upper half "
        f"of the completely stationary object, producing {effects} and leaving a razor-sharp clean boundary "
        f"revealing {clean_surf}. From {t2:.2f}s to {t3:.2f}s, the laser scan line continues sweeping "
        f"steadily down across the remaining lower half, vaporizing the final patches of {contam} into "
        f"thin drifting smoke until 100 percent of the surface gleams cleanly. From {t3:.2f}s to "
        f"{actual_sec:.2f}s, the laser beam switches off cleanly at the bottom edge while the last pale "
        f"smoke wisps dissipate upward, revealing the completely spotless restored {obj} resting motionless "
        f"in the exact lighting, proportions, and composition of Picture 2."
    )


def _synthesize_choice_motion_prompt(spec: dict[str, Any], duration: float) -> str:
    scene = str(spec.get("scene_name") or spec.get("subject") or "the breathtaking real-world scene").strip()
    setting = str(spec.get("setting") or "richly detailed photorealistic environment").strip()
    camera_move = str(
        spec.get("camera_move")
        or "ultra-smooth slow steady forward dolly-in glide with subtle cinematic parallax"
    ).strip()
    living = str(
        spec.get("living_details")
        or "natural atmospheric motion, gentle light shimmer, subtle water or wind movement, and authentic micro-details"
    ).strip()
    lighting = str(
        spec.get("lighting_mood") or "cinematic natural photorealistic lighting with rich depth of field"
    ).strip()

    actual_sec = snap_h3_frames(duration) / 24.0
    t1 = round(actual_sec * 0.34, 2)
    t2 = round(actual_sec * 0.72, 2)
    return (
        f"[Shot 1] Ultra-photorealistic cinematic live-action showcase video starting seamlessly from "
        f"Picture 1 at 0.00s, filmed on an ARRI Alexa 35mm wide-angle cinema lens with {lighting}, "
        f"single continuous unbroken take, no cuts, no sudden morphing, zero on-screen text or UI. "
        f"From 0.00s to {t1:.2f}s, the camera initiates {camera_move} into {scene} ({setting}) while "
        f"natural environmental life begins moving softly—{living}. From {t1:.2f}s to {t2:.2f}s, "
        f"the steady hypnotic camera motion deepens perspective and reveals intricate real-world textures, "
        f"authentic reflections, and rich atmospheric depth across the entire frame. From {t2:.2f}s to "
        f"{actual_sec:.2f}s, the camera eases into a serene breathtaking hero framing as the ambient "
        f"environmental motion continues smoothly and naturally to the final frame."
    )


def _synthesize_choice_music_prompt(spec: dict[str, Any], duration: float) -> str:
    actual_sec = snap_h3_frames(duration) / 24.0
    fade_len = min(2.0, max(1.5, round(actual_sec * 0.18, 2)))
    fade_start = max(0.5, round(actual_sec - fade_len, 2))
    mood = str(spec.get("music_mood") or spec.get("lighting_mood") or "cinematic atmospheric calm").strip()
    return (
        f"Subtle expressive instrumental background music evoking {mood} at low supportive volume beneath "
        f"the natural ambient soundscape (no vocals, no lyrics); fades in gently from 0.00s, swells softly "
        f"through the middle, and executes a smooth gradual fade-out (decrescendo) from {fade_start:.2f}s "
        f"down to quiet silence by {actual_sec:.2f}s to transition cleanly into the next choice."
    )


def _build_asmr_item_assets_and_shot(
    item: dict[str, Any],
    idx: int,
    used_shot_ids: set[str],
    default_duration: float = 6.0,
    default_preset: str = "asmr_fast",
    default_music: str = "N/A",
    default_use_last_frame: bool = False,
    duration_range: tuple[float, float] | None = None,
    prev_duration: float | None = None,
    template_kind: str = "asmr_cut_half",
) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    """Compile one `asmr_cut_half`, `laser_cleaning`, or `choice_showcase` item into `(assets_dict, v1_shot_dict)`."""
    is_choice = template_kind == "choice_showcase" or "choice_spec" in item
    is_laser = (not is_choice) and (template_kind == "laser_cleaning" or "cleaning_spec" in item)
    default_prefix = "PICK" if is_choice else ("CLEAN" if is_laser else "CUT")
    raw_id = str(item.get("id") or f"{default_prefix}_{idx:02d}").strip()
    item_id = make_unique_id(raw_id, used_shot_ids)
    used_shot_ids.add(item_id)

    title = str(item.get("title") or item_id).strip()
    duration = resolve_duration_value(
        item.get("duration"),
        default_duration=default_duration,
        duration_range=duration_range,
        prev_duration=prev_duration,
    )
    preset = str(
        item.get("quality_preset") or item.get("action_preset") or default_preset
    ).strip().lower()
    if is_choice and isinstance(item.get("choice_spec"), dict):
        spec = item.get("choice_spec") or {}
    elif is_laser and isinstance(item.get("cleaning_spec"), dict):
        spec = item.get("cleaning_spec") or {}
    elif isinstance(item.get("cutting_spec"), dict):
        spec = item.get("cutting_spec") or {}
    else:
        spec = {}

    # 1. First Frame asset
    raw_first = item.get("first_frame")
    if isinstance(raw_first, str):
        first_cfg: dict[str, Any] = {"source": "local", "file": raw_first.strip()}
    elif isinstance(raw_first, dict):
        first_cfg = dict(raw_first)
    else:
        first_cfg = {}

    first_gen_prompt = str(first_cfg.get("gen_prompt") or first_cfg.get("prompt") or "").strip()
    first_source_mode = _normalize_source_mode(
        first_cfg.get("source") or first_cfg.get("source_mode"),
        default="auto" if first_gen_prompt else "local",
    )
    first_file = str(first_cfg.get("file") or "").strip() or f"{item_id}_FIRST.png"
    first_crop = bool(first_cfg.get("crop_to_aspect", True))

    first_asset_id = f"{item_id}_FIRST"
    first_asset: dict[str, Any] = {
        "type": "start_frame",
        "file": first_file,
        "remove_bg": False,
        "source_mode": first_source_mode,
        "crop_to_aspect": first_crop,
    }
    if first_gen_prompt:
        first_asset["gen_prompt"] = first_gen_prompt

    # 2. Last Frame asset (pure 1-frame I2V for choice_showcase unless explicitly supplied)
    raw_last = item.get("last_frame")
    has_explicit_last = bool(raw_last) and (
        isinstance(raw_last, str)
        or (
            isinstance(raw_last, dict)
            and str(raw_last.get("source") or raw_last.get("source_mode") or "").strip().lower() != "none"
        )
    )
    include_last_asset = (not is_choice) or has_explicit_last
    last_explicit_none = (raw_last is None and "last_frame" in item) or (is_choice and not has_explicit_last)

    item_assets: dict[str, dict[str, Any]] = {
        first_asset_id: normalize_asset_v1(first_asset),
    }
    last_asset_id: str | None = None
    item_use_last = False

    if include_last_asset:
        if isinstance(raw_last, str):
            last_cfg: dict[str, Any] = {"source": "local", "file": raw_last.strip()}
        elif isinstance(raw_last, dict):
            last_cfg = dict(raw_last)
        else:
            last_cfg = {}

        raw_last_src = str(last_cfg.get("source") or last_cfg.get("source_mode") or "").strip().lower()
        if raw_last_src == "none":
            last_explicit_none = True
        last_source_mode = _normalize_source_mode(
            None if raw_last_src == "none" else raw_last_src,
            default="auto",
        )
        last_file = str(last_cfg.get("file") or "").strip() or f"{item_id}_LAST.png"
        last_crop = bool(last_cfg.get("crop_to_aspect", True))
        last_prompt = str(
            last_cfg.get("edit_prompt") or last_cfg.get("gen_prompt") or last_cfg.get("prompt") or ""
        ).strip()
        if not last_prompt and last_source_mode != "local" and spec and not is_choice:
            last_prompt = (
                _synthesize_laser_edit_prompt(spec)
                if is_laser
                else _synthesize_asmr_edit_prompt(spec)
            )

        if item.get("use_last_frame") is not None:
            item_use_last = bool(item["use_last_frame"])
        elif last_explicit_none:
            item_use_last = False
        else:
            item_use_last = bool(default_use_last_frame)

        last_asset_id = f"{item_id}_LAST"
        last_asset: dict[str, Any] = {
            "type": "start_frame",
            "file": last_file,
            "remove_bg": False,
            "source_mode": last_source_mode,
            "crop_to_aspect": last_crop,
        }
        if last_source_mode != "local":
            last_asset["edit_refs"] = [first_asset_id]
            last_asset["edit_refs_required"] = True
        if last_prompt:
            last_asset["gen_prompt"] = last_prompt
        item_assets[last_asset_id] = normalize_asset_v1(last_asset)

    # 3. Video Shot (I2V first_frame only by default; FL2VA first+last when enabled)
    vp = item.get("video_prompt") if isinstance(item.get("video_prompt"), dict) else {}
    motion = str(
        vp.get("motion")
        or vp.get("detail")
        or vp.get("integrated_multimodal_description")
        or ""
    ).strip()
    if not motion and spec:
        if is_choice:
            motion = _synthesize_choice_motion_prompt(spec, duration)
        elif is_laser:
            motion = _synthesize_laser_motion_prompt(spec, duration)
        else:
            motion = _synthesize_asmr_motion_prompt(spec, duration)

    sound = str(vp.get("sound") or vp.get("overall_soundscape") or spec.get("audio") or "").strip()
    raw_music = str(vp.get("music") or vp.get("non_diegetic_music") or "").strip()
    if not raw_music and is_choice and spec:
        music = _synthesize_choice_music_prompt(spec, duration)
    else:
        music = str(raw_music or default_music or "N/A").strip()

    prompt_dict: dict[str, Any] = {
        "subjects": "",
        "summary": "",
        "retention": "",
        "detail": motion,
        "sound": sound,
    }
    if music:
        prompt_dict["music"] = music

    shot: dict[str, Any] = {
        "id": item_id,
        "title": title,
        "duration": duration,
        "workflow": "i2v",
        "refs": [first_asset_id],
        "prompt": prompt_dict,
        "subs": list(item.get("subs") or []),
    }
    if last_asset_id is not None:
        shot["asmr_last_ref"] = last_asset_id
        shot["use_last_frame"] = item_use_last
    if is_choice:
        shot["template_kind"] = "choice_showcase"
    elif is_laser:
        shot["template_kind"] = "laser_cleaning"
    if preset in VALID_ACTION_PRESETS and preset != "default":
        shot["action_preset"] = preset

    if is_choice and last_asset_id is None:
        prompt_dict["subjects"] = f"<Picture 1> is the photorealistic opening frame of {title} at 0.00s."
        prompt_dict["summary"] = (
            f"Ultra-photorealistic cinematic living showcase of {title} starting from <Picture 1> "
            f"with smooth slow camera glide, rich living atmospheric details, and immersive ambient sound."
        )
        prompt_dict["retention"] = (
            "Preserve exact photorealistic architecture, materials, lighting, and perspective from "
            "<Picture 1> with zero morphing, zero cuts, and no text, subtitles, or watermarks."
        )
    else:
        set_shot_asmr_last_frame(
            shot,
            item_use_last,
            assets=item_assets,
            template_kind="laser_cleaning" if is_laser else ("choice_showcase" if is_choice else "asmr_cut_half"),
        )
    return item_assets, normalize_shot_v1(shot, idx=idx)


def _convert_asmr_cut_half(raw: dict[str, Any], fallback_id: str) -> dict[str, Any]:
    """Convert an `asmr_cut_half`, `laser_cleaning`, or `choice_showcase` JSON script into normalized v1.0 schema."""
    if is_choice_showcase_script(raw):
        template_kind = "choice_showcase"
    elif is_laser_cleaning_script(raw):
        template_kind = "laser_cleaning"
    else:
        template_kind = "asmr_cut_half"

    raw_proj = raw.get("project") if isinstance(raw.get("project"), dict) else {}
    project_id = str(raw_proj.get("id") or fallback_id).strip() or fallback_id
    title = str(raw_proj.get("title") or project_id).strip()
    aspect_ratio = str(raw_proj.get("aspect_ratio") or "9:16").strip() or "9:16"
    if template_kind == "choice_showcase":
        default_style = (
            "Ultra-photorealistic cinematic 8K live-action showcase video, slow hypnotic camera glide, "
            "authentic natural materials and atmospheric micro-motion, immersive ambient soundscape with tailored "
            "instrumental background music that fades out smoothly at the end of each choice."
        )
        default_music_fallback = (
            "Tailored atmospheric instrumental background music at gentle volume beneath natural ambience (no lyrics), "
            "fading in softly at 0.00s and fading out smoothly over the final 1.8 seconds for a seamless transition."
        )
    elif template_kind == "laser_cleaning":
        default_style = (
            "Hyper-realistic macro industrial laser rust-cleaning ASMR footage, stationary object, crisp raster laser beam, "
            "sparks and smoke, close-mic pulsed laser audio only, no music."
        )
        default_music_fallback = "N/A"
    else:
        default_style = (
            "Hyper-realistic macro ASMR studio video, natural physics, crisp close-mic diegetic cutting audio, no music."
        )
        default_music_fallback = "N/A"
    style = str(raw_proj.get("style") or default_style).strip()
    non_diegetic_music = str(raw_proj.get("non_diegetic_music") or default_music_fallback).strip()
    duration_range = parse_duration_range(
        raw_proj.get("duration_range") or raw_proj.get("random_duration_range")
    )
    raw_def_dur = raw_proj.get("default_duration")
    if duration_range is None and isinstance(raw_def_dur, (str, list, tuple, dict)):
        parsed_def_r = parse_duration_range(raw_def_dur)
        if parsed_def_r is not None:
            duration_range = parsed_def_r
        elif isinstance(raw_def_dur, str) and raw_def_dur.strip().lower() in ("random", "rand", "auto"):
            duration_range = (8.0, 12.0) if template_kind == "choice_showcase" else DEFAULT_RANDOM_DURATION_RANGE
    if duration_range is None and template_kind == "choice_showcase" and raw_def_dur is None:
        duration_range = (8.0, 12.0)

    default_duration = (
        float(raw_def_dur)
        if isinstance(raw_def_dur, (int, float)) and not isinstance(raw_def_dur, bool) and float(raw_def_dur) > 0
        else (10.0 if template_kind == "choice_showcase" else 6.0)
    )
    default_preset = str(
        raw_proj.get("quality_preset")
        or raw_proj.get("default_preset")
        or raw_proj.get("default_action_preset")
        or "asmr_fast"
    ).strip().lower()
    default_use_last_frame = bool(raw_proj.get("use_last_frame", False))

    assets: dict[str, dict[str, Any]] = {}
    if isinstance(raw.get("assets"), dict):
        for ref_id, ainfo in raw["assets"].items():
            if isinstance(ainfo, dict):
                assets[str(ref_id)] = normalize_asset_v1(ainfo)

    raw_items = raw.get("items") if isinstance(raw.get("items"), list) else (raw.get("choices") or [])
    shots: list[dict[str, Any]] = []
    used_shot_ids: set[str] = set()
    prev_dur: float | None = None
    for idx, item in enumerate(raw_items, start=1):
        if not isinstance(item, dict):
            raise ValueError(f"Mục thứ {idx} trong 'items' phải là object JSON.")
        item_assets, shot = _build_asmr_item_assets_and_shot(
            item=item,
            idx=idx,
            used_shot_ids=used_shot_ids,
            default_duration=default_duration,
            default_preset=default_preset,
            default_music=non_diegetic_music,
            default_use_last_frame=default_use_last_frame,
            duration_range=duration_range,
            prev_duration=prev_dur,
            template_kind=template_kind,
        )
        prev_dur = float(shot.get("duration") or default_duration)
        assets.update(item_assets)
        shots.append(shot)

    proj_out: dict[str, Any] = {
        "id": project_id,
        "title": title,
        "aspect_ratio": aspect_ratio,
        "style": style,
        "non_diegetic_music": non_diegetic_music,
        "use_last_frame": default_use_last_frame,
    }
    if "show_item_title" in raw_proj:
        proj_out["show_item_title"] = bool(raw_proj["show_item_title"])
    elif template_kind == "choice_showcase":
        proj_out["show_item_title"] = True
    choice_hook = str(raw_proj.get("choice_hook") or raw_proj.get("question_hook") or "").strip()
    if choice_hook:
        proj_out["choice_hook"] = choice_hook
    if "audio_fade_out_sec" in raw_proj:
        try:
            proj_out["audio_fade_out_sec"] = max(0.0, float(raw_proj["audio_fade_out_sec"]))
        except (TypeError, ValueError):
            pass
    elif template_kind == "choice_showcase":
        proj_out["audio_fade_out_sec"] = 1.8
    if "audio_fade_in_sec" in raw_proj:
        try:
            proj_out["audio_fade_in_sec"] = max(0.0, float(raw_proj["audio_fade_in_sec"]))
        except (TypeError, ValueError):
            pass
    elif template_kind == "choice_showcase":
        proj_out["audio_fade_in_sec"] = 0.35
    if duration_range is not None:
        lo, hi = duration_range
        proj_out["duration_range"] = [int(lo) if lo.is_integer() else lo, int(hi) if hi.is_integer() else hi]

    return {
        "schema_version": "1.0",
        "template": template_kind,
        "project": proj_out,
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
        used_ids: set[str] = set()
        for idx, item in enumerate(parsed, start=1):
            if not isinstance(item, dict):
                raise ValueError(f"Phần tử thứ {idx} không phải object JSON.")
            if (
                "first_frame" in item
                or "last_frame" in item
                or "cutting_spec" in item
                or "cleaning_spec" in item
                or "choice_spec" in item
            ):
                tkind = (
                    "choice_showcase"
                    if "choice_spec" in item
                    else ("laser_cleaning" if "cleaning_spec" in item else "asmr_cut_half")
                )
                item_assets, shot = _build_asmr_item_assets_and_shot(
                    item, idx, used_ids, template_kind=tkind
                )
                imported_assets.update(item_assets)
                imported_shots.append(shot)
            else:
                shot = _normalize_any_shot(item, idx=idx)
                used_ids.add(str(shot.get("id") or ""))
                imported_shots.append(shot)
    elif isinstance(parsed, dict):
        if is_asmr_cut_half_script(parsed):
            converted = _convert_asmr_cut_half(parsed, "asmr_import")
            imported_assets.update(converted.get("assets") or {})
            imported_shots.extend(converted.get("shots") or [])
        elif "shots" in parsed and isinstance(parsed["shots"], list):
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
        elif (
            "first_frame" in parsed
            or "last_frame" in parsed
            or "cutting_spec" in parsed
            or "cleaning_spec" in parsed
            or "choice_spec" in parsed
        ):
            tkind = (
                "choice_showcase"
                if "choice_spec" in parsed
                else ("laser_cleaning" if "cleaning_spec" in parsed else "asmr_cut_half")
            )
            item_assets, shot = _build_asmr_item_assets_and_shot(
                parsed, 1, set(), template_kind=tkind
            )
            imported_assets.update(item_assets)
            imported_shots.append(shot)
        else:
            imported_shots.append(_normalize_any_shot(parsed, idx=1))
    else:
        raise ValueError("JSON gốc phải là một object cảnh, mảng cảnh, hoặc gói {assets, shots}.")

    if not imported_shots:
        raise ValueError("Không tìm thấy cảnh nào trong JSON.")
    return imported_shots, imported_assets


def load_script(path: pathlib.Path | str) -> dict[str, Any]:
    """Load a standardized (v1.0), `asmr_cut_half`, or legacy MiniMax H3 script JSON file."""
    p = pathlib.Path(path)
    raw = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("Script JSON root must be an object.")

    fallback_id = re.sub(r"[^a-zA-Z0-9_-]+", "_", p.stem).strip("_") or "h3_project"
    if is_asmr_cut_half_script(raw):
        return _convert_asmr_cut_half(raw, fallback_id)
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
    """Compile the structured shot prompt into MiniMax H3 raw prompt text (ref2va or fl2va/i2v/t2v)."""
    p = shot.get("prompt") or {}
    wf = str(shot.get("workflow") or "ref2va").strip().lower()

    if wf in ("i2v", "fl2va", "t2v"):
        dur_sec = float(shot.get("duration") or 5.0)
        actual_sec = snap_h3_frames(dur_sec) / 24.0
        refs = list(shot.get("refs") or [])

        detail = str(
            p.get("detail") or p.get("integrated_multimodal_description") or ""
        ).strip()
        if wf != "t2v" and len(refs) == 1 and detail:
            detail = _adapt_motion_for_single_frame_i2v(
                detail,
                is_laser=_is_laser_shot(shot),
                is_choice=_is_choice_shot(shot),
            )
        sound = str(p.get("sound") or "").strip() or "N/A"
        if detail:
            detail, sound_rescaled = _rescale_timeline_timestamps(
                detail, "" if sound == "N/A" else sound, actual_sec
            )
            if sound != "N/A":
                sound = sound_rescaled
        if detail and "[Shot " not in detail:
            detail = f"[Shot 1] {detail}"

        music = str(p.get("music") or project.get("non_diegetic_music") or "N/A").strip()

        align_line = ""
        if wf != "t2v" and len(refs) >= 2:
            align_line = (
                "How the reference pictures align with the target video — "
                "Picture 1 (from Shot 1) aligns with the 0.00-second mark of the target video; "
                f"Picture 2 (from Shot 1) aligns with the {actual_sec:.2f}-second mark of the target video."
            )
        elif wf != "t2v" and len(refs) == 1:
            align_line = (
                "How the reference pictures align with the target video — "
                "Picture 1 (from Shot 1) aligns with the 0.00-second mark of the target video."
            )

        body = "\n".join(
            [
                f"integrated_multimodal_description: {detail}",
                f"overall_soundscape: {sound}",
                f"non_diegetic_music: {music}",
            ]
        )
        return f"{align_line}\n\n{body}" if align_line else body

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

    active_asmr_refs: set[str] | None = None
    if data.get("template") in ITEM_PIPELINE_TEMPLATES:
        active_asmr_refs = set()
        for s in shots:
            for r in s.get("refs") or []:
                active_asmr_refs.add(str(r))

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
            if not exists and (active_asmr_refs is None or ref_id in active_asmr_refs):
                missing_assets.append(ref_id)

    dep_graph: dict[str, set[str]] = {}
    for s_idx, shot in enumerate(shots):
        sid = str(shot.get("id", "?"))
        issues: list[str] = []

        duration = float(shot.get("duration", 0))
        if duration <= 0:
            issues.append("Thời lượng phải lớn hơn 0 giây.")

        wf = str(shot.get("workflow") or "ref2va").strip().lower()
        req_keys = ("detail", "sound") if wf in ("i2v", "fl2va", "t2v") else REQUIRED_PROMPT_KEYS
        prompt = shot.get("prompt") or {}
        for k in req_keys:
            if not str(prompt.get(k, "")).strip():
                issues.append(f"Thiếu nội dung prompt.{k}.")

        refs = list(shot.get("refs") or [])
        if wf in ("i2v", "fl2va"):
            if len(refs) == 0:
                warnings.append(
                    f"{sid}: Cảnh FL2VA/I2V chưa có ảnh tham chiếu (cần first_frame và nên có last_frame)."
                )
            elif len(refs) > 2:
                warnings.append(
                    f"{sid}: Workflow {wf} chỉ sử dụng tối đa 2 ảnh (refs[0]=first_frame, refs[1]=last_frame), hiện đang có {len(refs)} ảnh."
                )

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
                src_note = " (ảnh chụp thật - local)" if assets[ref_id].get("source_mode") == "local" else ""
                issues.append(f"<Picture {r_idx}> ({ref_id}): thiếu file '{assets[ref_id].get('file')}'{src_note}.")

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

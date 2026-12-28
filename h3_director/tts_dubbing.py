"""Local & neural Vietnamese TTS dubbing engine synchronized to VietSub / .SRT timelines.

Supports:
- VieNeu-TTS v3 Turbo (48 kHz, local NVIDIA GPU / CPU ONNX, preset voices + 3-8s voice cloning)
- Microsoft Edge-TTS (free neural Vietnamese fallback: NamMinhNeural, HoaiMyNeural)
"""

from __future__ import annotations

import asyncio
import dataclasses
import hashlib
import io
import json
import pathlib
import re
import threading
from typing import Any, Callable

import numpy as np

try:
    import av
except ImportError:  # pragma: no cover
    av = None  # type: ignore[assignment]

try:
    import librosa
except ImportError:  # pragma: no cover
    librosa = None  # type: ignore[assignment]

try:
    import soundfile as sf
except ImportError:  # pragma: no cover
    sf = None  # type: ignore[assignment]


TTS_ENGINE_PRESETS: dict[str, str] = {
    "VieNeu-TTS v3 Turbo (GPU Local / Clone giọng)": "vieneu",
    "Edge-TTS (Microsoft — Miễn phí siêu nhanh)": "edge",
}
TTS_ENGINE_LABEL_BY_KEY: dict[str, str] = {v: k for k, v in TTS_ENGINE_PRESETS.items()}

EDGE_VOICE_PRESETS: dict[str, str] = {
    "Nam Việt — NamMinh (Edge)": "vi-VN-NamMinhNeural",
    "Nữ Việt — HoaiMy (Edge)": "vi-VN-HoaiMyNeural",
}
EDGE_VOICE_LABEL_BY_ID: dict[str, str] = {v: k for k, v in EDGE_VOICE_PRESETS.items()}

VIENEU_AUTO_VOICE_LABEL = "Tự động (Giọng mặc định VieNeu)"
PV_VOICE_SAME_LABEL = "Dùng chung giọng chính (1 giọng)"

_PURE_SFX_CAPTION_RE = re.compile(
    r"^\s*[\(\[\{（【].*[\)\]\}）】]\s*$"
)
_INLINE_PAREN_SFX_RE = re.compile(
    r"\([^)]{0,32}[!\?💥🔥⚡🌋🦈🔔❄️🌪️🦖🪙💦💨🌀✨😱😵🤢🖱️🩴🐱🍽️🛵🦎🧋📅🪑🐓🔌🪖🐜]+\)"
)
_SPEAKER_PREFIX_RE = re.compile(r"^\s*(?:PV|MC|NGƯỜI DẪN|HOST|NỮ)\s*[:：]\s*", flags=re.IGNORECASE)
_ALT_MALE_PREFIX_RE = re.compile(r"^\s*(?:NAM)\s*[:：]\s*", flags=re.IGNORECASE)
_EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001FAFF"
    "\U00002600-\U000027BF"
    "\U0000FE00-\U0000FE0F"
    "\U0001F1E0-\U0001F1FF"
    "]+",
    flags=re.UNICODE,
)
_THOUSANDS_DOT_RE = re.compile(r"\b(\d{1,3})\.(\d{3})(?!\d)")
_UNIT_METERS_RE = re.compile(r"(\d+)\s*m\b", flags=re.IGNORECASE)
_PER_MONTH_RE = re.compile(r"/\s*tháng\b", flags=re.IGNORECASE)
_TIME_MIDNIGHT_RE = re.compile(r"\b00:00\b")


@dataclasses.dataclass
class TtsDubConfig:
    """Configuration for generating synchronized Vietnamese voiceover from SRT/VietSub."""

    enabled: bool = False
    engine: str = "vieneu"  # "vieneu" | "edge"
    voice: str = ""  # Main voice (subject / narrator): VieNeu preset name or Edge-TTS voice id
    pv_voice: str = ""  # Optional second voice for lines prefixed with "PV:" / "MC:" / "NỮ:"
    ref_audio_path: str = ""  # Optional 3-8s sample audio path for VieNeu voice cloning (main voice)
    speed: float = 1.0  # Base speech speed multiplier (0.8 .. 1.35)
    max_fit_speed: float = 1.25  # Max automatic pitch-preserving speedup to fit SRT slot
    voice_volume: float = 1.05  # Output voice gain
    sfx_duck_level: float = 0.42  # H3 SFX/ambient gain during speech (0.0 .. 1.0; 0.0 = mute H3 speech)
    bgm_duck_level: float = 0.40  # BGM multiplier during speech (0.1 .. 1.0)
    skip_sfx_captions: bool = True  # Skip "(RẦM!! 💥)" captions and strip emojis
    merge_shot_cues: bool = True  # Merge consecutive cues in same shot/speaker for seamless breath & prosody


_TRAILING_PUNCT = (".", "!", "?", ",", ";", ":", "…")


def _join_vietnamese_clauses(prev_text: str, next_text: str) -> str:
    """Join two consecutive Vietnamese caption clauses smoothly for single-pass TTS synthesis."""
    a = str(prev_text or "").strip()
    b = str(next_text or "").strip()
    if not a:
        return b
    if not b:
        return a
    if a.endswith(_TRAILING_PUNCT):
        return f"{a} {b}"
    # Lowercase continuation means the caption broke mid-sentence
    if b[0].islower():
        return f"{a} {b}"
    return f"{a}. {b}"


def group_speakable_cues(
    entries: list[Any],
    *,
    skip_sfx_captions: bool = True,
    merge_shot_cues: bool = True,
    max_gap_sec: float = 0.85,
    max_merged_chars: int = 240,
) -> list[tuple[float, float, str, bool]]:
    """Convert subtitle entries into speakable TTS groups, merging same-shot/speaker cues seamlessly.

    Returns:
        List of `(start_sec, end_sec, text, is_pv)` tuples.
    """
    ordered = sorted(entries, key=lambda e: (float(e.start_sec), float(e.end_sec)))
    if not merge_shot_cues:
        out_single: list[tuple[float, float, str, bool]] = []
        for ent in ordered:
            raw_text = getattr(ent, "text", "")
            is_pv = is_pv_speaker_caption(raw_text)
            cleaned = clean_caption_for_tts(raw_text, skip_sfx_captions=skip_sfx_captions)
            if not cleaned:
                continue
            out_single.append(
                (max(0.0, float(ent.start_sec)), max(0.0, float(ent.end_sec)), cleaned, is_pv)
            )
        return out_single

    groups: list[tuple[float, float, str, bool]] = []
    cur_start = 0.0
    cur_end = 0.0
    cur_text = ""
    cur_is_pv = False
    cur_shot_id = ""
    has_cur = False

    def _flush() -> None:
        nonlocal has_cur
        if has_cur and cur_text:
            groups.append((cur_start, cur_end, cur_text, cur_is_pv))
        has_cur = False

    for ent in ordered:
        raw_text = getattr(ent, "text", "")
        is_pv = is_pv_speaker_caption(raw_text)
        cleaned = clean_caption_for_tts(raw_text, skip_sfx_captions=skip_sfx_captions)
        if not cleaned:
            # Always break group across pure SFX captions so SFX plays in full silence
            _flush()
            continue

        st = max(0.0, float(ent.start_sec))
        en = max(st, float(ent.end_sec))
        sid = str(getattr(ent, "shot_id", "") or "").strip()

        can_merge = False
        if has_cur and is_pv == cur_is_pv:
            gap = st - cur_end
            if sid and cur_shot_id:
                same_scope = sid == cur_shot_id and gap <= max_gap_sec
            elif not sid and not cur_shot_id:
                same_scope = gap <= 0.45 and (en - cur_start) <= 9.5
            else:
                same_scope = False
            if same_scope:
                candidate = _join_vietnamese_clauses(cur_text, cleaned)
                if len(candidate) <= max_merged_chars:
                    cur_end = max(cur_end, en)
                    cur_text = candidate
                    can_merge = True

        if not can_merge:
            _flush()
            cur_start = st
            cur_end = en
            cur_text = cleaned
            cur_is_pv = is_pv
            cur_shot_id = sid
            has_cur = True

    _flush()
    return groups


_VIENEU_LOCK = threading.Lock()
_VIENEU_INSTANCE: Any = None
_VIENEU_DEVICE_INFO: str = ""


def is_pv_speaker_caption(text: str) -> bool:
    """Return True if caption begins with a reporter/female speaker prefix (PV:, MC:, NỮ:, HOST:)."""
    return bool(_SPEAKER_PREFIX_RE.match(str(text or "")))


def clean_caption_for_tts(text: str, *, skip_sfx_captions: bool = True) -> str:
    """Clean a VietSub caption into natural spoken Vietnamese for TTS synthesis."""
    raw = str(text or "").strip()
    if not raw:
        return ""
    # Flatten multiline captions
    raw = re.sub(r"\s*\n+\s*", " ", raw).strip()
    if skip_sfx_captions and _PURE_SFX_CAPTION_RE.match(raw):
        return ""
    cleaned = _SPEAKER_PREFIX_RE.sub("", raw)
    cleaned = _ALT_MALE_PREFIX_RE.sub("", cleaned)
    if skip_sfx_captions:
        cleaned = _INLINE_PAREN_SFX_RE.sub(" ", cleaned)
    cleaned = _EMOJI_RE.sub(" ", cleaned)
    # Normalize common Vietnamese shorthand for crisp TTS pronunciation
    cleaned = _TIME_MIDNIGHT_RE.sub("không giờ", cleaned)
    cleaned = _PER_MONTH_RE.sub(" một tháng", cleaned)
    # Convert 5.000 -> 5000 (Vietnamese thousand separator)
    prev = None
    while prev != cleaned:
        prev = cleaned
        cleaned = _THOUSANDS_DOT_RE.sub(r"\1\2", cleaned)
    cleaned = _UNIT_METERS_RE.sub(r"\1 mét", cleaned)
    cleaned = cleaned.replace("—", ", ").replace("–", ", ")
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" -—–")
    # Skip if nothing speakable (letters/digits) remains
    if not re.search(r"[0-9A-Za-zÀ-ỹ]", cleaned):
        return ""
    return cleaned


def _decode_audio_bytes_to_mono(data: bytes, target_sr: int = 48000) -> np.ndarray:
    """Decode encoded audio bytes (MP3/WAV/OGG) to 1D float32 mono at target_sr using PyAV."""
    if av is None:
        raise RuntimeError("Thiếu PyAV (`av`) để giải mã âm thanh TTS.")
    chunks: list[np.ndarray] = []
    resamp = av.AudioResampler(format="fltp", layout="mono", rate=target_sr)
    with av.open(io.BytesIO(data)) as container:
        if not container.streams.audio:
            return np.zeros(0, dtype=np.float32)
        stream = container.streams.audio[0]
        for frame in container.decode(stream):
            for rf in resamp.resample(frame):
                arr = rf.to_ndarray()
                chunks.append(arr[0].astype(np.float32, copy=False))
        for rf in resamp.resample(None):
            arr = rf.to_ndarray()
            chunks.append(arr[0].astype(np.float32, copy=False))
    if not chunks:
        return np.zeros(0, dtype=np.float32)
    return np.concatenate(chunks, axis=0)


def _resample_mono(audio: np.ndarray, orig_sr: int, target_sr: int) -> np.ndarray:
    """Resample 1D float32 mono audio to target_sr."""
    if orig_sr == target_sr or audio.size == 0:
        return audio.astype(np.float32, copy=False)
    if librosa is not None:
        return librosa.resample(
            audio.astype(np.float32, copy=False), orig_sr=orig_sr, target_sr=target_sr
        ).astype(np.float32, copy=False)
    n_out = max(1, int(round(audio.size * target_sr / float(orig_sr))))
    x_old = np.linspace(0.0, 1.0, audio.size, dtype=np.float32)
    x_new = np.linspace(0.0, 1.0, n_out, dtype=np.float32)
    return np.interp(x_new, x_old, audio).astype(np.float32)


def _trim_silence(
    audio: np.ndarray,
    sample_rate: int,
    threshold: float = 0.008,
    pad_sec: float = 0.04,
) -> np.ndarray:
    """Trim leading and trailing silence while keeping a tiny natural pad."""
    if audio.size == 0:
        return audio
    mask = np.abs(audio) > threshold
    if not np.any(mask):
        return audio
    idx = np.flatnonzero(mask)
    pad = int(round(pad_sec * sample_rate))
    start = max(0, int(idx[0]) - pad)
    end = min(audio.size, int(idx[-1]) + pad + 1)
    return audio[start:end].astype(np.float32, copy=False)


def _time_stretch_mono(audio: np.ndarray, rate: float) -> np.ndarray:
    """Pitch-preserving time-stretch of 1D float32 audio (rate > 1 speeds up)."""
    rate = float(rate)
    if audio.size < 256 or abs(rate - 1.0) < 0.015:
        return audio
    if librosa is not None:
        try:
            return librosa.effects.time_stretch(
                audio.astype(np.float32, copy=False), rate=rate
            ).astype(np.float32, copy=False)
        except Exception:
            pass
    # Fallback linear resample if librosa unavailable
    n_out = max(1, int(round(audio.size / rate)))
    x_old = np.linspace(0.0, 1.0, audio.size, dtype=np.float32)
    x_new = np.linspace(0.0, 1.0, n_out, dtype=np.float32)
    return np.interp(x_new, x_old, audio).astype(np.float32)


def _normalize_cue_rms(audio: np.ndarray, target_rms: float = 0.16, max_peak: float = 0.92) -> np.ndarray:
    """Normalize a single voiceover cue to consistent broadcast RMS loudness."""
    if audio.size == 0:
        return audio
    rms = float(np.sqrt(np.mean(np.square(audio, dtype=np.float64))))
    if rms < 1e-5:
        return audio
    gain = min(target_rms / rms, 4.0)
    out = audio * np.float32(gain)
    peak = float(np.max(np.abs(out)))
    if peak > max_peak:
        out = out * np.float32(max_peak / peak)
    return out.astype(np.float32, copy=False)


def _get_vieneu_instance(on_status: Callable[[str], None] | None = None) -> Any:
    """Lazy-load VieNeu-TTS v3 Turbo singleton (uses RTX GPU automatically if CUDA available)."""
    global _VIENEU_INSTANCE, _VIENEU_DEVICE_INFO
    with _VIENEU_LOCK:
        if _VIENEU_INSTANCE is not None:
            return _VIENEU_INSTANCE
        try:
            from vieneu import Vieneu
        except ImportError as exc:
            raise RuntimeError(
                "Chưa cài thư viện `vieneu`. Chạy: pip install vieneu"
            ) from exc

        if on_status:
            on_status("Đang nạp mô hình VieNeu-TTS v3 Turbo (48kHz) vào GPU...")
        try:
            _VIENEU_INSTANCE = Vieneu(mode="v3turbo", device="auto")
            _VIENEU_DEVICE_INFO = str(getattr(_VIENEU_INSTANCE, "device", "auto"))
        except Exception:
            if on_status:
                on_status("GPU gặp lỗi nạp VieNeu, tự chuyển sang chế độ ONNX CPU...")
            _VIENEU_INSTANCE = Vieneu(mode="v3turbo", device="cpu")
            _VIENEU_DEVICE_INFO = "cpu-onnx"
        return _VIENEU_INSTANCE


def unload_vieneu_model() -> None:
    """Release VieNeu-TTS model and free GPU VRAM if loaded."""
    global _VIENEU_INSTANCE
    with _VIENEU_LOCK:
        if _VIENEU_INSTANCE is not None:
            try:
                _VIENEU_INSTANCE.close()
            except Exception:
                pass
            _VIENEU_INSTANCE = None
    try:
        import torch

        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:
        pass


def load_vieneu_preset_voice_map() -> dict[str, str]:
    """Read VieNeu-TTS v3 Turbo built-in male/female voices directly from package metadata (instant, no GPU load)."""
    mapping: dict[str, str] = {VIENEU_AUTO_VOICE_LABEL: ""}
    try:
        import vieneu

        voices_json = pathlib.Path(vieneu.__file__).parent / "assets" / "voices_v3_turbo.json"
        if not voices_json.is_file():
            return mapping
        data = json.loads(voices_json.read_text(encoding="utf-8"))
        presets = data.get("presets", {})
        if not isinstance(presets, dict):
            return mapping

        def _sort_key(item: tuple[str, dict]) -> tuple[int, int, str]:
            name, meta = item
            feat = meta.get("featured")
            is_feat = 0 if (isinstance(feat, int) and feat > 0) else 1
            feat_rank = int(feat) if is_feat == 0 else 9999
            return (is_feat, feat_rank, name)

        for name, meta in sorted(presets.items(), key=_sort_key):
            if not isinstance(meta, dict):
                continue
            gender_raw = str(meta.get("gender") or "").lower()
            gender_vi = "Nam" if gender_raw == "male" else ("Nữ" if gender_raw == "female" else "")
            region = str(meta.get("region") or "").strip()
            desc = str(meta.get("description") or "").strip()
            star = "⭐ " if (isinstance(meta.get("featured"), int) and meta["featured"] > 0) else ""
            if gender_vi and region:
                # Extract short style hint from description if present
                parts = [p.strip() for p in desc.split("·")]
                style_hint = parts[-1] if len(parts) >= 3 else ""
                label = f"{star}{gender_vi} ({region}) — {name}"
                if style_hint:
                    label += f" [{style_hint}]"
            elif desc:
                label = f"{star}{name} ({desc})"
            else:
                label = f"{star}{name}"
            mapping[label] = name
    except Exception:
        pass
    return mapping


def list_vieneu_preset_voices() -> list[str]:
    """Return list of preset voice labels for VieNeu-TTS (instant metadata read)."""
    return list(load_vieneu_preset_voice_map().keys())


def _synth_edge_tts_mono(
    text: str,
    voice_id: str,
    speed: float,
    target_sr: int = 48000,
) -> np.ndarray:
    """Synthesize Vietnamese speech via Microsoft Edge-TTS into 1D float32 mono."""
    try:
        import edge_tts
    except ImportError as exc:
        raise RuntimeError("Chưa cài `edge-tts`. Chạy: pip install edge-tts") from exc

    v = voice_id.strip() or "vi-VN-NamMinhNeural"
    if not v.startswith("vi-VN-"):
        v = "vi-VN-NamMinhNeural"
    rate_pct = int(round((max(0.7, min(1.5, float(speed))) - 1.0) * 100.0))
    rate_str = f"+{rate_pct}%" if rate_pct >= 0 else f"{rate_pct}%"

    async def _run() -> bytes:
        comm = edge_tts.Communicate(text=text, voice=v, rate=rate_str)
        buf = bytearray()
        async for chunk in comm.stream():
            if chunk.get("type") == "audio":
                buf.extend(chunk["data"])
        return bytes(buf)

    loop = asyncio.new_event_loop()
    try:
        mp3_bytes = loop.run_until_complete(_run())
    finally:
        loop.close()
    if not mp3_bytes:
        return np.zeros(0, dtype=np.float32)
    return _decode_audio_bytes_to_mono(mp3_bytes, target_sr=target_sr)


def _synth_vieneu_mono(
    text: str,
    voice: str,
    ref_audio_path: str,
    speed: float,
    target_sr: int = 48000,
    on_status: Callable[[str], None] | None = None,
) -> np.ndarray:
    """Synthesize Vietnamese speech via local VieNeu-TTS v3 Turbo into 1D float32 mono."""
    tts = _get_vieneu_instance(on_status=on_status)
    ref_p = pathlib.Path(ref_audio_path.strip()) if ref_audio_path.strip() else None
    kwargs: dict[str, Any] = {
        "text": text,
        "denoise": True,
        "apply_watermark": False,
        "batch_size": 1,
    }
    if ref_p and ref_p.is_file():
        kwargs["ref_audio"] = str(ref_p)
    else:
        v = str(voice or "").strip()
        if v and v != VIENEU_AUTO_VOICE_LABEL:
            try:
                resolved = tts.get_preset_voice(v)
                kwargs["voice"] = resolved if resolved is not None else v
            except Exception:
                kwargs["voice"] = v

    wav = tts.infer(**kwargs)
    arr = np.asarray(wav, dtype=np.float32)
    if arr.ndim > 1:
        arr = np.mean(arr, axis=0 if arr.shape[0] <= 2 else 1).astype(np.float32)
    src_sr = int(getattr(tts, "sample_rate", 48000) or 48000)
    mono = _resample_mono(arr, src_sr, target_sr)
    if abs(float(speed) - 1.0) >= 0.02:
        mono = _time_stretch_mono(mono, float(speed))
    return mono


def synthesize_cue_mono(
    text: str,
    config: TtsDubConfig,
    *,
    target_sr: int = 48000,
    cache_dir: pathlib.Path | None = None,
    on_status: Callable[[str], None] | None = None,
) -> np.ndarray:
    """Synthesize one cleaned cue with optional disk cache."""
    engine = (config.engine or "vieneu").strip().lower()
    ref_sig = ""
    if engine == "vieneu" and config.ref_audio_path.strip():
        rp = pathlib.Path(config.ref_audio_path.strip())
        if rp.is_file():
            st = rp.stat()
            ref_sig = f"{rp.resolve()}|{st.st_size}|{int(st.st_mtime)}"

    cache_file: pathlib.Path | None = None
    if cache_dir is not None and sf is not None:
        cache_dir.mkdir(parents=True, exist_ok=True)
        key_raw = f"v1|{engine}|{config.voice}|{ref_sig}|{config.speed:.2f}|{target_sr}|{text}"
        digest = hashlib.sha1(key_raw.encode("utf-8")).hexdigest()[:20]
        cache_file = cache_dir / f"tts_{engine}_{digest}.wav"
        if cache_file.is_file():
            try:
                data, sr = sf.read(str(cache_file), dtype="float32", always_2d=False)
                arr = np.asarray(data, dtype=np.float32)
                if arr.ndim > 1:
                    arr = arr[:, 0]
                return _resample_mono(arr, int(sr), target_sr)
            except Exception:
                pass

    if engine == "edge":
        mono = _synth_edge_tts_mono(text, config.voice, config.speed, target_sr=target_sr)
    else:
        mono = _synth_vieneu_mono(
            text,
            config.voice,
            config.ref_audio_path,
            config.speed,
            target_sr=target_sr,
            on_status=on_status,
        )

    mono = _trim_silence(mono, target_sr)
    mono = _normalize_cue_rms(mono)
    if cache_file is not None and sf is not None and mono.size > 0:
        try:
            sf.write(str(cache_file), mono, target_sr, subtype="FLOAT")
        except Exception:
            pass
    return mono


def synthesize_srt_voice_track(
    entries: list[Any],
    total_samples: int,
    sample_rate: int,
    config: TtsDubConfig,
    *,
    cache_dir: pathlib.Path | None = None,
    on_progress: Callable[[float, str], None] | None = None,
    cancel_event: threading.Event | None = None,
) -> tuple[np.ndarray, np.ndarray, int, str]:
    """Synthesize a stereo voiceover track + speech activity mask synced to SRT entries.

    Returns:
        (voice_stereo_buf (2, total_samples), speech_mask (total_samples,), spoken_count, note)
    """
    voice_buf = np.zeros((2, total_samples), dtype=np.float32)
    speech_mask = np.zeros(total_samples, dtype=np.float32)
    if not config.enabled or total_samples <= 0 or not entries:
        return voice_buf, speech_mask, 0, ""

    # Prepare speakable cues grouped seamlessly per shot/speaker (breaking across SFX captions)
    speakable = group_speakable_cues(
        entries,
        skip_sfx_captions=config.skip_sfx_captions,
        merge_shot_cues=config.merge_shot_cues,
    )

    if not speakable:
        return voice_buf, speech_mask, 0, "không có dòng thoại cần đọc"

    total_sec = total_samples / float(sample_rate)
    engine_label = "VieNeu-TTS" if config.engine == "vieneu" else "Edge-TTS"
    max_fit = max(1.0, min(1.45, float(config.max_fit_speed or 1.25)))
    spoken_count = 0
    pv_count = 0
    use_pv_voice = bool(
        str(config.pv_voice or "").strip()
        and str(config.pv_voice or "").strip() != PV_VOICE_SAME_LABEL
    )

    for idx, (start_sec, end_sec, text, is_pv) in enumerate(speakable):
        if cancel_event and cancel_event.is_set():
            break

        if on_progress:
            pct = 4.0 + (idx / max(1, len(speakable))) * 24.0
            role_tag = " [PV]" if (is_pv and use_pv_voice) else ""
            on_progress(pct, f"🎙️ {engine_label}{role_tag}: tạo thoại câu {idx + 1}/{len(speakable)}...")

        if is_pv and use_pv_voice:
            cue_cfg = dataclasses.replace(
                config,
                voice=config.pv_voice,
                ref_audio_path="",  # Use selected PV preset voice rather than main character clone
            )
            pv_count += 1
        else:
            cue_cfg = config

        mono = synthesize_cue_mono(
            text,
            cue_cfg,
            target_sr=sample_rate,
            cache_dir=cache_dir,
            on_status=(lambda m: on_progress(2.0, m)) if on_progress else None,
        )
        if mono.size == 0:
            continue

        # Compute allowed playback slot: prefer cue window, allow borrowing small gap before next cue
        next_start = speakable[idx + 1][0] if idx + 1 < len(speakable) else total_sec
        hard_end = min(total_sec, max(end_sec, next_start - 0.12))
        nominal_slot = max(0.35, end_sec - start_sec)
        max_slot = max(nominal_slot, min(nominal_slot + 0.65, hard_end - start_sec))
        max_slot = min(max_slot, max(0.25, total_sec - start_sec))

        cue_dur = mono.size / float(sample_rate)
        if cue_dur > max_slot and max_slot > 0.25:
            needed_rate = cue_dur / max_slot
            eff_rate = min(max_fit, needed_rate)
            mono = _time_stretch_mono(mono, eff_rate)

        # Ensure cue never bleeds past next cue start or video end
        s0 = int(round(start_sec * sample_rate))
        if s0 >= total_samples:
            continue
        hard_limit_samples = max(1, int(round((min(total_sec, next_start - 0.08) - start_sec) * sample_rate)))
        max_avail = min(total_samples - s0, hard_limit_samples)
        if mono.size > max_avail:
            mono = mono[:max_avail].copy()
            # Apply smooth 35ms tail fade to prevent clicks
            fade_n = min(mono.size, int(round(0.035 * sample_rate)))
            if fade_n > 1:
                mono[-fade_n:] *= np.linspace(1.0, 0.0, fade_n, dtype=np.float32)

        # Apply tiny 10ms fade-in/out for click-free insertion
        edge_n = min(mono.size // 4, int(round(0.01 * sample_rate)))
        if edge_n > 1:
            mono = mono.copy()
            mono[:edge_n] *= np.linspace(0.0, 1.0, edge_n, dtype=np.float32)
            mono[-edge_n:] *= np.linspace(1.0, 0.0, edge_n, dtype=np.float32)

        s1 = s0 + mono.size
        voice_buf[0, s0:s1] += mono
        voice_buf[1, s0:s1] += mono
        speech_mask[s0:s1] = 1.0
        spoken_count += 1

    # Soft peak limit voice bus
    peak = float(np.max(np.abs(voice_buf)))
    if peak > 0.95:
        voice_buf *= np.float32(0.95 / peak)

    clone_tag = ""
    if config.engine == "vieneu" and config.ref_audio_path.strip():
        clone_tag = f" (clone: {pathlib.Path(config.ref_audio_path.strip()).name})"
    dual_tag = f" (2 giọng: {pv_count} PV + {spoken_count - pv_count} chính)" if pv_count > 0 else ""
    note = f"{spoken_count} câu thoại {engine_label}{dual_tag}{clone_tag}"
    return voice_buf, speech_mask, spoken_count, note

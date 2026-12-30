"""Unit and integration tests for Tab 5 Outro SFX & smooth fade-to-black."""

from __future__ import annotations

import pathlib
import tempfile
import tkinter as tk
import unittest
import wave

from unittest import mock

import av
import cv2
import numpy as np

from h3_director.app import H3DirectorApp
from h3_director.postprocess import (
    BgmConfig,
    ClipSpec,
    OutroConfig,
    assemble_video_with_subtitles,
    encode_wav_bytes,
    list_outro_sfx_presets,
    load_outro_buffer,
    pick_outro_track,
    probe_video_info,
)


def _write_bright_mp4(path: pathlib.Path, frames: int = 36, fps: int = 24) -> pathlib.Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(path), fourcc, float(fps), (64, 64))
    assert writer.isOpened()
    for _ in range(frames):
        writer.write(np.full((64, 64, 3), 220, dtype=np.uint8))
    writer.release()
    return path


def _write_tone_wav(path: pathlib.Path, duration_sec: float = 2.0, freq: float = 440.0, sr: int = 48000) -> pathlib.Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    n = int(round(duration_sec * sr))
    t = np.arange(n, dtype=np.float32) / float(sr)
    wave_sig = (0.35 * np.sin(2.0 * np.pi * freq * t)).astype(np.float32)
    stereo = np.vstack([wave_sig, wave_sig])
    pcm16 = (np.clip(stereo, -1.0, 1.0).T * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm16.tobytes())
    return path


def _read_video_stats(mp4: pathlib.Path) -> tuple[list[float], np.ndarray]:
    means: list[float] = []
    chunks: list[np.ndarray] = []
    with av.open(str(mp4)) as ic:
        if ic.streams.video:
            for f in ic.decode(ic.streams.video[0]):
                arr = f.to_ndarray(format="rgb24")
                means.append(float(arr.mean()))
    with av.open(str(mp4)) as ic:
        if ic.streams.audio:
            resamp = av.AudioResampler(format="fltp", layout="stereo", rate=48000)
            for af in ic.decode(ic.streams.audio[0]):
                for rf in resamp.resample(af):
                    chunks.append(rf.to_ndarray()[:2].astype(np.float32, copy=False))
            for rf in resamp.resample(None):
                chunks.append(rf.to_ndarray()[:2].astype(np.float32, copy=False))
    audio = np.concatenate(chunks, axis=1) if chunks else np.zeros((2, 0), dtype=np.float32)
    return means, audio


class OutroSfxPostProcessTests(unittest.TestCase):
    def test_presets_rotation_and_decode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "sfx_outro"
            c1 = _write_tone_wav(root / "01_laugh" / "a.wav", 1.2, 330.0)
            c2 = _write_tone_wav(root / "01_laugh" / "b.wav", 1.2, 550.0)

            presets = list_outro_sfx_presets(root)
            self.assertEqual(len(presets), 4)  # all pool + 1 folder + 2 files
            self.assertIn("Ngẫu nhiên", presets[0][0])

            used: set[pathlib.Path] = set()
            p1 = pick_outro_track(root, used_tracks=used)
            p2 = pick_outro_track(root, used_tracks=used)
            self.assertIsNotNone(p1)
            self.assertIsNotNone(p2)
            self.assertNotEqual(p1, p2)
            self.assertEqual(pick_outro_track(c1), c1)

            buf = load_outro_buffer(c2, sample_rate=48000, max_sec=6.0)
            self.assertEqual(buf.shape[0], 2)
            self.assertGreater(buf.shape[1], 40000)
            wav_bytes = encode_wav_bytes(buf, sample_rate=48000)
            self.assertTrue(wav_bytes.startswith(b"RIFF"))

    def test_fade_to_black_extends_tail_and_mixes_outro_audio(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            clip_mp4 = _write_bright_mp4(root / "c1.mp4", frames=36, fps=24)  # 1.50s
            outro_wav = _write_tone_wav(root / "laugh.wav", duration_sec=2.0, freq=520.0)
            out_on = root / "out_on.mp4"
            out_noext = root / "out_noext.mp4"
            out_off = root / "out_off.mp4"

            clips = [ClipSpec(clip_id="C1", title="C1", video_path=clip_mp4, nominal_duration=1.5)]

            ok, msg = assemble_video_with_subtitles(
                clips,
                out_on,
                burn_subtitles=False,
                outro_config=OutroConfig(
                    enabled=True,
                    source_path=str(outro_wav),
                    volume=0.9,
                    fade_to_black_sec=0.5,
                    extend_black_tail=True,
                ),
            )
            self.assertTrue(ok, msg)
            self.assertIn("Outro:", msg)
            means, audio = _read_video_stats(out_on)
            # 1.5s main - 0.5s fade + 2.0s outro = 3.0s (~72 frames)
            self.assertGreaterEqual(len(means), 70)
            self.assertGreater(means[0], 200.0)
            self.assertLess(means[-1], 2.0)
            self.assertLess(means[len(means) // 2 + 10], 2.0)
            # Outro tail must contain audible audio even though source video was silent!
            tail_rms = float(np.sqrt(np.mean(np.square(audio[:, int(1.5 * 48000) : int(2.6 * 48000)]))))
            self.assertGreater(tail_rms, 0.05)

            # extend_black_tail=False keeps exact 1.5s main frame count while still fading black
            ok2, msg2 = assemble_video_with_subtitles(
                clips,
                out_noext,
                burn_subtitles=False,
                outro_config=OutroConfig(
                    enabled=True,
                    source_path=str(outro_wav),
                    volume=0.9,
                    fade_to_black_sec=0.5,
                    extend_black_tail=False,
                ),
            )
            self.assertTrue(ok2, msg2)
            means2, audio2 = _read_video_stats(out_noext)
            self.assertEqual(len(means2), 36)
            self.assertLess(means2[-1], 2.0)
            self.assertGreater(float(np.sqrt(np.mean(np.square(audio2[:, -20000:])))), 0.05)

            # disabled keeps original brightness unchanged
            ok3, msg3 = assemble_video_with_subtitles(
                clips,
                out_off,
                burn_subtitles=False,
                outro_config=OutroConfig(enabled=False, source_path=str(outro_wav)),
            )
            self.assertTrue(ok3, msg3)
            means3, _ = _read_video_stats(out_off)
            self.assertEqual(len(means3), 36)
            self.assertGreater(means3[-1], 200.0)

    def test_outro_with_bgm_and_subtitles(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            clip_mp4 = _write_bright_mp4(root / "c1.mp4", frames=36, fps=24)
            bgm_wav = _write_tone_wav(root / "bgm.wav", duration_sec=3.0, freq=220.0)
            outro_wav = _write_tone_wav(root / "laugh.wav", duration_sec=1.5, freq=660.0)
            out_mp4 = root / "combo.mp4"

            clips = [
                ClipSpec(
                    clip_id="C1",
                    title="C1",
                    video_path=clip_mp4,
                    subs=[{"from": 0.1, "to": 1.2, "vi": "Hài quá trời!", "en": "Hilarious!"}],
                    nominal_duration=1.5,
                )
            ]
            ok, msg = assemble_video_with_subtitles(
                clips,
                out_mp4,
                burn_subtitles=True,
                bgm_config=BgmConfig(enabled=True, source_path=str(bgm_wav), volume=0.25),
                outro_config=OutroConfig(
                    enabled=True,
                    source_path=str(outro_wav),
                    volume=0.85,
                    fade_to_black_sec=0.5,
                    extend_black_tail=True,
                ),
            )
            self.assertTrue(ok, msg)
            info = probe_video_info(out_mp4)
            self.assertTrue(info["has_audio"])
            self.assertGreaterEqual(info["duration"], 2.3)

    def test_gui_tab5_outro_controls_and_library(self) -> None:
        real_outro_dir = pathlib.Path(__file__).resolve().parent.parent / "sfx_outro"
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            tk_root = tk.Tk()
            tk_root.withdraw()
            try:
                with mock.patch("h3_director.app.PROJECT_ROOT", root):
                    app = H3DirectorApp(tk_root, auto_load=False)
                app.outro_dir = real_outro_dir
                app._refresh_outro_sfx_presets()
                self.assertTrue(hasattr(app, "cmb_post_outro_source"))
                vals = list(app.cmb_post_outro_source["values"])
                self.assertGreaterEqual(len(vals), 13)
                self.assertFalse(app._current_outro_config().enabled)
                app.var_post_outro_enabled.set(True)
                app.var_post_outro_volume.set("95")
                app.var_post_outro_fade_sec.set("2.0")
                app.var_post_outro_extend_black.set(False)
                cfg = app._current_outro_config()
                self.assertTrue(cfg.enabled)
                self.assertAlmostEqual(cfg.volume, 0.95, places=2)
                self.assertAlmostEqual(cfg.fade_to_black_sec, 2.0, places=2)
                self.assertFalse(cfg.extend_black_tail)
                self.assertTrue(pathlib.Path(cfg.source_path).exists())
            finally:
                tk_root.destroy()


if __name__ == "__main__":
    unittest.main()

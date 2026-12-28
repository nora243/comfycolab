"""Unit and GUI integration tests for Tab 5 multi-JSON post-processing and Tab 7 -> Tab 5 handoff."""

from __future__ import annotations

import json
import pathlib
import tempfile
import time
import tkinter as tk
import unittest
from tkinter import messagebox
from typing import Any
from unittest import mock

import cv2
import numpy as np

from h3_director.app import H3DirectorApp
from h3_director.postprocess import (
    assemble_video_with_subtitles,
    build_script_post_clips,
    build_timeline_subtitles,
    compute_post_output_path,
    derive_bilingual_srt_paths,
    export_script_srt_only,
    inspect_post_batch_item,
    resolve_post_script_audio_title_options,
)
from h3_director.script_catalog import scan_scripts_catalog


def _write_json(path: pathlib.Path, data: dict[str, Any]) -> pathlib.Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def _make_script(
    project_id: str,
    title: str,
    shot_ids: list[str],
    *,
    ar: str = "9:16",
    choice_hook: str = "",
    show_item_title: bool = False,
    audio_fade_out_sec: float = 0.0,
    audio_fade_in_sec: float = 0.0,
    with_subs: bool = True,
    with_bilingual: bool = False,
) -> dict[str, Any]:
    proj: dict[str, Any] = {
        "id": project_id,
        "title": title,
        "aspect_ratio": ar,
    }
    if choice_hook:
        proj["choice_hook"] = choice_hook
    if show_item_title:
        proj["show_item_title"] = True
    if audio_fade_out_sec > 0.0:
        proj["audio_fade_out_sec"] = audio_fade_out_sec
    if audio_fade_in_sec > 0.0:
        proj["audio_fade_in_sec"] = audio_fade_in_sec

    shots: list[dict[str, Any]] = []
    for i, sid in enumerate(shot_ids, start=1):
        if with_bilingual:
            subs = [
                {
                    "from": 0.1,
                    "to": 0.4,
                    "vi": f"Phụ đề {sid} cảnh {i}",
                    "en": f"Subtitle {sid} scene {i}",
                }
            ]
        elif with_subs:
            subs = [{"start": 0.1, "end": 0.4, "text": f"Phụ đề {sid} cảnh {i}"}]
        else:
            subs = []
        shots.append(
            {
                "id": sid,
                "title": f"Cảnh {i} {sid}",
                "duration": 1.0,
                "workflow": "ref2va",
                "refs": ["BG"],
                "prompt": {
                    "subjects": "<Subject 1> in <Picture 1>",
                    "summary": "Summary",
                    "retention": "Fully preserved",
                    "detail": "Detail",
                    "sound": "Ambient only",
                },
                "subs": subs,
            }
        )
    return {
        "schema_version": "1.0",
        "project": proj,
        "assets": {"BG": {"type": "start_frame", "file": "BG.png", "remove_bg": False}},
        "shots": shots,
    }


def _write_dummy_mp4(path: pathlib.Path, frame_count: int = 8) -> pathlib.Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(path), fourcc, 24.0, (64, 64))
    assert writer.isOpened()
    for i in range(frame_count):
        frame = np.full((64, 64, 3), (i * 25) % 255, dtype=np.uint8)
        writer.write(frame)
    writer.release()
    return path


def _run_post_in_mainloop(
    tk_root: tk.Tk, app: H3DirectorApp, trigger_fn: Any, timeout: float = 20.0
) -> None:
    deadline = time.monotonic() + timeout
    state = {"timed_out": False, "started": False}

    def _poll() -> None:
        if state["started"] and not app._post_running:
            tk_root.quit()
            return
        if time.monotonic() >= deadline:
            state["timed_out"] = True
            tk_root.quit()
            return
        tk_root.after(20, _poll)

    def _start() -> None:
        trigger_fn()
        state["started"] = True
        tk_root.after(20, _poll)

    tk_root.after(0, _start)
    tk_root.mainloop()
    if state["timed_out"]:
        raise AssertionError("Timed out waiting for Tab 5 batch post-processing to finish.")


class PostProcessBatchHelperTests(unittest.TestCase):
    def test_inspect_post_batch_item_statuses_and_clips(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            scripts_dir = root / "kich-ban"
            outputs_dir = root / "outputs"

            # Ready script using state.json custom path + canonical fallback
            s_ready = _write_json(
                scripts_dir / "ep_ready.json",
                _make_script(
                    "ep_ready",
                    "Tập Sẵn Sàng",
                    ["R_01", "R_02"],
                    choice_hook="Chọn món nào?",
                ),
            )
            custom_r1 = root / "custom_clips" / "r1_alt.mp4"
            _write_dummy_mp4(custom_r1)
            _write_dummy_mp4(outputs_dir / "ep_ready" / "R_02.mp4")
            _write_json(
                outputs_dir / "ep_ready" / "state.json",
                {"R_01": {"status": "done", "output_file": str(custom_r1)}},
            )

            it_ready = inspect_post_batch_item(s_ready, outputs_dir)
            self.assertEqual(it_ready.status, "ready")
            self.assertEqual(it_ready.ready_shots, 2)
            self.assertEqual(it_ready.total_shots, 2)
            self.assertEqual(it_ready.missing_shot_ids, [])
            clips, missing = build_script_post_clips(it_ready.data or {}, outputs_dir, "ep_ready")
            self.assertEqual(missing, [])
            self.assertEqual(clips[0].video_path, custom_r1)
            self.assertEqual(clips[0].header_text, "Chọn món nào?")
            self.assertEqual(clips[1].video_path.name, "R_02.mp4")

            # Partial script
            s_partial = _write_json(
                scripts_dir / "ep_partial.json",
                _make_script("ep_partial", "Tập Làm Dở", ["P_01", "P_02"]),
            )
            _write_dummy_mp4(outputs_dir / "ep_partial" / "P_01.mp4")
            it_partial = inspect_post_batch_item(s_partial, outputs_dir)
            self.assertEqual(it_partial.status, "partial")
            self.assertEqual(it_partial.ready_shots, 1)
            self.assertEqual(it_partial.missing_shot_ids, ["P_02"])

            # Missing videos script
            s_missing = _write_json(
                scripts_dir / "ep_missing.json",
                _make_script("ep_missing", "Tập Chưa Render", ["M_01"]),
            )
            it_missing = inspect_post_batch_item(s_missing, outputs_dir)
            self.assertEqual(it_missing.status, "missing")
            self.assertEqual(it_missing.ready_shots, 0)

            # Corrupt JSON
            s_bad = scripts_dir / "ep_bad.json"
            s_bad.write_text("{broken json", encoding="utf-8")
            it_bad = inspect_post_batch_item(s_bad, outputs_dir)
            self.assertEqual(it_bad.status, "error")
            self.assertIsNone(it_bad.data)

    def test_output_path_and_audio_title_options(self) -> None:
        out_dir = pathlib.Path("E:/tmp/outputs")
        self.assertEqual(
            compute_post_output_path(
                out_dir, "p1", burn_subtitles=True, show_item_title=False, tts_enabled=False
            ).name,
            "p1_vietsub_full.mp4",
        )
        self.assertEqual(
            compute_post_output_path(
                out_dir, "p1", burn_subtitles=False, show_item_title=True, tts_enabled=False
            ).name,
            "p1_vietsub_full.mp4",
        )
        self.assertEqual(
            compute_post_output_path(
                out_dir, "p1", burn_subtitles=False, show_item_title=False, tts_enabled=True
            ).name,
            "p1_dub_nosub.mp4",
        )
        self.assertEqual(
            compute_post_output_path(
                out_dir, "p1", burn_subtitles=False, show_item_title=False, tts_enabled=False
            ).name,
            "p1_merged.mp4",
        )

        d1 = {"project": {"show_item_title": True, "audio_fade_out_sec": 1.2}}
        self.assertEqual(
            resolve_post_script_audio_title_options(d1, ui_show_item_title=False, ui_fade_out_sec=0.0),
            (True, 1.2, 0.35),
        )
        d2 = {"project": {"audio_fade_out_sec": 0.5, "audio_fade_in_sec": 0.8}}
        self.assertEqual(
            resolve_post_script_audio_title_options(d2, ui_show_item_title=False, ui_fade_out_sec=2.0),
            (False, 2.0, 0.8),
        )


class PostProcessBatchGuiTests(unittest.TestCase):
    def test_tab7_multiselect_send_to_tab5_and_queue_ops(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            scripts_dir = root / "kich-ban"
            outputs_dir = root / "outputs"

            s1 = _write_json(
                scripts_dir / "TOPIC" / "ep01.json",
                _make_script("ep01", "Tập 1", ["E1_01", "E1_02"]),
            )
            s2 = _write_json(
                scripts_dir / "TOPIC" / "ep02.json",
                _make_script("ep02", "Tập 2", ["E2_01"]),
            )
            s3 = _write_json(
                scripts_dir / "TOPIC" / "ep03.json",
                _make_script("ep03", "Tập 3", ["E3_01"]),
            )
            _write_dummy_mp4(outputs_dir / "ep01" / "E1_01.mp4")
            _write_dummy_mp4(outputs_dir / "ep01" / "E1_02.mp4")
            _write_dummy_mp4(outputs_dir / "ep02" / "E2_01.mp4")
            _write_dummy_mp4(outputs_dir / "ep03" / "E3_01.mp4")

            tk_root = tk.Tk()
            tk_root.withdraw()
            try:
                with mock.patch("h3_director.app.PROJECT_ROOT", root):
                    app = H3DirectorApp(tk_root, auto_load=False)
                app.outputs_dir = outputs_dir
                app.catalog_root = scripts_dir
                app.var_catalog_root.set(str(scripts_dir))
                app.refresh_catalog_tab(async_scan=False)

                iids = list(app.tree_catalog_scripts.get_children())
                self.assertEqual(len(iids), 3)

                # Multi-select first two scripts in Tab 7
                app.tree_catalog_scripts.selection_set(iids[:2])
                app._on_catalog_script_select()
                self.assertIn("(2)", str(app.btn_catalog_send_postprocess.cget("text")))

                # Send selected scripts to Tab 5
                app._on_catalog_send_to_postprocess()
                self.assertEqual(app.notebook.select(), str(app.tab_postprocess))
                self.assertEqual(len(app._post_batch_items), 2)
                self.assertEqual(app.script_path, s1)
                self.assertEqual(len(app._post_clips), 2)
                self.assertIn("2 file JSON", str(app.btn_post_render.cget("text")))
                self.assertEqual(str(app.ent_post_output_path.cget("state")), "disabled")

                # Deduplication check
                added_dup = app.add_post_batch_script_paths([s1, s2])
                self.assertEqual(added_dup, 0)
                self.assertEqual(len(app._post_batch_items), 2)

                # Toggle include on row 0
                app.tree_post_batch.selection_set("0")
                app._on_post_batch_toggle_selected()
                self.assertFalse(app._post_batch_items[0].include)
                self.assertIn("1 file JSON", str(app.btn_post_render.cget("text")))

                # Move row 0 down
                app.tree_post_batch.selection_set("0")
                app._on_post_batch_move(1)
                self.assertEqual(app._post_batch_items[1].path, s1)
                self.assertEqual(app._post_batch_items[0].path, s2)

                # Remove row 1
                app.tree_post_batch.selection_set("1")
                app._on_post_batch_remove_selected()
                self.assertEqual(len(app._post_batch_items), 1)
                self.assertEqual(app._post_batch_items[0].path, s2)

                # Clear -> returns to single-script mode
                app._on_post_batch_clear()
                self.assertEqual(len(app._post_batch_items), 0)
                self.assertEqual(str(app.ent_post_output_path.cget("state")), "normal")
                self.assertIn("Ghép Video Hoàn Chỉnh", str(app.btn_post_render.cget("text")))

                # Sending a new selection after previous batch items are all done replaces done items
                app.add_post_batch_script_paths([s1])
                app._post_batch_items[0].status = "done"
                app.open_scripts_in_postprocess_tab([s3], replace_done=True)
                self.assertEqual([it.path for it in app._post_batch_items], [s3])
            finally:
                with mock.patch.object(messagebox, "showinfo"):
                    tk_root.destroy()

    def test_tab5_batch_runner_error_isolation_and_shared_bgm_set(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            scripts_dir = root / "kich-ban"
            outputs_dir = root / "outputs"

            s1 = _write_json(scripts_dir / "s1.json", _make_script("p1", "P1", ["P1_01"]))
            s2 = _write_json(scripts_dir / "s2.json", _make_script("p2", "P2", ["P2_01"]))
            s3 = _write_json(scripts_dir / "s3.json", _make_script("p3", "P3", ["P3_01"]))
            _write_dummy_mp4(outputs_dir / "p1" / "P1_01.mp4")
            _write_dummy_mp4(outputs_dir / "p2" / "P2_01.mp4")
            _write_dummy_mp4(outputs_dir / "p3" / "P3_01.mp4")

            tk_root = tk.Tk()
            tk_root.withdraw()
            try:
                with mock.patch("h3_director.app.PROJECT_ROOT", root):
                    app = H3DirectorApp(tk_root, auto_load=False)
                app.outputs_dir = outputs_dir
                app.var_post_burn_sub.set(False)
                app.var_post_show_item_title.set(False)
                app.var_post_tts_enabled.set(True)
                app.add_post_batch_script_paths([s1, s2, s3])
                # Uncheck s2 so only s1 and s3 run
                app._post_batch_items[1].include = False
                app._render_post_batch_tree()

                calls: list[tuple[pathlib.Path, set[pathlib.Path] | None]] = []

                def _fake_assemble(clips, out_mp4, **kwargs):
                    bgm_used = kwargs.get("bgm_used_tracks")
                    calls.append((pathlib.Path(out_mp4), bgm_used))
                    if pathlib.Path(out_mp4).name.startswith("p1"):
                        return False, "Simulated encode failure"
                    pathlib.Path(out_mp4).parent.mkdir(parents=True, exist_ok=True)
                    pathlib.Path(out_mp4).write_bytes(b"ok")
                    return True, f"Done -> {out_mp4}"

                with (
                    mock.patch("h3_director.app.assemble_video_with_subtitles", side_effect=_fake_assemble),
                    mock.patch.object(messagebox, "showwarning") as mock_warn,
                    mock.patch.object(app.notifier, "notify_error"),
                    mock.patch.object(app.notifier, "notify_complete"),
                ):
                    _run_post_in_mainloop(tk_root, app, app._on_post_assemble_video)
                    mock_warn.assert_called_once()

                self.assertEqual([c[0].name for c in calls], ["p1_dub_nosub.mp4", "p3_dub_nosub.mp4"])
                self.assertIsNotNone(calls[0][1])
                self.assertIs(calls[0][1], calls[1][1])
                self.assertEqual(app._post_batch_items[0].status, "error")
                self.assertEqual(app._post_batch_items[1].status, "ready")
                self.assertEqual(app._post_batch_items[2].status, "done")
            finally:
                with mock.patch.object(messagebox, "showinfo"):
                    tk_root.destroy()

    def test_tab5_batch_real_pyav_merge_two_scripts_e2e(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            scripts_dir = root / "kich-ban"
            outputs_dir = root / "outputs"

            s1 = _write_json(
                scripts_dir / "CAT" / "m1.json",
                _make_script("m1", "Real Merge 1", ["M1_01", "M1_02"]),
            )
            s2 = _write_json(
                scripts_dir / "CAT" / "m2.json",
                _make_script("m2", "Real Merge 2", ["M2_01"]),
            )
            _write_dummy_mp4(outputs_dir / "m1" / "M1_01.mp4", frame_count=10)
            _write_dummy_mp4(outputs_dir / "m1" / "M1_02.mp4", frame_count=10)
            _write_dummy_mp4(outputs_dir / "m2" / "M2_01.mp4", frame_count=10)

            tk_root = tk.Tk()
            tk_root.withdraw()
            try:
                with mock.patch("h3_director.app.PROJECT_ROOT", root):
                    app = H3DirectorApp(tk_root, auto_load=False)
                app.outputs_dir = outputs_dir
                app.catalog_root = scripts_dir
                app.var_post_burn_sub.set(True)
                app.var_post_auto_srt.set(True)
                app.var_post_export_voice_wav.set(False)
                app.var_post_tts_enabled.set(False)
                app.var_post_bgm_enabled.set(False)

                app.open_scripts_in_postprocess_tab([s1, s2])

                with (
                    mock.patch.object(messagebox, "showinfo") as mock_info,
                    mock.patch.object(app.notifier, "notify_complete"),
                    mock.patch.object(app.notifier, "notify_error"),
                ):
                    _run_post_in_mainloop(tk_root, app, app._on_post_assemble_video, timeout=30.0)
                    mock_info.assert_called_once()

                out1 = outputs_dir / "m1" / "m1_vietsub_full.mp4"
                out2 = outputs_dir / "m2" / "m2_vietsub_full.mp4"
                srt1 = outputs_dir / "m1" / "m1_vietsub_full.srt"
                srt2 = outputs_dir / "m2" / "m2_vietsub_full.srt"
                self.assertTrue(out1.is_file() and out1.stat().st_size > 0)
                self.assertTrue(out2.is_file() and out2.stat().st_size > 0)
                self.assertTrue(srt1.is_file())
                self.assertTrue(srt2.is_file())
                self.assertEqual(app._post_batch_items[0].status, "done")
                self.assertEqual(app._post_batch_items[1].status, "done")

                snap = scan_scripts_catalog(scripts_dir, outputs_dir)
                by_pid = {e.project_id: e for e in snap.entries}
                self.assertEqual(by_pid["m1"].status_key, "merged")
                self.assertEqual(by_pid["m2"].status_key, "merged")
            finally:
                with mock.patch.object(messagebox, "showinfo"):
                    tk_root.destroy()

    def test_bilingual_srt_merge_and_standalone_export_single_and_batch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            scripts_dir = root / "kich-ban"
            outputs_dir = root / "outputs"

            s1 = _write_json(
                scripts_dir / "BL" / "b1.json",
                _make_script("b1", "Bilingual 1", ["B1_01", "B1_02"], with_bilingual=True),
            )
            s2 = _write_json(
                scripts_dir / "BL" / "b2.json",
                _make_script("b2", "Bilingual 2", ["B2_01"], with_bilingual=True),
            )
            _write_dummy_mp4(outputs_dir / "b1" / "B1_01.mp4", frame_count=10)
            _write_dummy_mp4(outputs_dir / "b1" / "B1_02.mp4", frame_count=10)
            # Leave b2 unrendered to verify SRT-only export works without MP4 files too

            # Helper check
            vi_p, en_p = derive_bilingual_srt_paths(outputs_dir / "b1" / "b1_merged.mp4")
            self.assertEqual(vi_p.name, "b1_merged_vi.srt")
            self.assertEqual(en_p.name, "b1_merged_en.srt")

            # Standalone export_script_srt_only on unrendered script
            b2_data = json.loads(s2.read_text(encoding="utf-8"))
            ok_only, msg_only, res_only = export_script_srt_only(b2_data, outputs_dir)
            self.assertTrue(ok_only, msg_only)
            self.assertTrue(res_only["vi_path"].is_file())
            self.assertTrue(res_only["en_path"].is_file())
            self.assertIn("Phụ đề B2_01 cảnh 1", res_only["vi_path"].read_text(encoding="utf-8"))
            self.assertIn("Subtitle B2_01 scene 1", res_only["en_path"].read_text(encoding="utf-8"))

            # Merge exports default .srt + _vi.srt + _en.srt
            b1_data = json.loads(s1.read_text(encoding="utf-8"))
            b1_clips, _ = build_script_post_clips(b1_data, outputs_dir, "b1")
            merged_mp4 = outputs_dir / "b1" / "b1_merged.mp4"
            ok_m, msg_m = assemble_video_with_subtitles(
                b1_clips,
                merged_mp4,
                burn_subtitles=False,
                export_srt_path=merged_mp4.with_suffix(".srt"),
            )
            self.assertTrue(ok_m, msg_m)
            self.assertTrue((outputs_dir / "b1" / "b1_merged.srt").is_file())
            self.assertTrue((outputs_dir / "b1" / "b1_merged_vi.srt").is_file())
            self.assertTrue((outputs_dir / "b1" / "b1_merged_en.srt").is_file())
            self.assertIn(
                "Subtitle B1_01 scene 1",
                (outputs_dir / "b1" / "b1_merged_en.srt").read_text(encoding="utf-8"),
            )
            self.assertIn(
                "Phụ đề B1_02 cảnh 2",
                (outputs_dir / "b1" / "b1_merged_vi.srt").read_text(encoding="utf-8"),
            )

            # GUI: Tab 5 standalone SRT-only button in single and batch modes
            tk_root = tk.Tk()
            tk_root.withdraw()
            try:
                with mock.patch("h3_director.app.PROJECT_ROOT", root):
                    app = H3DirectorApp(tk_root, auto_load=False)
                app.outputs_dir = outputs_dir
                app.catalog_root = scripts_dir

                # Single script mode
                app.load_script_file(s1)
                self.assertEqual(len(app._post_subs), 2)
                self.assertEqual(app._post_subs[0].text_en, "Subtitle B1_01 scene 1")
                self.assertIn("2 EngSub", app.var_post_summary.get())
                # Remove previous files
                for old_f in (outputs_dir / "b1").glob("*.srt"):
                    old_f.unlink()
                with mock.patch.object(messagebox, "showinfo") as mock_info:
                    app.btn_post_export_srt_only.invoke()
                    mock_info.assert_called_once()
                self.assertTrue((outputs_dir / "b1" / "b1_vi.srt").is_file())
                self.assertTrue((outputs_dir / "b1" / "b1_en.srt").is_file())

                # Batch queue mode
                for p_clean in (outputs_dir / "b1" / "b1_vi.srt", outputs_dir / "b1" / "b1_en.srt",
                                outputs_dir / "b2" / "b2_vi.srt", outputs_dir / "b2" / "b2_en.srt"):
                    p_clean.unlink(missing_ok=True)
                app.open_scripts_in_postprocess_tab([s1, s2])
                self.assertIn("2 file", str(app.btn_post_export_srt_only.cget("text")))
                with mock.patch.object(messagebox, "showinfo") as mock_info_batch:
                    app.btn_post_export_srt_only.invoke()
                    mock_info_batch.assert_called_once()
                self.assertTrue((outputs_dir / "b1" / "b1_vi.srt").is_file())
                self.assertTrue((outputs_dir / "b1" / "b1_en.srt").is_file())
                self.assertTrue((outputs_dir / "b2" / "b2_vi.srt").is_file())
                self.assertTrue((outputs_dir / "b2" / "b2_en.srt").is_file())
            finally:
                with mock.patch.object(messagebox, "showinfo"):
                    tk_root.destroy()


if __name__ == "__main__":
    unittest.main()

"""Unit and GUI tests for Tab 7 Script & Video Catalog (`h3_director/script_catalog.py`)."""

from __future__ import annotations

import json
import pathlib
import tempfile
import tkinter as tk
import unittest
from tkinter import messagebox
from typing import Any
from unittest import mock

from h3_director.app import (
    CATALOG_PUBLISH_LABEL_BY_KEY,
    CATALOG_STATUS_LABEL_BY_KEY,
    H3DirectorApp,
)
from h3_director.script_catalog import (
    build_multi_platform_publish_json,
    extract_episode_number,
    filter_catalog_entries,
    scan_scripts_catalog,
    sort_catalog_entries,
    update_publish_status,
)


def _write_json(path: pathlib.Path, data: dict[str, Any]) -> pathlib.Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def _make_script(project_id: str, title: str, shot_ids: list[str], ar: str = "16:9") -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "project": {"id": project_id, "title": title, "aspect_ratio": ar},
        "assets": {"BG": {"type": "start_frame", "file": "BG.png", "remove_bg": False}},
        "shots": [
            {
                "id": sid,
                "title": f"Cảnh {i}",
                "duration": 10,
                "workflow": "ref2va",
                "refs": ["BG"],
                "prompt": {
                    "subjects": "<Subject 1> in <Picture 1>",
                    "summary": "Summary",
                    "retention": "Fully preserved",
                    "detail": "Detail",
                    "sound": "Ambient only",
                },
            }
            for i, sid in enumerate(shot_ids, start=1)
        ],
    }


def _write_dummy_video(path: pathlib.Path, size: int = 2048) -> pathlib.Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x00" * size)
    return path


class ScriptCatalogScannerTests(unittest.TestCase):
    def test_scan_nested_folders_statuses_and_reached_scene(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            scripts_dir = root / "kich-ban"
            outputs_dir = root / "outputs"

            # Topic 1: merged video + in-progress (contiguous)
            _write_json(
                scripts_dir / "TOPIC_A" / "ep01.json",
                _make_script("a_01", "Topic A Ep 1", ["A1_01", "A1_02"]),
            )
            _write_dummy_video(outputs_dir / "a_01" / "A1_01.mp4")
            _write_dummy_video(outputs_dir / "a_01" / "A1_02.mp4")
            _write_dummy_video(outputs_dir / "a_01" / "a_01_dub_nosub.mp4", size=8192)

            _write_json(
                scripts_dir / "TOPIC_A" / "ep02.json",
                _make_script("a_02", "Topic A Ep 2", ["A2_01", "A2_02", "A2_03", "A2_04"]),
            )
            _write_dummy_video(outputs_dir / "a_02" / "A2_01.mp4")
            _write_dummy_video(outputs_dir / "a_02" / "A2_02.mp4")

            # Topic 2 (nested subfolder): shots_done (unmerged) + non-contiguous gap + not_started
            _write_json(
                scripts_dir / "TOPIC_B" / "SUB_1" / "b01.json",
                _make_script("b_01", "Topic B Sub1", ["B1_01", "B1_02"]),
            )
            _write_dummy_video(outputs_dir / "b_01" / "B1_01.mp4")
            _write_dummy_video(outputs_dir / "b_01" / "B1_02.mp4")

            _write_json(
                scripts_dir / "TOPIC_B" / "SUB_1" / "b02_gap.json",
                _make_script("b_02", "Topic B Gap", ["B2_01", "B2_02", "B2_03"]),
            )
            _write_dummy_video(outputs_dir / "b_02" / "B2_01.mp4")
            _write_dummy_video(outputs_dir / "b_02" / "B2_03.mp4")

            _write_json(
                scripts_dir / "TOPIC_B" / "SUB_2" / "b03_todo.json",
                _make_script("b_03", "Topic B Todo", ["B3_01", "B3_02"]),
            )
            # Empty folder should still appear in folder tree
            (scripts_dir / "EMPTY_TOPIC").mkdir(parents=True, exist_ok=True)

            # Corrupt JSON handled gracefully
            bad_json = scripts_dir / "TOPIC_B" / "broken.json"
            bad_json.write_text("{not valid json", encoding="utf-8")

            snap = scan_scripts_catalog(scripts_dir, outputs_dir)
            self.assertEqual(len(snap.entries), 6)
            self.assertIn("EMPTY_TOPIC", snap.folders)
            self.assertIn("TOPIC_B/SUB_1", snap.folders)

            # Root rollups
            root_node = snap.folders[""]
            self.assertEqual(root_node.total_scripts, 6)
            self.assertEqual(root_node.merged_scripts, 1)
            self.assertEqual(root_node.shots_done_scripts, 1)
            self.assertEqual(root_node.in_progress_scripts, 2)
            self.assertEqual(root_node.not_started_scripts, 1)
            self.assertEqual(root_node.error_scripts, 1)

            # Parent TOPIC_B rollup includes SUB_1, SUB_2, and direct broken.json
            tb = snap.folders["TOPIC_B"]
            self.assertEqual(tb.total_scripts, 4)
            self.assertEqual(tb.shots_done_scripts, 1)
            self.assertEqual(tb.in_progress_scripts, 1)
            self.assertEqual(tb.not_started_scripts, 1)
            self.assertEqual(tb.error_scripts, 1)

            by_pid = {e.project_id: e for e in snap.entries}
            self.assertEqual(by_pid["a_01"].status_key, "merged")
            self.assertEqual(by_pid["a_01"].latest_merged_video.name, "a_01_dub_nosub.mp4")  # type: ignore[union-attr]
            self.assertIn("Lồng tiếng (0 sub)", by_pid["a_01"].merged_text)

            self.assertEqual(by_pid["a_02"].status_key, "in_progress")
            self.assertEqual(by_pid["a_02"].last_done_index, 2)
            self.assertIn("Đến cảnh 2/4", by_pid["a_02"].reached_scene_text)
            self.assertEqual(by_pid["a_02"].best_video_target().name, "A2_02.mp4")  # type: ignore[union-attr]

            self.assertEqual(by_pid["b_01"].status_key, "shots_done")
            self.assertIn("Xong hết 2/2", by_pid["b_01"].reached_scene_text)

            self.assertEqual(by_pid["b_02"].status_key, "in_progress")
            self.assertEqual(by_pid["b_02"].last_done_index, 3)
            self.assertEqual(by_pid["b_02"].contiguous_done_index, 1)
            self.assertIn("liền mạch đến 1", by_pid["b_02"].reached_scene_text)

            self.assertEqual(by_pid["b_03"].status_key, "not_started")
            self.assertIsNone(by_pid["b_03"].best_video_target())

            # Subtree + status + text filters
            sub_b = filter_catalog_entries(snap.entries, folder_rel="TOPIC_B")
            self.assertEqual(len(sub_b), 4)
            only_has_vid = filter_catalog_entries(snap.entries, status_filter="has_video")
            self.assertEqual({e.project_id for e in only_has_vid}, {"a_01", "a_02", "b_01", "b_02"})
            search_gap = filter_catalog_entries(snap.entries, search_query="gap")
            self.assertEqual([e.project_id for e in search_gap], ["b_02"])

    def test_sort_episodes_descending_within_each_folder(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            scripts_dir = root / "kich-ban"
            outputs_dir = root / "outputs"

            # Leading prefix + number (check numeric order 12 > 10 > 2 > 1) + non-numbered file
            for fname, pid, title in [
                ("nq_01_intro.json", "nq_01", "Nội Quy - Tập 01"),
                ("nq_02_bai_tap_5_phut.json", "nq_02", "Nội Quy - Tập 02"),
                ("nq_10_mid.json", "nq_10", "Nội Quy - Tập 10"),
                ("nq_12_latest.json", "nq_12", "Nội Quy - Tập 12"),
                ("notes_misc.json", "nq_misc", "90 Ngày Không Đánh Số"),
            ]:
                _write_json(scripts_dir / "TOPIC_A" / fname, _make_script(pid, title, ["S1"]))

            # Explicit tap/ep tags anywhere in stem
            for fname, pid, title in [
                ("gate_keeper_tap_1_canh_1-5.json", "gk_1", "Gate Keeper"),
                ("gate_keeper_tap_3_canh_1-5.json", "gk_3", "Gate Keeper"),
                ("gate_keeper_tap_10_canh_1-5.json", "gk_10", "Gate Keeper"),
            ]:
                _write_json(scripts_dir / "TOPIC_B" / fname, _make_script(pid, title, ["S1"]))

            # Verify helper edge cases directly
            self.assertEqual(extract_episode_number(pathlib.Path("nq_02_bai_tap_5_phut.json")), 2)
            self.assertEqual(extract_episode_number(pathlib.Path("giot_nuoc_tran_ly_ep01.json")), 1)
            self.assertEqual(extract_episode_number(pathlib.Path("chon_lua_01_bua_toi.json")), 1)
            self.assertEqual(
                extract_episode_number(pathlib.Path("custom_story.json"), "Chuyện Đêm - Tập 07: Mở đầu"),
                7,
            )
            self.assertIsNone(
                extract_episode_number(pathlib.Path("custom_story.json"), "10 Cái Bẫy Thiết Kế")
            )

            snap = scan_scripts_catalog(scripts_dir, outputs_dir)
            self.assertEqual(
                [e.script_path.name for e in snap.entries],
                [
                    "nq_12_latest.json",
                    "nq_10_mid.json",
                    "nq_02_bai_tap_5_phut.json",
                    "nq_01_intro.json",
                    "notes_misc.json",
                    "gate_keeper_tap_10_canh_1-5.json",
                    "gate_keeper_tap_3_canh_1-5.json",
                    "gate_keeper_tap_1_canh_1-5.json",
                ],
            )
            # Confirm folders stay ascending (TOPIC_A before TOPIC_B)
            self.assertEqual(
                [e.folder_rel for e in snap.entries],
                ["TOPIC_A"] * 5 + ["TOPIC_B"] * 3,
            )
            # Ascending mode also works cleanly
            asc = sort_catalog_entries(
                filter_catalog_entries(snap.entries, folder_rel="TOPIC_A"),
                descending=False,
            )
            self.assertEqual(
                [e.script_path.name for e in asc],
                [
                    "nq_01_intro.json",
                    "nq_02_bai_tap_5_phut.json",
                    "nq_10_mid.json",
                    "nq_12_latest.json",
                    "notes_misc.json",
                ],
            )


class ScriptCatalogGuiTests(unittest.TestCase):
    def test_tab7_folder_filter_shot_breakdown_reveal_and_send_to_batch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            scripts_dir = root / "kich-ban"
            outputs_dir = root / "outputs"

            _write_json(
                scripts_dir / "KIEN_TRUC" / "kt01.json",
                _make_script("kt_01", "Siêu thị 10 bẫy", ["KT1_01", "KT1_02", "KT1_03"]),
            )
            _write_dummy_video(outputs_dir / "kt_01" / "KT1_01.mp4", size=4096)
            _write_dummy_video(outputs_dir / "kt_01" / "KT1_02.mp4", size=5120)

            _write_json(
                scripts_dir / "VUNG_CAM" / "vc01.json",
                _make_script("vc_01", "Vali thất lạc", ["VC1_01"]),
            )
            _write_dummy_video(outputs_dir / "vc_01" / "VC1_01.mp4", size=3072)
            _write_dummy_video(outputs_dir / "vc_01" / "vc_01_vietsub_full.mp4", size=9000)

            tk_root = tk.Tk()
            tk_root.withdraw()
            try:
                with mock.patch("h3_director.app.PROJECT_ROOT", root):
                    app = H3DirectorApp(tk_root, auto_load=False)
                app.outputs_dir = outputs_dir
                app.catalog_root = scripts_dir
                app.var_catalog_root.set(str(scripts_dir))

                # Sync refresh should populate both folders & scripts without video decoding
                app.refresh_catalog_tab(async_scan=False)
                self.assertIsNotNone(app.catalog_snapshot)
                self.assertEqual(len(app.tree_catalog_scripts.get_children()), 2)

                # Filter by folder KIEN_TRUC
                app.tree_catalog_folders.selection_set("dir::KIEN_TRUC")
                app._on_catalog_folder_select()
                self.assertEqual(len(app.tree_catalog_scripts.get_children()), 1)
                self.assertIsNotNone(app.catalog_selected_entry)
                assert app.catalog_selected_entry is not None
                self.assertEqual(app.catalog_selected_entry.project_id, "kt_01")
                self.assertEqual(len(app.tree_catalog_shots.get_children()), 3)

                # Open video path should reveal KT1_02.mp4 (highest done shot)
                revealed: list[pathlib.Path] = []
                with mock.patch.object(app, "_reveal_in_explorer", side_effect=revealed.append):
                    app._on_catalog_open_video_path()
                self.assertEqual(len(revealed), 1)
                self.assertEqual(revealed[0].name, "KT1_02.mp4")

                # Select shot 1 and open its path
                app.tree_catalog_shots.selection_set("sh_1")
                app._on_catalog_shot_select()
                with mock.patch.object(app, "_reveal_in_explorer", side_effect=revealed.append):
                    app._on_catalog_open_shot_path()
                self.assertEqual(revealed[-1].name, "KT1_01.mp4")

                # Send selected script to Tab 6 batch queue
                app._on_catalog_send_to_batch()
                self.assertEqual(len(app.batch_script_paths), 1)
                self.assertEqual(app.batch_script_paths[0].name, "kt01.json")

                # Status filter back on ROOT -> only merged
                app.tree_catalog_folders.selection_set("__ROOT__")
                app._on_catalog_folder_select()
                app.var_catalog_status_filter.set(CATALOG_STATUS_LABEL_BY_KEY["merged"])
                app._apply_catalog_filters()
                self.assertEqual(len(app.tree_catalog_scripts.get_children()), 1)
                assert app.catalog_selected_entry is not None
                self.assertEqual(app.catalog_selected_entry.project_id, "vc_01")

                # Multi-platform publish tracking: mark published + export JSON + publish filter
                app.catalog_publish_dir = root / "DangDaKenh"
                app._on_catalog_mark_published_all()
                assert app.catalog_selected_entry is not None
                self.assertTrue(app.catalog_selected_entry.publish.is_fully_published)
                self.assertEqual(
                    app.catalog_selected_entry.publish.display_label, "✅ Đã đăng (TT·YT·FB)"
                )

                # Filter by published_all should keep vc_01, filter by ready_to_publish should be empty
                app.var_catalog_status_filter.set(CATALOG_STATUS_LABEL_BY_KEY["all"])
                app.var_catalog_publish_filter.set(CATALOG_PUBLISH_LABEL_BY_KEY["published_all"])
                app._apply_catalog_filters()
                self.assertEqual(len(app.tree_catalog_scripts.get_children()), 1)

                app.var_catalog_publish_filter.set(CATALOG_PUBLISH_LABEL_BY_KEY["ready_to_publish"])
                app._apply_catalog_filters()
                self.assertEqual(len(app.tree_catalog_scripts.get_children()), 0)

                # Export publish JSON directly from catalog entry
                out_pub = root / "DangDaKenh" / "exported_test.json"
                _, included, skipped = build_multi_platform_publish_json(
                    [app.catalog_snapshot.entries[0], app.catalog_snapshot.entries[1]],  # type: ignore[union-attr]
                    out_pub,
                )
                self.assertEqual(included, ["vc_01"])
                self.assertEqual(skipped, ["kt01.json"])
                self.assertTrue(out_pub.is_file())

                # Reset manual publish flag on vc_01 -> should now auto-detect as queued from exported_test.json
                update_publish_status(
                    app.catalog_publish_dir,
                    ["vc_01"],
                    tiktok=False,
                    youtube=False,
                    facebook=False,
                    note="",
                )
                snap2 = scan_scripts_catalog(
                    scripts_dir, outputs_dir, publish_dir=app.catalog_publish_dir
                )
                vc_entry = next(e for e in snap2.entries if e.project_id == "vc_01")
                self.assertEqual(vc_entry.publish.state_key, "queued")
                self.assertIn("exported_test.json", vc_entry.publish.queued_files)
            finally:
                with mock.patch.object(messagebox, "showinfo"):
                    tk_root.destroy()

    def test_tab7_displays_episodes_descending(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            scripts_dir = root / "kich-ban"
            outputs_dir = root / "outputs"

            for fname, pid, title in [
                ("nq_01_first.json", "nq_01", "Nội Quy Sinh Tồn - Tập 01"),
                ("nq_02_second.json", "nq_02", "Nội Quy Sinh Tồn - Tập 02"),
                ("nq_10_tenth.json", "nq_10", "Nội Quy Sinh Tồn - Tập 10"),
            ]:
                _write_json(
                    scripts_dir / "NOI_QUY_SINH_TON" / fname,
                    _make_script(pid, title, ["S1"]),
                )

            tk_root = tk.Tk()
            tk_root.withdraw()
            try:
                with mock.patch("h3_director.app.PROJECT_ROOT", root):
                    app = H3DirectorApp(tk_root, auto_load=False)
                app.outputs_dir = outputs_dir
                app.catalog_root = scripts_dir
                app.var_catalog_root.set(str(scripts_dir))

                app.refresh_catalog_tab(async_scan=False)
                app.tree_catalog_folders.selection_set("dir::NOI_QUY_SINH_TON")
                app._on_catalog_folder_select()

                row_files = [
                    app.tree_catalog_scripts.item(iid, "values")[0]
                    for iid in app.tree_catalog_scripts.get_children()
                ]
                self.assertEqual(
                    row_files,
                    ["nq_10_tenth.json", "nq_02_second.json", "nq_01_first.json"],
                )
            finally:
                with mock.patch.object(messagebox, "showinfo"):
                    tk_root.destroy()


if __name__ == "__main__":
    unittest.main()

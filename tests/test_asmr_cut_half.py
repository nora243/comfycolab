"""Unit and end-to-end tests for ASMR 'Cắt đôi mọi thứ' (`asmr_cut_half`) automation."""

from __future__ import annotations

import hashlib
import io
import json
import pathlib
import random
import re
import tempfile
import tkinter as tk
import unittest
from tkinter import messagebox
from typing import Any
from unittest import mock

from PIL import Image

from h3_director.app import H3DirectorApp
from h3_director.batch_production import build_batch_plan, load_project_state
from h3_director.comfy_client import ComfyClient, ServerCapabilities
from h3_director.postprocess import (
    ClipSpec,
    SubtitleStyle,
    apply_audio_fade_envelope,
    assemble_video_with_subtitles,
    build_item_title_style,
    create_subtitle_overlay,
    extract_item_display_name,
    format_item_title_for_display,
    render_item_title_on_image,
)
from h3_director.schema import (
    RETENTION_NO_AUDIO_LINE,
    _synthesize_asmr_edit_prompt,
    _synthesize_asmr_motion_prompt,
    _synthesize_choice_motion_prompt,
    _synthesize_laser_edit_prompt,
    _synthesize_laser_motion_prompt,
    compile_h3_prompt,
    is_asmr_cut_half_script,
    is_choice_showcase_script,
    is_laser_cleaning_script,
    is_shot_using_asmr_last_frame,
    load_script,
    parse_duration_range,
    parse_imported_shots,
    randomize_script_durations,
    save_script,
    set_project_asmr_last_frame,
    set_shot_asmr_last_frame,
    snap_h3_frames,
    validate_project,
)
from h3_director.workflow_builder import (
    RenderSettings,
    build_shot_workflow,
    resolve_shot_render_settings,
)
from tests.test_batch_production import MockComfyClient, _write_json

PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[1]


def _make_asmr_raw_script(
    project_id: str = "asmr_test",
    items: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    if items is None:
        items = [
            {
                "id": "CUT_01",
                "title": "Cắt Đôi Tượng Thạch Cao",
                "duration": 6,
                "quality_preset": "asmr_realistic",
                "first_frame": {
                    "source": "local",
                    "file": "LOCAL_FIGURINE.jpg",
                    "crop_to_aspect": True,
                },
                "last_frame": {
                    "source": "auto",
                    "file": "LOCAL_FIGURINE_LAST.png",
                    "crop_to_aspect": True,
                    "edit_prompt": "Edit <Picture 1> cleanly sliced in half showing white plaster core.",
                },
                "cutting_spec": {
                    "object_name": "plaster bear figurine",
                    "material": "gypsum plaster",
                    "interior": "white chalky gypsum core",
                    "tool": "stainless steel knife",
                    "physics": "chalky dust falling",
                    "audio": "Dry chalky crunch",
                },
                "video_prompt": {
                    "motion": "[Shot 1] Knife slices Picture 1 cleanly down the center into Picture 2.",
                    "sound": "Close-mic chalky gypsum scraping crunch.",
                    "music": "N/A",
                },
                "subs": [],
            },
            {
                "id": "CUT_02",
                "title": "Cắt Đôi Thanh Long Pha Lê",
                "duration": 5,
                "quality_preset": "asmr_fast",
                "first_frame": {
                    "source": "auto",
                    "file": "AUTO_CRYSTAL_FIRST.png",
                    "crop_to_aspect": True,
                    "gen_prompt": "Macro photo of a crystal glass dragon fruit on oak board.",
                },
                "last_frame": {
                    "source": "auto",
                    "file": "AUTO_CRYSTAL_LAST.png",
                    "crop_to_aspect": True,
                    "edit_prompt": "Edit <Picture 1> cleanly sliced vertically into two halves.",
                },
                "video_prompt": {
                    "motion": "[Shot 1] Knife slices crystal fruit from Picture 1 to Picture 2.",
                    "sound": "Crisp crystalline slicing crackle.",
                    "music": "N/A",
                },
                "subs": [],
            },
        ]
    return {
        "template": "asmr_cut_half",
        "project": {
            "id": project_id,
            "title": "ASMR Cắt Đôi Test",
            "aspect_ratio": "9:16",
            "default_duration": 6,
            "default_preset": "asmr_realistic",
            "style": "Hyper-realistic macro ASMR.",
            "non_diegetic_music": "N/A",
        },
        "items": items,
    }


def _save_test_image(
    path: pathlib.Path, size: tuple[int, int], color: tuple[int, int, int] = (200, 180, 160)
) -> pathlib.Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fmt = "JPEG" if path.suffix.lower() in (".jpg", ".jpeg") else "PNG"
    Image.new("RGB", size, color).save(path, format=fmt)
    return path


class AsmrSchemaAndPromptTests(unittest.TestCase):
    """Tests for `asmr_cut_half` schema detection, save/reload, FL2VA prompt, and validation."""

    def test_detect_and_load_asmr_template_and_roundtrip_save(self) -> None:
        raw = _make_asmr_raw_script()
        self.assertTrue(is_asmr_cut_half_script(raw))

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            p = _write_json(root / "asmr.json", raw)
            loaded = load_script(p)

            self.assertEqual(loaded.get("template"), "asmr_cut_half")
            self.assertEqual(len(loaded["shots"]), 2)
            self.assertEqual(set(loaded["assets"].keys()), {"CUT_01_FIRST", "CUT_01_LAST", "CUT_02_FIRST", "CUT_02_LAST"})

            c1_first = loaded["assets"]["CUT_01_FIRST"]
            c1_last = loaded["assets"]["CUT_01_LAST"]
            c2_first = loaded["assets"]["CUT_02_FIRST"]
            c2_last = loaded["assets"]["CUT_02_LAST"]

            self.assertEqual(c1_first["source_mode"], "local")
            self.assertFalse(c1_first["remove_bg"])
            self.assertTrue(c1_first["crop_to_aspect"])
            self.assertEqual(c1_last["edit_refs"], ["CUT_01_FIRST"])
            self.assertTrue(c1_last["edit_refs_required"])

            self.assertEqual(c2_first["source_mode"], "auto")
            self.assertIn("crystal glass dragon fruit", c2_first["gen_prompt"])
            self.assertEqual(c2_last["edit_refs"], ["CUT_02_FIRST"])
            self.assertTrue(c2_last["edit_refs_required"])

            self.assertEqual(loaded["shots"][0]["workflow"], "i2v")
            self.assertEqual(loaded["shots"][0]["action_preset"], "asmr_realistic")
            # Default mode: First Frame only (I2V), Last Frame asset preserved for optional toggle
            self.assertEqual(loaded["shots"][0]["refs"], ["CUT_01_FIRST"])
            self.assertEqual(loaded["shots"][0]["asmr_last_ref"], "CUT_01_LAST")
            self.assertFalse(loaded["shots"][0]["use_last_frame"])
            self.assertEqual(loaded["shots"][1]["action_preset"], "asmr_fast")
            self.assertEqual(loaded["shots"][1]["refs"], ["CUT_02_FIRST"])

            # Enabling Last Frame on a single shot or whole project activates CUT_XX_LAST
            self.assertTrue(set_shot_asmr_last_frame(loaded["shots"][0], True, assets=loaded["assets"]))
            self.assertEqual(loaded["shots"][0]["refs"], ["CUT_01_FIRST", "CUT_01_LAST"])
            self.assertEqual(loaded["shots"][1]["refs"], ["CUT_02_FIRST"])

            # Save normalized JSON via save_script() and reload: preserves per-shot Last Frame state!
            saved_p = root / "asmr_saved.json"
            save_script(saved_p, loaded)
            reloaded = load_script(saved_p)
            self.assertEqual(reloaded.get("template"), "asmr_cut_half")
            self.assertEqual(len(reloaded["shots"]), 2)
            self.assertEqual(reloaded["shots"][0]["refs"], ["CUT_01_FIRST", "CUT_01_LAST"])
            self.assertEqual(reloaded["shots"][1]["refs"], ["CUT_02_FIRST"])
            self.assertEqual(reloaded["assets"]["CUT_01_FIRST"]["source_mode"], "local")
            self.assertTrue(reloaded["assets"]["CUT_01_LAST"]["edit_refs_required"])

            # Default preset when omitted in project & item must fall back to asmr_fast
            raw_omitted = _make_asmr_raw_script(project_id="asmr_default_fast")
            raw_omitted["project"].pop("default_preset", None)
            for it in raw_omitted["items"]:
                it.pop("quality_preset", None)
            omitted_p = _write_json(root / "asmr_omitted.json", raw_omitted)
            loaded_omitted = load_script(omitted_p)
            for s in loaded_omitted["shots"]:
                self.assertEqual(s["action_preset"], "asmr_fast")

    def test_parse_imported_shots_supports_asmr_formats(self) -> None:
        raw = _make_asmr_raw_script()
        shots_full, assets_full = parse_imported_shots(json.dumps(raw, ensure_ascii=False))
        self.assertEqual(len(shots_full), 2)
        self.assertIn("CUT_01_FIRST", assets_full)
        self.assertIn("CUT_02_LAST", assets_full)

        # Single item import
        shots_one, assets_one = parse_imported_shots(json.dumps(raw["items"][0], ensure_ascii=False))
        self.assertEqual(len(shots_one), 1)
        self.assertEqual(shots_one[0]["workflow"], "i2v")
        self.assertIn("CUT_01_FIRST", assets_one)
        self.assertIn("CUT_01_LAST", assets_one)

        # List of items import
        shots_list, assets_list = parse_imported_shots(json.dumps(raw["items"], ensure_ascii=False))
        self.assertEqual(len(shots_list), 2)
        self.assertEqual(len(assets_list), 4)

    def test_synthesize_asmr_edit_prompt_avoids_cloning_antipattern(self) -> None:
        from h3_director.schema import _synthesize_asmr_edit_prompt

        prompt = _synthesize_asmr_edit_prompt(
            {
                "object_name": "glass fish-sauce bottle",
                "material": "clear glass with red screw cap",
                "interior": "two open semicircular half-caps and drained wet glass interior",
                "physics": "liquid drains downward into a puddle",
            }
        )
        self.assertIn("Keep ONLY the exact camera angle", prompt)
        self.assertNotIn("100% identical", prompt)
        self.assertIn("NEVER duplicated into two smaller intact objects", prompt)

    def test_load_15_item_everyday_asmr_script_anti_cloning(self) -> None:
        script_path = (
            PROJECT_ROOT / "kich-ban" / "ASMR" / "DO_VAT_HANG_NGAY" / "asmr_cat_doi_do_dung_hang_ngay_01.json"
        )
        self.assertTrue(script_path.is_file(), f"Thiếu file kịch bản 15 món {script_path}")

        loaded = load_script(script_path)
        self.assertEqual(loaded.get("template"), "asmr_cut_half")
        expected_ids = [f"CUT_{i:02d}" for i in range(1, 16)]
        self.assertEqual([s["id"] for s in loaded["shots"]], expected_ids)
        self.assertEqual([s["action_preset"] for s in loaded["shots"]], ["asmr_fast"] * 15)
        self.assertEqual(len(loaded["assets"]), 30)

        for shot in loaded["shots"]:
            self.assertEqual(shot["workflow"], "i2v")
            compiled = compile_h3_prompt(shot, loaded["project"])
            self.assertEqual(shot["refs"], [f"{shot['id']}_FIRST"])
            self.assertIn("Picture 1 (from Shot 1) aligns with the 0.00-second mark", compiled)
            self.assertNotIn("Picture 2", compiled)
            self.assertIn("non_diegetic_music: N/A", compiled)

        with tempfile.TemporaryDirectory() as tmp:
            assets_dir = pathlib.Path(tmp) / "assets"
            outputs_dir = pathlib.Path(tmp) / "outputs"
            for ainfo in loaded["assets"].values():
                _save_test_image(assets_dir / ainfo["file"], (576, 1024))
            report = validate_project(loaded, assets_dir, outputs_dir=outputs_dir)
            self.assertTrue(report["ok"], f"Validate failed: {report['errors']}")
            self.assertEqual(report["warnings"], [])

        raw = json.loads(script_path.read_text("utf-8"))
        asymmetric_ids = {"CUT_04", "CUT_06", "CUT_08", "CUT_13", "CUT_15"}
        for item in raw["items"]:
            item_id = item["id"]
            edit_prompt = item["last_frame"]["edit_prompt"]
            self.assertTrue(
                edit_prompt.startswith("Edit the exact photograph in <Picture 1>. Keep ONLY"),
                f"{item_id}: edit_prompt must lock background ONLY, not object/cap",
            )
            self.assertNotIn("100% identical", edit_prompt, f"{item_id}: must not use 100% identical lock")
            self.assertIn("NEVER", edit_prompt, f"{item_id}: missing anti-cloning NEVER guard")
            if item_id in asymmetric_ids:
                item_blob = json.dumps(item, ensure_ascii=False).lower()
                self.assertNotIn(
                    "mirror-matched",
                    item_blob,
                    f"{item_id}: asymmetric item must not use mirror-matched",
                )

    def test_load_episode_2_15_item_asmr_script(self) -> None:
        ep1_path = (
            PROJECT_ROOT / "kich-ban" / "ASMR" / "DO_VAT_HANG_NGAY" / "asmr_cat_doi_do_dung_hang_ngay_01.json"
        )
        ep2_path = (
            PROJECT_ROOT / "kich-ban" / "ASMR" / "DO_VAT_HANG_NGAY" / "asmr_cat_doi_do_dung_hang_ngay_02.json"
        )
        self.assertTrue(ep2_path.is_file(), f"Thiếu file kịch bản Tập 2 {ep2_path}")

        loaded = load_script(ep2_path)
        self.assertEqual(loaded.get("template"), "asmr_cut_half")
        expected_ids = [f"CUT_{i:02d}" for i in range(1, 16)]
        self.assertEqual([s["id"] for s in loaded["shots"]], expected_ids)
        self.assertEqual([s["action_preset"] for s in loaded["shots"]], ["asmr_fast"] * 15)
        self.assertEqual(len(loaded["assets"]), 30)

        for shot in loaded["shots"]:
            self.assertEqual(shot["workflow"], "i2v")
            compiled = compile_h3_prompt(shot, loaded["project"])
            self.assertEqual(shot["refs"], [f"{shot['id']}_FIRST"])
            self.assertIn("Picture 1 (from Shot 1) aligns with the 0.00-second mark", compiled)
            self.assertNotIn("Picture 2", compiled)
            self.assertIn("non_diegetic_music: N/A", compiled)

        for item_id in expected_ids:
            first_asset = loaded["assets"][f"{item_id}_FIRST"]
            last_asset = loaded["assets"][f"{item_id}_LAST"]
            self.assertEqual(first_asset["source_mode"], "auto")
            self.assertTrue(first_asset["gen_prompt"].strip())
            self.assertTrue(last_asset["edit_refs_required"])
            self.assertEqual(last_asset["edit_refs"], [f"{item_id}_FIRST"])
            self.assertIn("<Picture 1>", last_asset["gen_prompt"])

        with tempfile.TemporaryDirectory() as tmp:
            assets_dir = pathlib.Path(tmp) / "assets"
            outputs_dir = pathlib.Path(tmp) / "outputs"
            for ainfo in loaded["assets"].values():
                _save_test_image(assets_dir / ainfo["file"], (576, 1024))
            report = validate_project(loaded, assets_dir, outputs_dir=outputs_dir)
            self.assertTrue(report["ok"], f"Validate failed: {report['errors']}")
            self.assertEqual(report["warnings"], [])

        raw_ep1 = json.loads(ep1_path.read_text("utf-8"))
        raw_ep2 = json.loads(ep2_path.read_text("utf-8"))
        ep1_files = {
            it[side]["file"]
            for it in raw_ep1["items"]
            for side in ("first_frame", "last_frame")
        }
        ep2_files = {
            it[side]["file"]
            for it in raw_ep2["items"]
            for side in ("first_frame", "last_frame")
        }
        self.assertTrue(ep1_files.isdisjoint(ep2_files), "Tên file ảnh Tập 2 bị trùng Tập 1")

        asymmetric_ids = {"CUT_02", "CUT_03", "CUT_07", "CUT_08", "CUT_09", "CUT_14", "CUT_15"}
        for item in raw_ep2["items"]:
            item_id = item["id"]
            edit_prompt = item["last_frame"]["edit_prompt"]
            self.assertTrue(
                edit_prompt.startswith("Edit the exact photograph in <Picture 1>. Keep ONLY"),
                f"{item_id}: edit_prompt must lock background ONLY, not object/cap",
            )
            self.assertNotIn("100% identical", edit_prompt, f"{item_id}: must not use 100% identical lock")
            self.assertIn("NEVER", edit_prompt, f"{item_id}: missing anti-cloning NEVER guard")
            if item_id in asymmetric_ids:
                item_blob = json.dumps(item, ensure_ascii=False).lower()
                self.assertNotIn(
                    "mirror-matched",
                    item_blob,
                    f"{item_id}: asymmetric item must not use mirror-matched",
                )

    def test_load_episode_3_15_item_asmr_script(self) -> None:
        hh_dir = PROJECT_ROOT / "kich-ban" / "ASMR" / "DO_VAT_HANG_NGAY"
        ep1_path = hh_dir / "asmr_cat_doi_do_dung_hang_ngay_01.json"
        ep2_path = hh_dir / "asmr_cat_doi_do_dung_hang_ngay_02.json"
        ep3_path = hh_dir / "asmr_cat_doi_do_dung_hang_ngay_03.json"
        self.assertTrue(ep3_path.is_file(), f"Thiếu file kịch bản Tập 3 {ep3_path}")

        loaded = load_script(ep3_path)
        self.assertEqual(loaded.get("template"), "asmr_cut_half")
        expected_ids = [f"CUT_{i:02d}" for i in range(1, 16)]
        self.assertEqual([s["id"] for s in loaded["shots"]], expected_ids)
        self.assertEqual([s["action_preset"] for s in loaded["shots"]], ["asmr_fast"] * 15)
        self.assertEqual(len(loaded["assets"]), 30)

        for shot in loaded["shots"]:
            self.assertEqual(shot["workflow"], "i2v")
            compiled = compile_h3_prompt(shot, loaded["project"])
            self.assertEqual(shot["refs"], [f"{shot['id']}_FIRST"])
            self.assertIn("Picture 1 (from Shot 1) aligns with the 0.00-second mark", compiled)
            self.assertNotIn("Picture 2", compiled)
            self.assertIn("non_diegetic_music: N/A", compiled)

        for item_id in expected_ids:
            first_asset = loaded["assets"][f"{item_id}_FIRST"]
            last_asset = loaded["assets"][f"{item_id}_LAST"]
            self.assertEqual(first_asset["source_mode"], "auto")
            self.assertTrue(first_asset["gen_prompt"].strip())
            self.assertTrue(last_asset["edit_refs_required"])
            self.assertEqual(last_asset["edit_refs"], [f"{item_id}_FIRST"])
            self.assertIn("<Picture 1>", last_asset["gen_prompt"])

        with tempfile.TemporaryDirectory() as tmp:
            assets_dir = pathlib.Path(tmp) / "assets"
            outputs_dir = pathlib.Path(tmp) / "outputs"
            for ainfo in loaded["assets"].values():
                _save_test_image(assets_dir / ainfo["file"], (576, 1024))
            report = validate_project(loaded, assets_dir, outputs_dir=outputs_dir)
            self.assertTrue(report["ok"], f"Validate failed: {report['errors']}")
            self.assertEqual(report["warnings"], [])

        prior_files: set[str] = set()
        for prev_path in (ep1_path, ep2_path):
            raw_prev = json.loads(prev_path.read_text("utf-8"))
            prior_files.update(
                it[side]["file"]
                for it in raw_prev["items"]
                for side in ("first_frame", "last_frame")
            )
        raw_ep3 = json.loads(ep3_path.read_text("utf-8"))
        ep3_files = {
            it[side]["file"]
            for it in raw_ep3["items"]
            for side in ("first_frame", "last_frame")
        }
        self.assertTrue(prior_files.isdisjoint(ep3_files), "Tên file ảnh Tập 3 bị trùng Tập 1/2")

        for item in raw_ep3["items"]:
            item_id = item["id"]
            edit_prompt = item["last_frame"]["edit_prompt"]
            self.assertTrue(
                edit_prompt.startswith("Edit the exact photograph in <Picture 1>. Keep ONLY"),
                f"{item_id}: edit_prompt must lock background ONLY, not object/cap",
            )
            self.assertNotIn("100% identical", edit_prompt, f"{item_id}: must not use 100% identical lock")
            self.assertIn("NEVER", edit_prompt, f"{item_id}: missing anti-cloning NEVER guard")
            self.assertNotIn(
                "mirror-matched",
                json.dumps(item, ensure_ascii=False).lower(),
                f"{item_id}: should not use mirror-matched",
            )

    def test_load_episode_4_15_item_asmr_script(self) -> None:
        ep_paths = [
            PROJECT_ROOT / "kich-ban" / "ASMR" / "DO_VAT_HANG_NGAY" / f"asmr_cat_doi_do_dung_hang_ngay_0{i}.json"
            for i in (1, 2, 3, 4)
        ]
        ep4_path = ep_paths[-1]
        self.assertTrue(ep4_path.is_file(), f"Thiếu file kịch bản Tập 4 {ep4_path}")

        loaded = load_script(ep4_path)
        self.assertEqual(loaded.get("template"), "asmr_cut_half")
        expected_ids = [f"CUT_{i:02d}" for i in range(1, 16)]
        self.assertEqual([s["id"] for s in loaded["shots"]], expected_ids)
        self.assertEqual([s["action_preset"] for s in loaded["shots"]], ["asmr_fast"] * 15)
        self.assertEqual(len(loaded["assets"]), 30)

        for shot in loaded["shots"]:
            self.assertEqual(shot["workflow"], "i2v")
            compiled = compile_h3_prompt(shot, loaded["project"])
            self.assertEqual(shot["refs"], [f"{shot['id']}_FIRST"])
            self.assertIn("Picture 1 (from Shot 1) aligns with the 0.00-second mark", compiled)
            self.assertNotIn("Picture 2", compiled)
            self.assertIn("non_diegetic_music: N/A", compiled)

        for item_id in expected_ids:
            first_asset = loaded["assets"][f"{item_id}_FIRST"]
            last_asset = loaded["assets"][f"{item_id}_LAST"]
            self.assertEqual(first_asset["source_mode"], "auto")
            self.assertTrue(first_asset["gen_prompt"].strip())
            self.assertTrue(last_asset["edit_refs_required"])
            self.assertEqual(last_asset["edit_refs"], [f"{item_id}_FIRST"])
            self.assertIn("<Picture 1>", last_asset["gen_prompt"])

        with tempfile.TemporaryDirectory() as tmp:
            assets_dir = pathlib.Path(tmp) / "assets"
            outputs_dir = pathlib.Path(tmp) / "outputs"
            for ainfo in loaded["assets"].values():
                _save_test_image(assets_dir / ainfo["file"], (576, 1024))
            report = validate_project(loaded, assets_dir, outputs_dir=outputs_dir)
            self.assertTrue(report["ok"], f"Validate failed: {report['errors']}")
            self.assertEqual(report["warnings"], [])

        prior_files: set[str] = set()
        for prev_path in ep_paths[:-1]:
            raw_prev = json.loads(prev_path.read_text("utf-8"))
            prior_files.update(
                it[side]["file"]
                for it in raw_prev["items"]
                for side in ("first_frame", "last_frame")
            )
        raw_ep4 = json.loads(ep4_path.read_text("utf-8"))
        ep4_files = {
            it[side]["file"]
            for it in raw_ep4["items"]
            for side in ("first_frame", "last_frame")
        }
        self.assertTrue(prior_files.isdisjoint(ep4_files), "Tên file ảnh Tập 4 bị trùng Tập 1/2/3")

        for item in raw_ep4["items"]:
            item_id = item["id"]
            edit_prompt = item["last_frame"]["edit_prompt"]
            self.assertTrue(
                edit_prompt.startswith("Edit the exact photograph in <Picture 1>. Keep ONLY"),
                f"{item_id}: edit_prompt must lock background ONLY, not object/cap",
            )
            self.assertNotIn("100% identical", edit_prompt, f"{item_id}: must not use 100% identical lock")
            self.assertIn("NEVER", edit_prompt, f"{item_id}: missing anti-cloning NEVER guard")
            self.assertNotIn(
                "mirror-matched",
                json.dumps(item, ensure_ascii=False).lower(),
                f"{item_id}: should not use mirror-matched",
            )

    def test_load_episode_5_15_item_asmr_script(self) -> None:
        ep_paths = [
            PROJECT_ROOT / "kich-ban" / "ASMR" / "DO_VAT_HANG_NGAY" / f"asmr_cat_doi_do_dung_hang_ngay_0{i}.json"
            for i in (1, 2, 3, 4, 5)
        ]
        ep5_path = ep_paths[-1]
        self.assertTrue(ep5_path.is_file(), f"Thiếu file kịch bản Tập 5 {ep5_path}")

        loaded = load_script(ep5_path)
        self.assertEqual(loaded.get("template"), "asmr_cut_half")
        expected_ids = [f"CUT_{i:02d}" for i in range(1, 16)]
        self.assertEqual([s["id"] for s in loaded["shots"]], expected_ids)
        self.assertEqual([s["action_preset"] for s in loaded["shots"]], ["asmr_fast"] * 15)
        self.assertEqual(len(loaded["assets"]), 30)

        for shot in loaded["shots"]:
            self.assertEqual(shot["workflow"], "i2v")
            compiled = compile_h3_prompt(shot, loaded["project"])
            self.assertEqual(shot["refs"], [f"{shot['id']}_FIRST"])
            self.assertIn("Picture 1 (from Shot 1) aligns with the 0.00-second mark", compiled)
            self.assertNotIn("Picture 2", compiled)
            self.assertIn("non_diegetic_music: N/A", compiled)

        for item_id in expected_ids:
            first_asset = loaded["assets"][f"{item_id}_FIRST"]
            last_asset = loaded["assets"][f"{item_id}_LAST"]
            self.assertEqual(first_asset["source_mode"], "auto")
            self.assertTrue(first_asset["gen_prompt"].strip())
            self.assertTrue(last_asset["edit_refs_required"])
            self.assertEqual(last_asset["edit_refs"], [f"{item_id}_FIRST"])
            self.assertIn("<Picture 1>", last_asset["gen_prompt"])

        with tempfile.TemporaryDirectory() as tmp:
            assets_dir = pathlib.Path(tmp) / "assets"
            outputs_dir = pathlib.Path(tmp) / "outputs"
            for ainfo in loaded["assets"].values():
                _save_test_image(assets_dir / ainfo["file"], (576, 1024))
            report = validate_project(loaded, assets_dir, outputs_dir=outputs_dir)
            self.assertTrue(report["ok"], f"Validate failed: {report['errors']}")
            self.assertEqual(report["warnings"], [])

        prior_files: set[str] = set()
        for prev_path in ep_paths[:-1]:
            raw_prev = json.loads(prev_path.read_text("utf-8"))
            prior_files.update(
                it[side]["file"]
                for it in raw_prev["items"]
                for side in ("first_frame", "last_frame")
            )
        raw_ep5 = json.loads(ep5_path.read_text("utf-8"))
        ep5_files = {
            it[side]["file"]
            for it in raw_ep5["items"]
            for side in ("first_frame", "last_frame")
        }
        self.assertTrue(prior_files.isdisjoint(ep5_files), "Tên file ảnh Tập 5 bị trùng Tập 1..4")

        for item in raw_ep5["items"]:
            item_id = item["id"]
            edit_prompt = item["last_frame"]["edit_prompt"]
            self.assertTrue(
                edit_prompt.startswith("Edit the exact photograph in <Picture 1>. Keep ONLY"),
                f"{item_id}: edit_prompt must lock background ONLY, not object/cap",
            )
            self.assertNotIn("100% identical", edit_prompt, f"{item_id}: must not use 100% identical lock")
            self.assertIn("NEVER", edit_prompt, f"{item_id}: missing anti-cloning NEVER guard")
            self.assertNotIn(
                "mirror-matched",
                json.dumps(item, ensure_ascii=False).lower(),
                f"{item_id}: should not use mirror-matched",
            )

    def test_load_nature_minerals_ep1_asmr_script(self) -> None:
        nature_path = (
            PROJECT_ROOT
            / "kich-ban"
            / "ASMR"
            / "THIEN_NHIEN_KHOANG_VAT"
            / "asmr_cat_doi_thien_nhien_khoang_vat_01.json"
        )
        self.assertTrue(nature_path.is_file(), f"Thiếu file kịch bản Thiên nhiên Tập 1 {nature_path}")

        loaded = load_script(nature_path)
        self.assertEqual(loaded.get("template"), "asmr_cut_half")
        expected_ids = [f"CUT_{i:02d}" for i in range(1, 16)]
        self.assertEqual([s["id"] for s in loaded["shots"]], expected_ids)
        self.assertEqual([s["action_preset"] for s in loaded["shots"]], ["asmr_fast"] * 15)
        self.assertEqual(len(loaded["assets"]), 30)

        for shot in loaded["shots"]:
            self.assertEqual(shot["workflow"], "i2v")
            compiled = compile_h3_prompt(shot, loaded["project"])
            self.assertEqual(shot["refs"], [f"{shot['id']}_FIRST"])
            self.assertIn("Picture 1 (from Shot 1) aligns with the 0.00-second mark", compiled)
            self.assertNotIn("Picture 2", compiled)
            self.assertIn("non_diegetic_music: N/A", compiled)

        for item_id in expected_ids:
            first_asset = loaded["assets"][f"{item_id}_FIRST"]
            last_asset = loaded["assets"][f"{item_id}_LAST"]
            self.assertEqual(first_asset["source_mode"], "auto")
            self.assertTrue(first_asset["gen_prompt"].strip())
            self.assertTrue(last_asset["edit_refs_required"])
            self.assertEqual(last_asset["edit_refs"], [f"{item_id}_FIRST"])
            self.assertIn("<Picture 1>", last_asset["gen_prompt"])

        with tempfile.TemporaryDirectory() as tmp:
            assets_dir = pathlib.Path(tmp) / "assets"
            outputs_dir = pathlib.Path(tmp) / "outputs"
            for ainfo in loaded["assets"].values():
                _save_test_image(assets_dir / ainfo["file"], (576, 1024))
            report = validate_project(loaded, assets_dir, outputs_dir=outputs_dir)
            self.assertTrue(report["ok"], f"Validate failed: {report['errors']}")
            self.assertEqual(report["warnings"], [])

        # Verify filenames don't collide with any of the 5 household scripts
        household_files: set[str] = set()
        for i in (1, 2, 3, 4, 5):
            raw_hh = json.loads(
                (
                    PROJECT_ROOT
                    / "kich-ban"
                    / "ASMR"
                    / "DO_VAT_HANG_NGAY"
                    / f"asmr_cat_doi_do_dung_hang_ngay_0{i}.json"
                ).read_text("utf-8")
            )
            household_files.update(
                it[side]["file"]
                for it in raw_hh["items"]
                for side in ("first_frame", "last_frame")
            )
        raw_nature = json.loads(nature_path.read_text("utf-8"))
        nature_files = {
            it[side]["file"]
            for it in raw_nature["items"]
            for side in ("first_frame", "last_frame")
        }
        self.assertTrue(household_files.isdisjoint(nature_files), "Tên file ảnh Thiên nhiên bị trùng series Đồ dùng")

        for item in raw_nature["items"]:
            item_id = item["id"]
            edit_prompt = item["last_frame"]["edit_prompt"]
            self.assertTrue(
                edit_prompt.startswith("Edit the exact photograph in <Picture 1>. Keep ONLY"),
                f"{item_id}: edit_prompt must lock background ONLY, not object",
            )
            self.assertNotIn("100% identical", edit_prompt, f"{item_id}: must not use 100% identical lock")
            self.assertIn("NEVER", edit_prompt, f"{item_id}: missing anti-cloning NEVER guard")
            self.assertNotIn(
                "mirror-matched",
                json.dumps(item, ensure_ascii=False).lower(),
                f"{item_id}: should not use mirror-matched",
            )

    def test_load_whats_inside_ep1_asmr_script(self) -> None:
        bt_path = (
            PROJECT_ROOT / "kich-ban" / "ASMR" / "BEN_TRONG_CO_GI" / "asmr_cat_doi_ben_trong_co_gi_01.json"
        )
        self.assertTrue(bt_path.is_file(), f"Thiếu file kịch bản Bên Trong Có Gì Tập 1 {bt_path}")

        loaded = load_script(bt_path)
        self.assertEqual(loaded.get("template"), "asmr_cut_half")
        expected_ids = [f"CUT_{i:02d}" for i in range(1, 16)]
        self.assertEqual([s["id"] for s in loaded["shots"]], expected_ids)
        self.assertEqual([s["action_preset"] for s in loaded["shots"]], ["asmr_fast"] * 15)
        self.assertEqual(len(loaded["assets"]), 30)

        for shot in loaded["shots"]:
            self.assertEqual(shot["workflow"], "i2v")
            compiled = compile_h3_prompt(shot, loaded["project"])
            self.assertEqual(shot["refs"], [f"{shot['id']}_FIRST"])
            self.assertIn("Picture 1 (from Shot 1) aligns with the 0.00-second mark", compiled)
            self.assertNotIn("Picture 2", compiled)
            self.assertIn("non_diegetic_music: N/A", compiled)

        for item_id in expected_ids:
            first_asset = loaded["assets"][f"{item_id}_FIRST"]
            last_asset = loaded["assets"][f"{item_id}_LAST"]
            self.assertEqual(first_asset["source_mode"], "auto")
            self.assertTrue(first_asset["gen_prompt"].strip())
            self.assertTrue(last_asset["edit_refs_required"])
            self.assertEqual(last_asset["edit_refs"], [f"{item_id}_FIRST"])
            self.assertIn("<Picture 1>", last_asset["gen_prompt"])

        with tempfile.TemporaryDirectory() as tmp:
            assets_dir = pathlib.Path(tmp) / "assets"
            outputs_dir = pathlib.Path(tmp) / "outputs"
            for ainfo in loaded["assets"].values():
                _save_test_image(assets_dir / ainfo["file"], (576, 1024))
            report = validate_project(loaded, assets_dir, outputs_dir=outputs_dir)
            self.assertTrue(report["ok"], f"Validate failed: {report['errors']}")
            self.assertEqual(report["warnings"], [])

        # Verify filenames don't collide with any of the 5 household scripts or nature script
        other_files: set[str] = set()
        other_paths = [
            PROJECT_ROOT / "kich-ban" / "ASMR" / "DO_VAT_HANG_NGAY" / f"asmr_cat_doi_do_dung_hang_ngay_0{i}.json"
            for i in (1, 2, 3, 4, 5)
        ] + [
            PROJECT_ROOT
            / "kich-ban"
            / "ASMR"
            / "THIEN_NHIEN_KHOANG_VAT"
            / "asmr_cat_doi_thien_nhien_khoang_vat_01.json"
        ]
        for p in other_paths:
            raw_other = json.loads(p.read_text("utf-8"))
            other_files.update(
                it[side]["file"]
                for it in raw_other["items"]
                for side in ("first_frame", "last_frame")
            )
        raw_bt = json.loads(bt_path.read_text("utf-8"))
        bt_files = {
            it[side]["file"]
            for it in raw_bt["items"]
            for side in ("first_frame", "last_frame")
        }
        self.assertTrue(
            other_files.isdisjoint(bt_files),
            "Tên file ảnh Bên Trong Có Gì bị trùng series khác",
        )

        for item in raw_bt["items"]:
            item_id = item["id"]
            edit_prompt = item["last_frame"]["edit_prompt"]
            self.assertTrue(
                edit_prompt.startswith("Edit the exact photograph in <Picture 1>. Keep ONLY"),
                f"{item_id}: edit_prompt must lock background ONLY, not object",
            )
            self.assertNotIn("100% identical", edit_prompt, f"{item_id}: must not use 100% identical lock")
            self.assertIn("NEVER", edit_prompt, f"{item_id}: missing anti-cloning NEVER guard")
            self.assertNotIn(
                "mirror-matched",
                json.dumps(item, ensure_ascii=False).lower(),
                f"{item_id}: should not use mirror-matched",
            )

    def test_load_tech_engineering_ep1_asmr_script(self) -> None:
        cn_path = (
            PROJECT_ROOT / "kich-ban" / "ASMR" / "CONG_NGHE_CO_KHI" / "asmr_cat_doi_cong_nghe_co_khi_01.json"
        )
        self.assertTrue(cn_path.is_file(), f"Thiếu file kịch bản Công nghệ & Cơ khí Tập 1 {cn_path}")

        loaded = load_script(cn_path)
        self.assertEqual(loaded.get("template"), "asmr_cut_half")
        expected_ids = [f"CUT_{i:02d}" for i in range(1, 16)]
        self.assertEqual([s["id"] for s in loaded["shots"]], expected_ids)
        self.assertEqual([s["action_preset"] for s in loaded["shots"]], ["asmr_fast"] * 15)
        self.assertEqual(len(loaded["assets"]), 30)

        for shot in loaded["shots"]:
            self.assertEqual(shot["workflow"], "i2v")
            compiled = compile_h3_prompt(shot, loaded["project"])
            self.assertEqual(shot["refs"], [f"{shot['id']}_FIRST"])
            self.assertIn("Picture 1 (from Shot 1) aligns with the 0.00-second mark", compiled)
            self.assertNotIn("Picture 2", compiled)
            self.assertIn("non_diegetic_music: N/A", compiled)

        for item_id in expected_ids:
            first_asset = loaded["assets"][f"{item_id}_FIRST"]
            last_asset = loaded["assets"][f"{item_id}_LAST"]
            self.assertEqual(first_asset["source_mode"], "auto")
            self.assertTrue(first_asset["gen_prompt"].strip())
            self.assertTrue(last_asset["edit_refs_required"])
            self.assertEqual(last_asset["edit_refs"], [f"{item_id}_FIRST"])
            self.assertIn("<Picture 1>", last_asset["gen_prompt"])

        with tempfile.TemporaryDirectory() as tmp:
            assets_dir = pathlib.Path(tmp) / "assets"
            outputs_dir = pathlib.Path(tmp) / "outputs"
            for ainfo in loaded["assets"].values():
                _save_test_image(assets_dir / ainfo["file"], (576, 1024))
            report = validate_project(loaded, assets_dir, outputs_dir=outputs_dir)
            self.assertTrue(report["ok"], f"Validate failed: {report['errors']}")
            self.assertEqual(report["warnings"], [])

        # Verify filenames don't collide with any of the 7 prior ASMR scripts
        other_files: set[str] = set()
        other_paths = [
            PROJECT_ROOT / "kich-ban" / "ASMR" / "DO_VAT_HANG_NGAY" / f"asmr_cat_doi_do_dung_hang_ngay_0{i}.json"
            for i in (1, 2, 3, 4, 5)
        ] + [
            PROJECT_ROOT
            / "kich-ban"
            / "ASMR"
            / "THIEN_NHIEN_KHOANG_VAT"
            / "asmr_cat_doi_thien_nhien_khoang_vat_01.json",
            PROJECT_ROOT / "kich-ban" / "ASMR" / "BEN_TRONG_CO_GI" / "asmr_cat_doi_ben_trong_co_gi_01.json",
        ]
        for p in other_paths:
            raw_other = json.loads(p.read_text("utf-8"))
            other_files.update(
                it[side]["file"]
                for it in raw_other["items"]
                for side in ("first_frame", "last_frame")
            )
        raw_cn = json.loads(cn_path.read_text("utf-8"))
        cn_files = {
            it[side]["file"]
            for it in raw_cn["items"]
            for side in ("first_frame", "last_frame")
        }
        self.assertTrue(
            other_files.isdisjoint(cn_files),
            "Tên file ảnh Công nghệ & Cơ khí bị trùng series khác",
        )

        for item in raw_cn["items"]:
            item_id = item["id"]
            edit_prompt = item["last_frame"]["edit_prompt"]
            self.assertTrue(
                edit_prompt.startswith("Edit the exact photograph in <Picture 1>. Keep ONLY"),
                f"{item_id}: edit_prompt must lock background ONLY, not object",
            )
            self.assertNotIn("100% identical", edit_prompt, f"{item_id}: must not use 100% identical lock")
            self.assertIn("NEVER", edit_prompt, f"{item_id}: missing anti-cloning NEVER guard")
            self.assertNotIn(
                "mirror-matched",
                json.dumps(item, ensure_ascii=False).lower(),
                f"{item_id}: should not use mirror-matched",
            )

    def test_load_all_three_episode_2_themed_asmr_scripts(self) -> None:
        ep2_specs = [
            ("BEN_TRONG_CO_GI/asmr_cat_doi_ben_trong_co_gi_02.json", "ASMR_BT_"),
            ("CONG_NGHE_CO_KHI/asmr_cat_doi_cong_nghe_co_khi_02.json", "ASMR_CN_"),
            ("THIEN_NHIEN_KHOANG_VAT/asmr_cat_doi_thien_nhien_khoang_vat_02.json", "ASMR_TN_"),
        ]
        asmr_dir = PROJECT_ROOT / "kich-ban" / "ASMR"
        expected_ids = [f"CUT_{i:02d}" for i in range(1, 16)]

        # Collect all asset filenames across all 21 ASMR scripts to enforce 100% global uniqueness
        all_script_paths = sorted(asmr_dir.rglob("*.json"))
        self.assertEqual(len(all_script_paths), 21)
        seen_files: set[str] = set()
        for sp in all_script_paths:
            self.assertTrue(sp.is_file(), f"Thiếu kịch bản ASMR {sp}")
            raw_sp = json.loads(sp.read_text("utf-8"))
            for it in raw_sp["items"]:
                for side in ("first_frame", "last_frame"):
                    fname = it[side]["file"]
                    self.assertNotIn(fname, seen_files, f"Trùng tên file ảnh toàn cục: {fname} trong {sp.name}")
                    seen_files.add(fname)
        self.assertEqual(len(seen_files), 21 * 30)

        for filename, prefix in ep2_specs:
            script_path = asmr_dir / filename
            loaded = load_script(script_path)
            self.assertEqual(loaded.get("template"), "asmr_cut_half", filename)
            self.assertEqual([s["id"] for s in loaded["shots"]], expected_ids, filename)
            self.assertEqual([s["action_preset"] for s in loaded["shots"]], ["asmr_fast"] * 15, filename)
            self.assertEqual(len(loaded["assets"]), 30, filename)

            for shot in loaded["shots"]:
                self.assertEqual(shot["workflow"], "i2v", f"{filename}:{shot['id']}")
                compiled = compile_h3_prompt(shot, loaded["project"])
                self.assertEqual(shot["refs"], [f"{shot['id']}_FIRST"])
                self.assertIn("Picture 1 (from Shot 1) aligns with the 0.00-second mark", compiled)
                self.assertNotIn("Picture 2", compiled)
                self.assertIn("non_diegetic_music: N/A", compiled)

            for item_id in expected_ids:
                first_asset = loaded["assets"][f"{item_id}_FIRST"]
                last_asset = loaded["assets"][f"{item_id}_LAST"]
                self.assertTrue(first_asset["file"].startswith(prefix), f"{filename}:{first_asset['file']}")
                self.assertTrue(last_asset["file"].startswith(prefix), f"{filename}:{last_asset['file']}")
                self.assertEqual(first_asset["source_mode"], "auto")
                self.assertTrue(first_asset["gen_prompt"].strip())
                self.assertTrue(last_asset["edit_refs_required"])
                self.assertEqual(last_asset["edit_refs"], [f"{item_id}_FIRST"])
                self.assertIn("<Picture 1>", last_asset["gen_prompt"])

            with tempfile.TemporaryDirectory() as tmp:
                assets_dir = pathlib.Path(tmp) / "assets"
                outputs_dir = pathlib.Path(tmp) / "outputs"
                for ainfo in loaded["assets"].values():
                    _save_test_image(assets_dir / ainfo["file"], (576, 1024))
                report = validate_project(loaded, assets_dir, outputs_dir=outputs_dir)
                self.assertTrue(report["ok"], f"{filename} validate failed: {report['errors']}")
                self.assertEqual(report["warnings"], [], filename)

            raw = json.loads(script_path.read_text("utf-8"))
            for item in raw["items"]:
                item_id = item["id"]
                edit_prompt = item["last_frame"]["edit_prompt"]
                self.assertTrue(
                    edit_prompt.startswith("Edit the exact photograph in <Picture 1>. Keep ONLY"),
                    f"{filename}:{item_id}: edit_prompt must lock background ONLY, not object",
                )
                self.assertNotIn("100% identical", edit_prompt, f"{filename}:{item_id}: must not use 100% identical")
                self.assertIn("NEVER", edit_prompt, f"{filename}:{item_id}: missing anti-cloning NEVER guard")
                self.assertNotIn(
                    "mirror-matched",
                    json.dumps(item, ensure_ascii=False).lower(),
                    f"{filename}:{item_id}: should not use mirror-matched",
                )

    def test_load_all_three_episode_3_themed_asmr_scripts(self) -> None:
        ep3_specs = [
            ("BEN_TRONG_CO_GI/asmr_cat_doi_ben_trong_co_gi_03.json", "ASMR_BT_"),
            ("CONG_NGHE_CO_KHI/asmr_cat_doi_cong_nghe_co_khi_03.json", "ASMR_CN_"),
            ("THIEN_NHIEN_KHOANG_VAT/asmr_cat_doi_thien_nhien_khoang_vat_03.json", "ASMR_TN_"),
        ]
        asmr_dir = PROJECT_ROOT / "kich-ban" / "ASMR"
        expected_ids = [f"CUT_{i:02d}" for i in range(1, 16)]

        for rel_path, prefix in ep3_specs:
            script_path = asmr_dir / rel_path
            self.assertTrue(script_path.is_file(), f"Thiếu kịch bản Tập 3 {script_path}")
            loaded = load_script(script_path)
            self.assertEqual(loaded.get("template"), "asmr_cut_half", rel_path)
            self.assertEqual([s["id"] for s in loaded["shots"]], expected_ids, rel_path)
            self.assertEqual([s["action_preset"] for s in loaded["shots"]], ["asmr_fast"] * 15, rel_path)
            self.assertEqual(len(loaded["assets"]), 30, rel_path)

            for shot in loaded["shots"]:
                self.assertEqual(shot["workflow"], "i2v", f"{rel_path}:{shot['id']}")
                self.assertFalse(shot["use_last_frame"], f"{rel_path}:{shot['id']}")
                compiled = compile_h3_prompt(shot, loaded["project"])
                self.assertEqual(shot["refs"], [f"{shot['id']}_FIRST"])
                self.assertIn("Picture 1 (from Shot 1) aligns with the 0.00-second mark", compiled)
                self.assertNotIn("Picture 2", compiled)
                self.assertIn("non_diegetic_music: N/A", compiled)

            for idx, item_id in enumerate(expected_ids, start=31):
                first_asset = loaded["assets"][f"{item_id}_FIRST"]
                last_asset = loaded["assets"][f"{item_id}_LAST"]
                expected_num_prefix = f"{prefix}{idx:02d}_"
                self.assertTrue(
                    first_asset["file"].startswith(expected_num_prefix),
                    f"{rel_path}:{first_asset['file']} must start with {expected_num_prefix}",
                )
                self.assertTrue(
                    last_asset["file"].startswith(expected_num_prefix),
                    f"{rel_path}:{last_asset['file']} must start with {expected_num_prefix}",
                )
                self.assertEqual(first_asset["source_mode"], "auto")
                self.assertTrue(first_asset["gen_prompt"].strip())
                self.assertTrue(last_asset["edit_refs_required"])
                self.assertEqual(last_asset["edit_refs"], [f"{item_id}_FIRST"])
                self.assertIn("<Picture 1>", last_asset["gen_prompt"])

            # Default mode (First Frame only) validates cleanly with ONLY FIRST images on disk
            with tempfile.TemporaryDirectory() as tmp:
                assets_dir = pathlib.Path(tmp) / "assets"
                outputs_dir = pathlib.Path(tmp) / "outputs"
                for ref_id, ainfo in loaded["assets"].items():
                    if ref_id.endswith("_FIRST"):
                        _save_test_image(assets_dir / ainfo["file"], (576, 1024))
                report = validate_project(loaded, assets_dir, outputs_dir=outputs_dir)
                self.assertTrue(report["ok"], f"{rel_path} validate failed: {report['errors']}")
                self.assertEqual(report["warnings"], [], rel_path)

            raw = json.loads(script_path.read_text("utf-8"))
            for item in raw["items"]:
                item_id = item["id"]
                edit_prompt = item["last_frame"]["edit_prompt"]
                self.assertTrue(
                    edit_prompt.startswith("Edit the exact photograph in <Picture 1>. Keep ONLY"),
                    f"{rel_path}:{item_id}: edit_prompt must lock background ONLY, not object",
                )
                self.assertNotIn("100% identical", edit_prompt, f"{rel_path}:{item_id}: must not use 100% identical")
                self.assertIn("NEVER", edit_prompt, f"{rel_path}:{item_id}: missing anti-cloning NEVER guard")
                self.assertNotIn(
                    "mirror-matched",
                    json.dumps(item, ensure_ascii=False).lower(),
                    f"{rel_path}:{item_id}: should not use mirror-matched",
                )

    def test_load_nature_minerals_ep4_to_ep10_random_5_to_10s_asmr_scripts(self) -> None:
        nature_dir = PROJECT_ROOT / "kich-ban" / "ASMR" / "THIEN_NHIEN_KHOANG_VAT"
        expected_ids = [f"CUT_{i:02d}" for i in range(1, 16)]
        ep_specs = [
            ("asmr_cat_doi_thien_nhien_khoang_vat_04.json", 46),
            ("asmr_cat_doi_thien_nhien_khoang_vat_05.json", 61),
            ("asmr_cat_doi_thien_nhien_khoang_vat_06.json", 76),
            ("asmr_cat_doi_thien_nhien_khoang_vat_07.json", 91),
            ("asmr_cat_doi_thien_nhien_khoang_vat_08.json", 106),
            ("asmr_cat_doi_thien_nhien_khoang_vat_09.json", 121),
            ("asmr_cat_doi_thien_nhien_khoang_vat_10.json", 136),
        ]
        seen_duration_sequences: set[tuple[float, ...]] = set()

        for fname, start_num in ep_specs:
            ep_path = nature_dir / fname
            self.assertTrue(ep_path.is_file(), f"Thiếu kịch bản Thiên nhiên {ep_path}")

            loaded = load_script(ep_path)
            self.assertEqual(loaded.get("template"), "asmr_cut_half", fname)
            self.assertEqual(loaded["project"].get("duration_range"), [5, 10], fname)
            self.assertEqual([s["id"] for s in loaded["shots"]], expected_ids, fname)
            self.assertEqual([s["action_preset"] for s in loaded["shots"]], ["asmr_fast"] * 15, fname)
            self.assertEqual(len(loaded["assets"]), 30, fname)

            durs = [float(s["duration"]) for s in loaded["shots"]]
            self.assertTrue(all(5.0 <= d <= 10.0 for d in durs), f"{fname}: durations out of [5, 10]: {durs}")
            self.assertEqual(set(durs), {5.0, 6.0, 7.0, 8.0, 9.0, 10.0}, fname)
            for a, b in zip(durs, durs[1:]):
                self.assertNotEqual(a, b, f"{fname}: adjacent shots repeat duration: {durs}")
            self.assertNotIn(tuple(durs), seen_duration_sequences, f"{fname}: duplicated duration pattern")
            seen_duration_sequences.add(tuple(durs))

            for idx, shot in enumerate(loaded["shots"], start=start_num):
                self.assertEqual(shot["workflow"], "i2v", f"{fname}:{shot['id']}")
                self.assertFalse(shot["use_last_frame"], f"{fname}:{shot['id']}")
                self.assertEqual(shot["refs"], [f"{shot['id']}_FIRST"])
                actual_sec = snap_h3_frames(float(shot["duration"])) / 24.0
                compiled = compile_h3_prompt(shot, loaded["project"])
                self.assertIn(f"to {actual_sec:.2f}s", compiled, f"{fname}:{shot['id']}")
                self.assertNotIn("Picture 2", compiled, f"{fname}:{shot['id']}")
                self.assertIn("non_diegetic_music: N/A", compiled)

                first_asset = loaded["assets"][f"{shot['id']}_FIRST"]
                last_asset = loaded["assets"][f"{shot['id']}_LAST"]
                self.assertTrue(first_asset["file"].startswith(f"ASMR_TN_{idx:02d}_"), f"{fname}:{first_asset['file']}")
                self.assertTrue(last_asset["file"].startswith(f"ASMR_TN_{idx:02d}_"), f"{fname}:{last_asset['file']}")

            with tempfile.TemporaryDirectory() as tmp:
                assets_dir = pathlib.Path(tmp) / "assets"
                outputs_dir = pathlib.Path(tmp) / "outputs"
                for ref_id, ainfo in loaded["assets"].items():
                    if ref_id.endswith("_FIRST"):
                        _save_test_image(assets_dir / ainfo["file"], (576, 1024))
                report = validate_project(loaded, assets_dir, outputs_dir=outputs_dir)
                self.assertTrue(report["ok"], f"{fname} validate failed: {report['errors']}")
                self.assertEqual(report["warnings"], [], fname)

    def test_all_21_asmr_scripts_lock_blade_axis_and_forbid_90deg_rotation(self) -> None:
        asmr_dir = PROJECT_ROOT / "kich-ban" / "ASMR"
        script_paths = sorted(asmr_dir.rglob("*.json"))
        self.assertEqual(len(script_paths), 21)

        total_checked = 0
        for sp in script_paths:
            raw = json.loads(sp.read_text("utf-8"))
            for item in raw["items"]:
                total_checked += 1
                tag = f"{sp.name}:{item['id']}"
                ep = item["last_frame"]["edit_prompt"]
                mo = item["video_prompt"]["motion"]

                self.assertIn("NEVER rotated 90 degrees", ep, f"{tag}: missing anti-90deg rotation guard in edit_prompt")
                self.assertIn("NEVER lying broadside horizontally", ep, f"{tag}: missing anti-broadside knife guard in edit_prompt")
                self.assertNotIn("like an open book", ep.lower(), f"{tag}: edit_prompt must not use 'like an open book'")
                self.assertNotIn("angled 15 degrees", ep.lower(), f"{tag}: edit_prompt must not use 'angled 15 degrees'")

                self.assertIn("EDGE-ON aligned front-to-back", mo, f"{tag}: missing edge-on front-to-back blade lock in motion")
                self.assertIn("STRICTLY NEVER held broadside horizontally", mo, f"{tag}: missing anti-broadside blade guard in motion")
                self.assertIn("NO impossible 90-degree rotation", mo, f"{tag}: missing anti-90deg rotation guard in motion")
                self.assertIn("front-to-back cut axis", mo, f"{tag}: missing front-to-back withdrawal lock in motion")

                fp_low = item["first_frame"]["gen_prompt"].lower()
                is_horiz = (
                    ("horizontally" in fp_low and "not lying horizontally" not in fp_low)
                    or "lying flat on its side" in fp_low
                    or "lying on its side" in fp_low
                )
                if is_horiz:
                    self.assertIn(
                        "NEVER rotating the object 90 degrees to vertical",
                        ep,
                        f"{tag}: horizontal object must lock horizontal orientation in edit_prompt",
                    )
                    self.assertNotIn(
                        "lengthwise straight down",
                        ep.lower(),
                        f"{tag}: horizontal object must not request lengthwise vertical split",
                    )

        self.assertEqual(total_checked, 315)

        synth_edit = _synthesize_asmr_edit_prompt(
            {"object_name": "DSLR camera lens", "interior": "7 curved glass elements"}
        )
        self.assertIn("NEVER rotated 90 degrees", synth_edit)
        self.assertIn("NEVER lying broadside horizontally", synth_edit)

        synth_motion = _synthesize_asmr_motion_prompt(
            {"object_name": "DSLR camera lens", "interior": "7 curved glass elements"},
            duration=6.0,
        )
        self.assertIn("EDGE-ON aligned front-to-back", synth_motion)
        self.assertIn("STRICTLY NEVER held broadside horizontally", synth_motion)
        self.assertIn("NO impossible 90-degree rotation", synth_motion)

    def test_compile_h3_prompt_fl2va_vs_ref2va(self) -> None:
        proj = {"non_diegetic_music": "N/A"}

        # 2-frame FL2VA (duration=6 -> 158 frames -> 6.58s)
        shot_i2v = {
            "workflow": "i2v",
            "duration": 6,
            "refs": ["FIRST_IMG", "LAST_IMG"],
            "prompt": {
                "detail": "Knife cuts cleanly from Picture 1 to Picture 2.",
                "sound": "Crisp gypsum crunch.",
                "music": "N/A",
            },
        }
        compiled = compile_h3_prompt(shot_i2v, proj)
        self.assertTrue(
            compiled.startswith(
                "How the reference pictures align with the target video — "
                "Picture 1 (from Shot 1) aligns with the 0.00-second mark of the target video; "
                "Picture 2 (from Shot 1) aligns with the 6.58-second mark of the target video."
            )
        )
        self.assertIn("integrated_multimodal_description: [Shot 1] Knife cuts cleanly", compiled)
        self.assertIn("overall_soundscape: Crisp gypsum crunch.", compiled)
        self.assertIn("non_diegetic_music: N/A", compiled)

        # 1-frame I2V
        shot_1f = {
            "workflow": "i2v",
            "duration": 5,
            "refs": ["FIRST_IMG"],
            "prompt": {"detail": "[Shot 1] Slow push in.", "sound": "Quiet air."},
        }
        compiled_1f = compile_h3_prompt(shot_1f, proj)
        self.assertIn("Picture 1 (from Shot 1) aligns with the 0.00-second mark", compiled_1f)
        self.assertNotIn("Picture 2", compiled_1f)

        # T2V (0 refs)
        shot_t2v = {
            "workflow": "t2v",
            "duration": 5,
            "refs": [],
            "prompt": {"detail": "[Shot 1] Pure text.", "sound": "Wind."},
        }
        compiled_t2v = compile_h3_prompt(shot_t2v, proj)
        self.assertFalse(compiled_t2v.startswith("How the reference pictures align"))
        self.assertIn("integrated_multimodal_description: [Shot 1] Pure text.", compiled_t2v)

        # Backward compatibility: ref2va keeps 6-section format verbatim
        shot_ref2va = {
            "workflow": "ref2va",
            "duration": 5,
            "refs": ["ENV", "CHAR"],
            "prompt": {
                "subjects": "S1",
                "summary": "Sum",
                "retention": "Ret",
                "detail": "Det",
                "sound": "Snd",
            },
        }
        compiled_r2v = compile_h3_prompt(shot_ref2va, {"non_diegetic_music": "None."})
        self.assertIn("subject_definitions:\nS1", compiled_r2v)
        self.assertIn(RETENTION_NO_AUDIO_LINE, compiled_r2v)
        self.assertNotIn("How the reference pictures align", compiled_r2v)

    def test_validate_project_i2v_rules(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            assets_dir = pathlib.Path(tmp) / "assets"
            data = {
                "schema_version": "1.0",
                "project": {"id": "p", "title": "P", "aspect_ratio": "9:16"},
                "assets": {
                    "A_FIRST": {"type": "start_frame", "file": "A_FIRST.jpg", "remove_bg": False, "source_mode": "local"},
                    "A_LAST": {"type": "start_frame", "file": "A_LAST.png", "remove_bg": False, "source_mode": "auto"},
                },
                "shots": [
                    {
                        "id": "S1",
                        "title": "S1",
                        "duration": 6,
                        "workflow": "i2v",
                        "refs": ["A_FIRST", "A_LAST"],
                        "prompt": {"detail": "[Shot 1] Cut.", "sound": "Crunch."},
                        "subs": [],
                    }
                ],
            }
            # Missing local file should report local hint without complaining about missing subjects/summary/retention
            rep_missing = validate_project(data, assets_dir)
            self.assertFalse(rep_missing["ok"])
            self.assertTrue(any("(ảnh chụp thật - local)" in e for e in rep_missing["errors"]))
            self.assertFalse(any("prompt.subjects" in e for e in rep_missing["errors"]))

            # Create files -> ok
            _save_test_image(assets_dir / "A_FIRST.jpg", (576, 1024))
            _save_test_image(assets_dir / "A_LAST.png", (576, 1024))
            rep_ok = validate_project(data, assets_dir)
            self.assertTrue(rep_ok["ok"])


class AsmrWorkflowAndUploadTests(unittest.TestCase):
    """Tests for `asmr_realistic`/`asmr_fast` workflow graphs and aspect-ratio image upload."""

    def test_build_shot_workflow_asmr_realistic_and_fast(self) -> None:
        caps = ServerCapabilities(
            pika_fl2va_lora="pika_h3_flex_fl2va_v1_bf16.safetensors",
            realism_lora="realism.safetensors",
            combat_lora="H3_COMBAT_V3.safetensors",
            has_auto_color_balance=True,
            has_auto_neutral_bg=True,
        )
        base_settings = RenderSettings(
            sampler_mode="pika_flex",
            enable_realism_lora=True,
            enable_color_balance=True,
        )
        project = {"id": "asmr_p", "aspect_ratio": "9:16", "non_diegetic_music": "N/A"}
        refs = [
            {"ref_id": "CUT_01_FIRST", "remote_path": "first.png", "type": "start_frame", "remove_bg": False},
            {"ref_id": "CUT_01_LAST", "remote_path": "last.png", "type": "start_frame", "remove_bg": False},
        ]

        # 1. asmr_realistic -> Full 20-step euler/simple, FL2VA unet, no realism/pika lora, tuned H3AutoColorBalance
        shot_real = {
            "id": "CUT_01",
            "duration": 6,
            "workflow": "fl2va",
            "action_preset": "asmr_realistic",
            "refs": ["CUT_01_FIRST", "CUT_01_LAST"],
            "prompt": {"detail": "[Shot 1] Cut.", "sound": "Crunch.", "music": "N/A"},
        }
        eff_real = resolve_shot_render_settings(base_settings, shot_real)
        g_real = build_shot_workflow(shot_real, project, refs, caps, eff_real, seed=12345)

        self.assertEqual(g_real["1"]["inputs"]["unet_name"], caps.fl2va_unet)
        self.assertNotIn("5", g_real)
        self.assertNotIn("6", g_real)
        self.assertNotIn("7", g_real)
        self.assertEqual(g_real["10"]["class_type"], "MiniMaxH3ImageToVideo")
        self.assertEqual(g_real["10"]["inputs"]["first_frame"], ["ref_load_0", 0])
        self.assertEqual(g_real["10"]["inputs"]["last_frame"], ["ref_load_1", 0])
        self.assertEqual(g_real["10"]["inputs"]["length"], 158)
        self.assertEqual(g_real["13"]["inputs"]["sampler_name"], "euler")
        self.assertEqual(g_real["14"]["class_type"], "BasicScheduler")
        self.assertEqual(g_real["14"]["inputs"]["scheduler"], "simple")
        self.assertEqual(g_real["14"]["inputs"]["steps"], 20)
        self.assertEqual(g_real["17"]["class_type"], "VAEDecodeAudio")
        cb = g_real["18"]["inputs"]
        self.assertAlmostEqual(cb["dered_strength"], 0.06)
        self.assertAlmostEqual(cb["saturation"], 1.0)
        self.assertAlmostEqual(cb["contrast"], 1.02)
        self.assertAlmostEqual(cb["sharpen"], 0.18)
        self.assertAlmostEqual(cb["color_match_strength"], 0.35)
        self.assertEqual(cb["reference_image"], ["ref_load_0", 0])

        # 2. asmr_fast -> Pika Flex 6 steps FL2VA
        shot_fast = dict(shot_real, action_preset="asmr_fast")
        eff_fast = resolve_shot_render_settings(base_settings, shot_fast)
        g_fast = build_shot_workflow(shot_fast, project, refs, caps, eff_fast, seed=99)
        self.assertEqual(g_fast["5"]["inputs"]["lora_name"], caps.pika_fl2va_lora)
        self.assertEqual(g_fast["14"]["class_type"], "ManualSigmas")

    def test_comfy_client_upload_image_center_crops_without_modifying_source(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            img_3_4 = _save_test_image(root / "photo_3x4.jpg", (768, 1024), (210, 140, 90))
            img_12mp = _save_test_image(root / "photo_12mp.jpg", (3000, 4000), (110, 160, 210))
            orig_bytes_3_4 = img_3_4.read_bytes()
            orig_hash_12mp = hashlib.md5(img_12mp.read_bytes()).hexdigest()

            client = ComfyClient("http://127.0.0.1:8188")
            captured: list[tuple[str, bytes]] = []

            def _fake_post(url: str, files: dict[str, Any], data: dict[str, Any], timeout: int = 60) -> Any:
                fname, raw_bytes, _mime = files["image"]
                captured.append((fname, raw_bytes))
                resp = mock.Mock()
                resp.raise_for_status = mock.Mock()
                resp.json = mock.Mock(return_value={"name": fname, "subfolder": data["subfolder"]})
                return resp

            with mock.patch.object(client._session, "post", side_effect=_fake_post):
                r1 = client.upload_image(img_3_4, subfolder="h3_batch/test", target_aspect_ratio="9:16")
                r2 = client.upload_image(img_12mp, subfolder="h3_batch/test", target_aspect_ratio="9:16")

            self.assertEqual(r1, "h3_batch/test/photo_3x4_ar9x16.png")
            self.assertEqual(r2, "h3_batch/test/photo_12mp_ar9x16.png")

            with Image.open(io.BytesIO(captured[0][1])) as out1:
                w1, h1 = out1.size
                self.assertEqual(w1 % 32, 0)
                self.assertEqual(h1 % 32, 0)
                self.assertAlmostEqual(w1 / h1, 9 / 16, delta=0.03)
                self.assertLessEqual(w1 * h1, 4_000_000)

            with Image.open(io.BytesIO(captured[1][1])) as out2:
                w2, h2 = out2.size
                self.assertEqual(w2 % 32, 0)
                self.assertEqual(h2 % 32, 0)
                self.assertAlmostEqual(w2 / h2, 9 / 16, delta=0.03)
                self.assertLessEqual(w2 * h2, 4_000_000)

            # Original files on disk remain completely untouched
            self.assertEqual(img_3_4.read_bytes(), orig_bytes_3_4)
            self.assertEqual(hashlib.md5(img_12mp.read_bytes()).hexdigest(), orig_hash_12mp)


class AsmrEndToEndGuiTests(unittest.TestCase):
    """End-to-end GUI tests for 1-click Run All and Tab 6 Batch on `asmr_cut_half`."""

    def _create_app(self, root_dir: pathlib.Path) -> tuple[tk.Tk, H3DirectorApp]:
        tk_root = tk.Tk()
        tk_root.withdraw()
        with mock.patch("h3_director.app.PROJECT_ROOT", root_dir):
            app = H3DirectorApp(tk_root, auto_load=False)
        app.notifier.config.enabled = False
        return tk_root, app

    def _run_in_mainloop(
        self, tk_root: tk.Tk, app: H3DirectorApp, trigger_fn: Any, timeout: float = 10.0
    ) -> None:
        import time

        deadline = time.monotonic() + timeout
        state = {"timed_out": False, "started": False}

        def _poll() -> None:
            if state["started"] and not app.is_running:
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
            self.fail("Async worker did not finish before timeout.")

    def test_one_click_run_all_mixed_local_and_auto(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = pathlib.Path(tmp)
            tk_root, app = self._create_app(tmp_root)
            try:
                # Provide real local 3:4 photo for CUT_01_FIRST
                local_photo = _save_test_image(app.assets_dir / "LOCAL_FIGURINE.jpg", (768, 1024))
                orig_local_bytes = local_photo.read_bytes()

                script_path = _write_json(tmp_root / "asmr_mixed.json", _make_asmr_raw_script("asmr_mix"))
                app.load_script_file(script_path)

                # Default: First Frame only (Last Frame OFF)
                self.assertFalse(app.var_asmr_all_last_frame.get())
                self.assertEqual(app.script_data["shots"][0]["refs"], ["CUT_01_FIRST"])
                self.assertEqual(app.script_data["shots"][1]["refs"], ["CUT_02_FIRST"])

                # Test enabling Last Frame for ALL videos via project-wide toggle
                app.var_asmr_all_last_frame.set(True)
                app._on_toggle_asmr_all_last_frame()
                self.assertEqual(app.script_data["shots"][0]["refs"], ["CUT_01_FIRST", "CUT_01_LAST"])
                self.assertEqual(app.script_data["shots"][1]["refs"], ["CUT_02_FIRST", "CUT_02_LAST"])

                mock_cli = MockComfyClient()
                rt = app.profile_mgr.get_runtime("acc1")
                rt.status = "ready"
                rt.gpu_name = "Mock L4"
                rt.vram_gb = 24.0
                rt.client = mock_cli  # type: ignore[assignment]
                rt.caps = ServerCapabilities(
                    pika_fl2va_lora="pika_h3_flex_fl2va_v1_bf16.safetensors",
                    has_auto_color_balance=True,
                )

                with mock.patch.object(messagebox, "showinfo"), mock.patch.object(
                    messagebox, "showwarning"
                ), mock.patch.object(messagebox, "showerror"):
                    def _trigger() -> None:
                        app._on_run_all()
                        self.assertTrue(app.is_running)

                    self._run_in_mainloop(tk_root, app, _trigger)

                # Local photo untouched
                self.assertEqual(local_photo.read_bytes(), orig_local_bytes)
                # Generated images exist on disk
                self.assertTrue((app.assets_dir / "LOCAL_FIGURINE_LAST.png").is_file())
                self.assertTrue((app.assets_dir / "AUTO_CRYSTAL_FIRST.png").is_file())
                self.assertTrue((app.assets_dir / "AUTO_CRYSTAL_LAST.png").is_file())

                img_recs = [r for r in mock_cli.queued_records if not r["is_video"]]
                vid_recs = [r for r in mock_cli.queued_records if r["is_video"]]

                # 3 images generated: CUT_01_LAST (edit), CUT_02_FIRST (T2I), CUT_02_LAST (edit)
                # CUT_01_FIRST MUST NOT run T2I!
                self.assertEqual(len(img_recs), 3)
                prefixes = [r["graph"]["8"]["inputs"]["filename_prefix"] for r in img_recs]
                self.assertNotIn("h3_assets/CUT_01_FIRST", prefixes)
                self.assertIn("h3_assets/CUT_01_LAST_edit", prefixes)
                self.assertIn("h3_assets/CUT_02_FIRST", prefixes)
                self.assertIn("h3_assets/CUT_02_LAST_edit", prefixes)

                # Dependency order: CUT_02_FIRST strictly before CUT_02_LAST, and all images before videos
                c2_first_rec = next(r for r in img_recs if r["graph"]["8"]["inputs"]["filename_prefix"] == "h3_assets/CUT_02_FIRST")
                c2_last_rec = next(r for r in img_recs if r["graph"]["8"]["inputs"]["filename_prefix"] == "h3_assets/CUT_02_LAST_edit")
                self.assertLess(c2_first_rec["time"], c2_last_rec["time"])
                self.assertLess(max(r["time"] for r in img_recs), min(r["time"] for r in vid_recs))

                # 2 FL2VA videos rendered with both first_frame and last_frame
                self.assertEqual(len(vid_recs), 2)
                for vr in vid_recs:
                    node10 = vr["graph"]["10"]
                    self.assertEqual(node10["class_type"], "MiniMaxH3ImageToVideo")
                    self.assertIn("first_frame", node10["inputs"])
                    self.assertIn("last_frame", node10["inputs"])
                    self.assertIn("How the reference pictures align", node10["inputs"]["prompt"])

                # Uploads from crop_to_aspect=True passed target_aspect_ratio="9:16"
                self.assertTrue(any(u["target_aspect_ratio"] == "9:16" for u in mock_cli.uploaded_images))

                # Outputs & state.json updated
                self.assertTrue((app.outputs_dir / "asmr_mix" / "CUT_01.mp4").is_file())
                self.assertTrue((app.outputs_dir / "asmr_mix" / "CUT_02.mp4").is_file())
                st = load_project_state(app.outputs_dir, "asmr_mix")
                self.assertEqual(st["CUT_01"]["status"], "done")
                self.assertEqual(st["CUT_02"]["status"], "done")
            finally:
                try:
                    tk_root.update()
                except Exception:
                    pass
                tk_root.destroy()

    def test_one_click_run_all_blocks_when_local_photo_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = pathlib.Path(tmp)
            tk_root, app = self._create_app(tmp_root)
            try:
                script_path = _write_json(tmp_root / "asmr_missing_local.json", _make_asmr_raw_script("asmr_blk"))
                app.load_script_file(script_path)

                mock_cli = MockComfyClient()
                rt = app.profile_mgr.get_runtime("acc1")
                rt.status = "ready"
                rt.gpu_name = "Mock L4"
                rt.vram_gb = 24.0
                rt.client = mock_cli  # type: ignore[assignment]
                rt.caps = ServerCapabilities()

                with mock.patch.object(messagebox, "showwarning") as warn_mock:
                    app._on_run_all()
                    self.assertFalse(app.is_running)
                    warn_mock.assert_called_once()
                    self.assertIn("LOCAL_FIGURINE.jpg", warn_mock.call_args[0][1])

                self.assertEqual(mock_cli.queued_records, [])
                self.assertFalse((app.assets_dir / "LOCAL_FIGURINE.jpg").exists())
            finally:
                try:
                    tk_root.update()
                except Exception:
                    pass
                tk_root.destroy()

    def test_batch_planner_and_tab6_asmr_cut_half(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = pathlib.Path(tmp)
            assets_dir = tmp_root / "assets"
            outputs_dir = tmp_root / "outputs"
            s_path = _write_json(tmp_root / "asmr.json", _make_asmr_raw_script("asmr_batch"))

            # Default mode (First Frame only): only CUT_01_FIRST and CUT_02_FIRST are planned!
            plan_default, errs_def = build_batch_plan([s_path], assets_dir, outputs_dir)
            self.assertEqual(errs_def, [])
            by_ref_def = {t.ref_id: t for t in plan_default.asset_tasks}
            self.assertEqual(set(by_ref_def.keys()), {"CUT_01_FIRST", "CUT_02_FIRST"})
            self.assertEqual(by_ref_def["CUT_01_FIRST"].status, "missing_local")
            self.assertEqual(by_ref_def["CUT_02_FIRST"].status, "pending")

            # With Last Frame enabled (force_asmr_last_frame=True): CUT_01_LAST waits on local, CUT_02_LAST depends on CUT_02_FIRST
            plan_missing, errs = build_batch_plan(
                [s_path], assets_dir, outputs_dir, force_asmr_last_frame=True
            )
            self.assertEqual(errs, [])
            by_ref = {t.ref_id: t for t in plan_missing.asset_tasks}
            self.assertEqual(by_ref["CUT_01_FIRST"].status, "missing_local")
            self.assertFalse(by_ref["CUT_01_FIRST"].can_generate)
            self.assertEqual(by_ref["CUT_01_LAST"].status, "waiting_local")
            self.assertFalse(by_ref["CUT_01_LAST"].can_generate)
            self.assertEqual(by_ref["CUT_02_FIRST"].status, "pending")
            self.assertTrue(by_ref["CUT_02_FIRST"].can_generate)
            self.assertEqual(by_ref["CUT_02_LAST"].status, "pending")
            self.assertTrue(by_ref["CUT_02_LAST"].can_generate)
            self.assertEqual(by_ref["CUT_02_LAST"].depends_on, [by_ref["CUT_02_FIRST"].task_id])

            # Once local photo is provided, test Tab 6 with Last Frame checkbox turned ON
            _save_test_image(assets_dir / "LOCAL_FIGURINE.jpg", (768, 1024))
            tk_root, app = self._create_app(tmp_root)
            try:
                app.var_batch_asmr_last_frame.set(True)
                app.add_batch_script_paths([s_path])
                assert app.batch_plan is not None
                by_ref_ready = {t.ref_id: t for t in app.batch_plan.asset_tasks}
                self.assertNotIn("CUT_01_FIRST", by_ref_ready)
                self.assertEqual(by_ref_ready["CUT_01_LAST"].status, "pending")
                self.assertTrue(by_ref_ready["CUT_01_LAST"].can_generate)

                mock_cli = MockComfyClient()
                rt = app.profile_mgr.get_runtime("acc1")
                rt.status = "ready"
                rt.gpu_name = "Mock L4"
                rt.vram_gb = 24.0
                rt.client = mock_cli  # type: ignore[assignment]
                rt.caps = ServerCapabilities(
                    pika_fl2va_lora="pika_h3_flex_fl2va_v1_bf16.safetensors",
                    has_auto_color_balance=True,
                )

                with mock.patch.object(messagebox, "showinfo"), mock.patch.object(
                    messagebox, "showwarning"
                ), mock.patch.object(messagebox, "showerror"):
                    self._run_in_mainloop(tk_root, app, app._on_start_batch_production)

                self.assertEqual([s.status for s in app.batch_plan.scripts], ["done"])
                self.assertTrue((app.outputs_dir / "asmr_batch" / "CUT_01.mp4").is_file())
                self.assertTrue((app.outputs_dir / "asmr_batch" / "CUT_02.mp4").is_file())
            finally:
                try:
                    tk_root.update()
                except Exception:
                    pass
                tk_root.destroy()

    def test_first_frame_only_default_and_per_shot_last_frame_toggle_e2e(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = pathlib.Path(tmp)
            tk_root, app = self._create_app(tmp_root)
            try:
                _save_test_image(app.assets_dir / "LOCAL_FIGURINE.jpg", (768, 1024))
                script_path = _write_json(tmp_root / "asmr_per_shot.json", _make_asmr_raw_script("asmr_ps"))
                app.load_script_file(script_path)

                # Default: both shots use ONLY First Frame (1 ref each)
                self.assertFalse(app.var_asmr_all_last_frame.get())
                self.assertFalse(app.var_shot_use_last_frame.get())
                self.assertEqual(app.script_data["shots"][0]["refs"], ["CUT_01_FIRST"])
                self.assertEqual(app.script_data["shots"][1]["refs"], ["CUT_02_FIRST"])

                # Enable Last Frame ONLY on shot 2 (CUT_02), leave shot 1 (CUT_01) First-Frame-only!
                app._show_shot_details(1)
                app.var_shot_use_last_frame.set(True)
                app._on_toggle_shot_use_last_frame()
                self.assertFalse(app.var_asmr_all_last_frame.get())  # Only 1 of 2 enabled
                self.assertEqual(app.script_data["shots"][0]["refs"], ["CUT_01_FIRST"])
                self.assertEqual(app.script_data["shots"][1]["refs"], ["CUT_02_FIRST", "CUT_02_LAST"])

                mock_cli = MockComfyClient()
                rt = app.profile_mgr.get_runtime("acc1")
                rt.status = "ready"
                rt.gpu_name = "Mock L4"
                rt.vram_gb = 24.0
                rt.client = mock_cli  # type: ignore[assignment]
                rt.caps = ServerCapabilities(
                    pika_fl2va_lora="pika_h3_flex_fl2va_v1_bf16.safetensors",
                    has_auto_color_balance=True,
                )

                with mock.patch.object(messagebox, "showinfo"), mock.patch.object(
                    messagebox, "showwarning"
                ), mock.patch.object(messagebox, "showerror"):
                    self._run_in_mainloop(tk_root, app, app._on_run_all)

                # CUT_01_LAST was NOT generated; CUT_02_FIRST & CUT_02_LAST WERE generated
                self.assertFalse((app.assets_dir / "LOCAL_FIGURINE_LAST.png").exists())
                self.assertTrue((app.assets_dir / "AUTO_CRYSTAL_FIRST.png").is_file())
                self.assertTrue((app.assets_dir / "AUTO_CRYSTAL_LAST.png").is_file())

                vid_recs = [r for r in mock_cli.queued_records if r["is_video"]]
                self.assertEqual(len(vid_recs), 2)
                by_prefix = {}
                for r in vid_recs:
                    save_node = next(
                        n for n in r["graph"].values() if n.get("class_type") == "SaveVideo"
                    )
                    by_prefix[save_node["inputs"]["filename_prefix"]] = r
                # CUT_01: pure single-frame I2V (first_frame only, NO last_frame, NO Picture 2 in prompt)
                c1_key = next(k for k in by_prefix if k.endswith("CUT_01"))
                n10_c1 = by_prefix[c1_key]["graph"]["10"]["inputs"]
                self.assertIn("first_frame", n10_c1)
                self.assertNotIn("last_frame", n10_c1)
                self.assertIn("Picture 1 (from Shot 1) aligns with the 0.00-second mark", n10_c1["prompt"])
                self.assertNotIn("Picture 2", n10_c1["prompt"])
                # CUT_02: 2-frame FL2VA (both first_frame and last_frame)
                c2_key = next(k for k in by_prefix if k.endswith("CUT_02"))
                n10_c2 = by_prefix[c2_key]["graph"]["10"]["inputs"]
                self.assertIn("first_frame", n10_c2)
                self.assertIn("last_frame", n10_c2)
                self.assertIn("Picture 2 (from Shot 1) aligns with the 5.17-second mark", n10_c2["prompt"])
            finally:
                try:
                    tk_root.update()
                except Exception:
                    pass
                tk_root.destroy()

    def test_random_duration_5_to_10_schema_rescaling_gui_and_batch(self) -> None:
        # 1. parse_duration_range formats
        self.assertEqual(parse_duration_range([5, 10]), (5.0, 10.0))
        self.assertEqual(parse_duration_range("5-10s"), (5.0, 10.0))
        self.assertEqual(parse_duration_range({"min": 10, "max": 5}), (5.0, 10.0))
        self.assertIsNone(parse_duration_range("invalid"))

        # 2. Load JSON with project.duration_range=[5, 10] and duration="random" / omitted / explicit range
        items = []
        for idx in range(1, 9):
            item = {
                "id": f"CUT_{idx:02d}",
                "title": f"Vật thể {idx}",
                "first_frame": {"source": "auto", "file": f"R_{idx:02d}_FIRST.png", "gen_prompt": "Macro."},
                "last_frame": {"source": "auto", "file": f"R_{idx:02d}_LAST.png", "edit_prompt": "Edit <Picture 1>."},
                "video_prompt": {
                    "motion": (
                        "[Shot 1] From 0.00s to 0.90s, knife enters. From 0.90s to 3.40s, cuts down. "
                        "From 3.40s to 5.10s, splits apart. From 5.10s to 6.58s, knife withdraws."
                    ),
                    "sound": "Crisp tap at 0.8s, crunch to 3.4s, settle at 5.5s.",
                    "music": "N/A",
                },
                "subs": [],
            }
            if idx % 3 == 1:
                item["duration"] = "random"
            elif idx % 3 == 2:
                item["duration"] = [6, 9]
            # idx % 3 == 0 omits duration -> falls back to project.duration_range
            items.append(item)

        raw = _make_asmr_raw_script("asmr_rand", items=items)
        raw["project"]["duration_range"] = [5, 10]
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = pathlib.Path(tmp)
            sp = _write_json(tmp_root / "asmr_rand.json", raw)
            loaded = load_script(sp)
            self.assertEqual(loaded["project"]["duration_range"], [5, 10])
            durs = [float(s["duration"]) for s in loaded["shots"]]
            for d in durs:
                self.assertGreaterEqual(d, 5.0)
                self.assertLessEqual(d, 10.0)
            for a, b in zip(durs, durs[1:]):
                self.assertNotEqual(a, b, f"Consecutive durations repeated: {durs}")

            # 3. compile_h3_prompt proportionally rescales 0.00s..6.58s timestamps when duration != 6
            shot_9s = dict(loaded["shots"][0], duration=9.0)
            compiled_9s = compile_h3_prompt(shot_9s, loaded["project"])
            self.assertIn("to 9.42s", compiled_9s)
            self.assertNotIn("6.58s", compiled_9s)
            self.assertIn("at 7.9s", compiled_9s)  # 5.5 * (9.4167 / 6.58) = 7.87 -> 7.9s

            shot_5s = dict(loaded["shots"][0], duration=5.0)
            compiled_5s = compile_h3_prompt(shot_5s, loaded["project"])
            self.assertIn("to 5.17s", compiled_5s)
            self.assertNotIn("6.58s", compiled_5s)

            shot_6s = dict(loaded["shots"][0], duration=6.0)
            compiled_6s = compile_h3_prompt(shot_6s, loaded["project"])
            self.assertIn("From 5.10s to 6.58s", compiled_6s)
            self.assertIn("at 5.5s", compiled_6s)

            # 4. randomize_script_durations helper
            updated = randomize_script_durations(loaded, 5.0, 10.0, rng=random.Random(42))
            self.assertEqual(updated, 8)
            durs2 = [float(s["duration"]) for s in loaded["shots"]]
            self.assertTrue(all(5.0 <= d <= 10.0 for d in durs2))
            self.assertTrue(len(set(durs2)) >= 3)

            # 5. Batch planner randomize_duration_range & GUI button
            fixed_sp = _write_json(tmp_root / "asmr_fixed.json", _make_asmr_raw_script("asmr_fix"))
            plan, errs = build_batch_plan(
                [fixed_sp],
                assets_dir=tmp_root / "assets",
                outputs_dir=tmp_root / "outputs",
                randomize_duration_range=(5.0, 10.0),
            )
            self.assertEqual(errs, [])
            for sh in plan.scripts[0].data["shots"]:
                self.assertGreaterEqual(float(sh["duration"]), 5.0)
                self.assertLessEqual(float(sh["duration"]), 10.0)

            tk_root, app = self._create_app(tmp_root)
            try:
                app.load_script_file(fixed_sp)
                app._on_randomize_durations()
                for sh in app.script_data["shots"]:
                    self.assertGreaterEqual(float(sh["duration"]), 5.0)
                    self.assertLessEqual(float(sh["duration"]), 10.0)
                app.var_batch_random_duration.set(True)
                app.add_batch_script_paths([fixed_sp])
                assert app.batch_plan is not None
                for sh in app.batch_plan.scripts[0].data["shots"]:
                    self.assertGreaterEqual(float(sh["duration"]), 5.0)
                    self.assertLessEqual(float(sh["duration"]), 10.0)
            finally:
                try:
                    tk_root.update()
                except Exception:
                    pass
                tk_root.destroy()

    def test_top_item_title_overlay_rendering_and_gui_toggle(self) -> None:
        # 1. Name extraction & top-position style
        self.assertEqual(
            extract_item_display_name("Cắt Đôi Tượng Tô Thạch Cao (Ảnh Thật)"),
            "Tượng Tô Thạch Cao",
        )
        self.assertEqual(
            extract_item_display_name("Cắt Đôi Chai Nước Mắm Thủy Tinh"),
            "Chai Nước Mắm Thủy Tinh",
        )
        self.assertEqual(extract_item_display_name("Quả Dừa Tươi"), "Quả Dừa Tươi")

        top_style = build_item_title_style(SubtitleStyle(position="bottom", margin_v=110))
        self.assertEqual(top_style.position, "top")
        ov, y0, y1 = create_subtitle_overlay(576, 1024, "Chai Nước Mắm Thủy Tinh", top_style)
        self.assertGreater(y1, y0)
        self.assertLess(y1, 1024 // 3, "Item title overlay must render at the top of the video")

        # 2. Image preview helper draws at top, leaves bottom untouched
        import numpy as np

        plain = Image.new("RGB", (576, 1024), (30, 60, 90))
        with_title = render_item_title_on_image(plain, "Cắt Đôi Quả Dừa Tươi", top_style)
        arr_plain = np.asarray(plain)
        arr_titled = np.asarray(with_title)
        self.assertGreater(int(np.abs(arr_titled[:300].astype(int) - arr_plain[:300].astype(int)).sum()), 0)
        self.assertEqual(int(np.abs(arr_titled[700:].astype(int) - arr_plain[700:].astype(int)).sum()), 0)

        # 3. Real PyAV MP4 assembly with show_item_title=True vs False
        import av
        from fractions import Fraction

        def _make_solid_mp4(path: pathlib.Path, rgb: tuple[int, int, int], frames: int = 8) -> None:
            path.parent.mkdir(parents=True, exist_ok=True)
            with av.open(str(path), mode="w", format="mp4") as oc:
                vs = oc.add_stream("libx264", rate=24)
                vs.width = 256
                vs.height = 448
                vs.pix_fmt = "yuv420p"
                arr = np.zeros((448, 256, 3), dtype=np.uint8)
                arr[:, :] = rgb
                for i in range(frames):
                    vf = av.VideoFrame.from_ndarray(arr, format="rgb24").reformat(format="yuv420p")
                    vf.pts = i
                    vf.time_base = Fraction(1, 24)
                    for pkt in vs.encode(vf):
                        oc.mux(pkt)
                for pkt in vs.encode(None):
                    oc.mux(pkt)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = pathlib.Path(tmp)
            v1 = tmp_root / "CUT_01.mp4"
            v2 = tmp_root / "CUT_02.mp4"
            _make_solid_mp4(v1, (20, 40, 80))
            _make_solid_mp4(v2, (20, 80, 40))
            clips = [
                ClipSpec(clip_id="CUT_01", title="Cắt Đôi Tảng Đá Ngọc Lam", video_path=v1, subs=[], nominal_duration=0.33),
                ClipSpec(clip_id="CUT_02", title="Cắt Đôi Quả Cam Đỏ Huyết", video_path=v2, subs=[], nominal_duration=0.33),
            ]
            out_on = tmp_root / "merged_title_on.mp4"
            srt_on = tmp_root / "merged_title_on.srt"
            ok_on, msg_on = assemble_video_with_subtitles(
                clips,
                out_on,
                burn_subtitles=False,
                show_item_title=True,
                export_srt_path=srt_on,
                crf=20,
            )
            self.assertTrue(ok_on, msg_on)
            self.assertIn("tên vật phẩm phía trên", msg_on)
            self.assertTrue(out_on.is_file())
            srt_txt = srt_on.read_text("utf-8")
            self.assertIn("Tảng Đá Ngọc Lam", srt_txt)
            self.assertIn("Quả Cam Đỏ Huyết", srt_txt)

            out_off = tmp_root / "merged_title_off.mp4"
            ok_off, msg_off = assemble_video_with_subtitles(
                clips,
                out_off,
                burn_subtitles=False,
                show_item_title=False,
                crf=20,
            )
            self.assertTrue(ok_off, msg_off)
            self.assertNotIn("tên vật phẩm", msg_off)

            # Compare decoded frame 2 top band: ON has bright white text pixels, OFF stays uniform dark
            with av.open(str(out_on)) as ic_on, av.open(str(out_off)) as ic_off:
                f_on = [f.to_ndarray(format="rgb24") for f in ic_on.decode(video=0)][2]
                f_off = [f.to_ndarray(format="rgb24") for f in ic_off.decode(video=0)][2]
            top_diff = float(np.abs(f_on[:160].astype(float) - f_off[:160].astype(float)).mean())
            bot_diff = float(np.abs(f_on[300:].astype(float) - f_off[300:].astype(float)).mean())
            self.assertGreater(top_diff, 5.0, "Top band should visibly render item title text")
            self.assertLess(bot_diff, 2.0, "Bottom band should remain clean when only top item title is enabled")

            # 4. GUI Tab 5 + Tab 6 checkboxes & JSON project.show_item_title sync
            raw = _make_asmr_raw_script("asmr_title_opt")
            raw["project"]["show_item_title"] = True
            sp = _write_json(tmp_root / "asmr_titled.json", raw)
            tk_root, app = self._create_app(tmp_root)
            try:
                self.assertFalse(app.var_post_show_item_title.get())
                self.assertFalse(app.var_batch_show_item_title.get())
                app.load_script_file(sp)
                self.assertTrue(app.var_post_show_item_title.get())
                app._update_subtitle_preview()
                self.assertIsNotNone(app._post_preview_tk_img)
            finally:
                try:
                    tk_root.update()
                except Exception:
                    pass
                tk_root.destroy()

    def test_laser_cleaning_template_engine_and_ep1_script(self) -> None:
        # 1. Title extraction strips Laser prefixes cleanly
        self.assertEqual(extract_item_display_name("Tẩy Rỉ Sét Đồng Xu Vàng Cổ Đại"), "Đồng Xu Vàng Cổ Đại")
        self.assertEqual(extract_item_display_name("Bắn Laser Tẩy Rỉ Sét Lưỡi Rìu Cổ"), "Lưỡi Rìu Cổ")
        self.assertEqual(extract_item_display_name("Phục Chế Laser Chuông Đồng Cổ"), "Chuông Đồng Cổ")

        # 2. Synthesizer helpers for minimal local-photo laser scripts
        synth_edit = _synthesize_laser_edit_prompt(
            {
                "object_name": "forged steel wrench",
                "contamination": "thick orange rust",
                "clean_surface": "gleaming bare satin steel",
            }
        )
        self.assertTrue(synth_edit.startswith("Edit the exact photograph in <Picture 1>."))
        self.assertIn("100% locked and motionless", synth_edit)
        self.assertIn("NO hands", synth_edit)
        self.assertIn("gleaming bare satin steel", synth_edit)

        synth_motion = _synthesize_laser_motion_prompt(
            {
                "object_name": "forged steel wrench",
                "contamination": "thick orange rust",
                "clean_surface": "gleaming bare satin steel",
            },
            duration=9.0,
        )
        self.assertIn("zero human hands", synth_motion)
        self.assertIn("to 9.42s", synth_motion)

        # 3. Verify all 4 Laser episodes (60 items, LASER_01..60, 120 globally unique filenames, 7-13s random)
        laser_dir = PROJECT_ROOT / "kich-ban" / "LASER" / "TAY_RI_SET"
        laser_paths = sorted(laser_dir.glob("laser_tay_ri_set_*.json"))
        self.assertEqual(len(laser_paths), 4)

        expected_ids = [f"CLEAN_{i:02d}" for i in range(1, 16)]
        global_seen_files: set[str] = set()
        global_seen_titles: set[str] = set()
        seen_duration_patterns: set[tuple[float, ...]] = set()
        ep_specs = [
            ("laser_tay_ri_set_01.json", 1),
            ("laser_tay_ri_set_02.json", 16),
            ("laser_tay_ri_set_03.json", 31),
            ("laser_tay_ri_set_04.json", 46),
        ]

        ep1_loaded: dict[str, Any] | None = None
        for fname, start_num in ep_specs:
            laser_path = laser_dir / fname
            self.assertTrue(laser_path.is_file(), f"Thiếu kịch bản Laser: {laser_path}")

            raw = json.loads(laser_path.read_text("utf-8"))
            self.assertTrue(is_laser_cleaning_script(raw), fname)
            self.assertTrue(is_asmr_cut_half_script(raw), fname)

            loaded = load_script(laser_path)
            if ep1_loaded is None:
                ep1_loaded = loaded
            self.assertEqual(loaded.get("template"), "laser_cleaning", fname)
            self.assertEqual(loaded["project"].get("duration_range"), [7, 13], fname)
            self.assertTrue(loaded["project"].get("show_item_title"), fname)
            self.assertFalse(loaded["project"].get("use_last_frame"), fname)

            self.assertEqual([s["id"] for s in loaded["shots"]], expected_ids, fname)
            self.assertEqual([s["action_preset"] for s in loaded["shots"]], ["asmr_fast"] * 15, fname)
            self.assertEqual(len(loaded["assets"]), 30, fname)

            durs = [float(s["duration"]) for s in loaded["shots"]]
            self.assertTrue(all(7.0 <= d <= 13.0 for d in durs), f"{fname}: Durations out of [7, 13]: {durs}")
            self.assertEqual(set(durs), {7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0}, fname)
            for a, b in zip(durs, durs[1:]):
                self.assertNotEqual(a, b, f"{fname}: Adjacent laser shots repeat duration: {durs}")
            self.assertNotIn(tuple(durs), seen_duration_patterns, f"{fname}: Duplicated duration sequence")
            seen_duration_patterns.add(tuple(durs))

            for idx, shot in enumerate(loaded["shots"], start=start_num):
                self.assertEqual(shot["workflow"], "i2v", f"{fname}:{shot['id']}")
                self.assertEqual(shot.get("template_kind"), "laser_cleaning", f"{fname}:{shot['id']}")
                self.assertFalse(shot["use_last_frame"], f"{fname}:{shot['id']}")
                self.assertEqual(shot["refs"], [f"{shot['id']}_FIRST"])
                self.assertIn("laser cleaning", shot["prompt"]["summary"].lower())
                self.assertNotIn("cutting", shot["prompt"]["summary"].lower())

                disp_title = extract_item_display_name(shot["title"]).lower()
                self.assertNotIn(disp_title, global_seen_titles, f"Trùng tiêu đề vật thể Laser: {shot['title']}")
                global_seen_titles.add(disp_title)

                actual_sec = snap_h3_frames(float(shot["duration"])) / 24.0
                compiled_1f = compile_h3_prompt(shot, loaded["project"])
                self.assertIn(f"to {actual_sec:.2f}s", compiled_1f, f"{fname}:{shot['id']}")
                self.assertIn("laser-cleaning vaporization physics", compiled_1f, f"{fname}:{shot['id']}")
                self.assertNotIn("cutting physics", compiled_1f, f"{fname}:{shot['id']}")
                self.assertNotIn("Picture 2", compiled_1f, f"{fname}:{shot['id']}")
                self.assertIn("non_diegetic_music: N/A", compiled_1f)

                f_asset = loaded["assets"][f"{shot['id']}_FIRST"]
                l_asset = loaded["assets"][f"{shot['id']}_LAST"]
                self.assertTrue(f_asset["file"].startswith(f"LASER_{idx:02d}_"), f"{fname}:{f_asset['file']}")
                self.assertTrue(l_asset["file"].startswith(f"LASER_{idx:02d}_"), f"{fname}:{l_asset['file']}")
                self.assertEqual(f_asset["source_mode"], "auto")
                self.assertTrue(l_asset["edit_refs_required"])
                self.assertEqual(l_asset["edit_refs"], [f"{shot['id']}_FIRST"])
                self.assertIn("100% locked and motionless", l_asset["gen_prompt"], f"{fname}:{shot['id']}")
                self.assertIn("zero hands", f_asset["gen_prompt"].lower(), f"{fname}:{shot['id']}")
                self.assertNotIn(f_asset["file"], global_seen_files)
                self.assertNotIn(l_asset["file"], global_seen_files)
                global_seen_files.add(f_asset["file"])
                global_seen_files.add(l_asset["file"])

            with tempfile.TemporaryDirectory() as tmp:
                assets_dir = pathlib.Path(tmp) / "assets"
                outputs_dir = pathlib.Path(tmp) / "outputs"
                for ref_id, ainfo in loaded["assets"].items():
                    if ref_id.endswith("_FIRST"):
                        _save_test_image(assets_dir / ainfo["file"], (576, 1024))
                rep_1f = validate_project(loaded, assets_dir, outputs_dir=outputs_dir)
                self.assertTrue(rep_1f["ok"], f"{fname} 1F validate failed: {rep_1f['errors']}")
                self.assertEqual(rep_1f["warnings"], [], fname)

        self.assertEqual(len(global_seen_files), 120)
        self.assertEqual(len(global_seen_titles), 60)

        # 4. Supports 1-click Last Frame toggle and GUI loading
        assert ep1_loaded is not None
        with tempfile.TemporaryDirectory() as tmp:
            assets_dir = pathlib.Path(tmp) / "assets"
            outputs_dir = pathlib.Path(tmp) / "outputs"
            updated = set_project_asmr_last_frame(ep1_loaded, True)
            self.assertEqual(updated, 15)
            shot0 = ep1_loaded["shots"][0]
            self.assertTrue(is_shot_using_asmr_last_frame(shot0, ep1_loaded["assets"]))
            self.assertIn("laser-cleaned restored final state", shot0["prompt"]["subjects"].lower())
            compiled_2f = compile_h3_prompt(shot0, ep1_loaded["project"])
            self.assertIn("Picture 2 (from Shot 1) aligns with the 9.42-second mark", compiled_2f)

            for ainfo in ep1_loaded["assets"].values():
                _save_test_image(assets_dir / ainfo["file"], (576, 1024))
            rep_2f = validate_project(ep1_loaded, assets_dir, outputs_dir=outputs_dir)
            self.assertTrue(rep_2f["ok"], f"Laser 2F validate failed: {rep_2f['errors']}")

            tk_root, app = self._create_app(pathlib.Path(tmp))
            try:
                app.load_script_file(laser_dir / "laser_tay_ri_set_04.json")
                self.assertEqual(app.script_data.get("template"), "laser_cleaning")
                self.assertTrue(app.var_post_show_item_title.get())
            finally:
                try:
                    tk_root.update()
                except Exception:
                    pass
                tk_root.destroy()

    def test_choice_showcase_template_engine_hook_banner_and_3_episodes(self) -> None:
        # 1. Hook + choice title formatting
        self.assertEqual(
            format_item_title_for_display(
                "1. Bò Wagyu Nướng Than Hoa Nhật Bản",
                "Bạn chọn bữa tối nào đêm nay?",
            ),
            "Bạn chọn bữa tối nào đêm nay?\n1. Bò Wagyu Nướng Than Hoa Nhật Bản",
        )
        self.assertEqual(
            format_item_title_for_display("1. Bò Wagyu Nướng Than Hoa Nhật Bản", ""),
            "1. Bò Wagyu Nướng Than Hoa Nhật Bản",
        )

        # 2. Synthesizer helper for local-photo choice scripts
        synth_motion = _synthesize_choice_motion_prompt(
            {
                "scene_name": "sunlit coastal cliffside espresso terrace",
                "setting": "Mediterranean limestone balcony overlooking turquoise sea",
                "camera_move": "ultra-smooth slow steady forward dolly-in",
                "living_details": "delicate steam curling off espresso and sparkling waves below",
                "lighting_mood": "golden-hour morning sunlight",
            },
            duration=10.0,
        )
        self.assertIn("to 10.12s", synth_motion)
        self.assertIn("zero on-screen text", synth_motion.lower())

        # 3. Verify all 12 multi-theme Choice Showcase episodes (66 picks, 5-6 picks/ep, random 8-12s, pure 1-frame I2V)
        choice_dir = PROJECT_ROOT / "kich-ban" / "CHON_LUA"
        all_choice_files = sorted(choice_dir.glob("chon_lua_*.json"))
        self.assertEqual(len(all_choice_files), 12)
        ep_specs = [
            ("chon_lua_01_bua_toi_dinh_cao.json", 6, "CHON_T01_"),
            ("chon_lua_02_phuong_tien_du_hanh.json", 5, "CHON_T02_"),
            ("chon_lua_03_noi_ngam_minh_thu_gian.json", 6, "CHON_T03_"),
            ("chon_lua_04_goc_doc_sach_ca_phe.json", 5, "CHON_T04_"),
            ("chon_lua_05_binh_minh_mo_rem.json", 6, "CHON_T05_"),
            ("chon_lua_06_noi_tru_an_tan_the.json", 5, "CHON_T06_"),
            ("chon_lua_07_trang_mieng_banh_ngot.json", 6, "CHON_T07_"),
            ("chon_lua_08_dem_cam_trai_thien_nhien.json", 5, "CHON_T08_"),
            ("chon_lua_09_khong_gian_giai_tri_tai_gia.json", 6, "CHON_T09_"),
            ("chon_lua_10_canh_cua_than_ky_viet_nam.json", 5, "CHON_T10_"),
            ("chon_lua_11_thu_cung_cuc_hiem.json", 6, "CHON_T11_"),
            ("chon_lua_12_thu_thach_7_ngay_1_ty.json", 5, "CHON_T12_"),
        ]
        global_files: set[str] = set()
        global_titles: set[str] = set()
        total_durations: list[float] = []

        for fname, expected_count, prefix in ep_specs:
            fpath = choice_dir / fname
            self.assertTrue(fpath.is_file(), f"Thiếu tập Chọn Lựa: {fpath}")

            raw = json.loads(fpath.read_text("utf-8"))
            self.assertTrue(is_choice_showcase_script(raw), fname)
            self.assertTrue(is_asmr_cut_half_script(raw), fname)

            loaded = load_script(fpath)
            self.assertEqual(loaded.get("template"), "choice_showcase", fname)
            self.assertEqual(loaded["project"].get("duration_range"), [8, 12], fname)
            self.assertTrue(loaded["project"].get("show_item_title"), fname)
            self.assertEqual(loaded["project"].get("audio_fade_out_sec"), 1.8, fname)
            self.assertEqual(loaded["project"].get("audio_fade_in_sec"), 0.35, fname)
            self.assertTrue(str(loaded["project"].get("choice_hook") or "").strip(), fname)

            expected_ids = [f"PICK_{i:02d}" for i in range(1, expected_count + 1)]
            self.assertEqual([s["id"] for s in loaded["shots"]], expected_ids, fname)
            self.assertEqual([s["action_preset"] for s in loaded["shots"]], ["asmr_fast"] * expected_count, fname)
            # Pure 1-frame I2V: only FIRST assets created, no unused _LAST clutter
            self.assertEqual(len(loaded["assets"]), expected_count, fname)
            self.assertTrue(all(aid.endswith("_FIRST") for aid in loaded["assets"]), fname)

            durs = [float(s["duration"]) for s in loaded["shots"]]
            self.assertTrue(all(8.0 <= d <= 12.0 for d in durs), f"{fname}: durations out of [8, 12]: {durs}")
            self.assertGreaterEqual(len(set(durs)), 4, f"{fname}: too few distinct durations: {durs}")
            for a, b in zip(durs, durs[1:]):
                self.assertNotEqual(a, b, f"{fname}: adjacent choices repeat duration: {durs}")
            total_durations.append(round(sum(snap_h3_frames(d) / 24.0 for d in durs), 2))

            for idx, shot in enumerate(loaded["shots"], start=1):
                self.assertEqual(shot["workflow"], "i2v", f"{fname}:{shot['id']}")
                self.assertEqual(shot.get("template_kind"), "choice_showcase", f"{fname}:{shot['id']}")
                self.assertEqual(shot["refs"], [f"{shot['id']}_FIRST"])
                self.assertTrue(shot["title"].startswith(f"{idx}. "), f"{fname}:{shot['title']}")

                norm_title = shot["title"].lower()
                self.assertNotIn(norm_title, global_titles, f"Trùng lựa chọn: {shot['title']}")
                global_titles.add(norm_title)

                actual_sec = snap_h3_frames(float(shot["duration"])) / 24.0
                compiled = compile_h3_prompt(shot, loaded["project"])
                self.assertIn(f"to {actual_sec:.2f}s", compiled, f"{fname}:{shot['id']}")
                self.assertIn("Picture 1 (from Shot 1) aligns with the 0.00-second mark", compiled)
                self.assertNotIn("Picture 2", compiled)
                self.assertNotIn("cutting physics", compiled.lower())
                self.assertNotIn("non_diegetic_music: N/A", compiled, f"{fname}:{shot['id']} must include tailored music")
                self.assertIn("fade-out", compiled.lower(), f"{fname}:{shot['id']} music must specify end fade-out")
                self.assertIn(f"by {actual_sec:.2f}s", compiled, f"{fname}:{shot['id']} music fade-out end mismatch")

                f_asset = loaded["assets"][f"{shot['id']}_FIRST"]
                self.assertTrue(f_asset["file"].startswith(f"{prefix}{idx:02d}_"), f"{fname}:{f_asset['file']}")
                self.assertEqual(f_asset["source_mode"], "auto")
                self.assertIn("zero people", f_asset["gen_prompt"].lower(), f"{fname}:{shot['id']}")
                self.assertNotIn(f_asset["file"], global_files)
                global_files.add(f_asset["file"])

            with tempfile.TemporaryDirectory() as tmp:
                assets_dir = pathlib.Path(tmp) / "assets"
                outputs_dir = pathlib.Path(tmp) / "outputs"
                for ainfo in loaded["assets"].values():
                    _save_test_image(assets_dir / ainfo["file"], (576, 1024))
                rep = validate_project(loaded, assets_dir, outputs_dir=outputs_dir)
                self.assertTrue(rep["ok"], f"{fname} validate failed: {rep['errors']}")
                self.assertEqual(rep["warnings"], [], fname)

        self.assertEqual(len(global_files), 66)
        self.assertEqual(len(global_titles), 66)
        # All 12 episodes have distinct total durations
        self.assertEqual(len(set(total_durations)), 12, f"Total durations should all vary: {total_durations}")

        # 4. Verify GUI loads choice_showcase with choice_hook & audio_fade_out synced + real PyAV audio fade-out
        import av
        import numpy as np
        from fractions import Fraction

        # Direct unit check of raised-cosine fade envelope
        sr = 48000
        flat = np.ones((2, sr * 3), dtype=np.float32)
        faded = apply_audio_fade_envelope(flat, sr, fade_in_sec=0.3, fade_out_sec=1.0)
        self.assertLess(float(np.abs(faded[:, 0]).max()), 1e-4)
        self.assertGreater(float(np.abs(faded[:, sr]).mean()), 0.99)
        self.assertLess(float(np.abs(faded[:, -1]).max()), 1e-4)
        self.assertLess(float(np.abs(faded[:, -sr // 4 :]).mean()), 0.16)

        def _make_tone_mp4(dest: pathlib.Path, rgb: tuple[int, int, int], sec: float = 2.0) -> None:
            fps = 24
            n_frames = int(round(sec * fps))
            with av.open(str(dest), mode="w") as oc:
                vs = oc.add_stream("libx264", rate=fps)
                vs.width = 256
                vs.height = 448
                vs.pix_fmt = "yuv420p"
                aus = oc.add_stream("aac", rate=sr)
                aus.layout = "stereo"
                arr = np.zeros((448, 256, 3), dtype=np.uint8)
                arr[:, :] = rgb
                for i in range(n_frames):
                    vf = av.VideoFrame.from_ndarray(arr, format="rgb24").reformat(format="yuv420p")
                    vf.pts = i
                    vf.time_base = Fraction(1, fps)
                    for pkt in vs.encode(vf):
                        oc.mux(pkt)
                total_s = int(round(sec * sr))
                t = np.arange(total_s, dtype=np.float32) / float(sr)
                tone = (0.5 * np.sin(2.0 * np.pi * 440.0 * t)).astype(np.float32)
                stereo = np.stack([tone, tone], axis=0)
                pts = 0
                for pos in range(0, total_s, 1024):
                    chunk = np.ascontiguousarray(stereo[:, pos : pos + 1024])
                    af = av.AudioFrame.from_ndarray(chunk, format="fltp", layout="stereo")
                    af.sample_rate = sr
                    af.pts = pts
                    af.time_base = Fraction(1, sr)
                    pts += chunk.shape[1]
                    for pkt in aus.encode(af):
                        oc.mux(pkt)
                for pkt in vs.encode(None):
                    oc.mux(pkt)
                for pkt in aus.encode(None):
                    oc.mux(pkt)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = pathlib.Path(tmp)
            v1 = tmp_root / "PICK_01.mp4"
            v2 = tmp_root / "PICK_02.mp4"
            _make_tone_mp4(v1, (40, 30, 60), sec=2.0)
            _make_tone_mp4(v2, (30, 60, 40), sec=2.0)
            merged_fade = tmp_root / "choice_merged_fade.mp4"
            clips = [
                ClipSpec(
                    clip_id="PICK_01",
                    title="1. Lựa Chọn Một",
                    video_path=v1,
                    nominal_duration=2.0,
                    header_text="Bạn chọn cảnh nào?",
                ),
                ClipSpec(
                    clip_id="PICK_02",
                    title="2. Lựa Chọn Hai",
                    video_path=v2,
                    nominal_duration=2.0,
                    header_text="Bạn chọn cảnh nào?",
                ),
            ]
            ok_f, msg_f = assemble_video_with_subtitles(
                clips,
                merged_fade,
                burn_subtitles=False,
                show_item_title=True,
                clip_audio_fade_out_sec=0.8,
                clip_audio_fade_in_sec=0.2,
                crf=22,
            )
            self.assertTrue(ok_f, msg_f)
            self.assertIn("fade-out nhạc 0.8s cuối mỗi cảnh", msg_f)
            # Decode merged audio and confirm Clip 1 mid is loud while Clip 1 tail (right before transition) fades near zero
            dec_chunks: list[np.ndarray] = []
            with av.open(str(merged_fade)) as ic:
                resamp = av.AudioResampler(format="fltp", layout="stereo", rate=sr)
                for af in ic.decode(audio=0):
                    for rf in resamp.resample(af):
                        dec_chunks.append(rf.to_ndarray()[:2])
            merged_aud = np.concatenate(dec_chunks, axis=1)
            mid_clip1_rms = float(np.sqrt(np.mean(merged_aud[:, int(0.6 * sr) : int(1.1 * sr)] ** 2)))
            tail_clip1_rms = float(np.sqrt(np.mean(merged_aud[:, int(1.85 * sr) : int(1.98 * sr)] ** 2)))
            tail_clip2_rms = float(np.sqrt(np.mean(merged_aud[:, -int(0.15 * sr) :] ** 2)))
            self.assertGreater(mid_clip1_rms, 0.25)
            self.assertLess(tail_clip1_rms, mid_clip1_rms * 0.2, "Clip 1 audio should smoothly fade down before Clip 2")
            self.assertLess(tail_clip2_rms, mid_clip1_rms * 0.2, "Clip 2 audio should smoothly fade down at the end")

            tk_root, app = self._create_app(tmp_root)
            try:
                app.load_script_file(choice_dir / "chon_lua_02_phuong_tien_du_hanh.json")
                self.assertEqual(app.script_data.get("template"), "choice_showcase")
                self.assertTrue(app.var_post_show_item_title.get())
                self.assertEqual(app.var_post_audio_fade_out.get(), "1.8")
                self.assertEqual(len(app._post_clips), 5)
                self.assertEqual(app._post_clips[0].header_text, "Bạn chọn phương tiện nào đi 1 tháng?")
                app._update_subtitle_preview()
                self.assertIsNotNone(app._post_preview_tk_img)
            finally:
                try:
                    tk_root.update()
                except Exception:
                    pass
                tk_root.destroy()

    def _assert_clean_single_speaker_vietnamese_sound(
        self, fname: str, shot: dict[str, Any]
    ) -> None:
        sound = str((shot.get("prompt") or {}).get("sound") or "")
        sid = str(shot.get("id") or "")
        dur = float(shot.get("duration") or 0.0)

        # 1. Strictly 1 quoted dialogue utterance per shot -> ZERO speaker mixing!
        quotes = re.findall(r'"([^"]+)"', sound)
        self.assertEqual(
            len(quotes),
            1,
            f"{fname}:{sid} must have strictly 1 spoken quote per shot (found {len(quotes)}: {quotes})",
        )
        spoken_text = quotes[0].strip()
        words = [w for w in re.split(r"\s+", spoken_text) if w]
        self.assertLessEqual(
            len(words),
            22,
            f"{fname}:{sid} has too many words ({len(words)} > 22): {spoken_text}",
        )

        # 2. Check timing window & speaking speed <= 3.1 words/sec with safe head/tail margins
        m_span = re.search(
            r'From\s+(\d+(?:\.\d+)?)s\s+to\s+(\d+(?:\.\d+)?)s,\s+[^."]+"[^"]+"',
            sound,
        )
        self.assertIsNotNone(m_span, f"{fname}:{sid} missing From X.Xs to Y.Ys dialogue span")
        assert m_span is not None
        t_from = float(m_span.group(1))
        t_to = float(m_span.group(2))
        self.assertGreaterEqual(t_from, 0.55, f"{fname}:{sid} dialogue starts too early ({t_from}s)")
        self.assertLessEqual(t_to, dur - 0.5, f"{fname}:{sid} dialogue ends too close to cut ({t_to}s / {dur}s)")
        rate = len(words) / max(0.1, t_to - t_from)
        self.assertLessEqual(
            rate,
            3.1,
            f"{fname}:{sid} speaking rate too fast ({rate:.2f} words/s > 3.1): {spoken_text}",
        )

        # 3. Clean vocal space & pure Vietnamese (no gibberish / loanword / voice-distorting triggers)
        sound_low = sound.lower()
        spoken_low = spoken_text.lower()
        self.assertIn("vietnamese", sound_low, f"{fname}:{sid} must explicitly specify Vietnamese")
        for forbidden_sound in ("muffled", "comms filter", "radio filter", "loud continuous"):
            self.assertNotIn(
                forbidden_sound,
                sound_low,
                f"{fname}:{sid} contains voice-distorting '{forbidden_sound}' in sound",
            )
        for forbidden_spoken in (
            "micro",
            "ô-xy",
            "phun tốp-ping",
            "săn seo",
            "mi-li",
            "bill",
            "sale",
            "game",
            "phùùù",
            "vèèè",
            "ùuuuu",
        ):
            self.assertNotIn(
                forbidden_spoken,
                spoken_low,
                f"{fname}:{sid} contains non-pure-Vietnamese trigger '{forbidden_spoken}' in dialogue",
            )

    def test_vietnamese_object_interview_3_pilot_scripts(self) -> None:
        pv_dir = PROJECT_ROOT / "kich-ban" / "PHONG_VAN_VN"
        pilot_files = [
            ("pv_01_cuc_nong_dieu_hoa.json", "ENV_PV01_BALCONY", "SCENE_PV01_CUC_NONG"),
            ("pv_02_con_gian_bay_phong_tro.json", "ENV_PV02_DORM_ROOM", "SCENE_PV02_CON_GIAN"),
            ("pv_03_vi_tien_cuoi_thang.json", "ENV_PV03_CAFE_DESK", "SCENE_PV03_VI_TIEN"),
            ("pv_04_cai_can_sau_tet.json", "ENV_PV04_BATHROOM_FLOOR", "SCENE_PV04_CAI_CAN"),
            ("pv_05_o_cam_dien_qua_tai.json", "ENV_PV05_RENTAL_CORNER", "SCENE_PV05_O_CAM_DIEN"),
            ("pv_06_con_muoi_tat_den.json", "ENV_PV06_BEDROOM_WALL", "SCENE_PV06_CON_MUOI"),
            ("pv_07_dong_ho_bao_thuc.json", "ENV_PV07_MORNING_BEDROOM", "SCENE_PV07_DONG_HO"),
            ("pv_08_cho_co_canh_cong.json", "ENV_PV08_VIETNAMESE_GATE", "SCENE_PV08_CHO_CO"),
            ("pv_09_noi_com_dien_quen_bat_nut.json", "ENV_PV09_FAMILY_KITCHEN", "SCENE_PV09_NOI_COM_DIEN"),
        ]
        seen_scene_files: set[str] = set()
        seen_env_files: set[str] = set()

        for fname, expected_env_id, expected_scene_id in pilot_files:
            fpath = pv_dir / fname
            self.assertTrue(fpath.is_file(), f"Thiếu tập Phỏng vấn VN: {fpath}")
            loaded = load_script(fpath)
            self.assertEqual(loaded.get("schema_version"), "1.0", fname)
            self.assertEqual(
                set(loaded["assets"].keys()),
                {"CHAR_PV_REPORTER", expected_env_id, expected_scene_id},
                fname,
            )
            self.assertTrue(loaded["assets"]["CHAR_PV_REPORTER"]["remove_bg"], fname)
            self.assertFalse(loaded["assets"][expected_env_id]["remove_bg"], fname)
            self.assertFalse(loaded["assets"][expected_scene_id]["remove_bg"], fname)

            env_file = loaded["assets"][expected_env_id]["file"]
            self.assertNotIn(env_file, seen_env_files)
            seen_env_files.add(env_file)

            scene_file = loaded["assets"][expected_scene_id]["file"]
            self.assertNotIn(scene_file, seen_scene_files)
            seen_scene_files.add(scene_file)

            shots = loaded["shots"]
            # 7 strictly alternating single-speaker shots: PV(1), Obj(2), PV(3), Obj(4), PV(5), Obj(6), Obj Finale(7)
            self.assertEqual(len(shots), 7, fname)
            for idx, sh in enumerate(shots, start=1):
                self.assertEqual(sh["workflow"], "ref2va", f"{fname}:{sh['id']}")
                self.assertEqual(sh.get("action_preset"), "dialogue_fast", f"{fname}:{sh['id']}")
                self._assert_clean_single_speaker_vietnamese_sound(fname, sh)

                if idx in (1, 3, 5):
                    # Reporter question shot: female reporter speaks alone
                    self.assertEqual(sh["refs"], [expected_env_id, "CHAR_PV_REPORTER"], f"{fname}:{sh['id']}")
                    self.assertIn("<Subject 2> speaks clearly in natural Vietnamese", sh["prompt"]["sound"])
                    self.assertIn("female voice", sh["prompt"]["sound"].lower())
                else:
                    # Object/animal reply shot: male object speaks alone while interviewer stays silent
                    self.assertEqual(sh["refs"], [expected_scene_id], f"{fname}:{sh['id']}")
                    self.assertIn("<Subject 1> speaks clearly in natural Vietnamese", sh["prompt"]["sound"])
                    self.assertIn("interviewer stays completely silent", sh["prompt"]["sound"].lower())
                    self.assertIn("male voice", sh["prompt"]["sound"].lower())

                self.assertTrue(sh["subs"], f"{fname}:{sh['id']} must include VietSub lines")
                actual_sec = snap_h3_frames(float(sh["duration"])) / 24.0
                for sub in sh["subs"]:
                    self.assertLessEqual(float(sub["to"]), actual_sec, f"{fname}:{sh['id']} sub exceeds shot duration")
                    self.assertTrue(str(sub["vi"]).strip())

                compiled = compile_h3_prompt(sh, loaded["project"])
                self.assertIn("<Picture 1>", compiled, f"{fname}:{sh['id']}")
                self.assertIn("subject_definitions:", compiled, f"{fname}:{sh['id']}")
                self.assertIn(RETENTION_NO_AUDIO_LINE, compiled, f"{fname}:{sh['id']}")
                self.assertIn("no background music", compiled.lower(), f"{fname}:{sh['id']}")

            with tempfile.TemporaryDirectory() as tmp:
                assets_dir = pathlib.Path(tmp) / "assets"
                outputs_dir = pathlib.Path(tmp) / "outputs"
                for ainfo in loaded["assets"].values():
                    _save_test_image(assets_dir / ainfo["file"], (576, 1024))
                rep = validate_project(loaded, assets_dir, outputs_dir=outputs_dir)
                self.assertTrue(rep["ok"], f"{fname} validate failed: {rep['errors']}")
                self.assertEqual(rep["warnings"], [], fname)

        self.assertEqual(len(seen_env_files), 9)
        self.assertEqual(len(seen_scene_files), 9)

    def test_vietnamese_interview_ep10_anti_double_speech_v2(self) -> None:
        """Verify Ep 10 enforces V2 anti-double-speech timing (0.2s start, 3.8-4.35 w/s, >=82% clip fill)."""
        fpath = PROJECT_ROOT / "kich-ban" / "PHONG_VAN_VN" / "pv_10_quat_cay_keu_cot_ket.json"
        self.assertTrue(fpath.is_file(), f"Thiếu Tập 10: {fpath}")
        loaded = load_script(fpath)
        self.assertEqual(loaded.get("schema_version"), "1.0")
        self.assertEqual(
            set(loaded["assets"].keys()),
            {"CHAR_PV_REPORTER", "ENV_PV10_LIVING_ROOM", "SCENE_PV10_QUAT_CAY"},
        )
        self.assertTrue(loaded["assets"]["CHAR_PV_REPORTER"]["remove_bg"])
        self.assertFalse(loaded["assets"]["ENV_PV10_LIVING_ROOM"]["remove_bg"])
        self.assertFalse(loaded["assets"]["SCENE_PV10_QUAT_CAY"]["remove_bg"])

        shots = loaded["shots"]
        self.assertEqual(len(shots), 7)
        for idx, sh in enumerate(shots, start=1):
            sid = sh["id"]
            self.assertGreaterEqual(float(sh["duration"]), 4.0, f"{sid} must be >= 4.0s for H3 stability")
            self.assertEqual(sh["workflow"], "ref2va", sid)
            self.assertEqual(sh.get("action_preset"), "dialogue_fast", sid)
            sound = str(sh["prompt"]["sound"])
            sound_low = sound.lower()

            # Strictly 1 Vietnamese utterance, explicit anti-foreign-adlib lock
            quotes = re.findall(r'"([^"]+)"', sound)
            self.assertEqual(len(quotes), 1, f"{sid} must have strictly 1 spoken quote")
            self.assertIn("strictly one continuous spoken vietnamese utterance", sound_low, sid)
            self.assertIn("zero english, zero chinese, zero thai", sound_low, sid)

            m_span = re.search(
                r'From\s+(\d+(?:\.\d+)?)s\s+to\s+(\d+(?:\.\d+)?)s,\s+[^."]+"[^"]+"',
                sound,
            )
            self.assertIsNotNone(m_span, f"{sid} missing dialogue span")
            assert m_span is not None
            t_from = float(m_span.group(1))
            t_to = float(m_span.group(2))
            actual_sec = snap_h3_frames(float(sh["duration"])) / 24.0

            # Immediate start at 0.2s prevents leading foreign ad-libbing
            self.assertLessEqual(t_from, 0.25, f"{sid} must start immediately (<=0.25s), got {t_from}s")
            self.assertLessEqual(t_to, actual_sec, f"{sid} speech exceeds snapped clip duration")

            words = [w for w in re.split(r"\s+", quotes[0].strip()) if w]
            rate = len(words) / max(0.1, t_to - t_from)
            self.assertGreaterEqual(rate, 3.8, f"{sid} too sparse ({rate:.2f} w/s < 3.8) -> risk of double speech")
            self.assertLessEqual(rate, 4.35, f"{sid} too rushed ({rate:.2f} w/s > 4.35)")

            if idx <= 6:
                fill_ratio = (t_to - t_from) / actual_sec
                self.assertGreaterEqual(
                    fill_ratio,
                    0.82,
                    f"{sid} fill ratio too low ({fill_ratio:.2%}) -> leaves empty gap for foreign hallucination",
                )

            if idx in (1, 3, 5):
                self.assertEqual(sh["refs"], ["ENV_PV10_LIVING_ROOM", "CHAR_PV_REPORTER"], sid)
                self.assertIn("<Subject 2> speaks clearly in natural Vietnamese", sound)
            else:
                self.assertEqual(sh["refs"], ["SCENE_PV10_QUAT_CAY"], sid)
                self.assertIn("<Subject 1> speaks clearly in natural Vietnamese", sound)
                self.assertIn("interviewer stays completely silent", sound_low)

            for sub in sh["subs"]:
                self.assertLessEqual(float(sub["to"]), float(sh["duration"]), f"{sid} sub > duration")
                self.assertLessEqual(float(sub["to"]), actual_sec, f"{sid} sub > actual_sec")

        with tempfile.TemporaryDirectory() as tmp:
            assets_dir = pathlib.Path(tmp) / "assets"
            outputs_dir = pathlib.Path(tmp) / "outputs"
            for ainfo in loaded["assets"].values():
                _save_test_image(assets_dir / ainfo["file"], (576, 1024))
            rep = validate_project(loaded, assets_dir, outputs_dir=outputs_dir)
            self.assertTrue(rep["ok"], f"pv_10 validate failed: {rep['errors']}")
            self.assertEqual(rep["warnings"], [])

    def test_impossible_job_gopro_vlog_3_pilot_scripts(self) -> None:
        jobs_dir = PROJECT_ROOT / "kich-ban" / "NGHE_KHONG_CO_THAT"
        pilot_specs = [
            ("nghe_01_bao_ve_kho_vat_the_cam.json", "POV_N01_"),
            ("nghe_02_tho_lan_sua_cap_day_bien.json", "POV_N02_"),
            ("nghe_03_shipper_giao_hang_mat_trang.json", "POV_N03_"),
        ]
        seen_asset_files: set[str] = set()

        for fname, asset_prefix in pilot_specs:
            fpath = jobs_dir / fname
            self.assertTrue(fpath.is_file(), f"Thiếu tập pilot Nghề không có thật: {fpath}")
            loaded = load_script(fpath)
            self.assertEqual(loaded.get("schema_version"), "1.0", fname)
            self.assertEqual(len(loaded["assets"]), 4, fname)
            self.assertEqual(len(loaded["shots"]), 4, fname)

            for aid, ainfo in loaded["assets"].items():
                self.assertTrue(aid.startswith(asset_prefix), f"{fname}:{aid}")
                self.assertFalse(ainfo["remove_bg"], f"{fname}:{aid}")
                self.assertIn("zero hud", ainfo["gen_prompt"].lower(), f"{fname}:{aid}")
                self.assertNotIn(ainfo["file"], seen_asset_files)
                seen_asset_files.add(ainfo["file"])

            for sh in loaded["shots"]:
                self.assertEqual(sh["workflow"], "ref2va", f"{fname}:{sh['id']}")
                self.assertEqual(sh.get("action_preset"), "dialogue_fast", f"{fname}:{sh['id']}")
                self.assertEqual(len(sh["refs"]), 1, f"{fname}:{sh['id']}")
                self.assertTrue(sh["refs"][0].startswith(asset_prefix), f"{fname}:{sh['id']}")
                self._assert_clean_single_speaker_vietnamese_sound(fname, sh)
                self.assertTrue(sh["subs"], f"{fname}:{sh['id']} must include VietSub")
                actual_sec = snap_h3_frames(float(sh["duration"])) / 24.0
                for sub in sh["subs"]:
                    self.assertLessEqual(float(sub["to"]), actual_sec, f"{fname}:{sh['id']} sub overflow")
                    self.assertTrue(str(sub["vi"]).strip())

                compiled = compile_h3_prompt(sh, loaded["project"])
                self.assertIn("<Picture 1>", compiled, f"{fname}:{sh['id']}")
                self.assertIn("subject_definitions:", compiled, f"{fname}:{sh['id']}")
                self.assertIn(RETENTION_NO_AUDIO_LINE, compiled, f"{fname}:{sh['id']}")
                self.assertIn("no background music", compiled.lower(), f"{fname}:{sh['id']}")

            with tempfile.TemporaryDirectory() as tmp:
                assets_dir = pathlib.Path(tmp) / "assets"
                outputs_dir = pathlib.Path(tmp) / "outputs"
                for ainfo in loaded["assets"].values():
                    _save_test_image(assets_dir / ainfo["file"], (576, 1024))
                rep = validate_project(loaded, assets_dir, outputs_dir=outputs_dir)
                self.assertTrue(rep["ok"], f"{fname} validate failed: {rep['errors']}")
                self.assertEqual(rep["warnings"], [], fname)

        self.assertEqual(len(seen_asset_files), 12)


if __name__ == "__main__":
    unittest.main()

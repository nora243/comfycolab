"""Unit and end-to-end tests for multi-JSON batch production."""

from __future__ import annotations

import json
import pathlib
import tempfile
import threading
import time
import tkinter as tk
import unittest
from tkinter import messagebox
from typing import Any
from unittest import mock

import cv2
import numpy as np
from PIL import Image

from h3_director.app import H3DirectorApp
from h3_director.batch_production import (
    BatchAssetTask,
    BatchShotJob,
    build_asset_pool_jobs,
    build_batch_plan,
    build_cross_script_shot_pool_jobs,
    build_shot_pool_jobs,
    collect_needed_asset_ids,
    compute_pending_shot_indices,
    load_project_state,
    save_project_state,
)
from h3_director.colab_manager import ProfileRuntime
from h3_director.comfy_client import ServerCapabilities

PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[1]


def _make_script_dict(
    project_id: str,
    title: str,
    assets: dict[str, dict[str, Any]],
    shots: list[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "project": {
            "id": project_id,
            "title": title,
            "aspect_ratio": "9:16",
            "style": "Cinematic Realistic",
            "non_diegetic_music": "None.",
        },
        "assets": assets,
        "shots": shots,
    }


def _make_shot(
    shot_id: str,
    refs: list[str],
    title: str | None = None,
    duration: float = 5.0,
) -> dict[str, Any]:
    return {
        "id": shot_id,
        "title": title or shot_id,
        "duration": duration,
        "workflow": "ref2va",
        "refs": refs,
        "prompt": {
            "subjects": "Subject in <Picture 1>.",
            "summary": "Summary.",
            "retention": "Retention.",
            "detail": "Detail.",
            "sound": "Sound.",
        },
        "subs": [],
    }


def _write_json(path: pathlib.Path, data: dict[str, Any]) -> pathlib.Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def _write_dummy_png(path: pathlib.Path, color: tuple[int, int, int] = (20, 120, 220)) -> pathlib.Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (64, 64), color).save(path, format="PNG")
    return path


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


class MockComfyClient:
    """Thread-safe mock ComfyUI client recording queued graphs for verification."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.queued_records: list[dict[str, Any]] = []
        self.uploaded_images: list[dict[str, Any]] = []
        self._counter = 0

    def get_queue_counts(self, timeout: float = 3.0) -> tuple[int, int]:
        return (0, 0)

    def upload_image(
        self,
        local_path: pathlib.Path,
        subfolder: str = "",
        force: bool = False,
        target_aspect_ratio: str | None = None,
        max_megapixels: float = 4.0,
    ) -> str:
        with self.lock:
            self.uploaded_images.append(
                {
                    "local_path": local_path,
                    "subfolder": subfolder,
                    "target_aspect_ratio": target_aspect_ratio,
                    "max_megapixels": max_megapixels,
                }
            )
        return f"{subfolder}/{local_path.name}" if subfolder else local_path.name

    def upload_video(self, local_path: pathlib.Path, prefix: str = "") -> str:
        return local_path.name

    def inspect_capabilities(self, timeout: float = 20.0) -> ServerCapabilities:
        return ServerCapabilities(available_loras=["H3_COMBAT_V3.safetensors"])

    def queue_prompt(self, graph: dict[str, Any], client_id: str = "") -> str:
        with self.lock:
            self._counter += 1
            pid = f"mock_pid_{self._counter}"
            is_video = any(
                node.get("class_type")
                in (
                    "MiniMaxH3ReferenceToVideo",
                    "MiniMaxH3FirstLastFrameToVideo",
                    "MiniMaxH3ImageToVideo",
                )
                for node in graph.values()
                if isinstance(node, dict)
            )
            is_edit = any(
                str(k).startswith("edit_img_") and isinstance(v, dict)
                for k, v in graph.items()
            )
            filename = (
                f"video_{self._counter}.mp4" if is_video else f"img_{self._counter}.png"
            )
            self.queued_records.append(
                {
                    "prompt_id": pid,
                    "is_video": is_video,
                    "is_edit": is_edit,
                    "graph": graph,
                    "filename": filename,
                    "time": time.perf_counter(),
                }
            )
            return pid

    def wait_for_prompt(
        self,
        prompt_id: str,
        client_id: str = "",
        on_progress: Any = None,
        cancel_event: threading.Event | None = None,
    ) -> list[dict[str, Any]]:
        if on_progress:
            on_progress(1, 2, "6")
        time.sleep(0.01)
        if cancel_event and cancel_event.is_set():
            raise InterruptedError("Đã dừng theo yêu cầu người dùng.")
        if on_progress:
            on_progress(2, 2, "6")
        with self.lock:
            rec = next(r for r in self.queued_records if r["prompt_id"] == prompt_id)
        return [{"filename": rec["filename"], "subfolder": "", "type": "output"}]

    def download_file(self, output_info: dict[str, Any], dest_path: pathlib.Path) -> None:
        fname = str(output_info.get("filename") or "")
        if fname.endswith(".mp4"):
            _write_dummy_mp4(dest_path)
        else:
            _write_dummy_png(dest_path)

    def interrupt(self) -> None:
        pass


class BatchPlannerTests(unittest.TestCase):
    """Tests for `h3_director.batch_production` planning, deduplication, and dependencies."""

    def test_dedup_skip_existing_and_from_video(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            assets_dir = root / "assets"
            outputs_dir = root / "outputs"
            _write_dummy_png(assets_dir / "EXISTING_BG.png")

            s1 = _write_json(
                root / "s1.json",
                _make_script_dict(
                    "proj_a",
                    "Script A",
                    assets={
                        "EXISTING_BG": {"type": "environment", "file": "EXISTING_BG.png", "gen_prompt": "bg"},
                        "SHARED_ENV": {"type": "environment", "file": "SHARED_ENV.png", "gen_prompt": "shared env"},
                        "FROM_VID": {"type": "start_frame", "file": "", "from_video": {"source": "SHOT_01", "position": "last"}},
                    },
                    shots=[
                        _make_shot("SHOT_01", ["EXISTING_BG", "SHARED_ENV"]),
                        _make_shot("SHOT_02", ["FROM_VID", "@PREV_LAST_FRAME", "@FRAME:SHOT_01:last"]),
                    ],
                ),
            )
            s2 = _write_json(
                root / "s2.json",
                _make_script_dict(
                    "proj_b",
                    "Script B",
                    assets={
                        "SHARED_ENV": {"type": "environment", "file": "SHARED_ENV.png", "gen_prompt": "shared env"},
                        "CHAR_B": {"type": "character", "file": "CHAR_B.png", "gen_prompt": "char b"},
                    },
                    shots=[
                        _make_shot("B_SHOT_01", ["SHARED_ENV", "CHAR_B"]),
                    ],
                ),
            )

            plan, errs = build_batch_plan([s1, s2], assets_dir, outputs_dir)
            self.assertEqual(errs, [])
            self.assertEqual(len(plan.scripts), 2)
            task_ids = [t.ref_id for t in plan.asset_tasks]
            self.assertEqual(task_ids, ["SHARED_ENV", "CHAR_B"])
            self.assertEqual(plan.asset_tasks[0].script_names, ["s1.json", "s2.json"])
            self.assertEqual(plan.generatable_assets_count, 2)
            self.assertEqual(plan.total_pending_shots, 3)

    def test_transitive_edit_refs_and_cross_script_deps(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            assets_dir = root / "assets"
            outputs_dir = root / "outputs"

            # Script 1 defines CHAR_ELENA_REAL (not directly in shots, or in shots)
            # Script 2 defines CHAR_ELENA_NEON with edit_refs=["CHAR_ELENA_REAL.png"] (filename style!)
            # Script 1 also has CHAR_LEO_NEON with edit_refs=["CHAR_LEO_1920S"] (asset ID style!)
            s1 = _write_json(
                root / "ep1.json",
                _make_script_dict(
                    "ep1",
                    "Ep 1",
                    assets={
                        "CHAR_LEO_1920S": {"type": "character", "file": "CHAR_LEO_1920S.png", "gen_prompt": "leo 1920s"},
                        "CHAR_LEO_NEON": {
                            "type": "character",
                            "file": "CHAR_LEO_NEON.png",
                            "edit_refs": ["CHAR_LEO_1920S"],
                            "gen_prompt": "keep <Picture 1> neon",
                        },
                        "CHAR_ELENA_REAL": {"type": "character", "file": "CHAR_ELENA_REAL.png", "gen_prompt": "elena real"},
                    },
                    shots=[
                        # Notice CHAR_LEO_1920S is NOT in shots, only pulled transitively via CHAR_LEO_NEON's edit_refs!
                        _make_shot("S1_01", ["CHAR_LEO_NEON", "CHAR_ELENA_REAL"]),
                    ],
                ),
            )
            s2 = _write_json(
                root / "ep2.json",
                _make_script_dict(
                    "ep2",
                    "Ep 2",
                    assets={
                        "CHAR_ELENA_NEON": {
                            "type": "character",
                            "file": "CHAR_ELENA_NEON.png",
                            "edit_refs": ["CHAR_ELENA_REAL.png"],
                            "gen_prompt": "keep <Picture 1> neon jacket",
                        },
                    },
                    shots=[_make_shot("S2_01", ["CHAR_ELENA_NEON"])],
                ),
            )

            needed_ep1 = collect_needed_asset_ids(json.loads(s1.read_text(encoding="utf-8")), [0])
            self.assertIn("CHAR_LEO_1920S", needed_ep1)

            plan, errs = build_batch_plan([s1, s2], assets_dir, outputs_dir)
            self.assertEqual(errs, [])
            by_id = {t.ref_id: t for t in plan.asset_tasks}
            self.assertEqual(
                set(by_id.keys()),
                {"CHAR_LEO_NEON", "CHAR_LEO_1920S", "CHAR_ELENA_REAL", "CHAR_ELENA_NEON"},
            )
            self.assertEqual(by_id["CHAR_LEO_NEON"].depends_on, [by_id["CHAR_LEO_1920S"].task_id])
            self.assertEqual(by_id["CHAR_ELENA_NEON"].depends_on, [by_id["CHAR_ELENA_REAL"].task_id])

            jobs = build_asset_pool_jobs(plan.asset_tasks)
            job_deps = {j.job_id: j.dependency_ids() for j in jobs}
            self.assertEqual(job_deps[by_id["CHAR_LEO_NEON"].task_id], {by_id["CHAR_LEO_1920S"].task_id})
            self.assertEqual(job_deps[by_id["CHAR_ELENA_NEON"].task_id], {by_id["CHAR_ELENA_REAL"].task_id})

    def test_cyclic_edit_refs_broken_safely(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            s = _write_json(
                root / "cycle.json",
                _make_script_dict(
                    "cyc",
                    "Cycle",
                    assets={
                        "A": {"type": "character", "file": "A.png", "edit_refs": ["B"], "gen_prompt": "a"},
                        "B": {"type": "character", "file": "B.png", "edit_refs": ["A"], "gen_prompt": "b"},
                    },
                    shots=[_make_shot("S1", ["A", "B"])],
                ),
            )
            plan, errs = build_batch_plan([s], root / "assets", root / "outputs")
            self.assertEqual(errs, [])
            by_id = {t.ref_id: t for t in plan.asset_tasks}
            # At most one direction remains so there is no cycle
            self.assertFalse(
                by_id["B"].task_id in by_id["A"].depends_on
                and by_id["A"].task_id in by_id["B"].depends_on
            )

    def test_missing_prompt_and_duplicate_project_ids_and_resume(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            assets_dir = root / "assets"
            outputs_dir = root / "outputs"

            done_mp4 = _write_dummy_mp4(outputs_dir / "dup_id" / "S1.mp4")
            save_project_state(
                outputs_dir,
                "dup_id",
                {"S1": {"status": "done", "output_file": str(done_mp4)}},
            )

            s1 = _write_json(
                root / "a.json",
                _make_script_dict(
                    "dup_id",
                    "A",
                    assets={
                        "NO_PROMPT": {"type": "character", "file": "NO_PROMPT.png"},
                        "HAS_PROMPT": {"type": "environment", "file": "HAS_PROMPT.png", "gen_prompt": "env"},
                    },
                    shots=[
                        _make_shot("S1", ["NO_PROMPT"]),
                        _make_shot("S2", ["HAS_PROMPT"]),
                    ],
                ),
            )
            s2 = _write_json(
                root / "b.json",
                _make_script_dict(
                    "dup_id",
                    "B",
                    assets={"HAS_PROMPT": {"type": "environment", "file": "HAS_PROMPT.png", "gen_prompt": "env"}},
                    shots=[_make_shot("S3", ["HAS_PROMPT"])],
                ),
            )

            plan, _ = build_batch_plan([s1, s2], assets_dir, outputs_dir, overwrite_done=False)
            self.assertIn("dup_id", plan.duplicate_project_ids)
            self.assertEqual(plan.duplicate_project_ids["dup_id"], ["a.json", "b.json"])
            # NO_PROMPT is only used by S1, which is already done! So only HAS_PROMPT is needed.
            self.assertEqual([t.ref_id for t in plan.asset_tasks], ["HAS_PROMPT"])

            # With overwrite_done=True, S1 is pending again so NO_PROMPT becomes unprompted missing.
            plan_ow, _ = build_batch_plan([s1, s2], assets_dir, outputs_dir, overwrite_done=True)
            self.assertEqual(plan_ow.unprompted_missing_assets_count, 1)
            self.assertEqual(plan_ow.generatable_assets_count, 1)
            no_p = next(t for t in plan_ow.asset_tasks if t.ref_id == "NO_PROMPT")
            self.assertFalse(no_p.can_generate)
            self.assertEqual(no_p.status, "missing_prompt")

    def test_smoke_real_tap5_scripts(self) -> None:
        scripts = sorted((PROJECT_ROOT / "kich-ban").rglob("gate_keeper_tap_5_chuong_3_*.json"))
        self.assertEqual(len(scripts), 4)
        plan, errs = build_batch_plan(
            scripts,
            assets_dir=PROJECT_ROOT / "assets",
            outputs_dir=PROJECT_ROOT / "outputs",
            overwrite_done=True,
        )
        self.assertEqual(errs, [])
        self.assertEqual(len(plan.scripts), 4)
        self.assertEqual(plan.total_shots, 59)
        self.assertEqual(plan.unprompted_missing_assets_count, 0)
        # ENV_SERVER_ZERO_VOID & ENV_SERVER_ZERO_CORE are shared across chapters -> deduplicated
        task_ids = [t.ref_id for t in plan.asset_tasks]
        self.assertEqual(len(task_ids), len(set(task_ids)))
        self.assertIn("ENV_SERVER_ZERO_VOID", task_ids)
        self.assertIn("ENV_SERVER_ZERO_CORE", task_ids)
        void_task = next(t for t in plan.asset_tasks if t.ref_id == "ENV_SERVER_ZERO_VOID")
        self.assertGreaterEqual(len(void_task.script_names), 2)

    def test_build_cross_script_shot_pool_jobs_preserves_intra_and_cross_script_deps(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            assets_dir = root / "assets"
            outputs_dir = root / "outputs"
            _write_dummy_png(assets_dir / "BASE.png")

            s1 = _write_json(
                root / "ep1.json",
                _make_script_dict(
                    "proj_a",
                    "Episode 1",
                    assets={"BASE": {"type": "environment", "file": "BASE.png"}},
                    shots=[
                        _make_shot("SHOT_01", ["BASE"]),
                        _make_shot("SHOT_02", ["@PREV_LAST_FRAME", "BASE"]),
                    ],
                ),
            )
            s2 = _write_json(
                root / "ep2.json",
                _make_script_dict(
                    "proj_b",
                    "Episode 2",
                    assets={"BASE": {"type": "environment", "file": "BASE.png"}},
                    shots=[
                        # Cross-script dependency on proj_a/SHOT_02.mp4
                        _make_shot("SHOT_01", ["@FRAME:proj_a/SHOT_02.mp4:last", "BASE"]),
                        # Completely independent shot in ep2 that idle GPUs can run immediately!
                        _make_shot("SHOT_02", ["BASE"]),
                    ],
                ),
            )
            plan, errs = build_batch_plan([s1, s2], assets_dir, outputs_dir)
            self.assertEqual(errs, [])

            pending_map = {
                idx: list(item.pending_shot_indices)
                for idx, item in enumerate(plan.scripts)
            }
            jobs = build_cross_script_shot_pool_jobs(
                plan.scripts, pending_map, outputs_dir=outputs_dir
            )

            # Globally unique IDs ordered FIFO script-by-script
            self.assertEqual(
                [j.job_id for j in jobs],
                ["S0:SHOT_01", "S0:SHOT_02", "S1:SHOT_01", "S1:SHOT_02"],
            )
            by_id = {j.job_id: j for j in jobs}
            self.assertIsInstance(by_id["S0:SHOT_01"].payload, BatchShotJob)
            self.assertEqual(by_id["S0:SHOT_01"].dependency_ids(), set())
            self.assertEqual(by_id["S0:SHOT_02"].dependency_ids(), {"S0:SHOT_01"})
            self.assertEqual(by_id["S1:SHOT_01"].dependency_ids(), {"S0:SHOT_02"})
            self.assertEqual(by_id["S1:SHOT_02"].dependency_ids(), set())


class BatchEndToEndAppTests(unittest.TestCase):
    """End-to-end mocked tests against `H3DirectorApp` Tab 6 & batch coordinator."""

    def _create_app(self, root_dir: pathlib.Path) -> tuple[tk.Tk, H3DirectorApp]:
        tk_root = tk.Tk()
        tk_root.withdraw()
        with mock.patch("h3_director.app.PROJECT_ROOT", root_dir):
            app = H3DirectorApp(tk_root, auto_load=False)
        app.notifier.config.enabled = False
        return tk_root, app

    def _run_in_mainloop(
        self,
        tk_root: tk.Tk,
        app: H3DirectorApp,
        trigger_fn: Any,
        timeout: float = 10.0,
    ) -> None:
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
            self.fail("Batch production did not finish before timeout.")

    def test_queue_actions_and_e2e_batch_production(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = pathlib.Path(tmp)
            tk_root, app = self._create_app(tmp_root)
            try:
                # Prepare a pre-done shot in script 1 so resume behavior is also tested
                done_s1 = _write_dummy_mp4(app.outputs_dir / "batch_p1" / "P1_SHOT_01.mp4")
                save_project_state(
                    app.outputs_dir,
                    "batch_p1",
                    {"P1_SHOT_01": {"status": "done", "output_file": str(done_s1)}},
                )

                s1 = _write_json(
                    tmp_root / "01.json",
                    _make_script_dict(
                        "batch_p1",
                        "Batch P1",
                        assets={
                            "ENV_SHARED": {"type": "environment", "file": "ENV_SHARED.png", "gen_prompt": "shared void"},
                            "CHAR_BASE": {"type": "character", "file": "CHAR_BASE.png", "gen_prompt": "base portrait"},
                        },
                        shots=[
                            _make_shot("P1_SHOT_01", ["ENV_SHARED"]),  # already done
                            _make_shot("P1_SHOT_02", ["ENV_SHARED", "CHAR_BASE"]),
                            _make_shot("P1_SHOT_03", ["@FRAME:P1_SHOT_02:last", "CHAR_BASE"]),
                        ],
                    ),
                )
                s2 = _write_json(
                    tmp_root / "02.json",
                    _make_script_dict(
                        "batch_p2",
                        "Batch P2",
                        assets={
                            "ENV_SHARED": {"type": "environment", "file": "ENV_SHARED.png", "gen_prompt": "shared void"},
                            "CHAR_EDIT": {
                                "type": "character",
                                "file": "CHAR_EDIT.png",
                                "edit_refs": ["CHAR_BASE.png"],
                                "gen_prompt": "Keep <Picture 1> in neon armor",
                            },
                        },
                        shots=[
                            _make_shot("P2_SHOT_01", ["ENV_SHARED", "CHAR_EDIT"]),
                        ],
                    ),
                )

                # Test queue management: add, deduplicate, move, remove, re-add
                added = app.add_batch_script_paths([s2, s1, s1])
                self.assertEqual(added, 2)
                self.assertEqual([p.name for p in app.batch_script_paths], ["02.json", "01.json"])

                app.tree_batch_scripts.selection_set("1")
                app._on_batch_move(-1)
                self.assertEqual([p.name for p in app.batch_script_paths], ["01.json", "02.json"])

                # Attach mocked GPU worker
                mock_cli = MockComfyClient()
                rt = app.profile_mgr.get_runtime("acc1")
                rt.status = "ready"
                rt.gpu_name = "Mock L4"
                rt.vram_gb = 24.0
                rt.client = mock_cli  # type: ignore[assignment]
                rt.caps = ServerCapabilities()

                with mock.patch.object(messagebox, "showinfo"), mock.patch.object(
                    messagebox, "showwarning"
                ), mock.patch.object(messagebox, "showerror"):
                    def _trigger() -> None:
                        app._on_start_batch_production()
                        self.assertTrue(app.is_running)

                    self._run_in_mainloop(tk_root, app, _trigger)

                # Verify all 3 deduplicated missing assets were created on disk
                self.assertTrue((app.assets_dir / "ENV_SHARED.png").is_file())
                self.assertTrue((app.assets_dir / "CHAR_BASE.png").is_file())
                self.assertTrue((app.assets_dir / "CHAR_EDIT.png").is_file())

                # Verify Phase 1 (3 images) completed strictly before Phase 2 (3 videos)
                img_recs = [r for r in mock_cli.queued_records if not r["is_video"]]
                vid_recs = [r for r in mock_cli.queued_records if r["is_video"]]
                self.assertEqual(len(img_recs), 3)  # ENV_SHARED deduplicated!
                self.assertEqual(len(vid_recs), 3)  # P1_SHOT_01 skipped!
                self.assertLess(
                    max(r["time"] for r in img_recs),
                    min(r["time"] for r in vid_recs),
                )

                # Verify CHAR_EDIT used Edit Image workflow after CHAR_BASE
                edit_recs = [r for r in img_recs if r["is_edit"]]
                self.assertEqual(len(edit_recs), 1)
                base_rec = next(
                    r
                    for r in img_recs
                    if r["graph"]["8"]["inputs"]["filename_prefix"] == "h3_assets/CHAR_BASE"
                )
                self.assertLess(base_rec["time"], edit_recs[0]["time"])

                # Verify outputs & per-project state.json
                self.assertTrue((app.outputs_dir / "batch_p1" / "P1_SHOT_02.mp4").is_file())
                self.assertTrue((app.outputs_dir / "batch_p1" / "P1_SHOT_03.mp4").is_file())
                self.assertTrue((app.outputs_dir / "batch_p2" / "P2_SHOT_01.mp4").is_file())

                st1 = load_project_state(app.outputs_dir, "batch_p1")
                st2 = load_project_state(app.outputs_dir, "batch_p2")
                self.assertEqual(st1["P1_SHOT_02"]["status"], "done")
                self.assertEqual(st1["P1_SHOT_03"]["status"], "done")
                self.assertEqual(st2["P2_SHOT_01"]["status"], "done")

                # Verify plan statuses in Tab 6
                assert app.batch_plan is not None
                self.assertEqual([s.status for s in app.batch_plan.scripts], ["done", "done"])
                self.assertTrue(all(t.status == "done" for t in app.batch_plan.asset_tasks))

                # Test remove & clear queue actions
                app.tree_batch_scripts.selection_set("0")
                app._on_batch_remove_selected()
                self.assertEqual([p.name for p in app.batch_script_paths], ["02.json"])
                app._on_batch_clear()
                self.assertEqual(app.batch_script_paths, [])
                self.assertIsNone(app.batch_plan)
            finally:
                tk_root.destroy()

    def test_continue_on_error_false_stops_before_phase2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = pathlib.Path(tmp)
            tk_root, app = self._create_app(tmp_root)
            try:
                s1 = _write_json(
                    tmp_root / "err.json",
                    _make_script_dict(
                        "err_proj",
                        "Err Proj",
                        assets={
                            "BAD_IMG": {"type": "character", "file": "BAD_IMG.png", "gen_prompt": "bad"},
                        },
                        shots=[_make_shot("E_01", ["BAD_IMG"])],
                    ),
                )
                app.add_batch_script_paths([s1])
                app.var_batch_continue_on_error.set(False)

                failing_cli = MockComfyClient()

                def _fail_queue(graph: dict[str, Any], client_id: str = "") -> str:
                    raise ValueError("Simulated asset error")

                failing_cli.queue_prompt = _fail_queue  # type: ignore[method-assign]
                rt = app.profile_mgr.get_runtime("acc1")
                rt.status = "ready"
                rt.gpu_name = "Mock L4"
                rt.vram_gb = 24.0
                rt.client = failing_cli  # type: ignore[assignment]
                rt.caps = ServerCapabilities()

                with mock.patch.object(messagebox, "showwarning"), mock.patch.object(
                    messagebox, "showerror"
                ):
                    self._run_in_mainloop(tk_root, app, app._on_start_batch_production)

                assert app.batch_plan is not None
                self.assertEqual(app.batch_plan.asset_tasks[0].status, "error")
                self.assertEqual(app.batch_plan.scripts[0].status, "stopped")
                self.assertFalse((app.outputs_dir / "err_proj" / "E_01.mp4").exists())
            finally:
                tk_root.destroy()

    def test_cross_script_multi_gpu_keeps_all_3_gpus_busy_without_script_barrier(self) -> None:
        """With 3 GPUs and two 4-shot scripts, GPUs 2 & 3 jump into Script 2 before Script 1's 4th shot ends."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = pathlib.Path(tmp)
            tk_root, app = self._create_app(tmp_root)
            try:
                _write_dummy_png(app.assets_dir / "SHARED_BG.png")

                s1 = _write_json(
                    tmp_root / "01_ep1.json",
                    _make_script_dict(
                        "multi_p1",
                        "Episode 1",
                        assets={"SHARED_BG": {"type": "environment", "file": "SHARED_BG.png"}},
                        shots=[
                            _make_shot("SHOT_01", ["SHARED_BG"]),
                            _make_shot("SHOT_02", ["SHARED_BG"]),
                            _make_shot("SHOT_03", ["SHARED_BG"]),
                            _make_shot("SHOT_04", ["SHARED_BG"]),
                        ],
                    ),
                )
                s2 = _write_json(
                    tmp_root / "02_ep2.json",
                    _make_script_dict(
                        "multi_p2",
                        "Episode 2",
                        assets={"SHARED_BG": {"type": "environment", "file": "SHARED_BG.png"}},
                        shots=[
                            _make_shot("SHOT_01", ["SHARED_BG"]),
                            _make_shot("SHOT_02", ["SHARED_BG"]),
                            _make_shot("SHOT_03", ["SHARED_BG"]),
                            _make_shot("SHOT_04", ["SHARED_BG"]),
                        ],
                    ),
                )
                app.add_batch_script_paths([s1, s2])
                app.var_batch_auto_merge.set(True)

                # Configure 3 active GPU workers
                p2 = app.profile_mgr.add_profile("GPU 2")
                p3 = app.profile_mgr.add_profile("GPU 3")
                gpu_ids = ["acc1", p2.id, p3.id]
                for gid in gpu_ids:
                    rt = app.profile_mgr.get_runtime(gid)
                    rt.status = "ready"
                    rt.gpu_name = "Mock L4"
                    rt.vram_gb = 24.0
                    rt.client = MockComfyClient()  # type: ignore[assignment]
                    rt.caps = ServerCapabilities()

                timeline_lock = threading.Lock()
                shot_events: list[dict[str, Any]] = []
                merge_events: list[dict[str, Any]] = []

                def _fake_render_shot_on_worker(
                    script_data: dict[str, Any],
                    s_idx: int,
                    render_state: dict[str, dict[str, Any]],
                    state_lock: threading.RLock,
                    output_dir: pathlib.Path,
                    settings: Any,
                    force_new_seed: bool,
                    rt: ProfileRuntime,
                    on_progress: Any = None,
                    save_state_fn: Any = None,
                    on_running_ui: Any = None,
                ) -> pathlib.Path:
                    pid = str((script_data.get("project") or {}).get("id") or "")
                    sid = str(script_data["shots"][s_idx]["id"])
                    t_start = time.perf_counter()
                    # Make Script 1's 4th shot intentionally slow so the other 2 GPUs
                    # MUST steal Script 2's shots before Script 1 finishes!
                    sleep_sec = 0.35 if (pid == "multi_p1" and sid == "SHOT_04") else 0.06
                    time.sleep(sleep_sec)
                    dest = _write_dummy_mp4(output_dir / f"{sid}.mp4")
                    with state_lock:
                        render_state[sid] = {
                            "status": "done",
                            "output_file": str(dest),
                            "worker_id": rt.profile_id,
                        }
                    if save_state_fn:
                        save_state_fn()
                    t_end = time.perf_counter()
                    with timeline_lock:
                        shot_events.append(
                            {
                                "project_id": pid,
                                "shot_id": sid,
                                "gpu": rt.profile_id,
                                "start": t_start,
                                "end": t_end,
                            }
                        )
                    return dest

                def _fake_assemble(
                    clips: Any,
                    out_path: pathlib.Path,
                    **kwargs: Any,
                ) -> tuple[bool, str]:
                    t_m = time.perf_counter()
                    _write_dummy_mp4(out_path)
                    with timeline_lock:
                        merge_events.append(
                            {"out": out_path.name, "time": t_m, "clips": len(clips)}
                        )
                    return True, f"Merged {len(clips)} clips"

                with mock.patch.object(
                    app, "_render_shot_on_worker", side_effect=_fake_render_shot_on_worker
                ), mock.patch(
                    "h3_director.app.assemble_video_with_subtitles",
                    side_effect=_fake_assemble,
                ), mock.patch.object(
                    messagebox, "showinfo"
                ), mock.patch.object(
                    messagebox, "showwarning"
                ), mock.patch.object(
                    messagebox, "showerror"
                ):
                    self._run_in_mainloop(tk_root, app, app._on_start_batch_production)

                # All 8 shots rendered across all 3 GPUs
                self.assertEqual(len(shot_events), 8)
                used_gpus = {e["gpu"] for e in shot_events}
                self.assertEqual(len(used_gpus), 3, f"Expected all 3 GPUs to work, got {used_gpus}")

                # Core assertion: Script 2 started BEFORE Script 1's slow 4th shot finished!
                p1_s4 = next(
                    e
                    for e in shot_events
                    if e["project_id"] == "multi_p1" and e["shot_id"] == "SHOT_04"
                )
                p2_starts = [e["start"] for e in shot_events if e["project_id"] == "multi_p2"]
                self.assertEqual(len(p2_starts), 4)
                self.assertLess(
                    min(p2_starts),
                    p1_s4["end"],
                    "Script 2 must start on idle GPUs before Script 1's last shot finishes!",
                )

                # Both scripts completed & background-merged cleanly
                assert app.batch_plan is not None
                self.assertEqual([s.status for s in app.batch_plan.scripts], ["done", "done"])
                self.assertEqual(len(merge_events), 2)
                for s_item in app.batch_plan.scripts:
                    self.assertIsNotNone(s_item.merged_output)
                    assert s_item.merged_output is not None
                    self.assertTrue(s_item.merged_output.is_file())
            finally:
                tk_root.destroy()

    def test_phase2_continue_on_error_false_stops_remaining_scripts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = pathlib.Path(tmp)
            tk_root, app = self._create_app(tmp_root)
            try:
                _write_dummy_png(app.assets_dir / "BG.png")
                s1 = _write_json(
                    tmp_root / "01.json",
                    _make_script_dict(
                        "err_p1",
                        "Err P1",
                        assets={"BG": {"type": "environment", "file": "BG.png"}},
                        shots=[
                            _make_shot("SHOT_01", ["BG"]),
                            _make_shot("SHOT_02", ["BG"]),
                        ],
                    ),
                )
                s2 = _write_json(
                    tmp_root / "02.json",
                    _make_script_dict(
                        "err_p2",
                        "Err P2",
                        assets={"BG": {"type": "environment", "file": "BG.png"}},
                        shots=[_make_shot("SHOT_01", ["BG"])],
                    ),
                )
                app.add_batch_script_paths([s1, s2])
                app.var_batch_continue_on_error.set(False)

                rt = app.profile_mgr.get_runtime("acc1")
                rt.status = "ready"
                rt.gpu_name = "Mock L4"
                rt.vram_gb = 24.0
                rt.client = MockComfyClient()  # type: ignore[assignment]
                rt.caps = ServerCapabilities()

                def _fail_first(*args: Any, **kwargs: Any) -> pathlib.Path:
                    raise RuntimeError("Simulated Phase 2 GPU failure")

                with mock.patch.object(
                    app, "_render_shot_on_worker", side_effect=_fail_first
                ), mock.patch.object(
                    messagebox, "showwarning"
                ), mock.patch.object(
                    messagebox, "showerror"
                ):
                    self._run_in_mainloop(tk_root, app, app._on_start_batch_production)

                assert app.batch_plan is not None
                self.assertEqual(app.batch_plan.scripts[0].status, "error")
                self.assertEqual(app.batch_plan.scripts[1].status, "stopped")
                self.assertFalse((app.outputs_dir / "err_p2" / "SHOT_01.mp4").exists())
            finally:
                tk_root.destroy()

    def test_batch_auto_merge_dub_without_subtitles_option(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = pathlib.Path(tmp)
            tk_root, app = self._create_app(tmp_root)
            try:
                # Mutually exclusive checkbox toggles
                app.var_batch_auto_merge.set(True)
                app._on_toggle_batch_auto_merge()
                self.assertTrue(app.var_batch_auto_merge.get())
                self.assertFalse(app.var_batch_auto_merge_dub_nosub.get())

                app.var_batch_auto_merge_dub_nosub.set(True)
                app._on_toggle_batch_auto_merge_dub_nosub()
                self.assertTrue(app.var_batch_auto_merge_dub_nosub.get())
                self.assertFalse(app.var_batch_auto_merge.get())

                # Even when Tab 5 has burn_sub=True and tts_enabled=False,
                # the batch dub-without-sub option must force burn_subtitles=False
                # and tts_config.enabled=True.
                app.var_post_burn_sub.set(True)
                app.var_post_tts_enabled.set(False)

                _write_dummy_png(app.assets_dir / "BG.png")
                s1 = _write_json(
                    tmp_root / "01_dub_nosub.json",
                    _make_script_dict(
                        "dub_nosub_p1",
                        "Dub No Sub Ep 1",
                        assets={"BG": {"type": "environment", "file": "BG.png"}},
                        shots=[_make_shot("SHOT_01", ["BG"])],
                    ),
                )
                # Pre-create the rendered shot so batch jumps straight to merge
                shot_out = _write_dummy_mp4(app.outputs_dir / "dub_nosub_p1" / "SHOT_01.mp4")
                (app.outputs_dir / "dub_nosub_p1" / "state.json").write_text(
                    json.dumps({"SHOT_01": {"status": "done", "output_file": str(shot_out)}}),
                    encoding="utf-8",
                )
                app.add_batch_script_paths([s1])

                captured: list[dict[str, Any]] = []

                def _fake_assemble(
                    clips: Any,
                    out_path: pathlib.Path,
                    **kwargs: Any,
                ) -> tuple[bool, str]:
                    _write_dummy_mp4(out_path)
                    captured.append(
                        {
                            "out_name": out_path.name,
                            "burn_subtitles": kwargs.get("burn_subtitles"),
                            "tts_enabled": bool(
                                kwargs.get("tts_config") and kwargs["tts_config"].enabled
                            ),
                        }
                    )
                    return True, f"Merged {len(clips)} clips"

                with mock.patch(
                    "h3_director.app.assemble_video_with_subtitles",
                    side_effect=_fake_assemble,
                ), mock.patch.object(
                    messagebox, "showinfo"
                ), mock.patch.object(
                    messagebox, "showwarning"
                ), mock.patch.object(
                    messagebox, "showerror"
                ):
                    self._run_in_mainloop(tk_root, app, app._on_start_batch_production)

                self.assertEqual(len(captured), 1)
                self.assertFalse(captured[0]["burn_subtitles"])
                self.assertTrue(captured[0]["tts_enabled"])
                self.assertEqual(captured[0]["out_name"], "dub_nosub_p1_dub_nosub.mp4")
            finally:
                tk_root.destroy()


if __name__ == "__main__":
    unittest.main()

"""Unit and GUI tests for Tab 8 Multi-Platform Publish Queue Manager (`h3_director/publish_manager.py`)."""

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
    H3DirectorApp,
    PUBMGR_PLATFORM_LABEL_BY_KEY,
    PUBMGR_STATE_LABEL_BY_KEY,
)
from h3_director.publish_manager import (
    delete_publish_videos,
    filter_publish_videos,
    format_copy_content,
    move_publish_video,
    save_publish_queue_settings,
    save_publish_video_edits,
    scan_publish_directory,
    validate_publish_queue_file,
)
from h3_director.script_catalog import update_publish_status


def _make_video(path: pathlib.Path, size: int = 4096) -> pathlib.Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x00" * size)
    return path


def _make_publish_pkg(v1: pathlib.Path, v2: pathlib.Path) -> dict[str, Any]:
    return {
        "version": 1,
        "platforms": ["tiktok", "youtube", "facebook"],
        "profiles": {
            "tiktok": "tt@example.com",
            "youtube": "yt@example.com",
            "facebook": "fb@example.com",
        },
        "tiktokSchedule": {"enabled": True, "maxPerDay": 4, "slots": ["08:00", "12:00", "16:00", "20:00"], "startDate": None},
        "youtubeSchedule": {"enabled": True, "maxPerDay": 6, "slots": ["08:00", "11:00"], "startDate": None},
        "facebookSchedule": {"enabled": True, "maxPerDay": 6, "slots": ["08:00", "11:00"], "startDate": None},
        "defaults": {
            "publishMode": "post",
            "visibility": "public",
            "aiGenerated": True,
            "hashtags": ["whatif", "shorts"],
            "youtube": {"madeForKids": False, "alteredContent": True, "autoAddShortsTag": True, "tags": ["khoa học"]},
            "facebook": {"reel": True, "pageName": "Test Page", "assetId": "123456"},
        },
        "videos": [
            {
                "id": "wi-01",
                "videoPath": str(v1),
                "title": "Tập 01: Mất Trọng Lực",
                "description": "Mô tả tập 1",
                "hashtags": ["mattrongluc"],
                "platforms": ["tiktok", "youtube", "facebook"],
                "publishMode": "post",
                "visibility": "public",
                "aiGenerated": True,
                "tiktok": {},
                "youtube": {"tags": ["trọng lực"]},
                "facebook": {"reel": True, "tags": ["trọng lực"]},
            },
            {
                "id": "wi-02",
                "videoPath": str(v2),
                "title": "Tập 02: Nước Biển Bốc Hơi",
                "description": "Mô tả tập 2",
                "hashtags": ["nuocbien"],
                "platforms": ["tiktok", "facebook"],
                "publishMode": "post",
                "visibility": "public",
                "aiGenerated": True,
                "tiktok": {},
                "youtube": {"tags": ["nước biển"]},
                "facebook": {"reel": True, "tags": ["nước biển"]},
            },
        ],
    }


class PublishManagerBackendTests(unittest.TestCase):
    def test_scan_validate_edit_reorder_delete_and_copy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            pub_dir = root / "DangDaKenh"
            pub_dir.mkdir(parents=True, exist_ok=True)

            v1 = _make_video(root / "outputs" / "wi_01_test" / "wi_01_test_merged.mp4", 8192)
            v2_missing = root / "outputs" / "wi_02_test" / "wi_02_test_merged.mp4"

            pkg_path = pub_dir / "what-if-test.json"
            pkg_path.write_text(
                json.dumps(_make_publish_pkg(v1, v2_missing), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            # Mark wi_01_test as published on all 3 channels
            update_publish_status(pub_dir, ["wi_01_test"], tiktok=True, youtube=True, facebook=True)

            snap = scan_publish_directory(pub_dir)
            self.assertEqual(len(snap.queue_files), 1)
            qf = snap.queue_files[0]
            self.assertEqual(qf.total_videos, 2)
            self.assertEqual(qf.existing_videos, 1)
            self.assertEqual(qf.missing_videos, 1)
            self.assertEqual(qf.published_all_count, 1)

            # Validate catches missing v2 file
            issues = validate_publish_queue_file(qf)
            self.assertTrue(any("wi-02" in msg and "không tìm thấy file" in msg for msg in issues))

            # Filters
            self.assertEqual(len(filter_publish_videos(qf.videos, platform_filter="youtube")), 1)
            self.assertEqual(len(filter_publish_videos(qf.videos, state_filter="missing_file")), 1)
            self.assertEqual(len(filter_publish_videos(qf.videos, state_filter="published_all")), 1)
            self.assertEqual(len(filter_publish_videos(qf.videos, search_query="bốc hơi")), 1)

            # Copy content formatting
            yt_copy = format_copy_content(qf.videos[0], qf.defaults, "youtube")
            self.assertIn("#Shorts", yt_copy)
            self.assertIn("trọng lực", yt_copy)
            tt_copy = format_copy_content(qf.videos[0], qf.defaults, "tiktok")
            self.assertIn("#mattrongluc", tt_copy)
            self.assertIn("#whatif", tt_copy)
            fb_copy = format_copy_content(qf.videos[0], qf.defaults, "facebook")
            self.assertIn("Tập 01: Mất Trọng Lực", fb_copy)

            # Edit video #1
            save_publish_video_edits(
                pkg_path,
                1,
                title="Tập 01: Tiêu Đề Mới",
                description="Mô tả đã sửa",
                hashtags=["tagmoi"],
                platforms=["tiktok", "youtube"],
                publish_mode="schedule",
                visibility="unlisted",
                schedule_at="2026-12-22 20:00",
                video_path=str(v1),
                youtube_tags=["tag yt"],
                facebook_tags=["tag fb"],
            )
            snap2 = scan_publish_directory(pub_dir)
            v1_new = snap2.queue_files[0].videos[0]
            self.assertEqual(v1_new.title, "Tập 01: Tiêu Đề Mới")
            self.assertEqual(v1_new.schedule_at, "2026-12-22 20:00")
            self.assertEqual(v1_new.platforms, ["tiktok", "youtube"])

            # Package settings edit
            save_publish_queue_settings(
                pkg_path,
                platforms=["tiktok", "youtube", "facebook"],
                profiles={"tiktok": "a@b.com", "youtube": "c@d.com", "facebook": "e@f.com"},
                page_name="Page Mới",
                asset_id="999888",
                default_hashtags=["newdef"],
                tiktok_schedule_enabled=False,
                youtube_schedule_enabled=True,
                facebook_schedule_enabled=True,
                sync_video_platforms=True,
            )
            snap3 = scan_publish_directory(pub_dir)
            self.assertEqual(snap3.queue_files[0].defaults["facebook"]["pageName"], "Page Mới")
            self.assertFalse(snap3.queue_files[0].tiktok_schedule["enabled"])
            self.assertEqual(snap3.queue_files[0].videos[1].platforms, ["tiktok", "youtube", "facebook"])

            # Move video #2 up to #1
            new_idx = move_publish_video(pkg_path, 2, -1)
            self.assertEqual(new_idx, 1)
            snap4 = scan_publish_directory(pub_dir)
            self.assertEqual(snap4.queue_files[0].videos[0].video_id, "wi-02")

            # Delete video #1 (now wi-02)
            removed = delete_publish_videos(pkg_path, [1])
            self.assertEqual(removed, 1)
            snap5 = scan_publish_directory(pub_dir)
            self.assertEqual([v.video_id for v in snap5.queue_files[0].videos], ["wi-01"])


class PublishManagerGuiTests(unittest.TestCase):
    def test_tab8_loads_filters_edits_and_marks_published(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            pub_dir = root / "DangDaKenh"
            pub_dir.mkdir(parents=True, exist_ok=True)

            v1 = _make_video(root / "outputs" / "wi_01_gui" / "wi_01_gui_merged.mp4")
            v2 = _make_video(root / "outputs" / "wi_02_gui" / "wi_02_gui_merged.mp4")
            pkg_path = pub_dir / "gui-pkg.json"
            pkg_path.write_text(
                json.dumps(_make_publish_pkg(v1, v2), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

            tk_root = tk.Tk()
            tk_root.withdraw()
            try:
                with mock.patch("h3_director.app.PROJECT_ROOT", root):
                    app = H3DirectorApp(tk_root, auto_load=False)
                app.pubmgr_dir = pub_dir
                app.var_pubmgr_dir.set(str(pub_dir))

                app.refresh_publish_manager_tab(async_scan=False)
                self.assertIsNotNone(app.pubmgr_snapshot)
                self.assertEqual(len(app.tree_pubmgr_files.get_children()), 1)
                self.assertEqual(len(app.tree_pubmgr_videos.get_children()), 2)
                self.assertIsNotNone(app.pubmgr_selected_video)
                assert app.pubmgr_selected_video is not None
                self.assertEqual(app.pubmgr_selected_video.video_id, "wi-01")

                # Edit title & save inline
                app.var_pubmgr_ed_title.set("Tập 01: Đã Sửa Trên Tab 8")
                app._on_pubmgr_save_video_edits()
                assert app.pubmgr_selected_video is not None
                self.assertEqual(app.pubmgr_selected_video.title, "Tập 01: Đã Sửa Trên Tab 8")

                # Mark published on all 3 channels
                app._on_pubmgr_mark_published_all()
                assert app.pubmgr_selected_video is not None
                self.assertTrue(app.pubmgr_selected_video.is_fully_published)

                # Filter by published_all -> 1 row
                app.var_pubmgr_state_filter.set(PUBMGR_STATE_LABEL_BY_KEY["published_all"])
                app._apply_pubmgr_video_filters()
                self.assertEqual(len(app.tree_pubmgr_videos.get_children()), 1)

                # Filter by platform YouTube -> 1 row (wi-01 only)
                app.var_pubmgr_state_filter.set(PUBMGR_STATE_LABEL_BY_KEY["all"])
                app.var_pubmgr_platform_filter.set(PUBMGR_PLATFORM_LABEL_BY_KEY["youtube"])
                app._apply_pubmgr_video_filters()
                self.assertEqual(len(app.tree_pubmgr_videos.get_children()), 1)
            finally:
                with mock.patch.object(messagebox, "showinfo"):
                    tk_root.destroy()

    def test_tab8_play_video_opens_existing_file_and_handles_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            pub_dir = root / "DangDaKenh"
            pub_dir.mkdir(parents=True, exist_ok=True)

            v1 = _make_video(root / "outputs" / "wi_01_play" / "wi_01_play_merged.mp4")
            v2 = _make_video(root / "outputs" / "wi_02_play" / "wi_02_play_merged.mp4")
            pkg_path = pub_dir / "gui-pkg.json"
            pkg_path.write_text(
                json.dumps(_make_publish_pkg(v1, v2), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

            tk_root = tk.Tk()
            tk_root.withdraw()
            try:
                with mock.patch("h3_director.app.PROJECT_ROOT", root):
                    app = H3DirectorApp(tk_root, auto_load=False)
                app.pubmgr_dir = pub_dir
                app.var_pubmgr_dir.set(str(pub_dir))

                app.refresh_publish_manager_tab(async_scan=False)
                self.assertEqual(str(app.btn_pubmgr_play_vid.cget("state")), "normal")

                with mock.patch("h3_director.app.os.startfile") as mock_startfile:
                    app._on_pubmgr_play_video()
                    mock_startfile.assert_called_once_with(str(v1.resolve()))

                with mock.patch("h3_director.app.os.startfile") as mock_startfile:
                    app._open_path(v1)
                    mock_startfile.assert_called_once_with(str(v1))

                v1.unlink()
                with (
                    mock.patch("h3_director.app.os.startfile") as mock_startfile,
                    mock.patch.object(messagebox, "showwarning") as mock_warn,
                ):
                    app._on_pubmgr_play_video()
                    mock_warn.assert_called_once()
                    mock_startfile.assert_not_called()
                    self.assertFalse(v1.exists())
            finally:
                with mock.patch.object(messagebox, "showinfo"):
                    tk_root.destroy()


if __name__ == "__main__":
    unittest.main()

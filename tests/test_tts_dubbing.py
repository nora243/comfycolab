"""Unit tests for seamless same-shot cue grouping in `h3_director/tts_dubbing.py`."""

from __future__ import annotations

import dataclasses
import unittest

from h3_director.tts_dubbing import group_speakable_cues


@dataclasses.dataclass
class _Cue:
    start_sec: float
    end_sec: float
    text: str
    shot_id: str = ""


class GroupSpeakableCuesTests(unittest.TestCase):
    def test_merges_same_shot_and_preserves_mid_sentence_case(self) -> None:
        cues = [
            _Cue(0.2, 4.3, "Bà ngoại mất tròn ba năm rồi,", "S01"),
            _Cue(4.5, 8.6, "tôi vẫn nghe tiếng dép ngoài hiên.", "S01"),
        ]
        groups = group_speakable_cues(cues, merge_shot_cues=True)
        self.assertEqual(len(groups), 1)
        st, en, text, is_pv = groups[0]
        self.assertAlmostEqual(st, 0.2)
        self.assertAlmostEqual(en, 8.6)
        self.assertFalse(is_pv)
        self.assertEqual(text, "Bà ngoại mất tròn ba năm rồi, tôi vẫn nghe tiếng dép ngoài hiên.")

    def test_breaks_across_sfx_caption_and_shot_boundary(self) -> None:
        cues = [
            _Cue(0.2, 3.2, "Tiếng gõ vừa dứt", "S06"),
            _Cue(3.4, 6.5, "Tôi soi đèn xuống bếp.", "S06"),
            _Cue(10.3, 12.2, "(RẮC... ĐOÀNG!! ⚡💧)", "S07"),
            _Cue(12.4, 15.9, "Tia lửa xanh nổ tung.", "S07"),
            _Cue(16.1, 19.6, "Trên kính hiện bóng mờ.", "S07"),
        ]
        groups = group_speakable_cues(cues, merge_shot_cues=True, skip_sfx_captions=True)
        self.assertEqual(len(groups), 2)
        self.assertEqual(groups[0][2], "Tiếng gõ vừa dứt. Tôi soi đèn xuống bếp.")
        self.assertAlmostEqual(groups[1][0], 12.4)
        self.assertAlmostEqual(groups[1][1], 19.6)
        self.assertEqual(groups[1][2], "Tia lửa xanh nổ tung. Trên kính hiện bóng mờ.")

    def test_breaks_on_speaker_change_and_sfx_even_within_same_shot(self) -> None:
        cues = [
            _Cue(0.2, 2.0, "PV: Bạn nghĩ sao?", "S01"),
            _Cue(2.2, 4.0, "Tôi thấy rất sợ.", "S01"),
            _Cue(4.2, 5.5, "(RẦM!! 💥)", "S01"),
            _Cue(5.7, 7.5, "Cửa tự đóng sập lại.", "S01"),
        ]
        groups = group_speakable_cues(cues, merge_shot_cues=True)
        self.assertEqual(len(groups), 3)
        self.assertTrue(groups[0][3])
        self.assertEqual(groups[0][2], "Bạn nghĩ sao?")
        self.assertFalse(groups[1][3])
        self.assertEqual(groups[1][2], "Tôi thấy rất sợ.")
        self.assertEqual(groups[2][2], "Cửa tự đóng sập lại.")

    def test_disable_merge_keeps_cues_separate(self) -> None:
        cues = [
            _Cue(0.2, 3.2, "Câu một.", "S01"),
            _Cue(3.4, 6.5, "Câu hai.", "S01"),
        ]
        groups = group_speakable_cues(cues, merge_shot_cues=False)
        self.assertEqual(len(groups), 2)


if __name__ == "__main__":
    unittest.main()

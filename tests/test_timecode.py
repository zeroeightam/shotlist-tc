import io
import unittest

from shotlist_tc import (
    TimecodeError,
    build_schedule,
    format_timecode,
    frames_per_second,
    is_drop_frame,
    load_shotlist,
    parse_timecode,
)
from shotlist_tc.timecode import add_timecode, duration_to_frames


class TestNonDrop(unittest.TestCase):
    def test_parse_24(self):
        self.assertEqual(parse_timecode("00:00:01:00", 24), 24)
        self.assertEqual(parse_timecode("01:00:00:00", 24), 24 * 3600)
        self.assertEqual(parse_timecode("00:00:00:23", 24), 23)

    def test_format_roundtrip_non_drop(self):
        for fps in (23.976, 24, 25, 29.97, 30, 50, 59.94, 60):
            for frames in (0, 1, 23, 24, 25, 1799, 1800, 17982, 107892, 3_000_000):
                text = format_timecode(frames, fps, drop_frame=False)
                self.assertEqual(parse_timecode(text, fps, drop_frame=False), frames, (fps, frames))

    def test_out_of_range_frame_field(self):
        with self.assertRaises(TimecodeError):
            parse_timecode("00:00:00:25", 24)
        with self.assertRaises(TimecodeError):
            parse_timecode("00:00:00:25", 25, drop_frame=False)

    def test_malformed(self):
        for bad in ("", "abc", "1:2:3", "00:00:00:00:00", "00:61:00:00"):
            with self.assertRaises(TimecodeError):
                parse_timecode(bad, 24)

    def test_unsupported_rate(self):
        with self.assertRaises(TimecodeError):
            frames_per_second(17)


class TestDropFrame(unittest.TestCase):
    def test_known_frames_2997(self):
        self.assertEqual(parse_timecode("00:00:00;00", 29.97), 0)
        self.assertEqual(parse_timecode("00:00:59;29", 29.97), 1799)
        self.assertEqual(parse_timecode("00:01:00;02", 29.97), 1800)
        self.assertEqual(parse_timecode("00:10:00;00", 29.97), 17982)
        self.assertEqual(parse_timecode("01:00:00;00", 29.97), 107892)
        self.assertEqual(format_timecode(1800, 29.97), "00:01:00;02")
        self.assertEqual(format_timecode(17982, 29.97), "00:10:00;00")
        self.assertEqual(format_timecode(107892, 29.97), "01:00:00;00")

    def test_known_frames_5994(self):
        self.assertEqual(format_timecode(3600, 59.94), "00:01:00;04")
        self.assertEqual(parse_timecode("00:01:00;04", 59.94), 3600)
        self.assertEqual(parse_timecode("01:00:00;00", 59.94), 215784)

    def test_roundtrip_drop_frame(self):
        for fps in (29.97, 59.94):
            for frames in range(0, 200_000):
                text = format_timecode(frames, fps)
                self.assertEqual(parse_timecode(text, fps), frames, (fps, frames, text))

    def test_nonexistent_timecode_rejected(self):
        with self.assertRaises(TimecodeError):
            parse_timecode("00:01:00;00", 29.97)
        with self.assertRaises(TimecodeError):
            parse_timecode("00:01:00;03", 59.94)

    def test_separator_infers_mode(self):
        self.assertTrue(is_drop_frame(29.97))
        self.assertFalse(is_drop_frame(25))
        self.assertEqual(parse_timecode("00:00:01;00", 29.97), 30)
        self.assertEqual(parse_timecode("00:00:01:00", 29.97, drop_frame=False), 30)

    def test_drop_frame_rejected_for_25(self):
        with self.assertRaises(TimecodeError):
            parse_timecode("00:00:01;00", 25, drop_frame=True)
        with self.assertRaises(TimecodeError):
            format_timecode(100, 25, drop_frame=True)


class TestDurations(unittest.TestCase):
    def test_seconds_and_timecode(self):
        self.assertEqual(duration_to_frames("4.5", 24), 108)
        self.assertEqual(duration_to_frames("4.5", 23.976), 108)
        self.assertEqual(duration_to_frames("00:00:04:12", 24), 108)
        self.assertEqual(duration_to_frames(2, 30), 60)

    def test_add_timecode(self):
        self.assertEqual(add_timecode("00:59:50:00", "00:00:15:00", 24), "01:00:05:00")
        self.assertEqual(add_timecode("00:00:00;00", 30, 29.97), "00:00:29;29")
        self.assertEqual(add_timecode("00:00:00:00", "1:00:00:00", 24), "01:00:00:00")


class TestShotlist(unittest.TestCase):
    CSV = "shot,description,duration\n1,Establishing wide,4.5\n2,Coffee cup close-up,2\n3,Door slam,00:00:03:00\n"

    def test_build_schedule_seconds_and_tc(self):
        shots = load_shotlist(io.StringIO(self.CSV), 24)
        schedule = build_schedule(shots, 24)
        self.assertEqual(schedule["shot_count"], 3)
        self.assertEqual(schedule["total_seconds"], 9.5)
        self.assertEqual(schedule["total_tc"], "00:00:09:12")
        self.assertEqual(schedule["shots"][1]["in_tc"], "00:00:04:12")
        self.assertEqual(schedule["shots"][2]["cumulative_tc"], "00:00:09:12")

    def test_offset_and_gaps(self):
        csv_text = "shot,start_tc,duration\nA,01:00:00:00,1\nB,01:00:10:00,2\n"
        shots = load_shotlist(io.StringIO(csv_text), 24)
        self.assertEqual(shots[1].in_frame, 24 * 3610)
        self.assertEqual(shots[1].duration_frames, 48)

    def test_missing_columns(self):
        with self.assertRaises(TimecodeError):
            load_shotlist(io.StringIO("shot,duration\n"), 24)
        with self.assertRaises(TimecodeError):
            load_shotlist(io.StringIO("name,duration\nx,1\n"), 24)
        with self.assertRaises(TimecodeError):
            load_shotlist(io.StringIO("shot,description\nx,y\n"), 24)


if __name__ == "__main__":
    unittest.main()

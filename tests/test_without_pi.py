"""Tests that run on any computer, with a fake camera and a fake servo.

They check the code, not the hardware: colour detection, the servo angle maths,
the tracking loop and the numbers from analyze_run.py.

Run from the repo folder:  python -m unittest discover tests
"""

import os
import sys
import tempfile
import unittest
from unittest import mock

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))

import analyze_run  # noqa: E402
import config  # noqa: E402
import sentinel  # noqa: E402
import servo  # noqa: E402
from tracker import find_target  # noqa: E402

# the middle of the limits in config.py, so recalibrating doesn't break the tests
TARGET_HSV = [(low + high) // 2 for low, high in zip(config.HSV_LOWER, config.HSV_UPPER)]


def make_frame(center_x=None, size=40):
    """A grey 640x480 picture, with a target-coloured square centred at center_x."""
    frame = np.full((480, 640, 3), 128, np.uint8)
    if center_x is not None:
        colour = cv2.cvtColor(np.uint8([[TARGET_HSV]]), cv2.COLOR_HSV2BGR)[0][0]
        half = size // 2
        cv2.rectangle(frame, (center_x - half, 240 - half), (center_x + half, 240 + half),
                      colour.tolist(), -1)
    return frame


def detect(frame):
    return find_target(frame, config.HSV_LOWER, config.HSV_UPPER, config.MIN_TARGET_AREA)


class FakeCamera:
    """Hands out a fixed list of frames, then stops the program like Ctrl+C."""
    backend = "fake"

    def __init__(self, frames):
        self.frames = [make_frame()] + frames   # main() uses the first one to check the camera

    def start(self):
        return self

    def next_frame(self, timeout=1.0):
        if not self.frames:
            raise KeyboardInterrupt
        return self.frames.pop(0)

    def stop(self):
        pass


class FakePWM:
    """Remembers the last pulse length instead of driving a pin."""

    def __init__(self, gpio, min_pulse, max_pulse):
        self.pulse = None

    def set_pulse(self, seconds):
        self.pulse = seconds

    def detach(self):
        pass

    def close(self):
        pass


def run_loop(frames, *options):
    """Run sentinel.py on the frames and return the servo angle after each one."""
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "run.csv")
        with mock.patch.object(sentinel, "VideoStream", lambda **kw: FakeCamera(frames)), \
             mock.patch.object(servo, "_SoftwarePWM", FakePWM), \
             mock.patch.object(sentinel.time, "sleep"), \
             mock.patch.multiple(config, KP=0.05, DEADBAND_PX=20, SERVO_DIRECTION=-1), \
             mock.patch.object(sys, "argv", ["sentinel.py", "--software-pwm", "--csv", path, *options]):
            sentinel.main()
        _, rows = analyze_run.load(path)
    return [float(r["angle_deg"]) for r in rows]


class DetectionTests(unittest.TestCase):
    def test_finds_the_centre_of_the_target(self):
        x, y, _ = detect(make_frame(400))
        self.assertAlmostEqual(x, 400, delta=1)
        self.assertAlmostEqual(y, 240, delta=1)

    def test_empty_picture_has_no_target(self):
        self.assertIsNone(detect(make_frame()))

    def test_ignores_small_specks(self):
        self.assertIsNone(detect(make_frame(400, size=10)))


class ServoTests(unittest.TestCase):
    def setUp(self):
        with mock.patch.object(servo, "_SoftwarePWM", FakePWM):
            self.servo = servo.Servo(min_pulse=config.SERVO_MIN_PULSE,
                                     max_pulse=config.SERVO_MAX_PULSE,
                                     prefer_hardware=False)

    def test_angle_to_pulse_length(self):
        # 1.17 ms at 60 degrees and 1.83 ms at 120, as in data/2026-12-08/NOTES.md
        for angle, ms in [(0, 0.5), (60, 1.17), (90, 1.5), (120, 1.83), (180, 2.5)]:
            self.servo.angle = angle
            self.assertAlmostEqual(self.servo._driver.pulse * 1000, ms, places=2)

    def test_angle_stays_in_range(self):
        self.servo.angle = 200
        self.assertEqual(self.servo.angle, 180)


class TrackingLoopTests(unittest.TestCase):
    def test_corrections_add_up(self):
        # 80 px off centre x 0.05 = 4 degrees on every frame
        self.assertEqual(run_loop([make_frame(400)] * 3), [86.0, 82.0, 78.0])

    def test_turns_the_other_way_on_the_other_side(self):
        self.assertEqual(run_loop([make_frame(240)]), [94.0])

    def test_invert_reverses_the_direction(self):
        self.assertEqual(run_loop([make_frame(400)], "--invert"), [94.0])

    def test_holds_still_inside_the_deadband(self):
        self.assertEqual(run_loop([make_frame(330)] * 3), [90.0, 90.0, 90.0])

    def test_holds_still_without_a_target(self):
        self.assertEqual(run_loop([make_frame()] * 3), [90.0, 90.0, 90.0])

    def test_stops_at_the_end_of_the_range(self):
        self.assertEqual(run_loop([make_frame(400)] * 3, "--start-angle", "5"), [1.0, 0.0, 0.0])


class AnalysisTests(unittest.TestCase):
    def test_settle_time_and_overshoot(self):
        # starts 100 px off, swings 30 px past centre, then stays inside 20 px
        errors = [100, 50, -30, -10, 5]
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "run.csv")
            with open(path, "w") as f:
                f.write("# kp=0.05 deadband=20\n")
                f.write("t_s,frame,detected,cx,cy,area,error_px,angle_deg,moved,proc_ms\n")
                for i, e in enumerate(errors):
                    f.write(f"{i * 0.1:.1f},{i + 1},1,{320 + e},240,900,{e},90,{int(abs(e) > 20)},1.0\n")
            result, _ = analyze_run.analyse(path)
        self.assertAlmostEqual(result["settle_s"], 0.3)
        self.assertAlmostEqual(result["overshoot_pct"], 30)
        self.assertAlmostEqual(result["hold_err"], 7.5)
        self.assertEqual(result["moves_after"], 0)


if __name__ == "__main__":
    unittest.main()

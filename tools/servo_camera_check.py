"""Check that the servo really moves, using the camera mounted on it.

Commands a set of angles, grabs a frame at each, and measures how far the
image shifted horizontally (phase correlation) relative to the first angle.
If the servo is not moving, every shift is ~0 px. Results go to a CSV.

    .venv/bin/python tools/servo_camera_check.py --csv data/<date>/T2_camera_shift.csv
"""

import argparse
import csv
import os
import sys
import time

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

import config  # noqa: E402
from servo import Servo  # noqa: E402
from vision import VideoStream  # noqa: E402

ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
ap.add_argument("--angles", default="90,80,70,60,90,100,110,120,90")
ap.add_argument("--settle", type=float, default=0.8, help="seconds to wait after each move")
ap.add_argument("--csv", default=None)
ap.add_argument("--software-pwm", action="store_true")
args = ap.parse_args()

angles = [float(a) for a in args.angles.split(",")]
stream = VideoStream(resolution=(config.FRAME_WIDTH, config.FRAME_HEIGHT)).start()
servo = Servo(gpio=config.SERVO_GPIO, min_angle=config.SERVO_MIN_ANGLE,
              max_angle=config.SERVO_MAX_ANGLE, min_pulse=config.SERVO_MIN_PULSE,
              max_pulse=config.SERVO_MAX_PULSE, prefer_hardware=not args.software_pwm)
print(f"servo backend: {servo.backend}")


def grab():
    # drop a few frames so the one we keep was taken after the move
    for _ in range(4):
        stream.next_frame(timeout=1.0)
    f = stream.next_frame(timeout=1.0)
    g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(np.float32)
    return g * cv2.createHanningWindow(g.shape[::-1], cv2.CV_32F)


rows = []
try:
    servo.angle = angles[0]
    time.sleep(args.settle + 0.5)
    ref = grab()
    for a in angles:
        servo.angle = a
        time.sleep(args.settle)
        img = grab()
        (dx, dy), resp = cv2.phaseCorrelate(ref, img)
        rows.append((a, a - angles[0], round(dx, 1), round(dy, 1), round(resp, 3)))
        print(f"angle {a:6.1f}  (delta {a - angles[0]:+6.1f})  image shift x {dx:+7.1f} px  "
              f"y {dy:+6.1f} px  confidence {resp:.2f}")
finally:
    servo.angle = config.SERVO_CENTER_ANGLE
    time.sleep(0.4)
    servo.detach()
    servo.close()
    stream.stop()

moving = [r for r in rows if r[1] != 0]
if moving:
    # only trust moves where the match is confident and the image really shifted
    px_per_deg = [r[2] / r[1] for r in moving if abs(r[2]) > 2 and r[4] > 0.3]
    if len(px_per_deg) * 2 >= len(moving):
        print(f"median image shift: {np.median(px_per_deg):.1f} px per commanded degree "
              f"({len(px_per_deg)}/{len(moving)} moves produced a shift > 2 px)")
    else:
        print("NO image shift for most moves: the servo is not turning the camera "
              f"({len(px_per_deg)}/{len(moving)} confident shifts)")

if args.csv:
    os.makedirs(os.path.dirname(os.path.abspath(args.csv)), exist_ok=True)
    with open(args.csv, "w", newline="") as f:
        f.write(f"# servo backend={servo.backend} settle_s={args.settle}\n")
        w = csv.writer(f)
        w.writerow(["angle_deg", "delta_deg", "shift_x_px", "shift_y_px", "confidence"])
        w.writerows(rows)
    print(f"saved {args.csv}")

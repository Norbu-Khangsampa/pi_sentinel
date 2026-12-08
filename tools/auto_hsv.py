"""Headless colour calibration: find the target in view and suggest HSV limits.

Put the target in front of the camera, then run:
    .venv/bin/python tools/auto_hsv.py --hue 120 170          # purple/magenta
    .venv/bin/python tools/auto_hsv.py --hue 120 170 --write  # also update src/config.py

It masks a broad hue band, keeps the largest blob, and sets the limits from
the 2nd-98th percentile of that blob's H, S and V values (with a small margin).
A snapshot and the resulting mask are saved for checking.
"""

import argparse
import os
import re
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

import config  # noqa: E402
from tracker import find_target  # noqa: E402
from vision import VideoStream  # noqa: E402

ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
ap.add_argument("--hue", nargs=2, type=int, default=[120, 170], metavar=("LO", "HI"),
                help="broad OpenCV hue band to search (0-179)")
ap.add_argument("--min-sat", type=int, default=60)
ap.add_argument("--min-val", type=int, default=40)
ap.add_argument("--frames", type=int, default=15)
ap.add_argument("--out", default="data/calibration")
ap.add_argument("--write", action="store_true", help="write the limits into src/config.py")
args = ap.parse_args()

stream = VideoStream(resolution=(config.FRAME_WIDTH, config.FRAME_HEIGHT)).start()
frames = []
for _ in range(args.frames + 5):
    f = stream.next_frame(timeout=1.0)
    if f is not None:
        frames.append(f)
stream.stop()
frames = frames[5:]  # skip auto-exposure warm-up
frame = frames[-1]

hsv_all = np.concatenate([cv2.cvtColor(f, cv2.COLOR_BGR2HSV).reshape(-1, 3) for f in frames])
hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
lo, hi = args.hue
broad = cv2.inRange(hsv, (lo, args.min_sat, args.min_val), (hi, 255, 255))
broad = cv2.morphologyEx(broad, cv2.MORPH_OPEN, None, iterations=2)
n, labels, stats, cent = cv2.connectedComponentsWithStats(broad)
if n <= 1:
    print("No pixels in that hue band. Is the target in view and lit?")
    sys.exit(1)
big = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
area = int(stats[big, cv2.CC_STAT_AREA])
blob = hsv[labels == big]
print(f"largest blob: {area} px ({100 * area / labels.size:.1f}% of frame), "
      f"centre x={cent[big][0]:.0f} y={cent[big][1]:.0f}")

if area > 0.4 * labels.size:
    print("Target fills too much of the frame: move it back to about 1 m so it "
          "covers less than ~10-20% of the picture.")
    sys.exit(2)

p_lo = np.percentile(blob, 2, axis=0)
p_hi = np.percentile(blob, 98, axis=0)
margin = np.array([4, 25, 25])
lower = tuple(int(v) for v in np.clip(p_lo - margin, 0, [179, 255, 255]))
upper = tuple(int(v) for v in np.clip(p_hi + margin, 0, [179, 255, 255]))
print(f"blob HSV median: {tuple(int(v) for v in np.median(blob, axis=0))}")
print(f"suggested HSV_LOWER = {lower}")
print(f"suggested HSV_UPPER = {upper}")

# how the real tracker sees it with these limits
hits = sum(find_target(f, lower, upper, config.MIN_TARGET_AREA) is not None for f in frames)
mask_full = cv2.inRange(cv2.cvtColor(frame, cv2.COLOR_BGR2HSV), lower, upper)
outside = int(np.count_nonzero(mask_full[labels != big]))
print(f"tracker finds the target in {hits}/{len(frames)} frames; "
      f"{outside} matching px outside the target blob")

os.makedirs(args.out, exist_ok=True)
cv2.imwrite(os.path.join(args.out, "snapshot.jpg"), frame)
cv2.imwrite(os.path.join(args.out, "mask.png"), mask_full)
print(f"saved {args.out}/snapshot.jpg and mask.png")

if args.write:
    path = os.path.join(HERE, "..", "src", "config.py")
    text = open(path).read()
    text = re.sub(r"^HSV_LOWER = .*$", f"HSV_LOWER = {lower}", text, flags=re.M)
    text = re.sub(r"^HSV_UPPER = .*$", f"HSV_UPPER = {upper}", text, flags=re.M)
    open(path, "w").write(text)
    print("updated src/config.py")

# Test session 2026-12-08

The second run used the same file names, so three files from this one were
replaced. I got them back from git and put them in `first_run/`.

Setup: see `first_run/setup.txt` (Pi 5, IMX219 on CAM/DISP 1, SG90 on GPIO 18).
Hardware PWM was enabled partway through the session (the 17:17
`first_run/setup.txt` still shows software PWM; `first_run/T2_camera_shift.csv`
was taken with hardware PWM).

| File | Valid? | Notes |
|---|---|---|
| `first_run/T1_fps_run01.txt`, `T1_fps_run02-03.txt` | yes | 894 frames in 30 s each: 29.79, 29.78, 29.78 FPS at 640×480 |
| `T4_kp0.05_start60_run01.csv` | no | old green HSV limits; target never detected (0 %), so no step response |
| `T5_db20_run01.csv`, `T5_db0_run01.csv` | no | same: target detected in 0 % / 0.2 % of frames. Loop timing is still valid: 30.0 FPS, detection + control 1.7 ms mean / 1.8 ms p95 per frame |
| `first_run/T2_camera_shift.csv` | yes (fault found) | hardware PWM sent correct pulses (1.17 ms at 60°, 1.83 ms at 120°, 50 Hz), but the image did not shift at any angle (< 1 px), so the servo was not turning the camera. Physical cause (wiring, power or mounting) still to fix |

Next session: fix the servo, put the purple lid ~1 m in front of the camera,
then run `tools/run_session.sh`.

## Second run, 17:42 (`session_1742.txt`), stopped by hand during T4

| File | Valid? | Notes |
|---|---|---|
| `T1_fps_run01-03.txt` | yes | 29.78 FPS in all three 30 s runs, same as the first set |
| `calibration/`, `src/config.py` | yes | purple lid HSV limits (149,81,56)–(169,246,229); found in 15/15 frames. The lid filled 90 % of the frame, i.e. it was held right in front of the camera, not at 1 m |
| `T2_camera_shift.csv` | no | lid covered most of the view, so the image matching was unreliable (confidence 0.01–0.17 on most moves); the session's servo check passed by mistake. The first T2 (`first_run/`, no lid in view, confidence 0.84) showed no movement. The check now needs confident shifts on at least half the moves |
| `T3_1m_room.csv` | no | target detected in 0 % of frames (lid no longer in view) |
| `T4_*` | no | detection 0–88 % and changing between runs, so the target was moving or out of view; the servo is still not confirmed to move. Not usable as step-response data |

Still open: servo not turning the camera; rerun with the lid standing still about 1 m away.

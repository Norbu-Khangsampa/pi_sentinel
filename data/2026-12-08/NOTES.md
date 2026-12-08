# Test session 2026-12-08

Setup: see `setup.txt` (Pi 5, IMX219 on CAM/DISP 1, SG90 on GPIO 18).
Hardware PWM was enabled partway through the session (the 17:17 `setup.txt`
still shows software PWM; `T2_camera_shift.csv` was taken with hardware PWM).

| File | Valid? | Notes |
|---|---|---|
| `T1_fps_run01-03.txt` | yes | 894 frames in 30 s each: 29.79, 29.78, 29.78 FPS at 640×480 |
| `T4_kp0.05_start60_run01.csv` | no | old green HSV limits; target never detected (0 %), so no step response |
| `T5_db20_run01.csv`, `T5_db0_run01.csv` | no | same: target detected in 0 % / 0.2 % of frames. Loop timing is still valid: 30.0 FPS, detection + control 1.7 ms mean / 1.8 ms p95 per frame |
| `T2_camera_shift.csv` | yes (fault found) | hardware PWM sent correct pulses (1.17 ms at 60°, 1.83 ms at 120°, 50 Hz), but the image did not shift at any angle (< 1 px), so the servo was not turning the camera. Physical cause (wiring, power or mounting) still to fix |

Next session: fix the servo, put the purple lid ~1 m in front of the camera,
then run `tools/run_session.sh`.

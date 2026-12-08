# Pi Sentinel – Test Plan

Purpose: replace every "should" and "about" in this project with a number
measured on the real hardware, saved as raw data in this repo, so that the
README, portfolio, résumé and LinkedIn quote the same figures.

## Rules

1. **Only measured numbers get published.** If a test hasn't been run, the
   README says "not measured yet".
2. **Keep every run.** Raw files go in `data/`, including failed or bad runs.
   Report the median and range across trials, never the best single run.
3. **Record the setup every session** (`tools/record_setup.sh`), because
   results depend on lighting, power, PWM mode and gains.
4. **Change one thing at a time** (gain, deadband, distance or lighting) and
   put that value in the file name.
5. **A claim is allowed only if a test below supports it** (see the last
   section).

## Hardware under test

| Item | Value |
|---|---|
| Board | Raspberry Pi 5 |
| Camera | IMX219 CSI module on the second camera connector (CAM/DISP 1) |
| Servo | SG90 micro servo on GPIO 18 (pin 12), 5 V from pin 2, GND pin 6 |
| Target | One solid, brightly coloured object (write down what it is) |
| Frame size | 640 × 480 |

## Tests

| ID | What it measures | How | Trials | Data file(s) | Pass / report |
|---|---|---|---|---|---|
| T0 | Setup snapshot | `tools/record_setup.sh` | each session | `setup.txt` | — |
| T1 | Camera throughput (no control) | `tools/fps_benchmark.py --seconds 30` | 3 | `T1_fps_runNN.txt` | median FPS, range |
| T2 | Servo moves the camera | `tools/servo_camera_check.py`: command 60–120° and measure the image shift with phase correlation (no protractor needed); optional protractor check of 0, 45, 90, 135, 180° | 1 | `T2_camera_shift.csv` (+ optional `T2_servo_calibration.csv`) | px of image shift per degree; 0 px = servo not turning the camera |
| T3 | Detection reliability | servo frozen (`--deadband 9999`), target still at 0.5 m, 1 m, 2 m in room light and in dim light, 10 s each; plus 10 s with no target | 1 per case | `T3_<dist>_<light>.csv`, `T3_empty_<light>.csv` | detect %, false detections in the empty scene |
| T4 | Step response (main result) | target fixed straight ahead at 1 m; start servo at 75° and at 105° (15° off, so the target starts off-centre but still in view); track for 8 s | Kp 0.05: 5 per side; Kp 0.03 and 0.08: 3 per side | `T4_kp<K>_start<A>_runNN.csv` + `.png` | settle time, overshoot %, hold error, loop FPS |
| T5 | Deadband vs hunting | target still and centred, 30 s, deadband 20 then deadband 0 | 3 each | `T5_db<D>_runNN.csv` | servo moves after settling, hold error |
| T6 | Moving target | slide the target slowly left to right and back for 20 s; film it on your phone at the same time | 3 | `T6_moving_runNN.csv` + video | % of frames inside ±50 px |
| T7 | Starts at boot | install the systemd service, reboot, check it's running | 3 reboots | `T7_boot.txt` | active after each reboot (yes/no), seconds to first log line |
| T8 | Power and heat | `vcgencmd get_throttled` and `measure_temp` after T4 and T6 | each session | in `setup.txt` / `T8_power.txt` | 0x0 = no under-voltage |

#### Running a session

`tools/run_session.sh` runs T0, T2, colour calibration (`tools/auto_hsv.py`),
T1, T3 (one case), T4, T5 and T8 in one go, about 12 minutes, and writes
`summary.md` in the day's data folder. It stops early if the servo does not
move the camera or the target is not in view. T3's other distances and
lighting, T6 and T7 still need a person.

## Metric definitions (computed by `tools/analyze_run.py`)

- **error** = target x − 320 px (frame centre). The deadband is ±20 px by default.
- **settle time**: from the first frame until |error| stays inside the deadband for the rest of the run.
- **overshoot %**: largest error on the opposite side of centre after the first crossing, ÷ starting error.
- **hold error**: mean |error| after settling.
- **moves after settle**: servo commands sent after settling; 0 means no hunting.
- **proc ms**: time for detection + control on each frame (mean / 95th percentile).

## Folder layout

```
data/
  2026-12-08/
    setup.txt
    T1_fps_run01.txt …
    T2_servo_calibration.csv
    T3_1m_room.csv …
    T4_kp0.05_start60_run01.csv  (+ .png)
    …
results/
  README.md   ← summary tables pasted from analyze_run.py, plots, notes on what went wrong
```

## Which claims each test supports

| Claim (README / portfolio / résumé) | Needs | Status |
|---|---|---|
| Camera pipeline runs at N FPS at 640×480 | T1 | first single run: 29.4 FPS (10 s); 3 × 30 s runs still to do |
| Tracks a coloured target and centres it in X s | T4 | not measured |
| Deadband stops the servo hunting near centre | T5 (moves after settle ≈ 0 with deadband, > 0 without) | not measured |
| Follows a moving target | T6 + video | not measured |
| Runs at boot as a systemd service | T7 (3/3 reboots) | not measured |
| Runs without under-voltage on the Pi's 5 V pin | T8 | not measured |

## Known issues to fix before T7

- `deploy/sentinel.service` uses `User=pi` and `/home/pi/...`; this Pi's user is `tenor`.
- It calls `/usr/bin/python3`, but OpenCV is currently installed only in `.venv`.
  Point `ExecStart` at `/home/tenor/pi_sentinel/.venv/bin/python`, or install
  `python3-opencv` from apt.
- `docs/wiring.md` says CAM/DISP 0; the camera is on CAM/DISP 1. Both work
  (it is auto-detected), but the doc should match.

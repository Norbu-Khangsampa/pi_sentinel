# Pi Sentinel

A Raspberry Pi 5 with a camera finds a coloured object (a purple lid) in each
frame and turns an SG90 servo so the camera follows it left and right. The
control is a simple proportional loop with a deadband, written in Python with
OpenCV.

I built this to learn how a camera, a control loop and a servo work together
on a Pi 5, and to test it properly: every number below comes from raw data in
[`data/`](data/), and the test plan is in [`docs/test-plan.md`](docs/test-plan.md).

## Where it stands

- The camera and colour detection work and are measured (see Results).
- The servo gets the right PWM pulses (1.17 ms at 60°, 1.83 ms at 120°,
  50 Hz), but in my last test the camera image did not move, so the servo is
  not turning the camera yet. It's a physical problem (wiring, power or how the
  camera is mounted) that I still have to find.
- Because of that, there are no tracking results yet (settle time, overshoot,
  following a moving target). Those tests are written and ready to run.

## How it works

1. `vision.py` grabs frames in a background thread with Picamera2 (or a USB
   camera with `--usb-camera`).
2. `tracker.py` converts each frame to HSV, masks the target colour, cleans up
   the mask and finds the centre of the largest blob.
3. `sentinel.py` takes the horizontal error from the centre of the frame. If
   it's more than 20 px, it moves the servo by `Kp × error` degrees
   (`Kp = 0.05` by default). Inside 20 px it holds still, so it doesn't jitter.
4. `servo.py` drives the SG90 with the Pi 5's hardware PWM on GPIO 18, and
   falls back to software PWM if the PWM overlay isn't enabled.

It runs headless over SSH, or at boot as a systemd service.

## Results

Test session on 2026-12-08, 640×480. Details and which runs were invalid:
[`data/2026-12-08/NOTES.md`](data/2026-12-08/NOTES.md)

| Test | Result |
|---|---|
| Camera throughput, 3 × 30 s | 29.78 to 29.79 FPS (894 frames per run) |
| Detection + control time per frame | 1.7 ms mean, 1.8 ms 95th percentile, at 30.0 FPS. Measured with the target out of view, so the time with a target in view could be a bit higher |
| Servo turns the camera | No: under 1 px of image shift at every angle |

## Problems I ran into

- My first runs used old HSV limits for a green target, so the tracker never
  found the purple lid (0 % of frames). I wrote `tools/auto_hsv.py` to work out
  the limits from what the camera actually sees.
- The servo seemed fine from the logs, but I couldn't tell by eye whether the
  camera moved. `tools/servo_camera_check.py` commands a set of angles and
  measures how far the image shifts (phase correlation). That's how I found
  the servo isn't turning the camera.
- I calibrated the colour with the lid held right in front of the camera
  (90 % of the frame). `auto_hsv.py` now refuses if the target fills more than
  40 % of the frame.
- One servo check passed by mistake: the lid covered the view, so the image
  matching wasn't reliable. The check now needs confident shifts on at least
  half the moves.

## Project structure

- `src/`: `sentinel.py` (main loop), `vision.py` (camera), `tracker.py`
  (colour detection), `servo.py` (servo driver), `config.py` (pins, colours, gains)
- `tools/`: servo and camera checks, FPS benchmark, colour calibration,
  `analyze_run.py` for the CSV logs, `run_session.sh` to run all the automatic tests
- `deploy/`: `setup_pi.sh` (one-time setup) and the systemd unit
- `docs/`: wiring and the test plan
- `data/`: raw data from each test session, including the bad runs

## Hardware

- Raspberry Pi 5 running Raspberry Pi OS (64-bit). Mine is on the Debian 13
  "trixie" release with Python 3.13
- IMX219 CSI camera module on CAM/DISP 1 (either connector works, it's
  auto-detected)
- SG90 micro servo
- Optional: a separate 5 V supply for the servo, with its ground tied to the Pi

| SG90 wire | Pi 5 |
|-----------|------|
| Orange (signal) | GPIO 18, pin 12 |
| Red (+5 V) | Pin 2 or 4 |
| Brown (GND) | Pin 6 |

See [`docs/wiring.md`](docs/wiring.md) for the header diagram, camera setup
and power notes.

## Quickstart

```bash
# 1. System packages (Picamera2 is only available from apt)
sudo apt update
sudo apt install -y python3-opencv python3-numpy python3-picamera2 \
                    python3-gpiozero python3-lgpio

# 2. Enable hardware PWM on GPIO 18 for smooth servo control
echo "dtoverlay=pwm-2chan,pin=18,func=2,pin2=19,func2=2" | sudo tee -a /boot/firmware/config.txt
sudo reboot
#    (or run: sudo deploy/setup_pi.sh, which also backs up config.txt first)

# 3. Check the hardware
rpicam-hello --list-cameras
python3 tools/servo_test.py        # servo sweeps centre → left → right → centre
python3 tools/fps_benchmark.py     # camera throughput, headless

# 4. Run the tracker
python3 src/sentinel.py            # headless, status printed to the log
python3 src/sentinel.py --show     # with a preview window (desktop/VNC only)
```

If you use a virtual environment, create it with
`python3 -m venv --system-site-packages .venv` so it can see Picamera2.

### Options

| Flag | Purpose |
|------|---------|
| `--invert` | Reverse the servo direction if it turns away from the target |
| `--kp 0.03` | Proportional gain (degrees per pixel); lower it if the servo oscillates |
| `--deadband 20` | Pixels from centre within which the servo holds still |
| `--usb-camera 0` | Use a USB webcam instead of the CSI camera |
| `--software-pwm` | Skip hardware PWM (it's used automatically when the overlay is missing) |
| `--csv run.csv` | Log every frame (target, error, servo angle, time) to a CSV |
| `--duration 30` | Stop after 30 seconds |
| `-v` | Debug logging |

## Calibrating the target colour

`tools/color_tuner.py` opens HSV sliders with live mask and result views. It
needs a screen, so run it from the Pi desktop, over VNC, or with `ssh -X`.
Press `q` when only the target shows white, then paste the printed
`HSV_LOWER` / `HSV_UPPER` values into `src/config.py`.

## Running at boot

Edit `User` and the paths in `deploy/sentinel.service` to match your Pi, then:

```bash
sudo cp deploy/sentinel.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now sentinel
journalctl -u sentinel -f
```

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| `No frames from the camera` | Check the ribbon cable orientation and run `rpicam-hello --list-cameras` |
| Log says "using software PWM" | The PWM overlay isn't active; check `/boot/firmware/config.txt` and reboot |
| Servo oscillates around the target | Lower `--kp` or raise `--deadband` |
| Servo turns away from the target | Add `--invert` |
| Pi reboots when the servo moves | Power the servo from a separate 5 V supply (common ground) |

## License

MIT, see [LICENSE](LICENSE).

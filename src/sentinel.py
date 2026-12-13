"""Pi Sentinel: pan a camera-mounted SG90 servo to keep a coloured target centred.

Runs headless by default (no windows, status goes to the log), so it can be
started over SSH or as a systemd service. Pass --show to open a preview
window when a desktop session is available.
"""

import argparse
import csv
import logging
import os
import signal
import sys
import time

import cv2

import config
from servo import Servo
from tracker import find_target
from vision import VideoStream

log = logging.getLogger("sentinel")


def parse_args():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--show", action="store_true",
                   help="open a preview window (needs a desktop or VNC session)")
    p.add_argument("--usb-camera", metavar="SRC", default=None,
                   help="use a V4L2/USB camera (e.g. 0 or /dev/video0) instead of the CSI Arducam")
    p.add_argument("--width", type=int, default=config.FRAME_WIDTH)
    p.add_argument("--height", type=int, default=config.FRAME_HEIGHT)
    p.add_argument("--gpio", type=int, default=config.SERVO_GPIO)
    p.add_argument("--kp", type=float, default=config.KP,
                   help="proportional gain in degrees per pixel (default: %(default)s)")
    p.add_argument("--deadband", type=int, default=config.DEADBAND_PX)
    p.add_argument("--invert", action="store_true",
                   help="reverse the servo direction if it turns away from the target")
    p.add_argument("--software-pwm", action="store_true",
                   help="skip hardware PWM and use gpiozero/lgpio software PWM")
    p.add_argument("--csv", metavar="PATH", default=None,
                   help="write one row per frame (time, target, error, servo angle) to this CSV file")
    p.add_argument("--start-angle", type=float, default=config.SERVO_CENTER_ANGLE,
                   help="servo angle to start from, e.g. 60 for a step-response test (default: %(default)s)")
    p.add_argument("--duration", type=float, default=None,
                   help="stop automatically after this many seconds")
    p.add_argument("-v", "--verbose", action="store_true")
    return p.parse_args()


def display_available():
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def _raise_interrupt(signum, frame):
    raise KeyboardInterrupt


def open_camera(args):
    """Start the CSI camera, or a USB camera with --usb-camera."""
    if args.usb_camera is not None:
        src = int(args.usb_camera) if args.usb_camera.isdigit() else args.usb_camera
        stream = VideoStream(src=src, resolution=(args.width, args.height), use_picamera=False)
    else:
        stream = VideoStream(resolution=(args.width, args.height))
    stream.start()
    log.info("Camera started (%s, %dx%d)", stream.backend, args.width, args.height)
    return stream


def open_servo(args):
    """Start the servo driver: hardware PWM if possible, software PWM otherwise."""
    servo = Servo(
        gpio=args.gpio,
        min_angle=config.SERVO_MIN_ANGLE,
        max_angle=config.SERVO_MAX_ANGLE,
        min_pulse=config.SERVO_MIN_PULSE,
        max_pulse=config.SERVO_MAX_PULSE,
        prefer_hardware=not args.software_pwm,
    )
    if servo.backend == "software" and not args.software_pwm:
        log.warning("Hardware PWM unavailable (%s); using software PWM",
                    getattr(servo, "fallback_reason", "unknown"))
    log.info("Servo on GPIO %d using %s PWM", args.gpio, servo.backend)
    return servo


def open_csv_log(args, servo):
    """Open the per-frame CSV log. Returns (file, writer), or (None, None) without --csv."""
    if not args.csv:
        return None, None
    os.makedirs(os.path.dirname(os.path.abspath(args.csv)), exist_ok=True)
    csv_file = open(args.csv, "w", newline="")
    writer = csv.writer(csv_file)
    # comment lines record the settings this run used
    csv_file.write(f"# kp={args.kp} deadband={args.deadband} start_angle={args.start_angle} "
                   f"width={args.width} height={args.height} pwm={servo.backend} "
                   f"invert={args.invert} hsv_lower={config.HSV_LOWER} hsv_upper={config.HSV_UPPER}\n")
    writer.writerow(["t_s", "frame", "detected", "cx", "cy", "area",
                     "error_px", "angle_deg", "moved", "proc_ms"])
    log.info("Logging every frame to %s", args.csv)
    return csv_file, writer


def write_csv_row(writer, t_s, frame_no, target, error, angle, moved, proc_ms):
    if target is not None:
        writer.writerow([f"{t_s:.4f}", frame_no, 1, target[0], target[1],
                         int(target[2]), f"{error:.1f}", f"{angle:.2f}", moved,
                         f"{proc_ms:.2f}"])
    else:
        writer.writerow([f"{t_s:.4f}", frame_no, 0, "", "", "", "",
                         f"{angle:.2f}", 0, f"{proc_ms:.2f}"])


def log_status(fps, target, angle):
    if target is not None:
        log.info("%.1f fps | target x=%d y=%d | servo %.1f deg",
                 fps, target[0], target[1], angle)
    else:
        log.info("%.1f fps | no target | servo %.1f deg", fps, angle)


def draw_preview(frame, target, center_x, height):
    if target is not None:
        cv2.circle(frame, (target[0], target[1]), 50, (0, 255, 255), 2)
    cv2.line(frame, (int(center_x), 0), (int(center_x), height), (255, 0, 0), 1)
    cv2.imshow("Pi Sentinel", frame)


def main():
    args = parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    show = args.show
    if show and not display_available():
        log.warning("--show ignored: no display found (running headless)")
        show = False

    # Let systemd's SIGTERM go through the same clean-shutdown path as Ctrl+C
    signal.signal(signal.SIGTERM, _raise_interrupt)

    stream = open_camera(args)
    if stream.next_frame(timeout=5.0) is None:
        log.error("No frames from the camera after 5 s, giving up")
        stream.stop()
        return 1

    servo = open_servo(args)
    angle = args.start_angle
    servo.angle = angle
    time.sleep(1.0)  # let the servo reach the start angle before tracking begins

    csv_file, writer = open_csv_log(args, servo)

    direction = -config.SERVO_DIRECTION if args.invert else config.SERVO_DIRECTION
    center_x = args.width / 2
    frames = 0
    last_report = time.monotonic()
    target = None
    t0 = time.monotonic()
    frame_no = 0

    try:
        while True:
            if args.duration is not None and time.monotonic() - t0 >= args.duration:
                break
            frame = stream.next_frame(timeout=1.0)
            if frame is None:
                log.warning("Camera stalled, waiting for frames...")
                continue
            frames += 1
            frame_no += 1
            t_frame = time.monotonic()

            # proportional control: turn by kp degrees per pixel of error,
            # but only when the target is outside the deadband
            target = find_target(frame, config.HSV_LOWER, config.HSV_UPPER,
                                 config.MIN_TARGET_AREA)
            error = None
            moved = 0
            if target is not None:
                cx, cy, _ = target
                error = cx - center_x
                if abs(error) > args.deadband:
                    angle += direction * args.kp * error
                    angle = max(config.SERVO_MIN_ANGLE, min(config.SERVO_MAX_ANGLE, angle))
                    servo.angle = angle
                    moved = 1

            if writer is not None:
                proc_ms = (time.monotonic() - t_frame) * 1000
                write_csv_row(writer, t_frame - t0, frame_no, target, error, angle, moved, proc_ms)

            now = time.monotonic()
            if now - last_report >= 2.0:
                log_status(frames / (now - last_report), target, angle)
                frames = 0
                last_report = now

            if show:
                draw_preview(frame, target, center_x, args.height)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
    except KeyboardInterrupt:
        pass
    finally:
        log.info("Shutting down")
        if csv_file is not None:
            csv_file.close()
        servo.angle = config.SERVO_CENTER_ANGLE
        time.sleep(0.3)
        servo.detach()
        servo.close()
        stream.stop()
        if show:
            cv2.destroyAllWindows()
    return 0


if __name__ == "__main__":
    sys.exit(main())

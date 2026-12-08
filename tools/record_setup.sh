#!/usr/bin/env bash
# Print the hardware and software setup a test session ran on.
# Usage:  tools/record_setup.sh > data/setup_$(date +%F).txt
cd "$(dirname "$0")/.."
PY=python3
[ -x .venv/bin/python ] && PY=.venv/bin/python

echo "date:        $(date -Is)"
echo "git commit:  $(git rev-parse --short HEAD 2>/dev/null)$(git diff --quiet 2>/dev/null || echo ' (uncommitted changes)')"
echo "board:       $(tr -d '\0' < /proc/device-tree/model)"
echo "os:          $(. /etc/os-release; echo "$PRETTY_NAME") / kernel $(uname -r)"
echo "python:      $($PY --version 2>&1)"
$PY - <<'EOF'
import cv2, numpy
print(f"opencv:      {cv2.__version__}")
print(f"numpy:       {numpy.__version__}")
try:
    from picamera2 import Picamera2
    for i, c in enumerate(Picamera2.global_camera_info()):
        print(f"camera {i}:    {c.get('Model')} ({c.get('Id')})")
except Exception as exc:
    print(f"camera:      picamera2 error: {exc}")
EOF
echo "gpio18:      $(pinctrl get 18 2>/dev/null)"
echo "pwm overlay: $(grep -E '^dtoverlay=pwm' /boot/firmware/config.txt || echo 'not enabled (software PWM)')"
echo "throttled:   $(vcgencmd get_throttled 2>/dev/null)   (0x0 = no under-voltage or throttling so far)"
echo "cpu temp:    $(vcgencmd measure_temp 2>/dev/null)"
echo "--- src/config.py settings ---"
grep -E '^[A-Z_]+ *=' src/config.py

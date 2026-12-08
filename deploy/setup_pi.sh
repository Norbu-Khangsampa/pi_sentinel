#!/usr/bin/env bash
# One-time system setup for Pi Sentinel. Run with:  sudo deploy/setup_pi.sh
# 1. enables hardware PWM on GPIO 18 (backs up config.txt first)
# 2. installs the systemd unit (installed but NOT enabled, so it doesn't grab
#    the camera during testing; enable it for test T7)
set -e
[ "$(id -u)" -eq 0 ] || { echo "Run with sudo: sudo $0"; exit 1; }
cd "$(dirname "$0")/.."

CFG=/boot/firmware/config.txt
LINE="dtoverlay=pwm-2chan,pin=18,func=2,pin2=19,func2=2"
if grep -qxF "$LINE" "$CFG"; then
    echo "[ok] PWM overlay already in $CFG"
else
    cp "$CFG" "$CFG.bak-$(date +%F-%H%M%S)"
    printf '\n# Pi Sentinel: hardware PWM on GPIO 18\n%s\n' "$LINE" >> "$CFG"
    echo "[done] added PWM overlay to $CFG (backup saved next to it)"
    NEED_REBOOT=1
fi

cp deploy/sentinel.service /etc/systemd/system/sentinel.service
systemctl daemon-reload
echo "[done] installed /etc/systemd/system/sentinel.service (not enabled yet)"

echo
if [ -n "$NEED_REBOOT" ]; then
    echo "Reboot now to turn on hardware PWM:  sudo reboot"
    echo "After the reboot, check:  pinctrl get 18   (should show a PWM function)"
fi
echo "For test T7 later:  sudo systemctl enable --now sentinel"

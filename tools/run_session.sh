#!/usr/bin/env bash
# Run every automatic test in docs/test-plan.md in one go (about 12 minutes).
#
# Before starting:
#   - camera taped to the servo horn, servo wired to pins 2 / 6 / 12
#   - target (purple lid) about 1 m in front of the camera, roughly centred
#   - nothing else purple in view, nobody walking through the frame
#
# Results go in data/<date>. If that folder already exists, a new one with the
# time added is used, so a second session never overwrites the first.
#
#   tools/run_session.sh            # all tests
#   tools/run_session.sh --no-t1    # skip the camera-speed runs
set -u
cd "$(dirname "$0")/.."
PY=.venv/bin/python
D=data/$(date +%F)
if [ -e "$D" ]; then
    D="${D}_$(date +%H%M%S)"   # keep the earlier session's files
fi
mkdir -p "$D"
LOG="$D/session_$(date +%H%M).txt"
exec > >(tee -a "$LOG") 2>&1
quiet() { grep -vE '^\[[0-9:. ]+\] \[[0-9]+\] +(INFO|WARN)' ; }

echo "=== T0 setup ==="
tools/record_setup.sh > "$D/setup.txt" 2>/dev/null
grep -E 'date|pwm overlay|gpio18|throttled|temp' "$D/setup.txt"

echo "=== T2 servo moves the camera? ==="
T2_OUT=$($PY tools/servo_camera_check.py --csv "$D/T2_camera_shift.csv" 2>&1 | quiet)
echo "$T2_OUT" | tail -4
if echo "$T2_OUT" | grep -q "NO image shift"; then
    echo "STOP: the servo is not turning the camera. Check wiring/power and the tape on the horn."
    exit 1
fi

echo "=== calibrate target colour ==="
if ! $PY tools/auto_hsv.py --hue 120 170 --write --out "$D/calibration" > "$D/calibration.txt" 2>&1; then
    quiet < "$D/calibration.txt"
    echo "STOP: the purple target is not in view. Put it ~1 m in front of the camera."
    exit 1
fi
quiet < "$D/calibration.txt"
grep -E '^HSV_' src/config.py

if [ "${1:-}" != "--no-t1" ]; then
    echo "=== T1 camera throughput, 3 x 30 s ==="
    for i in 01 02 03; do
        $PY tools/fps_benchmark.py --seconds 30 2>/dev/null > "$D/T1_fps_run$i.txt"
        grep 'Average FPS' "$D/T1_fps_run$i.txt"
    done
fi

echo "=== T3 detection, servo frozen, 10 s (target in place) ==="
$PY src/sentinel.py --csv "$D/T3_1m_room.csv" --deadband 100000 --duration 10 2>&1 | quiet | tail -1

run_t4() {  # kp start trials
    for n in $(seq -w 1 "$3"); do
        $PY src/sentinel.py --csv "$D/T4_kp$1_start$2_run$n.csv" --kp "$1" --start-angle "$2" --duration 8 2>&1 | quiet | tail -1
        sleep 1
    done
}
echo "=== T4 step response (start 15 deg off target, both sides) ==="
run_t4 0.05 75 5;  run_t4 0.05 105 5
run_t4 0.03 75 3;  run_t4 0.03 105 3
run_t4 0.08 75 3;  run_t4 0.08 105 3

echo "=== T5 deadband vs hunting, 30 s each ==="
for n in 01 02 03; do
    $PY src/sentinel.py --csv "$D/T5_db20_run$n.csv" --duration 30 2>&1 | quiet | tail -1
    $PY src/sentinel.py --csv "$D/T5_db0_run$n.csv" --deadband 0 --duration 30 2>&1 | quiet | tail -1
done

echo "=== T8 power and heat ==="
{ date -Is; vcgencmd get_throttled; vcgencmd measure_temp; } | tee "$D/T8_power.txt"

echo "=== summary ==="
{
  echo "## T3 detection"; $PY tools/analyze_run.py "$D"/T3_*.csv
  echo; echo "## T4 step response"; $PY tools/analyze_run.py --plot "$D"/T4_*.csv
  echo; echo "## T5 deadband"; $PY tools/analyze_run.py --plot "$D"/T5_*.csv
} | tee "$D/summary.md"
echo "Saved everything in $D"

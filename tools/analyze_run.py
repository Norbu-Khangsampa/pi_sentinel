"""Summarise one or more per-frame CSV logs written by sentinel.py --csv.

Prints one Markdown table row per run (tools/run_session.sh saves them in the
day's data folder as summary.md). With --plot it also saves an error-vs-time PNG next
to each CSV (needs matplotlib: sudo apt install python3-matplotlib).

Metrics
  fps          frames logged per second of run time
  detect %     share of frames in which the target was found
  proc ms      mean / 95th percentile time for detection + control per frame
  start err    |error| in pixels on the first frame with the target
  settle s     time from the first frame until |error| stays inside the
               deadband for the rest of the run (blank = never settled)
  overshoot %  largest error on the opposite side of centre after the
               first crossing, as a % of the starting error
  hold |err|   mean |error| in pixels after settling
  moves        servo commands sent after settling (0 = no hunting)
"""

import argparse
import csv
import os
import statistics


def load(path):
    meta = ""
    rows = []
    with open(path, newline="") as f:
        lines = []
        for line in f:
            if line.startswith("#"):
                meta = line[1:].strip()
            else:
                lines.append(line)
    for r in csv.DictReader(lines):
        rows.append(r)
    return meta, rows


def parse_meta(meta):
    out = {}
    for part in meta.split():
        if "=" in part:
            k, v = part.split("=", 1)
            out[k] = v
    return out


def p95(values):
    if not values:
        return float("nan")
    s = sorted(values)
    return s[min(len(s) - 1, int(round(0.95 * (len(s) - 1))))]


def analyse(path):
    meta_line, rows = load(path)
    meta = parse_meta(meta_line)
    deadband = float(meta.get("deadband", 20))
    t = [float(r["t_s"]) for r in rows]
    duration = (t[-1] - t[0]) if len(t) > 1 else 0.0
    det = [r for r in rows if r["detected"] == "1"]
    proc = [float(r["proc_ms"]) for r in rows]

    res = {
        "run": os.path.splitext(os.path.basename(path))[0],
        "kp": meta.get("kp", "?"),
        "deadband": meta.get("deadband", "?"),
        "frames": len(rows),
        "fps": (len(rows) - 1) / duration if duration > 0 else float("nan"),
        "detect_pct": 100.0 * len(det) / len(rows) if rows else float("nan"),
        "proc_mean": statistics.mean(proc) if proc else float("nan"),
        "proc_p95": p95(proc),
        "start_err": None, "settle_s": None, "overshoot_pct": None,
        "hold_err": None, "moves_after": None,
    }
    if not det:
        return res, rows

    errs = [(float(r["t_s"]), float(r["error_px"]), r["moved"] == "1") for r in det]
    e0 = errs[0][1]
    res["start_err"] = abs(e0)

    # settle: first index after which every detected frame is inside the deadband
    settle_idx = None
    for i in range(len(errs) - 1, -1, -1):
        if abs(errs[i][1]) > deadband:
            settle_idx = i + 1
            break
    else:
        settle_idx = 0
    if settle_idx < len(errs):
        res["settle_s"] = errs[settle_idx][0] - float(rows[0]["t_s"])
        after = errs[settle_idx:]
        res["hold_err"] = statistics.mean(abs(e) for _, e, _ in after)
        res["moves_after"] = sum(1 for _, _, m in after if m)

    # overshoot: opposite-sign error after the first sign change
    if abs(e0) > deadband:
        sign = 1 if e0 > 0 else -1
        crossed = False
        worst = 0.0
        for _, e, _ in errs:
            if not crossed and e * sign <= 0:
                crossed = True
            if crossed and e * sign < 0:
                worst = max(worst, abs(e))
        res["overshoot_pct"] = 100.0 * worst / abs(e0)
    return res, rows


def fmt(v, spec):
    return "" if v is None else format(v, spec)


def plot(path, rows, deadband):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    t = [float(r["t_s"]) for r in rows if r["detected"] == "1"]
    e = [float(r["error_px"]) for r in rows if r["detected"] == "1"]
    a_t = [float(r["t_s"]) for r in rows]
    a = [float(r["angle_deg"]) for r in rows]
    fig, (ax1, ax2) = plt.subplots(2, 1, sharex=True, figsize=(7, 5))
    ax1.plot(t, e, lw=1)
    ax1.axhspan(-deadband, deadband, alpha=0.15)
    ax1.axhline(0, lw=0.5, color="k")
    ax1.set_ylabel("error (px)")
    ax2.plot(a_t, a, lw=1)
    ax2.set_ylabel("servo angle (deg)")
    ax2.set_xlabel("time (s)")
    fig.suptitle(os.path.basename(path))
    fig.tight_layout()
    out = os.path.splitext(path)[0] + ".png"
    fig.savefig(out, dpi=120)
    plt.close(fig)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("csv", nargs="+")
    ap.add_argument("--plot", action="store_true")
    args = ap.parse_args()

    print("| run | Kp | deadband | frames | fps | detect % | proc ms (mean/p95) "
          "| start err px | settle s | overshoot % | hold \\|err\\| px | moves after settle |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for path in args.csv:
        res, rows = analyse(path)
        print(f"| {res['run']} | {res['kp']} | {res['deadband']} | {res['frames']} "
              f"| {res['fps']:.1f} | {res['detect_pct']:.1f} "
              f"| {res['proc_mean']:.1f} / {res['proc_p95']:.1f} "
              f"| {fmt(res['start_err'], '.0f')} | {fmt(res['settle_s'], '.2f')} "
              f"| {fmt(res['overshoot_pct'], '.0f')} | {fmt(res['hold_err'], '.1f')} "
              f"| {fmt(res['moves_after'], 'd')} |")
        if args.plot and rows:
            try:
                plot(path, rows, float(res["deadband"]) if res["deadband"] != "?" else 20)
            except ImportError:
                print("  (plot skipped: matplotlib not installed)")


if __name__ == "__main__":
    main()

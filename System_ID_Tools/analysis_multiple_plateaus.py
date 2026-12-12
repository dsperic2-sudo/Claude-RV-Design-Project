#!/usr/bin/env python3
"""
Tests Rev8_1.docx section 2.9.1's key testable prediction: that flat
plateaus (CAPTURE-mode segments) occur at many different absolute
calm_relative levels -- both across sessions AND, more specifically, within
a single session across separate capture episodes -- rather than clustering
at one or a few fixed values. The latter, within-session test is the
stronger one: if the same session's tracker releases and re-captures at a
genuinely different level, that's hard to explain with a static, absolute
deadband (which would pull the trace back toward the SAME fixed reference
every time), and is a direct, specific prediction of the hysteretic
capture/release model.

Reuses the plateau-detection logic from analysis_centerline_beta_vs_time.py
but finds ALL sufficiently-long near-flat runs per session, not just the
longest one.
"""
import csv
import glob
import numpy as np

TOTAL_DURATION = 180.0
PLATEAU_TOL = 0.15
PLATEAU_WIN_S = 10.0
MIN_PLATEAU_S = 15.0   # slightly shorter than analysis 1's 20s, to catch secondary/shorter re-captures
MIN_GAP_BETWEEN_PLATEAUS_S = 5.0  # two flat runs separated by less than this are treated as one


def load_session(path):
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    sid = rows[0]["legacy_sid"]
    t = np.array([float(r["t_s"]) for r in rows])
    calm = np.array([float(r["calm_relative"]) if r["calm_relative"] else np.nan for r in rows])
    dwell = (float(rows[0]["dwell_active_s"]), float(rows[0]["dwell_neutral_s"]), float(rows[0]["dwell_calm_s"]))
    return {"sid": sid, "t": t, "calm": calm, "dwell": dwell}


def find_all_plateaus(t, calm, t_start):
    mask = (t >= t_start) & ~np.isnan(calm)
    tt, cc = t[mask], calm[mask]
    n = len(tt)
    if n < 5:
        return []
    dt = np.median(np.diff(tt)) if n > 1 else 0.5
    win = max(3, int(round(PLATEAU_WIN_S / dt)))

    flat = np.zeros(n, dtype=bool)
    for i in range(n):
        lo, hi = max(0, i - win // 2), min(n, i + win // 2 + 1)
        if hi - lo < 3:
            continue
        if (cc[lo:hi].max() - cc[lo:hi].min()) <= PLATEAU_TOL:
            flat[i] = True

    # find runs of flat=True, merging runs separated by a short non-flat gap
    runs = []
    cur_start = None
    last_true = None
    for i in range(n):
        if flat[i]:
            if cur_start is None:
                cur_start = i
            last_true = i
        else:
            if cur_start is not None and (tt[i] - tt[last_true]) > MIN_GAP_BETWEEN_PLATEAUS_S:
                runs.append((cur_start, last_true))
                cur_start = None
    if cur_start is not None:
        runs.append((cur_start, last_true))

    plateaus = []
    for start, end in runs:
        seg_t, seg_c = tt[start:end + 1], cc[start:end + 1]
        duration = seg_t[-1] - seg_t[0]
        if duration >= MIN_PLATEAU_S:
            plateaus.append((float(seg_t.mean()), float(np.median(seg_c)), float(duration)))
    return plateaus


def main():
    paths = sorted(glob.glob("data/session_*_full_table_0p5s.csv"))
    multi_sessions = []
    all_within_session_deltas = []
    single_plateau_count = 0
    no_plateau_count = 0

    for path in paths:
        s = load_session(path)
        active, neutral, calm = s["dwell"]
        cal_end = TOTAL_DURATION - (active + neutral + calm)
        plateaus = find_all_plateaus(s["t"], s["calm"], cal_end)
        if len(plateaus) == 0:
            no_plateau_count += 1
        elif len(plateaus) == 1:
            single_plateau_count += 1
        else:
            multi_sessions.append((s["sid"], plateaus))
            levels = [p[1] for p in plateaus]
            spread = max(levels) - min(levels)
            all_within_session_deltas.append(spread)

    print(f"{no_plateau_count} sessions: no plateau found; {single_plateau_count} sessions: exactly "
          f"one plateau; {len(multi_sessions)} sessions: multiple distinct plateaus.\n")

    print("=== Sessions with multiple distinct capture episodes ===")
    for sid, plateaus in multi_sessions:
        print(f"{sid}:")
        for center_t, level, dur in plateaus:
            print(f"    t~{center_t:6.1f}s  level={level:+.3f}  duration={dur:5.1f}s")
        levels = [p[1] for p in plateaus]
        print(f"    -> within-session spread: {max(levels) - min(levels):.3f}")
    print()

    if all_within_session_deltas:
        arr = np.array(all_within_session_deltas)
        print(f"Within-session level spread across {len(arr)} multi-plateau sessions: "
              f"mean={arr.mean():.3f}  median={np.median(arr):.3f}  min={arr.min():.3f}  max={arr.max():.3f}")
        print(f"(For reference, PLATEAU_TOL={PLATEAU_TOL} is the max allowed range WITHIN a single "
              f"plateau -- any within-session spread meaningfully larger than that reflects two "
              f"genuinely different capture levels, not measurement noise.)")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Re-runs Finding 5's within-session multi-plateau test (does the SAME
session's tracker release and re-capture at a genuinely different level?)
on the ORIGINAL 25-session batch (3-minute sessions, CSVs with dwell
metadata) PLUS the new second batch of longer (5-15 min) calm-only
sessions, which exist only as raw calm_relative_0p5s.json files with
dwell values recorded separately (no EEG, no full_table CSV).

The longer sessions specifically target this test's previously-noted
weakness: 3-minute sessions rarely give the tracker time for a second
qualifying (>=15s) capture episode.
"""
import csv
import glob
import json
import numpy as np

PLATEAU_TOL = 0.15
PLATEAU_WIN_S = 10.0
MIN_PLATEAU_S = 15.0
MIN_GAP_BETWEEN_PLATEAUS_S = 5.0

# (sid, total_duration_s, dwell_active_s, dwell_neutral_s, dwell_calm_s)
BATCH2_DWELL = [
    ("61_100", 300.0, 0, 0, 242),
    ("62_94",  900.0, 8, 36, 815),
    ("63_95",  300.0, 0, 12, 230),
    ("64_99",  900.0, 0, 8, 847),
    ("65_100", 600.0, 0, 0, 559),
    ("66_97",  600.0, 0, 12, 547),
    ("67_98",  716.0, 0, 12, 659),
    ("69_98",  300.0, 0, 4, 238),
    ("70_94",  471.0, 0, 25, 401),
    ("71_83",  900.0, 0, 138, 721),
    ("72_97",  525.0, 0, 12, 476),
    # 73_90 intentionally NOT listed here -- it now has its own full_table_0p5s.csv
    # (EEG1 was added later), so it's picked up by load_batch1() instead. Listing it
    # in both places would double-count it.
    ("74_80",  416.0, 0, 73, 302),
    ("76_93",  600.0, 0, 36, 523),
]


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


SESSION_DURATION_OVERRIDE = {
    "77_90": 180.0,  # "3 mins" -- same as default, listed for clarity
    "73_90": 399.0,  # "6 mins 39 sec"
    "79_98": 300.0,  # "5 mins"
    "81_98": 300.0,  # "5 mins"
    "80_92": 600.0,  # "10 mins"
    "82_93": 218.0,  # "3 mins 38 sec"
}


def load_batch1():
    """Original 25 sessions plus later individually-added full_table CSVs (73_90,
    77_90, 79_98, 81_98). All have embedded dwell; duration defaults to 180s
    (the original batch is all 3-minute sessions) with per-session overrides for
    the later additions, which are NOT all 3 minutes."""
    paths = sorted(glob.glob("data/session_*_full_table_0p5s.csv"))
    out = []
    for path in paths:
        with open(path, newline="") as f:
            rows = list(csv.DictReader(f))
        sid = rows[0]["legacy_sid"]
        active, neutral, calm = (float(rows[0]["dwell_active_s"]),
                                  float(rows[0]["dwell_neutral_s"]),
                                  float(rows[0]["dwell_calm_s"]))
        total_duration = SESSION_DURATION_OVERRIDE.get(sid, 180.0)
        cal_end = total_duration - (active + neutral + calm)
        t = np.array([float(r["t_s"]) for r in rows])
        calm_arr = np.array([float(r["calm_relative"]) if r["calm_relative"] else np.nan for r in rows])
        out.append((sid, t, calm_arr, cal_end))
    return out


def load_batch2():
    out = []
    for sid, dur, active, neutral, calm in BATCH2_DWELL:
        cal_end = dur - (active + neutral + calm)
        path = f"data/session_{sid}_calm_relative_0p5s.json"
        with open(path) as f:
            data = json.load(f)
        t = np.array(sorted(float(k) for k in data.keys()))
        calm_arr = np.array([data[str(tt) if str(tt) in data else f"{tt:.1f}"] for tt in t])
        out.append((sid, t, calm_arr, cal_end))
    return out


def main():
    sessions = load_batch1() + load_batch2()
    no_plateau, single, multi = 0, 0, []
    all_levels = []

    for sid, t, calm_arr, cal_end in sessions:
        plateaus = find_all_plateaus(t, calm_arr, cal_end)
        if len(plateaus) == 0:
            no_plateau += 1
        elif len(plateaus) == 1:
            single += 1
            all_levels.append(plateaus[0][1])
        else:
            multi.append((sid, plateaus))
            all_levels.extend(p[1] for p in plateaus)

    print(f"{len(sessions)} total sessions ({len(load_batch1())} original 3-min + {len(load_batch2())} new "
          f"longer calm-only).")
    print(f"{no_plateau} no plateau; {single} exactly one; {len(multi)} multiple distinct plateaus.\n")

    print("=== Sessions with multiple distinct capture episodes ===")
    within_spreads = []
    for sid, plateaus in multi:
        print(f"{sid}:")
        for center_t, level, dur in plateaus:
            print(f"    t~{center_t:7.1f}s  level={level:+.3f}  duration={dur:6.1f}s")
        levels = [p[1] for p in plateaus]
        spread = max(levels) - min(levels)
        within_spreads.append((sid, spread))
        print(f"    -> within-session spread: {spread:.3f}")
    print()

    if within_spreads:
        arr = np.array([s for _, s in within_spreads])
        print(f"Within-session spread across {len(arr)} multi-plateau sessions: "
              f"mean={arr.mean():.3f} median={np.median(arr):.3f} min={arr.min():.3f} max={arr.max():.3f}")
        n_clear = sum(1 for s in arr if s > 2 * PLATEAU_TOL)
        print(f"({n_clear} of {len(arr)} clearly exceed 2x PLATEAU_TOL={PLATEAU_TOL}, i.e. clearly not just noise)")

    print()
    levels_arr = np.array(all_levels)
    print(f"Cross-session/plateau level distribution, n={len(levels_arr)} plateaus total: "
          f"min={levels_arr.min():.3f} max={levels_arr.max():.3f} std={levels_arr.std():.3f}")


if __name__ == "__main__":
    main()

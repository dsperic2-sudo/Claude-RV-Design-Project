#!/usr/bin/env python3
"""
Sanity-check harness for core/muse_state_machine_REV9.py.

WHAT THIS DOES: loads real digitized delta/theta/alpha/beta band-power
timeseries for a handful of sessions (from output/SystemID_Signals_
PixelExtracted_2026-08-02.xlsx), feeds them through run_session() using the
module's default, UNTUNED parameters, and compares the simulated output
(badge %, tracked_level trace, plateau count) against each session's real
reported badge % and digitized calm trace.

WHAT THIS IS NOT: a calibration or validation study. RenderTrackerParams,
RewardParams, and ZoneParams all still hold whatever defaults were carried
over from the original Rev.7/8 file -- as far as this project's own files
show, those were never fit against real data (no calibrate_params.py or
equivalent exists anywhere in this repo, despite being described in
System_ID_Tools/README.md/ARCHITECTURE.md -- checked directly, see
IMPLEMENTATION_CHECKLIST.md which does not list any such script as built).
So a badge mismatch here is EXPECTED and does not by itself indicate a flaw
in the model structure; a badge match would be a coincidence, not evidence.
What this check actually establishes: (1) the Rev 9 module runs end-to-end
against real data without errors, (2) whether it spontaneously reproduces
qualitative structure Rev 9 confirmed in real data (multiple distinct
capture plateaus per session -- Finding 5), and (3) a rough, honest baseline
number (badge error, trace correlation) to compare against once real
parameter fitting is eventually done.
"""
import sys
import math
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "core"))
import muse_state_machine_REV9 as msm  # noqa: E402

import openpyxl

XLSX_PATH = Path(__file__).parent.parent / "output" / "SystemID_Signals_PixelExtracted_2026-08-12.xlsx"
SESSIONS = ["34_100", "45_97", "24_85", "58_81", "60_77", "52_69"]
DT = 0.5


def load_session(ws):
    rows = list(ws.iter_rows(values_only=True))
    header = rows[0]
    idx = {h: i for i, h in enumerate(header)}
    data = rows[1:]

    def ffill(col):
        vals = [r[idx[col]] for r in data]
        last = None
        out = []
        for v in vals:
            if v is None:
                out.append(last)
            else:
                out.append(v)
                last = v
        for i in range(len(out) - 1, -1, -1):
            if out[i] is None:
                out[i] = out[i + 1] if i + 1 < len(out) else 0.0
        return out

    t = [r[idx["t_s"]] for r in data]
    delta = ffill("delta_dB")
    theta = ffill("theta_dB")
    alpha = ffill("alpha_dB")
    beta = ffill("beta_dB")
    calm_real = [r[idx["calm_relative"]] for r in data]
    badge_real = data[0][idx["badge_pct"]]

    samples = [msm.SessionSample(t=t[i], delta=delta[i], theta=theta[i],
                                  alpha=alpha[i], beta=beta[i]) for i in range(len(data))]
    return samples, calm_real, t, badge_real


def count_plateaus(ticks, tol=0.15, min_dur_s=15.0, dt=DT):
    """Same style of plateau detection used in REV9_FINDINGS.md's Finding 5
    analysis (analysis_multiple_plateaus_v2.py): a run of CAPTURED-mode ticks
    whose tracked_level stays within `tol` of its own local window is one
    plateau episode; count episodes lasting >= min_dur_s."""
    episodes = []
    cur_start = None
    cur_vals = []
    for i, tick in enumerate(ticks):
        if tick.render_mode is msm.RenderMode.CAPTURED:
            if cur_start is None:
                cur_start = i
                cur_vals = []
            cur_vals.append(tick.tracked_level)
        else:
            if cur_start is not None:
                dur = (i - cur_start) * dt
                if dur >= min_dur_s and (max(cur_vals) - min(cur_vals)) <= tol * 4:
                    episodes.append((cur_start * dt, dur, sum(cur_vals) / len(cur_vals)))
                cur_start = None
    if cur_start is not None:
        dur = (len(ticks) - cur_start) * dt
        if dur >= min_dur_s:
            episodes.append((cur_start * dt, dur, sum(cur_vals) / len(cur_vals)))
    return episodes


def correlation(xs, ys):
    pairs = [(x, y) for x, y in zip(xs, ys) if x is not None and y is not None]
    if len(pairs) < 3:
        return None
    n = len(pairs)
    mx = sum(p[0] for p in pairs) / n
    my = sum(p[1] for p in pairs) / n
    cov = sum((p[0] - mx) * (p[1] - my) for p in pairs)
    vx = sum((p[0] - mx) ** 2 for p in pairs)
    vy = sum((p[1] - my) ** 2 for p in pairs)
    if vx == 0 or vy == 0:
        return None
    return cov / math.sqrt(vx * vy)


def main():
    wb = openpyxl.load_workbook(XLSX_PATH, read_only=True)
    print(f"muse_state_machine_REV9.py check -- {len(SESSIONS)} sessions, "
          f"UNTUNED default parameters (not a calibration study, see module docstring)\n")
    print(f"{'session':8s} {'real_badge':>10s} {'sim_badge':>9s} {'diff':>5s} "
          f"{'sim_episodes':>12s} {'trace_corr':>10s}")

    for sid in SESSIONS:
        ws = wb[sid]
        samples, calm_real, t, badge_real = load_session(ws)

        ticks = msm.run_session(samples, dt=DT)
        score = msm.score_session(ticks, dt=DT)
        episodes = count_plateaus(ticks)

        tick_t = {round(tk.t, 2): tk.tracked_level for tk in ticks}
        sim_at_real_t = [tick_t.get(round(tt, 2)) for tt in t]
        corr = correlation(sim_at_real_t, calm_real)

        diff = score.badge_pct - badge_real
        corr_str = f"{corr:+.2f}" if corr is not None else "n/a"
        print(f"{sid:8s} {badge_real:10d} {score.badge_pct:9d} {diff:+5d} "
              f"{len(episodes):12d} {corr_str:>10s}")

        if episodes:
            for start_t, dur, level in episodes:
                print(f"           episode: t={start_t:6.1f}s dur={dur:5.1f}s level={level:+.3f}")

    print("\nReading notes:")
    print("- diff = simulated badge - real badge. Large diffs are expected: RenderTracker/")
    print("  RewardQualifier/ZoneParams parameters are untuned defaults, not fit to data.")
    print("- sim_episodes = distinct CAPTURED-mode plateaus the simulator produced on its own")
    print("  from real EEG input, using the same detection style as Finding 5's real-data")
    print("  analysis. Nonzero counts here would be a structural (qualitative) echo of Finding")
    print("  5, not a quantitative validation of it -- the real analysis used 44 real sessions.")
    print("- trace_corr = Pearson correlation between simulated tracked_level(t) and the real")
    print("  digitized calm_relative(t) at matching timestamps. Scales/signs are NOT the same")
    print("  units, so this checks co-movement shape, not magnitude agreement.")


if __name__ == "__main__":
    main()

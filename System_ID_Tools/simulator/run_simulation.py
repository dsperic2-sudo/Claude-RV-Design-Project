#!/usr/bin/env python3
"""
run_simulation.py -- the main entry point: turns one session's real
digitized EEG bands (from the pixel-extracted xlsx) into a predicted
calm(t) trace and badge, and compares both against that session's real
recorded values.

    calm_predicted(t), badge_predicted  <-  run_session(EEG bands)
                                                      |
                                        compared against
                                                      v
    calm(t), badge_real                 <-  the xlsx (ground truth)

fit_params.py calls simulate_session()/compare() below many times over a
parameter grid; this script calls them once, for one session, so it's the
smallest possible "does the whole chain work end to end" example.

Usage:
    python3 run_simulation.py [session_id]      # default: 45_97
"""
import sys
import math
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "core"))
import muse_state_machine_REV9 as msm  # noqa: E402
from session_loader import load_sessions, LoadedSession  # noqa: E402

XLSX_PATH = Path(__file__).parent.parent / "output" / "SystemID_Signals_PixelExtracted_2026-08-12.xlsx"
DT = 0.5


def simulate_session_full(loaded: LoadedSession, render_params=None, reward_params=None,
                           zone_params=None, composite_params=None, calib_duration_s=46.0, dt=DT):
    """Same as simulate_session(), but also returns the raw per-tick list --
    needed by callers (e.g. random_search.py) that want RenderTracker's mode
    history (for episode/plateau counting), not just the aggregated score."""
    ticks = msm.run_session(
        loaded.samples, dt=dt, calib_duration_s=calib_duration_s,
        render_params=render_params or msm.RenderTrackerParams(),
        reward_params=reward_params or msm.RewardParams(),
        zone_params=zone_params or msm.ZoneParams(),
        composite_params=composite_params or msm.CompositeIndexParams(),
    )
    score = msm.score_session(ticks, dt=dt)
    calm_predicted = {round(tick.t, 2): tick.tracked_level for tick in ticks}
    return ticks, calm_predicted, score


def simulate_session(loaded: LoadedSession, **kwargs):
    """The single call that turns real EEG bands into calm_predicted(t) + a predicted badge."""
    _, calm_predicted, score = simulate_session_full(loaded, **kwargs)
    return calm_predicted, score


def compare(loaded: LoadedSession, calm_predicted: dict, score: msm.SessionScore):
    """Trace correlation + badge error against the session's real ground truth."""
    pred_at_t = [calm_predicted.get(round(tt, 2)) for tt in loaded.t]
    corr = _correlation(pred_at_t, loaded.calm_real)
    badge_diff = score.badge_pct - loaded.badge_real
    return corr, badge_diff


def _correlation(xs, ys):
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
    sid = sys.argv[1] if len(sys.argv) > 1 else "45_97"
    loaded = load_sessions(XLSX_PATH, [sid])[sid]

    calm_predicted, score = simulate_session(loaded)
    corr, badge_diff = compare(loaded, calm_predicted, score)

    print(f"session {sid}  (default, untuned parameters)")
    print(f"  real badge  = {loaded.badge_real}")
    print(f"  pred badge  = {score.badge_pct}  (diff {badge_diff:+d})")
    print(f"  dwell (active/neutral/calm), real = n/a from this call, "
          f"predicted = {score.dwell_active_s:.1f}/{score.dwell_neutral_s:.1f}/{score.dwell_calm_s:.1f}s")
    corr_str = f"{corr:+.3f}" if corr is not None else "n/a"
    print(f"  trace correlation (predicted vs real calm_relative) = {corr_str}")


if __name__ == "__main__":
    main()

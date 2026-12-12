#!/usr/bin/env python3
"""
oracle_centerline_test.py -- tests whether per-session zone-threshold
placement (the "does calibration set a session-specific centerline"
question -- Technical_Description_Rev9_1.docx SS2.5.2, element 132,
Finding 4) is the dominant source of badge error, BEFORE building any
mechanism that tries to predict what that centerline should be.

Method: for each of the 26 gold sessions, RenderTrackerParams and
RewardParams are held at the global defaults (identical tracked_level(t)
trace for every session, same as the untuned-defaults baseline already
reported). Then ZoneParams (neutral_thresh, active_thresh) is searched
PER SESSION, using that session's own real badge as the fit target, to
find the best-case badge match achievable by classification-boundary
placement alone.

This is deliberately an ORACLE / upper-bound test, not a predictive model:
each session gets to "see" its own real badge to pick its own thresholds,
which no real predictive use of the simulator could do. That is the point
-- it isolates and quantifies how much of the badge error a session-
specific centerline could fix, separate from the harder and still-open
question of what determines that centerline from calibration data alone
(which is what Finding 4's R^2~=0.35 result was actually trying, and only
partly succeeding, to answer).

Since ZoneParams has zero effect on tracked_level, RenderMode, or reward
events in this model (classification happens strictly after tracking),
run_session() is called ONCE per session (with default render/reward
params) and the resulting ticks are reclassified many times against
different ZoneParams -- much cheaper than rerunning the full state machine
per candidate threshold.
"""
import sys
import math
import random
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "core"))
import muse_state_machine_REV9 as msm  # noqa: E402
from session_loader import load_sessions  # noqa: E402
from run_simulation import simulate_session_full  # noqa: E402
from fit_params import GOLD_SESSIONS  # noqa: E402

XLSX_PATH = Path(__file__).parent.parent / "output" / "SystemID_Signals_PixelExtracted_2026-08-12.xlsx"
DT = 0.5
N_SAMPLES_PER_SESSION = 400


def score_with_zone_params(ticks, zone_params, dt=DT):
    active_s = neutral_s = calm_s = 0.0
    for tick in ticks:
        zone = msm.classify_zone(tick.tracked_level, zone_params)
        if zone is msm.Zone.ACTIVE:
            active_s += dt
        elif zone is msm.Zone.NEUTRAL:
            neutral_s += dt
        else:
            calm_s += dt
    total = active_s + neutral_s + calm_s
    return math.floor(100 * calm_s / total) if total > 0 else 0


def oracle_fit_session(ticks, badge_real, rng, n_samples=N_SAMPLES_PER_SESSION):
    best = None
    for _ in range(n_samples):
        neutral_thresh = rng.uniform(-30.0, 30.0)
        active_thresh = neutral_thresh + rng.uniform(0.5, 40.0)
        zp = msm.ZoneParams(neutral_thresh=neutral_thresh, active_thresh=active_thresh)
        badge_pred = score_with_zone_params(ticks, zp)
        err = abs(badge_pred - badge_real)
        if best is None or err < best[0]:
            best = (err, badge_pred, zp)
            if err == 0:
                break
    return best


def main():
    rng = random.Random(0)
    loaded_sessions = load_sessions(XLSX_PATH, GOLD_SESSIONS)

    default_zone = msm.ZoneParams()
    print(f"{len(GOLD_SESSIONS)} gold sessions. RenderTrackerParams/RewardParams held at "
          f"global defaults throughout -- only ZoneParams varies, per session, against that "
          f"session's own real badge (oracle / upper-bound test, see module docstring).\n")
    print(f"{'session':8s} {'real':>5s} {'default_pred':>13s} {'default_err':>12s} "
          f"{'oracle_pred':>12s} {'oracle_err':>11s} {'oracle_neutral':>15s} {'oracle_active':>14s}")

    default_errs, oracle_errs = [], []
    fitted_thresholds = []
    for sid in GOLD_SESSIONS:
        loaded = loaded_sessions[sid]
        ticks, _, _ = simulate_session_full(loaded)  # default render/reward/zone params

        default_pred = score_with_zone_params(ticks, default_zone)
        default_err = abs(default_pred - loaded.badge_real)

        oracle_err, oracle_pred, oracle_zp = oracle_fit_session(ticks, loaded.badge_real, rng)

        default_errs.append(default_err)
        oracle_errs.append(oracle_err)
        fitted_thresholds.append((sid, oracle_zp.neutral_thresh, oracle_zp.active_thresh))

        print(f"{sid:8s} {loaded.badge_real:5d} {default_pred:13d} {default_err:12d} "
              f"{oracle_pred:12d} {oracle_err:11d} {oracle_zp.neutral_thresh:15.2f} "
              f"{oracle_zp.active_thresh:14.2f}")

    mean_default = sum(default_errs) / len(default_errs)
    mean_oracle = sum(oracle_errs) / len(oracle_errs)
    median_default = sorted(default_errs)[len(default_errs) // 2]
    median_oracle = sorted(oracle_errs)[len(oracle_errs) // 2]
    n_oracle_within_5 = sum(1 for e in oracle_errs if e <= 5)
    n_default_within_5 = sum(1 for e in default_errs if e <= 5)

    print(f"\nmean |badge error|:   default={mean_default:.1f}   oracle-per-session={mean_oracle:.1f}")
    print(f"median |badge error|: default={median_default:.1f}   oracle-per-session={median_oracle:.1f}")
    print(f"sessions within 5 badge points of real: "
          f"default={n_default_within_5}/{len(GOLD_SESSIONS)}   oracle={n_oracle_within_5}/{len(GOLD_SESSIONS)}")

    neutral_vals = [t[1] for t in fitted_thresholds]
    print(f"\nfitted neutral_thresh across sessions: min={min(neutral_vals):.2f} "
          f"max={max(neutral_vals):.2f} spread={max(neutral_vals) - min(neutral_vals):.2f}")
    print("(the wider this spread, the more each session needed its own, different centerline "
          "to fit its own badge -- a single global threshold could not do this)")


if __name__ == "__main__":
    main()

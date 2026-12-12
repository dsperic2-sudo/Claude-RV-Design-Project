#!/usr/bin/env python3
"""
regress_centerline.py -- closes the loop from oracle_centerline_test.py:
that script showed each session needs its OWN ZoneParams to get its badge
right (mean |error| 23.7 -> 2.8), but it "cheated" by fitting against each
session's real badge directly. This script tests whether that per-session
threshold can instead be PREDICTED from calibration-window statistics
alone (delta/theta/beta median+MAD from the Calibrator, i.e. exactly the
numbers module 130 already computes) -- which is Finding 4's question,
re-asked against a concrete simulator-derived target instead of Finding
4's original, more abstract formulation.

Method:
  1. Re-derive each of the 26 gold sessions' oracle-fitted (neutral_thresh,
     active_thresh) (same procedure as oracle_centerline_test.py) and its
     own calibration Baseline (delta/theta/beta median+MAD).
  2. Correlate the oracle thresholds against each baseline statistic (and a
     few derived ones -- inverse-MAD, since a tight calibration-window
     variance should amplify later z-scores -- see module docstring
     reasoning), both Pearson and Spearman (rank correlation is checked
     alongside Pearson throughout REV9_FINDINGS.md specifically because a
     single high-leverage session can fake a strong Pearson r at n=26; same
     discipline applied here).
  3. Fit a single-predictor OLS using the strongest candidate.
  4. Validate with LEAVE-ONE-OUT cross-validation (the appropriate honesty
     check at n=26 -- a single train/test split would waste too much of an
     already-small sample; LOOCV refits 26 times, each time predicting the
     one held-out session's threshold from a regression that never saw it).
  5. Report the LOOCV-predicted badge error, three-way against: global
     default (23.7, established), oracle upper bound (2.8, established),
     and this regression's genuinely-predictive, held-out number.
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
from oracle_centerline_test import score_with_zone_params, oracle_fit_session  # noqa: E402

XLSX_PATH = Path(__file__).parent.parent / "output" / "SystemID_Signals_PixelExtracted_2026-08-12.xlsx"
DT = 0.5


def get_baseline(loaded, calib_duration_s=46.0, dt=DT):
    calibrator = msm.Calibrator(fixed_duration_s=calib_duration_s, dt=dt)
    for s in loaded.samples:
        if calibrator.baseline.locked:
            break
        calibrator.update(s.delta, s.theta, s.alpha, s.beta)
    return calibrator.baseline


def pearson(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    vx = sum((x - mx) ** 2 for x in xs)
    vy = sum((y - my) ** 2 for y in ys)
    if vx == 0 or vy == 0:
        return None
    return cov / math.sqrt(vx * vy)


def rankdata(xs):
    n = len(xs)
    order = sorted(range(n), key=lambda i: xs[i])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        avg_rank = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg_rank
        i = j + 1
    return ranks


def spearman(xs, ys):
    return pearson(rankdata(xs), rankdata(ys))


def ols_fit(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    vx = sum((x - mx) ** 2 for x in xs)
    b = cov / vx if vx != 0 else 0.0
    a = my - b * mx
    r = pearson(xs, ys)
    r2 = r * r if r is not None else 0.0
    return a, b, r2


def main():
    rng = random.Random(0)
    loaded_sessions = load_sessions(XLSX_PATH, GOLD_SESSIONS)

    rows = []
    for sid in GOLD_SESSIONS:
        loaded = loaded_sessions[sid]
        baseline = get_baseline(loaded)
        ticks, _, _ = simulate_session_full(loaded)
        oracle_err, oracle_badge, oracle_zp = oracle_fit_session(ticks, loaded.badge_real, rng)
        rows.append(dict(
            sid=sid, badge_real=loaded.badge_real,
            neutral=oracle_zp.neutral_thresh, active=oracle_zp.active_thresh,
            delta_median=baseline.delta_median, delta_mad=baseline.delta_mad,
            theta_median=baseline.theta_median, theta_mad=baseline.theta_mad,
            beta_median=baseline.beta_median, beta_mad=baseline.beta_mad,
        ))

    # Candidate predictors: raw baseline stats + a physically-motivated
    # derived one (inverse combined MAD -- tighter calibration variance
    # should mechanically amplify later z-scores, per the module docstring).
    predictors = {
        "delta_median": [r["delta_median"] for r in rows],
        "delta_mad": [r["delta_mad"] for r in rows],
        "theta_median": [r["theta_median"] for r in rows],
        "theta_mad": [r["theta_mad"] for r in rows],
        "beta_median": [r["beta_median"] for r in rows],
        "beta_mad": [r["beta_mad"] for r in rows],
        "inv_mad_sum": [1.0 / max(r["delta_mad"] + r["theta_mad"], 1e-6) for r in rows],
    }
    neutral_vals = [r["neutral"] for r in rows]
    active_vals = [r["active"] for r in rows]

    print(f"{len(GOLD_SESSIONS)} gold sessions. Correlating oracle-fitted neutral_thresh against "
          f"calibration-window statistics (Calibrator's own Baseline, calib_duration_s=46.0).\n")
    print(f"{'predictor':14s} {'pearson_r':>10s} {'spearman_rho':>13s}")
    for name, xs in predictors.items():
        pr = pearson(xs, neutral_vals)
        sr = spearman(xs, neutral_vals)
        pr_s = f"{pr:+.3f}" if pr is not None else "n/a"
        sr_s = f"{sr:+.3f}" if sr is not None else "n/a"
        print(f"{name:14s} {pr_s:>10s} {sr_s:>13s}")

    best_name = max(predictors, key=lambda n: abs(spearman(predictors[n], neutral_vals) or 0))
    best_xs = predictors[best_name]
    a, b, r2 = ols_fit(best_xs, neutral_vals)
    a2, b2, r2_active = ols_fit(best_xs, active_vals)
    print(f"\nstrongest single predictor (by |Spearman rho|): {best_name}")
    print(f"in-sample OLS: neutral_thresh = {a:.3f} + {b:.4f}*{best_name}   (R^2={r2:.3f})")
    print(f"in-sample OLS: active_thresh  = {a2:.3f} + {b2:.4f}*{best_name}   (R^2={r2_active:.3f})")

    # Leave-one-out cross-validation: refit on the other 25 sessions each
    # time, predict the held-out session's thresholds, score its badge.
    print(f"\n{'session':8s} {'real':>5s} {'default':>8s} {'oracle':>7s} {'LOOCV_pred':>11s} {'LOOCV_err':>10s}")
    loocv_errs = []
    default_zone = msm.ZoneParams()
    for i, row in enumerate(rows):
        train_idx = [j for j in range(len(rows)) if j != i]
        train_x = [predictors[best_name][j] for j in train_idx]
        train_neutral = [neutral_vals[j] for j in train_idx]
        train_active = [active_vals[j] for j in train_idx]
        a_i, b_i, _ = ols_fit(train_x, train_neutral)
        a2_i, b2_i, _ = ols_fit(train_x, train_active)

        x_i = predictors[best_name][i]
        pred_neutral = a_i + b_i * x_i
        pred_active = a2_i + b2_i * x_i
        if pred_active <= pred_neutral:
            pred_active = pred_neutral + 0.5  # keep a valid ordering

        loaded = loaded_sessions[row["sid"]]
        ticks, _, _ = simulate_session_full(loaded)
        loocv_zp = msm.ZoneParams(neutral_thresh=pred_neutral, active_thresh=pred_active)
        loocv_badge = score_with_zone_params(ticks, loocv_zp)
        loocv_err = abs(loocv_badge - row["badge_real"])
        loocv_errs.append(loocv_err)

        default_badge = score_with_zone_params(ticks, default_zone)
        default_err = abs(default_badge - row["badge_real"])

        oracle_err, _, _ = oracle_fit_session(ticks, row["badge_real"], rng)

        print(f"{row['sid']:8s} {row['badge_real']:5d} {default_err:8d} {oracle_err:7d} "
              f"{loocv_badge:11d} {loocv_err:10d}")

    mean_loocv = sum(loocv_errs) / len(loocv_errs)
    median_loocv = sorted(loocv_errs)[len(loocv_errs) // 2]
    n_within_5 = sum(1 for e in loocv_errs if e <= 5)
    print(f"\nmean |badge error|:   default=23.7   oracle=2.8   LOOCV-regression={mean_loocv:.1f}")
    print(f"median |badge error|: LOOCV-regression={median_loocv:.1f}")
    print(f"sessions within 5 badge points: default=5/26   oracle=21/26   "
          f"LOOCV-regression={n_within_5}/26")


if __name__ == "__main__":
    main()

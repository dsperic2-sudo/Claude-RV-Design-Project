#!/usr/bin/env python3
"""
Tests Technical_Description_Rev8_1.docx section 2.5.2's central open question:
does the per-session centerline-placement correction needed on top of the
confirmed e(t) approx delta_z + theta_z model (Rev 7) track (a) beta power,
or (b) elapsed session time -- against the new 25-session pixel-extracted
dataset (output/SystemID_Signals_PixelExtracted_2026-08-02.xlsx).

Method (recorded per project data-discipline rules):
1. Per session, calibration-window length = 180 - (dwell_active_s +
   dwell_neutral_s + dwell_calm_s) -- the app's own dwell accounting starts
   only after calibration, so whatever time is left over is the calibration
   window.
2. Per-band baseline = median/MAD of delta_dB/theta_dB/beta_dB over
   [0, calibration_end] -- robust estimator, per Rev 8 section 2.5.1's
   recommendation (a mean/SD estimator is inflated by the settling
   transient inside that same window).
3. z-score delta/theta/beta for t > calibration_end using
   z = (x - median) / (1.4826 * MAD) (1.4826 makes MAD comparable to SD
   under normality -- standard robust z-score convention, not claimed to be
   the app's own internal formula).
4. Find each session's dominant CAPTURE-mode plateau in calm_relative(t):
   the longest run (t > calibration_end) where a rolling window's range
   stays under PLATEAU_TOL. This is a direct pixel-measured proxy for the
   "resting centerline offset" described in Rev 8 2.5.2 -- NOT itself proof
   of the state-machine model, just the flattest sustained segment.
5. At that plateau, compute mean e1_z = delta_z + theta_z (the confirmed
   Rev 7 predictor), mean beta_z, and elapsed time at the plateau's center.
6. Fit plateau_level ~ e1_z (Model 1, baseline). Take the residual.
   Correlate that residual against beta_z and against elapsed_time
   separately (candidate corrections), and check how collinear beta_z and
   elapsed_time are with each other across sessions -- if that collinearity
   is high, the two hypotheses cannot be cleanly separated with this data,
   and the result must be reported as inconclusive rather than a winner.

This is exploratory hypothesis-testing on a small sample (n <= 25, likely
fewer after excluding sessions with no clear plateau). Report effect sizes
and correlation coefficients plainly; do not overstate significance.
"""
import csv
import glob
import numpy as np

DEFAULT_TOTAL_DURATION = 180.0  # the original 25-session batch are all 3-minute sessions
# Sessions added later are NOT 3 minutes -- true session length, read directly off each
# session's own badge screenshot, not inferred from data coverage (coverage can fall short
# of true length e.g. due to the calm trace's documented missing front sliver).
SESSION_DURATION_OVERRIDE = {
    "77_90": 180.0,   # confirmed "3 mins" on the badge screenshot -- same as default, listed for clarity
    "73_90": 399.0,   # "6 mins 39 sec"
    "79_98": 300.0,   # "5 mins"
    "81_98": 300.0,   # "5 mins"
    "80_92": 600.0,   # "10 mins"
    "82_93": 218.0,   # "3 mins 38 sec"
}
PLATEAU_TOL = 0.15       # max range (in calm_relative units) inside a candidate plateau window
PLATEAU_WIN_S = 10.0     # rolling window width used to test flatness, in seconds
MIN_PLATEAU_S = 20.0     # minimum plateau duration to accept a session into the regression


def load_session(path):
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    sid = rows[0]["legacy_sid"]
    t, delta, theta, beta, calm = [], [], [], [], []
    for r in rows:
        t.append(float(r["t_s"]))
        delta.append(float(r["delta_dB"]) if r["delta_dB"] else np.nan)
        theta.append(float(r["theta_dB"]) if r["theta_dB"] else np.nan)
        beta.append(float(r["beta_dB"]) if r["beta_dB"] else np.nan)
        calm.append(float(r["calm_relative"]) if r["calm_relative"] else np.nan)
    dwell = (float(rows[0]["dwell_active_s"]), float(rows[0]["dwell_neutral_s"]), float(rows[0]["dwell_calm_s"]))
    return {
        "sid": sid, "t": np.array(t), "delta": np.array(delta), "theta": np.array(theta),
        "beta": np.array(beta), "calm": np.array(calm), "badge_pct": float(rows[0]["badge_pct"]),
        "dwell": dwell,
    }


def robust_z(x, med, mad):
    if mad == 0 or np.isnan(mad):
        return np.full_like(x, np.nan)
    return (x - med) / (1.4826 * mad)


def find_plateau(t, calm, t_start):
    """Longest run (t >= t_start) where a PLATEAU_WIN_S rolling window's range stays
    under PLATEAU_TOL. Returns (center_t, level, duration) or None."""
    mask = (t >= t_start) & ~np.isnan(calm)
    tt, cc = t[mask], calm[mask]
    if len(tt) < 5:
        return None
    n = len(tt)
    dt = np.median(np.diff(tt)) if n > 1 else 0.5
    win = max(3, int(round(PLATEAU_WIN_S / dt)))

    flat = np.zeros(n, dtype=bool)
    for i in range(n):
        lo, hi = max(0, i - win // 2), min(n, i + win // 2 + 1)
        if hi - lo < 3:
            continue
        if (cc[lo:hi].max() - cc[lo:hi].min()) <= PLATEAU_TOL:
            flat[i] = True

    best_start, best_len, cur_start = None, 0, None
    for i in range(n):
        if flat[i]:
            if cur_start is None:
                cur_start = i
        else:
            if cur_start is not None and i - cur_start > best_len:
                best_start, best_len = cur_start, i - cur_start
            cur_start = None
    if cur_start is not None and n - cur_start > best_len:
        best_start, best_len = cur_start, n - cur_start
    if best_start is None:
        return None

    seg_t = tt[best_start:best_start + best_len]
    seg_c = cc[best_start:best_start + best_len]
    duration = seg_t[-1] - seg_t[0]
    if duration < MIN_PLATEAU_S:
        return None
    return float(seg_t.mean()), float(np.median(seg_c)), float(duration)


def main():
    paths = sorted(glob.glob("data/session_*_full_table_0p5s.csv"))
    results = []
    excluded = []
    for path in paths:
        s = load_session(path)
        active, neutral, calm_dwell = s["dwell"]
        total_duration = SESSION_DURATION_OVERRIDE.get(s["sid"], DEFAULT_TOTAL_DURATION)
        cal_end = total_duration - (active + neutral + calm_dwell)
        if cal_end <= 0 or cal_end > 90:
            excluded.append((s["sid"], f"implausible calibration window ({cal_end:.1f}s)"))
            continue

        cal_mask = s["t"] <= cal_end
        stats = {}
        ok = True
        for band in ("delta", "theta", "beta"):
            vals = s[band][cal_mask]
            vals = vals[~np.isnan(vals)]
            if len(vals) < 5:
                ok = False
                break
            med = np.median(vals)
            mad = np.median(np.abs(vals - med))
            stats[band] = (med, mad)
        if not ok:
            excluded.append((s["sid"], "insufficient calibration-window band data"))
            continue

        plateau = find_plateau(s["t"], s["calm"], cal_end)
        if plateau is None:
            excluded.append((s["sid"], "no sustained plateau found"))
            continue
        center_t, plateau_level, duration = plateau

        win_mask = (s["t"] >= center_t - PLATEAU_WIN_S / 2) & (s["t"] <= center_t + PLATEAU_WIN_S / 2)
        delta_z = robust_z(s["delta"][win_mask], *stats["delta"])
        theta_z = robust_z(s["theta"][win_mask], *stats["theta"])
        beta_z = robust_z(s["beta"][win_mask], *stats["beta"])
        e1 = np.nanmean(delta_z + theta_z)
        beta_z_mean = np.nanmean(beta_z)
        if np.isnan(e1) or np.isnan(beta_z_mean):
            excluded.append((s["sid"], "nan in plateau-window band z-scores"))
            continue

        results.append({
            "sid": s["sid"], "cal_end": cal_end, "plateau_center_t": center_t,
            "plateau_level": plateau_level, "plateau_duration": duration,
            "e1_z": e1, "beta_z": beta_z_mean, "badge_pct": s["badge_pct"],
        })

    print(f"Included {len(results)} of {len(paths)} sessions in the regression.")
    print("Excluded:")
    for sid, reason in excluded:
        print(f"  {sid}: {reason}")
    print()

    print(f"{'sid':10s} {'cal_end':>8s} {'t_capture':>10s} {'plateau_lvl':>12s} {'dur_s':>6s} {'e1_z':>7s} {'beta_z':>7s} {'badge':>6s}")
    for r in results:
        print(f"{r['sid']:10s} {r['cal_end']:8.1f} {r['plateau_center_t']:10.1f} {r['plateau_level']:12.3f} "
              f"{r['plateau_duration']:6.1f} {r['e1_z']:7.2f} {r['beta_z']:7.2f} {r['badge_pct']:6.0f}")
    print()

    if len(results) < 5:
        print("Too few sessions with a usable plateau to regress meaningfully.")
        return

    y = np.array([r["plateau_level"] for r in results])
    e1 = np.array([r["e1_z"] for r in results])
    beta_z = np.array([r["beta_z"] for r in results])
    t_cap = np.array([r["plateau_center_t"] for r in results])

    def linreg(x, y):
        A = np.vstack([x, np.ones_like(x)]).T
        (m, b), res, *_ = np.linalg.lstsq(A, y, rcond=None)
        pred = m * x + b
        ss_res = np.sum((y - pred) ** 2)
        ss_tot = np.sum((y - y.mean()) ** 2)
        r2 = 1 - ss_res / ss_tot if ss_tot > 0 else float("nan")
        r = np.corrcoef(x, y)[0, 1]
        return m, b, r2, r, pred

    print("=== Model 1 (Rev 7 baseline): plateau_level ~ e1_z (delta_z+theta_z) ===")
    m1, b1, r2_1, r_1, pred1 = linreg(e1, y)
    print(f"  slope={m1:.3f} intercept={b1:.3f} r={r_1:.3f} R^2={r2_1:.3f}")
    residual1 = y - pred1
    print()

    print("=== Collinearity check: beta_z vs elapsed time at capture ===")
    r_beta_time = np.corrcoef(beta_z, t_cap)[0, 1]
    print(f"  corr(beta_z, t_capture) across sessions = {r_beta_time:.3f}")
    if abs(r_beta_time) > 0.7:
        print("  -> HIGH collinearity: beta and elapsed time are not well separated in this")
        print("     sample either. Any 'winner' below should be read with that caveat.")
    print()

    print("=== Does the Model-1 residual correlate with beta_z? (Hypothesis a) ===")
    r_resid_beta = np.corrcoef(residual1, beta_z)[0, 1]
    _, _, r2_beta_only, _, _ = linreg(beta_z, residual1)
    print(f"  corr(residual1, beta_z) = {r_resid_beta:.3f}  (R^2 of residual1~beta_z: {r2_beta_only:.3f})")
    print()

    print("=== Does the Model-1 residual correlate with elapsed time at capture? (Hypothesis b) ===")
    r_resid_time = np.corrcoef(residual1, t_cap)[0, 1]
    _, _, r2_time_only, _, _ = linreg(t_cap, residual1)
    print(f"  corr(residual1, t_capture) = {r_resid_time:.3f}  (R^2 of residual1~t_capture: {r2_time_only:.3f})")
    print()

    print("=== Multiple regression: plateau_level ~ e1_z + beta_z (Model 2, hyp. a) ===")
    A2 = np.vstack([e1, beta_z, np.ones_like(e1)]).T
    coef2, *_ = np.linalg.lstsq(A2, y, rcond=None)
    pred2 = A2 @ coef2
    ss_res2 = np.sum((y - pred2) ** 2)
    ss_tot = np.sum((y - y.mean()) ** 2)
    r2_2 = 1 - ss_res2 / ss_tot
    print(f"  e1_z coef={coef2[0]:.3f}  beta_z coef={coef2[1]:.3f}  intercept={coef2[2]:.3f}  R^2={r2_2:.3f}"
          f"  (delta R^2 over Model 1: {r2_2 - r2_1:+.3f})")
    print()

    print("=== Multiple regression: plateau_level ~ e1_z + t_capture (Model 3, hyp. b) ===")
    A3 = np.vstack([e1, t_cap, np.ones_like(e1)]).T
    coef3, *_ = np.linalg.lstsq(A3, y, rcond=None)
    pred3 = A3 @ coef3
    ss_res3 = np.sum((y - pred3) ** 2)
    r2_3 = 1 - ss_res3 / ss_tot
    print(f"  e1_z coef={coef3[0]:.3f}  t_capture coef={coef3[1]:.5f}  intercept={coef3[2]:.3f}  R^2={r2_3:.3f}"
          f"  (delta R^2 over Model 1: {r2_3 - r2_1:+.3f})")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Second test of Rev8_1.docx section 2.5.2's open question (beta-negative vs.
elapsed-time correction to e(t)), using all 25 sessions rather than the 13
with a clean plateau -- mirrors the original document's own methodology
("Testing e(t)=delta_z+theta_z-beta_z... reduced total badge-prediction SSE
from 12331 to 7756 (~37%)"), just against the new pixel-extracted dataset.

Method:
1. Per session, calibration-window length = 180 - (dwell_active_s +
   dwell_neutral_s + dwell_calm_s).
2. Robust (median/MAD) baseline per band over the calibration window;
   z-score delta/theta/beta for t > calibration_end. This uses ONLY
   delta/theta/beta, which have near-complete t=0..180s coverage from the
   stitched EEG1+EEG2 images (unlike calm_relative, which has a documented
   missing front sliver) -- so no plateau-detection or session exclusion is
   needed; all 25 sessions are used.
3. Candidate composites, evaluated at every post-calibration timestep t:
     Model 1 (Rev 7 baseline):  e1(t) = delta_z(t) + theta_z(t)
     Model 2 (hyp. a, beta):    e2(t) = delta_z(t) + theta_z(t) - c*beta_z(t)
     Model 3 (hyp. b, time):    e3(t) = delta_z(t) + theta_z(t) - k*tau(t)
       where tau(t) = (t - cal_end) / (180 - cal_end) in [0,1], a normalized
       elapsed-time-since-calibration fraction -- chosen as the most direct
       analog to beta_z(t)'s role in Model 2 (both are roughly monotonic
       0->1-ish quantities over the session).
     Model 4 (both):            e4(t) = delta_z(t) + theta_z(t) - c*beta_z(t) - k*tau(t)
4. Predicted Calm fraction = fraction of post-calibration timesteps where
   composite(t) < 0 -- using threshold 0 with NO free parameter, per
   section 2.5.2's own finding that "the zero-crossing of the
   baseline-relative composite IS the true Calm/Neutral boundary." Predicted
   badge = 100 * that fraction (Active vs Neutral doesn't change the
   Calm-side split and isn't modeled here, consistent with the document's
   own note that Active is a separate, not-yet-characterized criterion).
5. c (Model 2) and k (Model 3) are each grid-searched to MINIMIZE SSE
   against actual badge_pct across all 25 sessions (fair best-case
   comparison, not an arbitrarily chosen coefficient); Model 4 grid-searches
   both jointly.

This remains a small-sample (n=25), 1-2-free-parameter comparison -- report
SSE reduction plainly, and treat the "winning" model's fitted coefficient as
a live hypothesis, not a confirmed physiological weight.
"""
import csv
import glob
import numpy as np

DEFAULT_TOTAL_DURATION = 180.0  # the original 25-session batch are all 3-minute sessions
SESSION_DURATION_OVERRIDE = {
    "77_90": 180.0,   # confirmed "3 mins" on the badge screenshot
    "73_90": 399.0,   # "6 mins 39 sec"
    "79_98": 300.0,   # "5 mins"
    "81_98": 300.0,   # "5 mins"
    "80_92": 600.0,   # "10 mins"
    "82_93": 218.0,   # "3 mins 38 sec"
}


def load_session(path):
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    sid = rows[0]["legacy_sid"]
    t = np.array([float(r["t_s"]) for r in rows])
    delta = np.array([float(r["delta_dB"]) if r["delta_dB"] else np.nan for r in rows])
    theta = np.array([float(r["theta_dB"]) if r["theta_dB"] else np.nan for r in rows])
    beta = np.array([float(r["beta_dB"]) if r["beta_dB"] else np.nan for r in rows])
    dwell = (float(rows[0]["dwell_active_s"]), float(rows[0]["dwell_neutral_s"]), float(rows[0]["dwell_calm_s"]))
    return {"sid": sid, "t": t, "delta": delta, "theta": theta, "beta": beta,
            "badge_pct": float(rows[0]["badge_pct"]), "dwell": dwell}


def robust_z(x, med, mad):
    if mad == 0 or np.isnan(mad):
        return np.full_like(x, np.nan)
    return (x - med) / (1.4826 * mad)


def prep_session(s):
    active, neutral, calm = s["dwell"]
    total_duration = SESSION_DURATION_OVERRIDE.get(s["sid"], DEFAULT_TOTAL_DURATION)
    cal_end = total_duration - (active + neutral + calm)
    if cal_end <= 0 or cal_end > 90:
        return None
    cal_mask = s["t"] <= cal_end
    stats = {}
    for band in ("delta", "theta", "beta"):
        vals = s[band][cal_mask]
        vals = vals[~np.isnan(vals)]
        if len(vals) < 5:
            return None
        med = np.median(vals)
        mad = np.median(np.abs(vals - med))
        stats[band] = (med, mad)

    post_mask = s["t"] > cal_end
    t_post = s["t"][post_mask]
    delta_z = robust_z(s["delta"][post_mask], *stats["delta"])
    theta_z = robust_z(s["theta"][post_mask], *stats["theta"])
    beta_z = robust_z(s["beta"][post_mask], *stats["beta"])
    tau = (t_post - cal_end) / (total_duration - cal_end)

    valid = ~(np.isnan(delta_z) | np.isnan(theta_z) | np.isnan(beta_z))
    if valid.sum() < 10:
        return None
    return {
        "sid": s["sid"], "cal_end": cal_end, "badge_pct": s["badge_pct"],
        "delta_z": delta_z[valid], "theta_z": theta_z[valid],
        "beta_z": beta_z[valid], "tau": tau[valid], "n": int(valid.sum()),
        "coverage": float(valid.sum()) / len(t_post),
    }


def predicted_badge(sess, c=0.0, k=0.0):
    e = sess["delta_z"] + sess["theta_z"] - c * sess["beta_z"] - k * sess["tau"]
    return 100.0 * float(np.mean(e < 0))


def sse_for(sessions, c=0.0, k=0.0):
    err = np.array([predicted_badge(s, c, k) - s["badge_pct"] for s in sessions])
    return float(np.sum(err ** 2)), err


def main():
    paths = sorted(glob.glob("data/session_*_full_table_0p5s.csv"))
    sessions, excluded = [], []
    for path in paths:
        s = load_session(path)
        prepped = prep_session(s)
        if prepped is None:
            excluded.append(s["sid"])
        else:
            sessions.append(prepped)

    print(f"Included {len(sessions)} of {len(paths)} sessions.")
    if excluded:
        print("Excluded (bad calibration window or insufficient post-calibration coverage):", excluded)
    low_cov = [s["sid"] for s in sessions if s["coverage"] < 0.9]
    if low_cov:
        print(f"Note: <90% post-calibration band coverage (gaps/merge boundaries) in: {low_cov}")
    print()

    print(f"{'sid':10s} {'cal_end':>8s} {'badge':>6s} {'pred_M1':>8s} {'err_M1':>8s}")
    _, err1_preview = sse_for(sessions, c=0.0, k=0.0)
    for s, e in zip(sessions, err1_preview):
        print(f"{s['sid']:10s} {s['cal_end']:8.1f} {s['badge_pct']:6.0f} "
              f"{predicted_badge(s):8.1f} {e:8.1f}")
    print()

    sse1, _ = sse_for(sessions, c=0.0, k=0.0)
    print(f"=== Model 1 (Rev 7 baseline, e1 = delta_z+theta_z): SSE = {sse1:.1f} ===\n")

    c_grid = np.arange(-3.0, 3.01, 0.05)
    sse_c = [sse_for(sessions, c=c, k=0.0)[0] for c in c_grid]
    best_c = c_grid[int(np.argmin(sse_c))]
    sse2 = min(sse_c)
    print(f"=== Model 2 (hyp. a, beta term): best c = {best_c:.2f}, SSE = {sse2:.1f} "
          f"({100*(1-sse2/sse1):.1f}% reduction vs Model 1) ===\n")

    k_grid = np.arange(-6.0, 6.01, 0.1)
    sse_k = [sse_for(sessions, c=0.0, k=k)[0] for k in k_grid]
    best_k = k_grid[int(np.argmin(sse_k))]
    sse3 = min(sse_k)
    print(f"=== Model 3 (hyp. b, elapsed-time term): best k = {best_k:.2f}, SSE = {sse3:.1f} "
          f"({100*(1-sse3/sse1):.1f}% reduction vs Model 1) ===\n")

    best = (None, None, np.inf)
    for c in c_grid:
        for k in k_grid:
            sse, _ = sse_for(sessions, c=c, k=k)
            if sse < best[2]:
                best = (c, k, sse)
    print(f"=== Model 4 (both terms jointly): best c = {best[0]:.2f}, best k = {best[1]:.2f}, "
          f"SSE = {best[2]:.1f} ({100*(1-best[2]/sse1):.1f}% reduction vs Model 1) ===\n")

    print("=== Summary ===")
    print(f"  Model 1 (baseline):        SSE={sse1:.1f}")
    print(f"  Model 2 (beta,  c={best_c:+.2f}): SSE={sse2:.1f}  reduction={100*(1-sse2/sse1):.1f}%")
    print(f"  Model 3 (time,  k={best_k:+.2f}): SSE={sse3:.1f}  reduction={100*(1-sse3/sse1):.1f}%")
    print(f"  Model 4 (both, c={best[0]:+.2f}, k={best[1]:+.2f}): SSE={best[2]:.1f}  "
          f"reduction={100*(1-best[2]/sse1):.1f}%")


if __name__ == "__main__":
    main()

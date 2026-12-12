"""Reusable gamma extraction pipeline, developed on 24_85 and 34_100.

Strategy:
1. Use the session's already-finalized 4-band CSV to build a per-column
   exclusion mask (a narrow band around each known band's pixel row), so the
   gamma search never re-grabs an already-identified band's own line.
2. Search remaining pixels via 5-way nearest-band-wins classification
   (delta/theta/alpha/beta/gamma), picking the strongest surviving cluster
   whose nearest reference is gamma.
3. When two source images (early/late) overlap in time, prefer agreement
   (average); on disagreement, take the more confident (lower-distance) one.
4. Two-pass outlier rejection on the raw measured points BEFORE interpolating
   any gaps: (a) iterative local-median rejection (window +/-8s, threshold
   2.5dB, run to convergence) catches spurious secondary-cluster locks from
   compression noise; (b) an absolute sanity check against beta's own CSV
   value (reject if >6dB away) catches isolated survivors pass (a) missed.
   This was required starting with 24_85 -- a fixed exclusion mask alone
   let some pixels near a DIFFERENT known band's own antialiased edge get
   misclassified as gamma.
5. Fill remaining short gaps by linear interpolation between clean anchors
   (only the gap, not overwriting confident neighbors).
6. Explicit merge-with-beta zones (told to us by the user, confirmed
   visually) get gamma = beta_dB exactly, not a fabricated near-beta value.
"""
import sys
sys.path.insert(0, '.')
import numpy as np
from PIL import Image
import pandas as pd
from pixel_color_tracker import calibrate_image

EXCLUDE_PX = 4
FADE = 65.0


def extract_gamma_raw(img_path, ticks, db_top, db_bottom, t_range, df, gamma_ref, gridline_y_range=None, py_range_override=None, band_color_overrides=None):
    calib = calibrate_image(img_path, ticks, db_top, db_bottom, gridline_y_range=gridline_y_range)
    t_from_x = calib['t_from_x']; y_from_db = calib['y_from_db']; db_from_y = calib['db_from_y']
    py0, py1 = calib['plot_y_range']
    if py_range_override is not None:
        py0, py1 = py_range_override
    _t0, _t1 = t_from_x(0.0), t_from_x(1000.0)
    _a = (_t1 - _t0) / 1000.0; _b = _t0
    def x_from_t(t): return (t - _b) / _a
    img = np.array(Image.open(img_path).convert('RGB'), dtype=float)
    H, W, _ = img.shape
    REFS = {k: np.array(v) for k, v in calib['band_colors'].items()}
    if band_color_overrides:
        for k, v in band_color_overrides.items():
            REFS[k] = np.array(v)
    REFS['gamma'] = np.array(gamma_ref)
    names = ['delta', 'theta', 'alpha', 'beta', 'gamma']

    results = {}
    for t in np.arange(t_range[0], t_range[1] + 1e-9, 0.5):
        t = round(t, 1)
        row = df[df.t_s == t]
        if not len(row):
            continue
        x = int(round(x_from_t(t)))
        if x < 0 or x >= W:
            continue
        col = img[py0:py1, x, :]
        dists = np.stack([np.sqrt(((col - REFS[n]) ** 2).sum(axis=1)) for n in names], axis=1)
        nearest_idx = np.argmin(dists, axis=1)
        nearest_dist = np.min(dists, axis=1)
        is_gamma = (nearest_idx == names.index('gamma')) & (nearest_dist < FADE)

        excluded = np.zeros(py1 - py0, dtype=bool)
        for band in ['delta_dB', 'theta_dB', 'alpha_dB', 'beta_dB']:
            v = row[band].values[0]
            if pd.isna(v):
                continue
            y = int(round(y_from_db(v))) - py0
            lo, hi = max(0, y - EXCLUDE_PX), min(py1 - py0, y + EXCLUDE_PX + 1)
            excluded[lo:hi] = True
        # Gridlines render as pale/near-white pixels that can be close enough to
        # gamma's own (often pale/desaturated) color to get mistaken for it --
        # confirmed on 42_32, where gamma's bright signature repeatedly locked
        # onto exact gridline rows (e.g. constant -1.0dB / 9.01dB reads at many
        # different t). Exclude a small band around every detected gridline.
        for gy in calib.get('gridlines_y', []):
            gy_rel = gy - py0
            lo, hi = max(0, gy_rel - 3), min(py1 - py0, gy_rel + 4)
            excluded[lo:hi] = True

        candidate_mask = is_gamma & (~excluded)
        ys = np.where(candidate_mask)[0]
        if len(ys) == 0:
            results[t] = None
            continue
        runs = []
        start = ys[0]; prev = ys[0]
        for y in ys[1:]:
            if y - prev > 2:
                runs.append((start, prev)); start = y
            prev = y
        runs.append((start, prev))
        best = None
        for s, e in runs:
            seg = nearest_dist[s:e + 1]
            m = seg.min()
            if best is None or m < best[1]:
                ymid = s + np.argmin(seg)
                best = (ymid, m)
        results[t] = (db_from_y(best[0] + py0), best[1])
    return results


def combine_early_late(res_early, res_late, agree_tol=1.5):
    all_t = sorted(set(res_early) | set(res_late))
    final = {}
    for t in all_t:
        e = res_early.get(t); l = res_late.get(t)
        if e is not None and l is not None:
            if abs(e[0] - l[0]) < agree_tol:
                final[t] = ((e[0] + l[0]) / 2, min(e[1], l[1]))
            else:
                final[t] = e if e[1] < l[1] else l
        elif e is not None:
            final[t] = e
        elif l is not None:
            final[t] = l
        else:
            final[t] = None
    return final


def detect_freeze_t(df, bands=('delta_dB', 'theta_dB', 'alpha_dB', 'beta_dB'), min_run=3, tol=0.02):
    """Return the set of t_s values that fall inside a run of >=min_run
    consecutive rows where ALL of `bands` are bit-identical to their own
    previous row. This is the signature of a genuine whole-chart render
    freeze (the app holding its last frame), confirmed as a recurring,
    expected pattern at the end of many sessions. Used to exempt gamma's
    own matching flat tail from reject_static_feature_locks -- during a
    real freeze, gamma legitimately repeats exactly too, which otherwise
    looks identical to a spurious static-image-feature lock.
    """
    ts = sorted(df.t_s.tolist())
    frozen = set()
    run = []
    prev_vals = None
    for t in ts:
        row = df[df.t_s == t].iloc[0]
        vals = tuple(row[b] for b in bands)
        # Both-NaN does NOT count as "frozen" -- that's the 4-band pipeline
        # having no data at all (e.g. the source image ending early), a
        # different situation from a genuine held last-frame. Confirmed on
        # 69_98: all 4 bands go NaN (not frozen-constant) for the session's
        # final ~57s where the chart simply doesn't extend that far: prior
        # to this fix, both-NaN was scored as "same" and the whole tail was
        # wrongly flagged as a render freeze.
        same = prev_vals is not None and all(
            not pd.isna(a) and not pd.isna(b) and abs(a - b) < tol
            for a, b in zip(vals, prev_vals)
        )
        if same:
            run.append(t)
        else:
            if len(run) + 1 >= min_run:
                frozen.update(run)
            run = [t]
        prev_vals = vals
    if len(run) + 1 >= min_run:
        frozen.update(run)
    return frozen


def reject_static_feature_locks(raw, min_run=3, tol=1e-6, exempt_t=None):
    """Drop runs of >=min_run consecutive (in time-order) raw values that are
    bit-identical (within tol). Real per-column pixel measurements of a
    genuinely moving trace essentially never repeat exactly across many
    consecutive columns even when confidence is high -- a long exact-repeat
    run is the signature of the search locking onto a STATIC image feature
    (a text label, icon, or other fixed pixel content) rather than the trace.
    Confirmed on 49_94: a weak-confidence (dist~42-44, near the FADE=65
    ceiling) but suspiciously exact 20.92dB value repeated for 6 straight
    columns, passing both the local-median check (self-consistent within the
    window) and the beta-sanity check (diff was under the 6dB threshold).

    `exempt_t` (optional, from detect_freeze_t): within a qualifying run,
    any t that is in this set is kept rather than dropped -- i.e. the other
    4 known bands are frozen at the same time, meaning that point is part of
    a genuine whole-chart freeze, not a spurious lock. Only the non-exempt
    remainder of the run is dropped (a run can straddle the freeze boundary:
    confirmed on 55_71, where the pixel extraction happened to repeat the
    same rounded value starting one column BEFORE the true freeze actually
    began in the 4-band CSV -- exempting only the true freeze columns and
    still dropping the earlier coincidental-repeat column is correct, not
    an all-or-nothing call). Confirmed on 54_74: a session's real
    end-of-chart freeze produced an exact-repeat gamma tail that this
    filter otherwise wrongly discarded, even though the value was
    independently verified correct by direct pixel inspection.
    """
    exempt_t = exempt_t or set()
    ts = sorted(raw)
    vs = [raw[t] for t in ts]
    to_drop = set()
    i = 0
    while i < len(ts):
        j = i
        while j + 1 < len(ts) and abs(vs[j + 1] - vs[i]) < tol:
            j += 1
        run_len = j - i + 1
        run_ts = ts[i:j + 1]
        if run_len >= min_run:
            to_drop.update(t for t in run_ts if t not in exempt_t)
        i = j + 1
    return {t: v for t, v in raw.items() if t not in to_drop}


def reject_outliers_iterative(raw, window=3.0, dev=2.5, max_iter=4):
    active = set(raw)
    for _ in range(max_iter):
        changed = False
        cur_t = np.array(sorted(active))
        cur_v = np.array([raw[t] for t in cur_t])
        to_drop = []
        for i, t in enumerate(cur_t):
            nbrs = cur_v[(cur_t >= t - window) & (cur_t <= t + window) & (cur_t != t)]
            if len(nbrs) < 3:
                continue
            local_med = np.median(nbrs)
            if abs(cur_v[i] - local_med) > dev:
                to_drop.append(t); changed = True
        for t in to_drop:
            active.discard(t)
        if not changed:
            break
    return {t: raw[t] for t in active}


def reject_vs_beta(clean, bmap, dev=6.0):
    out = {}
    for t, v in clean.items():
        b = bmap.get(t)
        if b is not None and not pd.isna(b) and abs(v - b) > dev:
            continue
        out[t] = v
    return out


def finalize_series(df, clean, merge_t_ranges, pre_t_max):
    """merge_t_ranges: list of (lo,hi) t-ranges (inclusive) where gamma=beta."""
    bmap = dict(zip(df.t_s, df.beta_dB))
    all_t = sorted(df.t_s.tolist())

    def in_merge(t):
        return any(lo <= t <= hi for lo, hi in merge_t_ranges)

    interp_t = [t for t in all_t if t < pre_t_max and not in_merge(t)]
    mt = np.array(sorted(clean))
    mv = np.array([clean[t] for t in sorted(clean)])

    gamma_final = {}
    flags = {}
    for t in interp_t:
        if t in clean:
            gamma_final[t] = clean[t]; flags[t] = 'measured'
        elif len(mt) and mt.min() <= t <= mt.max():
            gamma_final[t] = float(np.interp(t, mt, mv)); flags[t] = 'interpolated'
        else:
            gamma_final[t] = None; flags[t] = 'gap'
    for t in all_t:
        if in_merge(t) or t >= pre_t_max:
            b = bmap.get(t)
            gamma_final[t] = b if not (b is None or pd.isna(b)) else None
            flags[t] = 'merged_with_beta'

    outdf = pd.DataFrame({'t_s': all_t,
                           'gamma_dB': [gamma_final[t] for t in all_t],
                           'flag': [flags[t] for t in all_t]})
    return outdf

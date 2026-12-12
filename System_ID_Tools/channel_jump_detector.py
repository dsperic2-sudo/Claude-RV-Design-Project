"""
Derivative-outlier / cross-channel jump detector.

For each band in each session, independently: compute the point-to-point
derivative (diff between adjacent 0.5s grid values). Flag a point as a
"discontinuity" when its jump is large both in absolute terms and relative
to that band's own recent local variability (a robust local-MAD baseline).

For every flagged point, check whether the NEW (post-jump) value sits close
to one of the OTHER bands' own recorded value at that same timestamp. A
close match is strong circumstantial evidence the point actually belongs to
a neighboring channel (a "channel jump" / identity-swap artifact) rather
than being a genuine fast excursion in its own band.

ANALYSIS ONLY -- this script never writes to any CSV. It only reports.
"""
import sys
sys.path.insert(0, '.')
import glob
import re
import numpy as np
import pandas as pd

BANDS = ['delta_dB', 'theta_dB', 'alpha_dB', 'beta_dB']

# absolute-dB floor: a jump smaller than this is never flagged, regardless
# of how "unusual" it looks relative to local variability (avoids drowning
# in noise in ultra-quiet stretches).
ABS_FLOOR_DB = 2.0
# relative multiplier against the local median absolute derivative.
REL_MULT = 6.0
# how close (dB) a post-jump value has to sit to a neighbor's own value at
# the same timestamp to count as a "match" (candidate channel jump).
MATCH_TOL_DB = 0.5
# local window (in samples, i.e. *0.5s) used to estimate a band's own
# typical derivative magnitude at a given point.
WINDOW = 10


def local_mad(diffs, i, window=WINDOW):
    lo = max(0, i - window)
    hi = min(len(diffs), i + window + 1)
    seg = np.abs(diffs[lo:hi])
    seg = seg[~np.isnan(seg)]
    if len(seg) < 4:
        return np.nan
    return np.median(seg)


def find_jumps_for_band(t, v):
    """Return list of (idx, t_at_idx, jump_size, direction) for flagged points."""
    v = np.asarray(v, dtype=float)
    diffs = np.diff(v)
    flags = []
    for i, d in enumerate(diffs):
        if np.isnan(d):
            continue
        mad = local_mad(diffs, i)
        if np.isnan(mad):
            continue
        threshold = max(ABS_FLOOR_DB, REL_MULT * mad)
        if abs(d) > threshold:
            # the flagged point is the LANDING point of the jump: index i+1
            flags.append((i + 1, t[i + 1], d, mad))
    return flags


def analyze_session(csv_path, gamma_path=None):
    df = pd.read_csv(csv_path)
    bands = list(BANDS)
    if gamma_path:
        g = pd.read_csv(gamma_path)
        df = df.merge(g[['t_s', 'gamma_dB']], on='t_s', how='left')
        bands = bands + ['gamma_dB']

    t = df['t_s'].values
    results = []
    for band in bands:
        if band not in df.columns:
            continue
        v = df[band].values
        jumps = find_jumps_for_band(t, v)
        for idx, tt, jump, mad in jumps:
            val = v[idx]
            if np.isnan(val):
                continue
            # check neighbors at this same row
            row = df.iloc[idx]
            best_match = None
            for other in bands:
                if other == band or other not in df.columns:
                    continue
                ov = row[other]
                if pd.isna(ov):
                    continue
                dist = abs(val - ov)
                if best_match is None or dist < best_match[1]:
                    best_match = (other, dist)
            match_band, match_dist = (best_match if best_match else (None, None))
            is_match = match_dist is not None and match_dist <= MATCH_TOL_DB
            results.append(dict(
                t_s=tt, band=band, jump_db=jump, value=val,
                local_typical_step=mad,
                nearest_other_band=match_band, nearest_other_dist=match_dist,
                channel_jump_candidate=is_match,
            ))
    return pd.DataFrame(results)


def main():
    csvs = sorted(glob.glob('data/session_*_full_table_0p5s.csv'))
    all_rows = []
    for csv_path in csvs:
        m = re.search(r'session_(.+)_full_table_0p5s\.csv', csv_path)
        sid = m.group(1)
        gamma_path = f'data/gamma_pilot/session_{sid}_gamma_0p5s.csv'
        import os
        if not os.path.exists(gamma_path):
            gamma_path = None
        res = analyze_session(csv_path, gamma_path)
        if len(res):
            res.insert(0, 'session', sid)
            all_rows.append(res)
        print(f'{sid}: {len(res)} flagged points ({(res.channel_jump_candidate.sum() if len(res) else 0)} candidate channel jumps)')

    full = pd.concat(all_rows, ignore_index=True) if all_rows else pd.DataFrame()
    full.to_csv('data/channel_jump_report_full.csv', index=False)
    candidates = full[full.channel_jump_candidate] if len(full) else full
    candidates = candidates.sort_values(['session', 't_s'])
    candidates.to_csv('data/channel_jump_report_candidates.csv', index=False)
    print()
    print(f'TOTAL flagged points: {len(full)}')
    print(f'TOTAL candidate channel jumps (matches a neighbor within {MATCH_TOL_DB}dB): {len(candidates)}')
    print()
    print('Per-session candidate counts:')
    if len(candidates):
        print(candidates.groupby('session').size().sort_values(ascending=False).to_string())


if __name__ == '__main__':
    main()

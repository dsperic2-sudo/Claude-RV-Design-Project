import sys
sys.path.insert(0, '.')
import numpy as np
import pandas as pd
from PIL import Image
from pixel_color_tracker import calibrate_image

EEG1 = '../EEG_Trace_Database/54_74_EEG1.jpg'
calib1 = calibrate_image(EEG1, [0, 30, 60, 90, 120], db_scale_top=16, db_scale_bottom=0, include_gamma=True)
img = np.array(Image.open(EEG1)).astype(float)
x0, x1 = calib1['plot_x_range']
y0, y1 = calib1['plot_y_range']
t_from_x = calib1['t_from_x']
db_from_y = calib1['db_from_y']
_t0, _t1 = t_from_x(0.0), t_from_x(1000.0)
_a = (_t1 - _t0) / 1000.0
_b = _t0
def x_from_t(t):
    return (t - _b) / _a

STRICT = 45.0
MIN_N = 2

def strict_value(band_ref, t):
    xc = int(round(x_from_t(t)))
    col = img[y0:y1, xc, :3]
    dists = np.linalg.norm(col - band_ref, axis=1)
    match_rows = np.where(dists < STRICT)[0]
    if len(match_rows) == 0:
        return None
    clusters = []
    cur = [match_rows[0]]
    for r in match_rows[1:]:
        if r - cur[-1] <= 2:
            cur.append(r)
        else:
            clusters.append(cur)
            cur = [r]
    clusters.append(cur)
    # pick the largest cluster (most confident)
    best = max(clusters, key=len)
    if len(best) < MIN_N:
        return None
    rows = np.array(best)
    dbs = db_from_y(rows + y0)
    return float(np.mean(dbs)), len(best)

def build_series(band_name, t_values):
    ref = np.array(calib1['band_colors'][band_name])
    raw = {}
    for t in t_values:
        r = strict_value(ref, t)
        if r is not None:
            raw[t] = r[0]
    # fill gaps via linear interpolation between nearest known points
    known_ts = sorted(raw.keys())
    filled = {}
    for t in t_values:
        if t in raw:
            filled[t] = raw[t]
        else:
            # find neighbors
            left = [kt for kt in known_ts if kt < t]
            right = [kt for kt in known_ts if kt > t]
            if left and right:
                lt, rt = left[-1], right[0]
                lv, rv = raw[lt], raw[rt]
                filled[t] = lv + (rv - lv) * (t - lt) / (rt - lt)
            elif left:
                filled[t] = raw[left[-1]]
            elif right:
                filled[t] = raw[right[0]]
    return filled

theta_t_values = [round(t, 2) for t in np.arange(2.5, 38.01, 0.5)]
delta_t_values = [round(t, 2) for t in np.arange(2.5, 18.51, 0.5)]

true_theta = build_series('theta', theta_t_values)
true_delta = build_series('delta', delta_t_values)

df = pd.read_csv('data/session_54_74_full_table_0p5s.csv')

print("=== THETA fix (t=2.5-38.0) ===")
for t in theta_t_values:
    old = df.loc[(df.t_s - t).abs() < 1e-6, 'theta_dB'].values
    old_v = old[0] if len(old) else None
    print(f"t={t:5.2f}  old={old_v:8.3f}  new={true_theta[t]:8.3f}  diff={true_theta[t]-old_v:+.3f}" if old_v is not None else f"t={t} old=MISSING new={true_theta[t]:.3f}")

print("\n=== DELTA fix (t=2.5-18.5) ===")
for t in delta_t_values:
    old = df.loc[(df.t_s - t).abs() < 1e-6, 'delta_dB'].values
    old_v = old[0] if len(old) else None
    print(f"t={t:5.2f}  old={old_v:8.3f}  new={true_delta[t]:8.3f}  diff={true_delta[t]-old_v:+.3f}" if old_v is not None else f"t={t} old=MISSING new={true_delta[t]:.3f}")

import json
json.dump({'theta': true_theta, 'delta': true_delta}, open('54_74_swap_fix_values.json', 'w'))
print("\nsaved 54_74_swap_fix_values.json")

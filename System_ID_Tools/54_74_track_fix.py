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
y_from_db = calib1['y_from_db']
_t0, _t1 = t_from_x(0.0), t_from_x(1000.0)
_a = (_t1 - _t0) / 1000.0
_b = _t0
def x_from_t(t):
    return (t - _b) / _a

FADE = 95.0

def track(band_name, t_start, v_start, t_end, step=0.1, window=1.2):
    ref = np.array(calib1['band_colors'][band_name])
    cur_v = v_start
    results = {}
    t = round(t_start + step, 2)
    while t <= t_end + 1e-9:
        dlo, dhi = cur_v - window, cur_v + window
        y_top = int(y_from_db(dhi))
        y_bot = int(y_from_db(dlo))
        xc = int(round(x_from_t(t)))
        col = img[y_top:y_bot, xc, :3]
        dists = np.linalg.norm(col - ref, axis=1)
        match_rows = np.where(dists < FADE)[0]
        if len(match_rows) > 0:
            dbs = db_from_y(match_rows + y_top)
            # weight toward the tightest (most color-confident) pixels
            w = 1.0 / (dists[match_rows] + 1.0)
            new_v = float(np.average(dbs, weights=w))
            cur_v = new_v
        results[round(t, 2)] = cur_v
        t = round(t + step, 2)
    return results

# theta: anchor at t=2.0 (confirmed-correct CSV value 5.551), track to t=38.0
theta_track = track('theta', 2.0, 5.551, 38.0)

# delta: anchor at t=2.0 (confirmed-correct CSV value 5.817), track to t=18.5
delta_track = track('delta', 2.0, 5.817, 18.5)

df = pd.read_csv('data/session_54_74_full_table_0p5s.csv')

print("=== THETA tracked (0.5 grid) ===")
theta_result = {}
for t in np.arange(2.5, 38.01, 0.5):
    t = round(t, 2)
    v = theta_track.get(t)
    theta_result[t] = v
    old = df.loc[(df.t_s - t).abs() < 1e-6, 'theta_dB'].values
    old_v = old[0] if len(old) else None
    print(f"t={t:5.2f}  old={old_v:8.3f}  new={v:8.3f}  diff={v-old_v:+.3f}")

print("\n=== DELTA tracked (0.5 grid) ===")
delta_result = {}
for t in np.arange(2.5, 18.51, 0.5):
    t = round(t, 2)
    v = delta_track.get(t)
    delta_result[t] = v
    old = df.loc[(df.t_s - t).abs() < 1e-6, 'delta_dB'].values
    old_v = old[0] if len(old) else None
    print(f"t={t:5.2f}  old={old_v:8.3f}  new={v:8.3f}  diff={v-old_v:+.3f}")

import json
json.dump({'theta': theta_result, 'delta': delta_result}, open('54_74_track_fix_values.json', 'w'))
print("\nsaved 54_74_track_fix_values.json")

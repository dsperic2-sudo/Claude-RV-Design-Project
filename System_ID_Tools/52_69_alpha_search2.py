import sys
sys.path.insert(0, '.')
import numpy as np
from PIL import Image
from pixel_color_tracker import calibrate_image

EEG1 = '../EEG_Trace_Database/52_69_EEG1.jpg'
calib1 = calibrate_image(EEG1, [0, 30, 60, 90, 120], db_scale_top=18, db_scale_bottom=1, include_gamma=True)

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
colors = calib1['band_colors']
alpha_ref = np.array(colors['alpha'])

FADE = 95.0

def scan(t_range, db_lo, db_hi, label):
    y_top = int(y_from_db(db_hi))
    y_bot = int(y_from_db(db_lo))
    print(f"--- {label} (db {db_lo}-{db_hi}, y {y_top}-{y_bot}) ---")
    for t in np.arange(*t_range):
        xc = int(round(x_from_t(t)))
        col = img[y_top:y_bot, xc, :3]
        dists = np.linalg.norm(col - alpha_ref, axis=1)
        match_rows = np.where(dists < FADE)[0]
        if len(match_rows) == 0:
            print(f"t={t:.2f} no match in restricted range")
            continue
        dbs = db_from_y(match_rows + y_top)
        print(f"t={t:.2f} n={len(match_rows)} db_mean={np.mean(dbs):.2f} db_range=({dbs.min():.2f},{dbs.max():.2f}) mindist={dists[match_rows].min():.1f}")

scan((6.75, 8.35, 0.1), 10.0, 12.5, "gap t=6.75-8.25")
scan((1.0, 1.85, 0.1), 5.0, 7.0, "gap t=1.0-1.75")
scan((3.0, 4.05, 0.1), 7.5, 10.0, "gap t=3.0-4.0")

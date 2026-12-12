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
# invert the linear t_from_x fit: t = a*x + b -> x = (t-b)/a
_t0, _t1 = t_from_x(0.0), t_from_x(1000.0)
_a = (_t1 - _t0) / 1000.0
_b = _t0
def x_from_t(t):
    return (t - _b) / _a
colors = calib1['band_colors']

alpha_ref = np.array(colors['alpha'])
theta_ref = np.array(colors['theta'])
beta_ref = np.array(colors['beta'])

STRICT = 45.0

for t in np.arange(0.5, 9.01, 0.25):
    xc = int(round(x_from_t(t)))
    col = img[y0:y1, xc, :3]
    dists_alpha = np.linalg.norm(col - alpha_ref, axis=1)
    dists_theta = np.linalg.norm(col - theta_ref, axis=1)
    dists_beta = np.linalg.norm(col - beta_ref, axis=1)
    match_rows = np.where(dists_alpha < STRICT)[0]
    if len(match_rows) == 0:
        print(f"t={t:.2f} NO strict alpha match")
        continue
    # cluster rows (contiguous)
    clusters = []
    cur = [match_rows[0]]
    for r in match_rows[1:]:
        if r - cur[-1] <= 2:
            cur.append(r)
        else:
            clusters.append(cur)
            cur = [r]
    clusters.append(cur)
    parts = []
    for c in clusters:
        rows = np.array(c)
        dbs = db_from_y(rows + y0)
        n = len(rows)
        meandb = np.mean(dbs)
        parts.append(f"n={n} db={meandb:.2f}")
    print(f"t={t:.2f} clusters: " + " | ".join(parts))

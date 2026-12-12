#!/usr/bin/env python3
"""85_94 calm_relative: full recalibration from a new, cleaner source
(85_94.png, a direct crop of just the calm chart) after the user found the
original extraction (from 85_94.jpg, the full phone screenshot) was
completely wrong-scaled -- confirmed: old range was ~-2.0 to +1.7 (matching
no other session in the dataset), new range is ~-0.9 to +0.65 (consistent
with typical sessions). Calibrated fresh via direct pixel inspection of the
new image: two gridlines at y=101 (+1 boundary) and y=137 (0 boundary),
ticks from label-text centers (same reason as before -- bird icons blanket
the tick-mark row), plot_y_range=(65,175) keeping clear of both the header
text above and the bird-icon row below."""
import json
import sys
sys.path.insert(0, '.')
import numpy as np
from calm_trace_tracker import extract_calm_trace
from PIL import Image

PATH = "../EEG_Trace_Database/SysID_DataSet/85_94.png"
GRID_END = 900.0


def calibrate():
    img = Image.open(PATH).convert('RGB')
    arr = np.array(img).astype(int)
    ticks_x = np.array([40.5, 95.5, 151.5, 207.0, 263.0, 319.0, 375.0])
    tick_t = np.array([120, 240, 360, 480, 600, 720, 840], dtype=float)
    A = np.vstack([ticks_x, np.ones_like(ticks_x)]).T
    (a, b), *_ = np.linalg.lstsq(A, tick_t, rcond=None)

    def t_from_x(x):
        return a * x + b

    y_plus1, y_zero = 101, 137

    def score_from_y(y):
        return (y_zero - y) / (y_zero - y_plus1)

    row = arr[y_zero].astype(int)
    r, g, bl = row[:, 0], row[:, 1], row[:, 2]
    mask = (r > 60) & (g > 60) & (bl > 60) & (np.abs(r - g) < 25) & (np.abs(g - bl) < 25)
    xs = np.where(mask)[0]
    plot_x_range = (int(xs.min()), int(xs.max()))

    return dict(arr=arr, score_from_y=score_from_y, t_from_x=t_from_x,
                plot_x_range=plot_x_range, plot_y_range=(65, 175),
                lines_y=[101, 137], ticks_x=list(ticks_x))


def resample_canonical(trace, dt=0.5, t_max=GRID_END):
    if len(trace) < 2:
        return {}
    trace_sorted = sorted(trace, key=lambda p: p[0])
    ts = np.array([p[0] for p in trace_sorted], dtype=float)
    vs = np.array([p[1] for p in trace_sorted], dtype=float)
    ts_unique, idx = np.unique(ts, return_index=True)
    vs_unique = vs[idx]
    grid = np.arange(dt, t_max + 1e-9, dt)
    valid = (grid >= ts_unique[0]) & (grid <= ts_unique[-1])
    out = {}
    if valid.sum() > 0:
        vals = np.interp(grid[valid], ts_unique, vs_unique)
        for t, v in zip(grid[valid], vals):
            out[str(round(float(t), 1))] = round(float(v), 3)
    return out


def main():
    calib = calibrate()
    raw = extract_calm_trace(calib)
    calm = resample_canonical(raw)
    ts = sorted(float(k) for k in calm)
    print(f"calm: {len(calm)} pts, t=[{ts[0]},{ts[-1]}], "
          f"value range=[{min(calm.values()):.3f},{max(calm.values()):.3f}]")
    with open('data/session_85_94_calm_relative_0p5s.json', 'w') as f:
        json.dump(calm, f)


if __name__ == "__main__":
    main()

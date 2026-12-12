#!/usr/bin/env python3
"""84_44 calm_relative: quantize the two flat plateaus and the tail, and
de-stairstep the down-transition (raw extraction has embedded flat "holds"
mid-transition -- a pixel-resolution artifact, not in the source screenshot,
which shows one smooth decline). Up-transition is already smooth, left as-is."""
import sys, json
sys.path.insert(0, '.')
from calm_trace_tracker import calibrate_calm_trace, extract_calm_trace
import numpy as np

TOP_LEVEL, MID_LEVEL, TAIL_LEVEL = 0.500198, -0.754386, -0.061234
TOP_END, TRANS_DOWN_END, MID_END, TRANS_UP_END = 112.9, 129.0, 171.13, 176.0
GRID_END = 180.0

calib = calibrate_calm_trace('../EEG_Trace_Database/SysID_DataSet/84_44.jpg', [60,90,120,150,180])
raw = extract_calm_trace(calib)
ts = np.array([p[0] for p in raw]); vs = np.array([p[1] for p in raw])
t_start = ts.min()

# down-transition: keep only strictly-decreasing raw points (drops the
# embedded flat "stair" holds), then interpolate through the gaps
mask = (ts > TOP_END) & (ts < TRANS_DOWN_END)
tt, vv = ts[mask], vs[mask]
keep_t, keep_v = [TOP_END], [TOP_LEVEL]
for t, v in zip(tt, vv):
    if v < keep_v[-1]:
        keep_t.append(t); keep_v.append(v)
keep_t.append(TRANS_DOWN_END); keep_v.append(MID_LEVEL)

grid = np.arange(round(t_start * 2) / 2 + 0.5, GRID_END + 1e-9, 0.5)
out = {}
for t in grid:
    if t <= TOP_END:
        v = TOP_LEVEL
    elif t < TRANS_DOWN_END:
        v = float(np.interp(t, keep_t, keep_v))
    elif t <= MID_END:
        v = MID_LEVEL
    elif t < TRANS_UP_END:
        v = float(np.interp(t, tt2 := ts[(ts >= MID_END) & (ts <= TRANS_UP_END)],
                             vv2 := vs[(ts >= MID_END) & (ts <= TRANS_UP_END)]))
    else:
        v = TAIL_LEVEL
    out[str(round(float(t), 1))] = round(v, 6)

with open('data/session_84_44_calm_relative_0p5s.json', 'w') as f:
    json.dump(out, f)
print(f"saved {len(out)} points, t=[{grid[0]},{grid[-1]}]")

#!/usr/bin/env python3
"""69_98 calm_relative: quantize the flat plateau to one level.
Real boundaries (verified against source, not the rough estimate): flat run is
t=126.0-261.5s (before that is a real dip/bump, not flat; rise starts ~262s).
Level = median of that window, -0.6836734693877551 (also the modal exact value,
96/272 raw points already sit exactly there)."""
import json
import numpy as np

SRC = 'data/session_69_98_calm_relative_0p5s.json'
DST = 'data/session_69_98_calm_relative_0p5s_FIXED.json'
START, END, LEVEL = 126.0, 261.5, -0.6836734693877551

with open(SRC) as f:
    calm = json.load(f)
keys_sorted = sorted(calm.keys(), key=lambda k: float(k))
ts = np.array([float(k) for k in keys_sorted])
vs = np.array([calm[k] for k in keys_sorted])
in_window = (ts >= START) & (ts <= END)
out_vs = vs.copy()
out_vs[in_window] = LEVEL

fixed = dict(calm)
n = 0
for k, o, v in zip(keys_sorted, vs, out_vs):
    if v != o:
        fixed[k] = float(v)
        n += 1
print(f"{n} points quantized to {LEVEL}")

with open(DST, 'w') as f:
    json.dump(fixed, f)
print(f"saved {DST}")

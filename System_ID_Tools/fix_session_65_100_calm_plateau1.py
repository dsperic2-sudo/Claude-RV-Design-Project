#!/usr/bin/env python3
"""
Fix for session 65_100 calm_relative: the first plateau (t~58-237.5s, before
the real transition down into the second plateau) renders with four small
glitch notches in the digitized/resampled data -- NOT present in the source
screenshot itself (65_100.jpg's trace is visibly clean and flat there; user
confirmed the problem is in the extracted/rendered data, not the source).

Root cause, confirmed via raw (non-resampled) per-column extraction
(calm_trace_tracker.extract_calm_trace, before any 0.5s-grid interpolation):
four single-column anomalies sit in an otherwise near-perfectly flat run
(background noise ~0.0002, i.e. sub-pixel):
  t=132.08s -> -0.428571  (exact repeated artifact value)
  t=173.25s -> -0.428571  (same exact value)
  t=214.42s -> -0.428571  (same exact value)
  t=235.00s -> -0.408163  (opposite-direction artifact, right before the
                           real transition ramp begins ~238.5s)
Each is a single isolated raw column, not a trend -- confirmed not part of
the real signal by checking neighboring raw columns on both sides, which
sit tightly at the flat baseline. When resampled onto the canonical 0.5s
grid, each isolated raw point's neighbors get linearly interpolated toward
it, producing the small V-shaped notches visible in the rendered plot
(session's calm_relative as merged into the workbook).

The real transition into the second plateau starts ~t=238.5s (canonical
grid values depart smoothly and monotonically from there: -0.4188 at
238.0 -> -0.4227 at 238.5 -> ... -> -0.77 by t=250) -- confirmed via a
direct pixel-row scan of the source image (the trace's pixel row is
constant through x=214, i.e. t=239s, and only starts shifting at x=215,
t=240s). t=235's glitch sits just before this real ramp and must not be
confused with it.

Per explicit user instruction: no filtering, no tolerance check, no
per-glitch localization -- just a quantizer. Find the flat level from the
segment prior to the first glitch (t=58-132s, 66 raw points, median
-0.4184543757492077, tightly clustered -- 39/66 round to -0.4185, 27/66 to
-0.4184) and hard-set the ENTIRE first-plateau window [58.0, 237.5] on the
canonical grid to that one value, unconditionally. t=238.0 onward (the real
transition) is left completely untouched.
"""
import json
import numpy as np

SRC = 'data/session_65_100_calm_relative_0p5s.json'
DST = 'data/session_65_100_calm_relative_0p5s_FIXED.json'

PLATEAU1_START = 58.0
PLATEAU1_END = 237.5
PLATEAU1_LEVEL = -0.4184543757492077


def main():
    with open(SRC) as f:
        calm = json.load(f)
    keys_sorted = sorted(calm.keys(), key=lambda k: float(k))
    ts = np.array([float(k) for k in keys_sorted])
    vs = np.array([calm[k] for k in keys_sorted])

    in_window = (ts >= PLATEAU1_START) & (ts <= PLATEAU1_END)
    print(f"plateau 1 window t=[{PLATEAU1_START},{PLATEAU1_END}]: "
          f"{in_window.sum()} points -> quantized to {PLATEAU1_LEVEL}")

    out_vs = vs.copy()
    out_vs[in_window] = PLATEAU1_LEVEL

    fixed = dict(calm)
    n_written = 0
    for k, orig_v, new_v in zip(keys_sorted, vs, out_vs):
        if new_v != orig_v:
            fixed[k] = float(new_v)
            n_written += 1
    print(f"{n_written} values actually overwritten (rest untouched, bit-for-bit)")

    assert set(fixed.keys()) == set(calm.keys()), "key set changed -- grid misalignment bug"

    for k, orig_v in calm.items():
        t = float(k)
        if not (PLATEAU1_START <= t <= PLATEAU1_END):
            assert fixed[k] == orig_v, f"unexpected change outside plateau-1 window at t={t}"

    with open(DST, 'w') as f:
        json.dump(fixed, f)
    print(f"saved {DST} ({len(fixed)} points, same grid as {SRC})")


if __name__ == "__main__":
    main()

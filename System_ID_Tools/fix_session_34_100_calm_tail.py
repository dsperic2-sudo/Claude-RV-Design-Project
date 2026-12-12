#!/usr/bin/env python3
"""
Fix for session 34_100 calm_relative: the source screenshot (34_100.jpg) is
visibly dead flat from ~1:10 to the session end at 3:00 (confirmed by direct
native-resolution pixel-row inspection: the trace's pixel row is constant
across the entire chart width right up to the plot's edge at t=180s -- see
34_100_tail_zoom.png), but the digitized/resampled data had three distinct
artifacts after t=90s (1:30):

  1. t=113.14s -> -0.403509  (single isolated raw column, exact artifact value)
  2. t=125.59s -> -0.403509  (same exact value, also a single isolated column)
  3. t~172.4-179.5s -> sustained shift to a new constant -0.385965, starting
     right at the plot's right-edge boundary (plot_x_range ends at x=566,
     the shift begins ~x=507-520) -- an edge-of-image tracking effect, not a
     real signal transition. Confirmed via direct crop inspection that the
     source trace has zero visible bend/step anywhere in this region.

Both spike glitches read the identical erroneous value, and the tail shift
holds at a single new constant rather than trending -- none of these are
real signal, all three are digitization artifacts.

Per explicit user instruction ("quantize the trace to all points after the
1:30 minute mark that deviate from the trace... we already know the correct
answer, it's a flat horizontal trace"): no filtering, no per-artifact
localization -- the ENTIRE window from t=90.0s (1:30) through the end of the
canonical grid (t=179.5s) is hard-set to the one flat baseline value,
unconditionally. That baseline was computed as the median of the raw
(non-resampled) per-column extraction over [90,172)s -- 164 points, 143 of
which already round to -0.39483 at 5 decimals, median -0.3948295686361789.
Nothing before t=90.0s is touched.
"""
import json
import numpy as np

SRC = 'data/session_34_100_calm_relative_0p5s.json'
DST = 'data/session_34_100_calm_relative_0p5s_FIXED.json'

TAIL_START = 90.0
TAIL_LEVEL = -0.3948295686361789


def main():
    with open(SRC) as f:
        calm = json.load(f)
    keys_sorted = sorted(calm.keys(), key=lambda k: float(k))
    ts = np.array([float(k) for k in keys_sorted])
    vs = np.array([calm[k] for k in keys_sorted])

    tail_end = ts.max()
    in_window = ts >= TAIL_START
    print(f"tail window t=[{TAIL_START},{tail_end}]: "
          f"{in_window.sum()} points -> quantized to {TAIL_LEVEL}")

    out_vs = vs.copy()
    out_vs[in_window] = TAIL_LEVEL

    fixed = dict(calm)
    n_written = 0
    for k, orig_v, new_v in zip(keys_sorted, vs, out_vs):
        if new_v != orig_v:
            fixed[k] = float(new_v)
            n_written += 1
    print(f"{n_written} values actually overwritten (rest untouched, bit-for-bit)")

    assert set(fixed.keys()) == set(calm.keys()), "key set changed -- grid misalignment bug"

    for k, orig_v in calm.items():
        if float(k) < TAIL_START:
            assert fixed[k] == orig_v, f"unexpected change before t={TAIL_START} at t={k}"

    with open(DST, 'w') as f:
        json.dump(fixed, f)
    print(f"saved {DST} ({len(fixed)} points, same grid as {SRC})")


if __name__ == "__main__":
    main()

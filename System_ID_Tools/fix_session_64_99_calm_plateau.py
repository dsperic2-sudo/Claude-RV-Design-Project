#!/usr/bin/env python3
"""
Fix for session 64_99 calm_relative: the first plateau body has a systematic
~0.0096-unit anti-aliasing/rendering-derived jitter from the pixel digitizer
(digitized values oscillate back and forth between -0.7959 and -0.7864
rather than sitting flat). Confirmed NOT bird-reward-marker overlap (icons
are in a separate row, no overlap with the trace) and NOT part of a real
signal transition (see boundary analysis below).

CROSS-CHECK AGAINST SOURCE (2026-08-08), prompted by user request to verify
via computer vision against the source screenshot before trusting the fix.
A fresh, independent extract_calm_trace() run directly on 64_99.jpg (the
calm-score screenshot, not the EEG chart) shows the "flat region" the user
flagged is actually THREE separate plateaus at three distinct values, not
one -- confirmed by both an exact-identical-consecutive-value scan of the
digitized data AND direct zoomed crop inspection of the source image:

  A: t=169.0-397.5s  -> -0.7959183673469388  (jaggy in the digitized data,
                                               THIS is what needs cleaning)
  [ambiguous kink/transition zone, t=398-413.5s -- see below, NOT touched]
  B: t=414.0-607.0s  -> -0.8571428571428571 (= -6/7, already EXACTLY
                         constant across 387 consecutive points -- no glitch)
  [genuine ramp, t=607.5-611.5s -- NOT touched]
  C: t=612.0-777.0s  -> -0.8979591836734694 (already EXACTLY constant
                         across 331 consecutive points -- no glitch)

A first version of this fix (window+tolerance auto-detector, win_s=8.0,
tol=0.025) was too loose: an 8s window straddling the ~0.041-unit step at
t~608-612 stayed under the 0.05 flatness threshold, so B and C were
incorrectly merged into one run and snapped to a single blended median --
silently overwriting the genuinely sloped transition ramp at t=607.5-610.5s
(real data) with a flat extension of plateau B's value, and corrupting part
of plateau C's already-perfect data. A second, tighter version (win_s=4.0,
tol=0.01) correctly separated A/B/C but still incorrectly snapped 3 points
at t=607.5-608.5 (the very start of the B->C ramp) because their values
happened to fall within tol of plateau B's median purely by coincidence of
the ramp's shallow initial slope. A monotonic-run guard was tried to
auto-reject ramp points, but plateau A's own jitter contains comparably
long same-direction runs by chance (verified programmatically), so no
generic tolerance/window/monotonicity heuristic reliably separates "real
jitter" from "real shallow ramp" in this dataset.

Direct zoomed-crop inspection of 64_99.jpg at t=395-416s (see
64_99_wobble_395_416_zoom.png) shows the trace arriving flat from the left,
a small local "kink" thickening right where the slope changes, then a clean
monotonic ramp down into plateau B -- i.e. the wobble in the digitized data
at t=398-413.5s plausibly reflects a real (if visually small) feature at
the start of the transition, not digitizer noise. Per project data
discipline (never fabricate/alter data without clear evidence, mark
uncertain regions as such rather than silently "fixing" them), this
ambiguous zone is deliberately left completely untouched -- only the
unambiguous flat body of plateau A (t=169.0-397.5s, confirmed flat by both
the exact-repeat scan and back-and-forth (non-monotonic) jitter pattern) is
cleaned. B and C are already perfect and are not touched at all.

Method for the plateau-A body (updated per user instruction 2026-08-08 --
"just use a quantizer... determine level and quantize to it... no filter"):
no tolerance check, no filter. Determine the flat level once -- the mode of
the plateau-A window (303/458 points already sit exactly there, matching
both the median and every confirmed exact-repeat sub-run in the window) --
and quantize every single point in [169.0, 397.5] to that one level,
unconditionally. Everything outside the window keeps its original value
bit-for-bit.
"""
import json
import numpy as np

SRC = 'data/session_64_99_calm_relative_0p5s.json'
DST = 'data/session_64_99_calm_relative_0p5s_FIXED.json'

PLATEAU_A_START = 169.0
PLATEAU_A_END = 397.5

# Quantization level: determined empirically as the mode of the plateau-A
# window (303 of 458 points already sit exactly here, and it also matches
# the median and the value of every confirmed exact-repeat sub-run within
# the window -- see module docstring). Hardcoded, not recomputed per-run,
# so the level is traceable to this one verified number rather than
# silently drifting if the source data changes.
PLATEAU_A_LEVEL = -0.7959183673469388


def main():
    with open(SRC) as f:
        calm = json.load(f)
    keys_sorted = sorted(calm.keys(), key=lambda k: float(k))
    ts = np.array([float(k) for k in keys_sorted])
    vs = np.array([calm[k] for k in keys_sorted])

    in_window = (ts >= PLATEAU_A_START) & (ts <= PLATEAU_A_END)
    print(f"plateau A window t=[{PLATEAU_A_START},{PLATEAU_A_END}]: "
          f"{in_window.sum()} points -> quantized to {PLATEAU_A_LEVEL}")

    # Pure quantizer, per user instruction: no tolerance check, no filter --
    # every point in the window is set to the determined flat level.
    out_vs = vs.copy()
    out_vs[in_window] = PLATEAU_A_LEVEL
    n_snapped = int(in_window.sum())

    fixed = dict(calm)
    n_written = 0
    for k, orig_v, new_v in zip(keys_sorted, vs, out_vs):
        if new_v != orig_v:
            fixed[k] = float(new_v)
            n_written += 1
    print(f"{n_written} values actually overwritten (rest untouched, bit-for-bit)")

    assert set(fixed.keys()) == set(calm.keys()), "key set changed -- grid misalignment bug"

    # sanity: nothing outside [PLATEAU_A_START, PLATEAU_A_END] should ever change
    for k, orig_v in calm.items():
        t = float(k)
        if not (PLATEAU_A_START <= t <= PLATEAU_A_END):
            assert fixed[k] == orig_v, f"unexpected change outside plateau-A window at t={t}"

    with open(DST, 'w') as f:
        json.dump(fixed, f)
    print(f"saved {DST} ({len(fixed)} points, same grid as {SRC})")


if __name__ == "__main__":
    main()

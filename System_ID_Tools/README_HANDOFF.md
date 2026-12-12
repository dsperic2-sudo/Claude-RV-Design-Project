# Handoff: how the July 28 signal data (SystemID_Signals_2026-07-28_v2.xlsx) was built

## Method
NOT automated pixel extraction. An automated attempt (gridline detection via
brightness/saturation, curve-color classification via hue clustering) was tried
first and abandoned — see "Why automation failed" below. The data in the xlsx
is **manual visual digitization**: reading the visible axis labels on each
screenshot (dB gridline values, time-axis tick labels) and hand-picking
`(t_seconds, value_dB)` anchor points at visually distinct features (peaks,
troughs, gridline crossings), denser through the 0-40s calibration window than
through the rest of the session. Precision is ~1dB; treat absolute values as
approximate, relative shape/timing as the more reliable signal.

## Why automation failed (worth fixing properly this time)
1. Delta (teal-green) and theta (cyan) line colors are too close in hue to
   separate reliably via color thresholding on these compressed screenshots.
2. Horizontal gridlines get erased from row-wise brightness/saturation
   detection wherever any curve crosses them — which is most of the plot area
   once curves get dense, so gridline-row detection only works reliably in the
   sparse top portion of each chart.
   A smarter approach next time: sample the 4 legend-dot swatch colors
   per-image (not assumed globally — colors drift slightly between
   screenshots/JPEG compression) for nearest-color classification instead of
   hue-only thresholding, and derive y-axis calibration from the text *labels'
   pixel positions* (via OCR or careful cropping) rather than from gridline
   detection, since the label text sits in a curve-free margin.

## Data structure
Per session: four Python lists of `(t, value_dB)` tuples — one each for
delta, theta, alpha, beta — plus a `calm` list of `(t, value_relative)` for
the displayed trace (arbitrary relative scale, NOT the app's native units:
roughly -2=deep Calm, 0=Neutral centerline, +2=high Active; negative=calm is
the sign convention used throughout). See `sessions_batch3.py` and
`new_sessions.py` for the exact format used for real examples.

These sparse anchor points get linearly interpolated onto a uniform dt=2.5s
grid via `interp()` (in `run_sysid.py`) or `interp_range()` (in
`interp_range.py` — use this one for series like `calm` that don't start at
t=0, since `interp()` incorrectly extrapolates backward to t=0 otherwise;
this was a real bug caught mid-session, see the calm_relative column fix).

`build_full_signal_file.py` takes the per-session dicts and writes the final
multi-sheet xlsx (one sheet per session + README sheet), styled with Arial
font via openpyxl. This part IS directly reusable — drop in new sessions'
data dicts following the same pattern and re-run it.

## What is NOT automated / what you need to do for sessions 44-50
There is no script that takes a screenshot file path and outputs digitized
points. Each session's anchor-point lists were produced by looking at the
image and reading values off it. For 44-50, either:
(a) repeat the same manual process (view each screenshot, transcribe visible
    gridline/tick labels, pick anchor points at inflections), or
(b) build real automated extraction now, informed by the two specific
    failure modes above — per-image swatch-color sampling + OCR'd axis
    labels would likely work where the naive hue/gridline approach didn't.
    Worth doing properly if 44-50 is not the last batch.

## EEG1 + EEG2 (calibration + tail) combination
No formal alignment/stitching algorithm. Each screenshot was calibrated
independently to its own visible axis labels (Muse rescales the y-axis per
view, so EEG1 and EEG2 often cover different dB ranges), digitized
separately over its own time range, then the two point-lists were
concatenated in time order into one continuous per-session sequence. The
overlap between EEG1's tail and EEG2's head was used only as a visual sanity
check that the two independent readings roughly agreed — not as a
mathematical cross-correlation alignment.

## Other fields in the xlsx (not from the EEG charts)
`badge_pct` and the dwell breakdown (`dwell_active_s`, `dwell_neutral_s`,
`dwell_calm_s`) were read directly from the text/UI overlay on the trace
screenshot (the "Mind Session" summary card), not derived from the curve.
The badge formula `floor(100 * calm_s / (active_s+neutral_s+calm_s))` was
validated exactly against every session digitized this way (13/13 so far) —
useful as a sanity check on new sessions' dwell readings.

Gamma was deliberately excluded throughout (confirmed by the user as not
material to this analysis, and not shown in most Muse chart crops anyway).

## Files included in this handoff
- `run_sysid.py` — `interp()`, `build_samples()`, session data for the
  original 7 (37-43/46), and the `RenderTracker` simulation harness.
- `interp_range.py` — the corrected interpolator for series with a non-zero
  start time (use for calm(t)).
- `sessions_batch3.py` — data + digitization for sessions 23_85, 27_97, 33_100.
- `new_sessions.py` — data for 17_44, 5_Dolphin, 15_94 (no-calibration
  sessions, provisional-baseline only).
- `beta_data.py` — digitized beta(t) for all sessions collected so far.
- `build_full_signal_file.py` — builds the final multi-sheet xlsx.
- `muse_state_machine.py` — the actual system model (Calibrator, EMA,
  RenderTracker, RewardQualifier, zone classifier, run_session()) that all
  of this data was tested against.

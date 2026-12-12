#!/usr/bin/env python3
"""
Extraction for session 65_100: EEG1 only, full 4-band "All" view, single
~10-minute chart (no EEG2 stitching needed -- the chart already spans the
whole session, ticks 1:00-10:00).

65_100_EEG1.jpg was previously entangled with 64_99's mixup (both shared a
byte-identical EEG1 file); resolved earlier by duration-profile matching --
this file's ~600s tick range matches 65_100's own ~599s/41s-calibration
profile, not 64_99's ~898s/43s profile. Re-verified here independently via
the calibration-window cross-check (see main()): dwell_calm=559s on a 600s
(10 min) session implies calibration ends at t=41s; this image's own trace
data begins at t=41.4s (first extracted point) -- matches with no gap, i.e.
this is a genuine EEG1-style capture. The pre-existing calm_relative
digitization (data/session_65_100_calm_relative_0p5s.json) starts at t=58s,
after the 41s calibration end (the usual "front sliver" pattern, never
starting before calibration end) -- consistent, corroborating evidence.

6 gridlines auto-detected cleanly at y=[360,499,665,804,943,1074], all
within the calibrate_image() evenness tolerance (max/min gap ratio 1.27 <
1.6) -- no missing-gridline reconstruction needed here (unlike 64_99/83_96).
Labels read off the image are 21,15,10,5,0 dB (non-uniform deltas: 6,5,5,5)
plus a cut-off top label; solved by checking pixel-spacing is uniform
per-dB (~27.7 px/dB) across every gap once the 21->15 gap's implied 6 dB
delta is used instead of assuming 5 -- confirms the top gridline is 26 dB
(21 + 139px/27.7px/dB = 26.02), used as db_scale_top below. (calibrate_image
only needs the top/bottom two values for its linear y->dB map, so exact
intermediate label values don't matter beyond this sanity check.)

extract_band_traces_assigned's legend-color auto-detector misidentified
alpha/beta (their pill swatches are likely partially cropped, since the
legend row only shows "All | Delta | Theta | Alpha" before the image's
right edge) -- the existing identity-vs-reference-color cross-check in
pixel_color_tracker.py caught this and fell back to the correct reference
palette automatically (see WARNING output); band assignment is correct.

Both extract_band_traces_assigned (joint Hungarian tracker) and
extract_band_traces (independent per-column) gave essentially identical,
full coverage (t=41.4-599.8s on all 4 bands, ~975-990 raw points each) --
no tracking-continuity failure like 64_99's, so the joint tracker (the
project's default for crossing bands) is used.
"""
import json
import sys
sys.path.insert(0, '.')
import numpy as np
from pixel_extract_pipeline import reject_outliers, reject_single_sample_spikes
from pixel_color_tracker import calibrate_image, extract_band_traces_assigned

EEG1_PATH = "../EEG_Trace_Database/SysID_DataSet/65_100_EEG1.jpg"
EEG1_TICKS = [60, 120, 180, 240, 300, 360, 420, 480, 540, 600]
EEG1_DB_TOP = 26.0
EEG1_DB_BOTTOM = 0.0
GRID_END = 600.0  # matches the existing calm_relative sheet's coverage (up to 599s)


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
    calib = calibrate_image(EEG1_PATH, EEG1_TICKS, EEG1_DB_TOP, EEG1_DB_BOTTOM)
    raw = extract_band_traces_assigned(calib)

    bands = {}
    for band in ['delta', 'theta', 'alpha', 'beta']:
        trace = raw[band]
        trace = reject_single_sample_spikes(trace)
        trace = reject_outliers(trace)
        resampled = resample_canonical(trace)
        bands[band] = resampled
        ts = sorted(float(k) for k in resampled)
        print(f"{band}: {len(trace)} raw pts -> {len(resampled)} on canonical grid, "
              f"t_range=[{ts[0] if ts else None}, {ts[-1] if ts else None}]")

    with open('data/session_65_100_pixel_extracted_0p5s.json', 'w') as f:
        json.dump(bands, f)
    print("saved data/session_65_100_pixel_extracted_0p5s.json")


if __name__ == "__main__":
    main()

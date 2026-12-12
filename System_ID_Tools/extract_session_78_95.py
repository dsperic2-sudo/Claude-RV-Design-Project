#!/usr/bin/env python3
"""
Extraction for session 78_95: EEG1 only (no EEG2), 5-minute session, badge 95.
Follows the same established pipeline as prior EEG1-only sessions (77_90,
79_98, 81_98): calibrate_image + extract_band_traces_assigned for the bands,
calibrate_calm_trace + extract_calm_trace for the calm trace.

Both are resampled onto the project's CANONICAL 0.5s grid (0.5, 1.0, 1.5, ...)
rather than a grid anchored to this image's own raw calibrated t_start (which
is not itself a round number, since the plot area's left edge sits before the
first tick) -- matching the key convention every other session's saved JSON
already uses (see e.g. data/session_77_90_pixel_extracted_0p5s.json). Grid
points outside the source trace's own covered range are left absent rather
than extrapolated, per this project's data-discipline rule against
fabricating missing values.
"""
import json
import sys
import numpy as np
sys.path.insert(0, '.')
from pixel_extract_pipeline import reject_outliers, reject_single_sample_spikes
from pixel_color_tracker import calibrate_image, extract_band_traces_assigned
from calm_trace_tracker import calibrate_calm_trace, extract_calm_trace

EEG1_PATH = "../EEG_Trace_Database/SysID_DataSet/78_95_EEG1.jpg"
CALM_PATH = "../EEG_Trace_Database/SysID_DataSet/78_95.jpg"

# EEG1: 6 gridlines (2..26 dB, uneven label steps but evenly spaced pixels,
# confirmed via find_horizontal_gridlines), 8 x-ticks every 30s from 30-240s.
EEG1_TICKS = [30, 60, 90, 120, 150, 180, 210, 240]
EEG1_DB_TOP = 26.0
EEG1_DB_BOTTOM = 2.0

# Calm trace: 9 x-ticks every 30s from 60-300s (labels at 60,120,180,240,300).
CALM_TICKS = [60, 90, 120, 150, 180, 210, 240, 270, 300]

GRID_END = 300.0  # session is labeled "5 mins" = 300s


def resample_canonical(trace, dt=0.5, t_max=GRID_END):
    """Interpolate (t, v) points onto the canonical dt-grid, bounded strictly
    to the source trace's own covered time range (no extrapolation)."""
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

    calm_calib = calibrate_calm_trace(CALM_PATH, CALM_TICKS)
    calm_trace = extract_calm_trace(calm_calib)
    calm_dict = resample_canonical(calm_trace)
    ts = sorted(float(k) for k in calm_dict)
    print(f"calm: {len(calm_trace)} raw pts -> {len(calm_dict)} on canonical grid, "
          f"t_range=[{ts[0] if ts else None}, {ts[-1] if ts else None}]")

    with open('data/session_78_95_pixel_extracted_0p5s.json', 'w') as f:
        json.dump(bands, f)
    with open('data/session_78_95_calm_relative_0p5s.json', 'w') as f:
        json.dump(calm_dict, f)
    print("saved data/session_78_95_pixel_extracted_0p5s.json and data/session_78_95_calm_relative_0p5s.json")


if __name__ == "__main__":
    main()

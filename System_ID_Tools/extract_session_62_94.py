#!/usr/bin/env python3
"""
Extraction for session 62_94: EEG1 only (per user instruction -- EEG2 is a
partial crop we don't need; the resulting gap at the end of the ~898.5s
session, beyond wherever EEG1's chart ends, is accepted, not filled).
calm_relative/badge_pct/dwell are REUSED from the already-digitized xlsx
sheet (calm-only tier), not re-extracted.

Full 4-band "Todos" view, joint Hungarian-algorithm assignment (bands cross
significantly, especially delta/theta in the lower cluster) via the same
extract_band_traces_assigned pipeline used for the original 25-session batch.
6 gridlines (24,19,13,8,2,-3 dB, confirmed evenly pixel-spaced), 7 x-ticks
1:1 with the visible 2:00-14:00 labels.
"""
import json
import sys
sys.path.insert(0, '.')
import numpy as np
from pixel_extract_pipeline import reject_outliers, reject_single_sample_spikes
from pixel_color_tracker import calibrate_image, extract_band_traces_assigned

EEG1_PATH = "../EEG_Trace_Database/SysID_DataSet/62_94_EEG1.jpg"
EEG1_TICKS = [120, 240, 360, 480, 600, 720, 840]
EEG1_DB_TOP = 24.0
EEG1_DB_BOTTOM = -3.0
GRID_END = 900.0  # matches the existing calm_relative sheet's coverage (up to 898.5s)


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

    with open('data/session_62_94_pixel_extracted_0p5s.json', 'w') as f:
        json.dump(bands, f)
    print("saved data/session_62_94_pixel_extracted_0p5s.json")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""69_98: EEG1 only, single chart t=0-242.4s (of a 300s session), calm reused from calm-only tier."""
import json
import sys
sys.path.insert(0, '.')
import numpy as np
from pixel_extract_pipeline import reject_outliers, reject_single_sample_spikes
from pixel_color_tracker import calibrate_image, extract_band_traces_assigned

EEG1_PATH = "../EEG_Trace_Database/SysID_DataSet/69_98_EEG1.jpg"
EEG1_TICKS = [0, 30, 60, 90, 120, 150, 180, 210, 240]
EEG1_DB_TOP = 27.0
EEG1_DB_BOTTOM = 2.0
GRID_END = 300.0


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
        print(f"{band}: {len(resampled)} pts, t_range=[{ts[0]},{ts[-1]}]")
    with open('data/session_69_98_pixel_extracted_0p5s.json', 'w') as f:
        json.dump(bands, f)
    print("saved data/session_69_98_pixel_extracted_0p5s.json")


if __name__ == "__main__":
    main()

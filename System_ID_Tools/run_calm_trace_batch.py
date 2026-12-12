#!/usr/bin/env python3
"""Reusable calm-trace runner for any session (used by the SysID_DataSet batch)."""
import json
import sys
import numpy as np
from calm_trace_tracker import calibrate_calm_trace, extract_calm_trace, resample_uniform


def despike_calm_trace(trace, window_s=6.0, max_dev=0.3):
    """
    Remove brief 1-2 point outliers from the raw extracted trace before
    resampling. Confirmed source on session 38_94: bird-reward icons drawn
    near the bottom of the scan area include small near-pure-white
    highlight pixels that occasionally pass the same strict curve-color
    filter used to find the real (also white) curve, producing sharp
    isolated dips unrelated to the actual signal. Same style of fix as
    reject_outliers in pixel_extract_pipeline.py: a local-median check
    catches these because a real signal excursion persists across many
    points, while a spurious icon-pixel match is essentially a single
    column wide.
    """
    if len(trace) < 5:
        return trace
    trace_sorted = sorted(trace, key=lambda p: p[0])
    ts = np.array([p[0] for p in trace_sorted])
    vs = np.array([p[1] for p in trace_sorted])
    keep = np.ones(len(ts), dtype=bool)
    for i in range(len(ts)):
        neighborhood = (ts >= ts[i] - window_s) & (ts <= ts[i] + window_s)
        neighborhood[i] = False
        if neighborhood.sum() < 3:
            continue
        local_median = np.median(vs[neighborhood])
        if abs(vs[i] - local_median) > max_dev:
            keep[i] = False
    return list(zip(ts[keep].tolist(), vs[keep].tolist()))


def run_calm_trace(img_path, tick_time_values, out_json_path, total_duration=180.0):
    calib = calibrate_calm_trace(img_path, tick_time_values)
    print("lines_y:", calib['lines_y'])
    print("ticks_x:", calib['ticks_x'])
    raw_trace = extract_calm_trace(calib)
    print(f"Raw trace: {len(raw_trace)} points, t={raw_trace[0][0]:.1f} to {raw_trace[-1][0]:.1f}")
    raw_trace = despike_calm_trace(raw_trace)
    print(f"After despike: {len(raw_trace)} points")
    grid = resample_uniform(raw_trace, 0, total_duration, 0.5)
    print(f"Resampled: {len(grid)} points at 0.5s")
    with open(out_json_path, 'w') as f:
        json.dump({str(t): v for t, v in sorted(grid.items())}, f, indent=2)
    print(f"Saved: {out_json_path}")
    return grid


if __name__ == "__main__":
    img_path = sys.argv[1]
    ticks = [float(x) for x in sys.argv[2].split(",")]
    out_path = sys.argv[3]
    run_calm_trace(img_path, ticks, out_path)

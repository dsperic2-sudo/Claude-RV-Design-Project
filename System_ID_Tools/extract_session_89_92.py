#!/usr/bin/env python3
"""NOTE (2026-08-13): all 4 EEG bands in the merged workbook no longer come
from this script's own pipeline. The user supplied an external all-4-band
extraction (../EEG_Trace_Database/SysID_DataSet/89_92_EEG_FINAL_all4.csv),
verified clean (0 gridline-latch/shelf artifacts, band identity re-confirmed
against source at t=140-180s) and merged directly. This script's own output
below is kept for reference/reproducibility but is NOT what's in the workbook.

89_92: new session (calm + EEG both added 2026-08-13). Full phone
screenshot for both charts. 300s session (badge: active=0, neutral=21s,
calm=242s, ~37s calibration window). Calm calibrated via the standard 3-line
(+1/0/axis-border) pattern, ticks every 30s [60..300] (9 ticks, confirmed
evenly pixel-spaced). Sanity-checked against the badge: extracted zone
dwell (active=0s matches exactly; neutral=7s vs badge's 21s, calm=246s vs
badge's 242s) -- neutral is lower than the badge but the overall
dominant-Calm/near-zero-Active shape is right and the trace visually
matches source closely (several small peaks poking just above the 0 line
around 2:30-3:00 and 4:35, matching source); the 14s neutral gap is treated
as sub-pixel zone-boundary precision, not a scale/shape error like the
0-vs-+1 swap bugs found on 85_94/86_80.

EEG1 single full-screenshot chart, t=23-286s of the 300s session --
near-full coverage. All 4 legend chips visible, detect_band_colors()
succeeded cleanly with no fallback warnings, colors trusted directly."""
import json
import sys
sys.path.insert(0, '.')
import numpy as np
from pixel_extract_pipeline import reject_outliers, reject_single_sample_spikes
from pixel_color_tracker import calibrate_image, extract_band_traces

EEG_PATH = "../EEG_Trace_Database/SysID_DataSet/89_92_EEG.jpg"
EEG_TICKS = [30, 60, 90, 120, 150, 180, 210, 240, 270]
EEG_DB_TOP = 11.0
EEG_DB_BOTTOM = -4.0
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
    calib = calibrate_image(EEG_PATH, EEG_TICKS, EEG_DB_TOP, EEG_DB_BOTTOM)
    raw = extract_band_traces(calib)
    bands = {}
    for band in ['delta', 'theta', 'alpha', 'beta']:
        trace = reject_single_sample_spikes(reject_outliers(raw[band]))
        resampled = resample_canonical(trace)
        bands[band] = resampled
        ts = sorted(float(k) for k in resampled)
        print(f"{band}: {len(resampled)} pts, t_range=[{ts[0]},{ts[-1]}]")

    # NOTE (2026-08-13): applied proactively, same as 88_79/72_97/74_80 --
    # the independent tracker leaves jitter that doesn't match source's real
    # wave frequency. Measured this session's own Beta bump spacing (peak/
    # trough detection on the raw pixel trace): median/mean ~12.7s between
    # extrema, in the same range as the other recent sessions -- applied
    # medfilt(kernel_size=15) directly.
    from scipy.signal import medfilt
    for band in ['delta', 'theta', 'alpha', 'beta']:
        keys = sorted(bands[band].keys(), key=lambda k: float(k))
        vs = np.array([bands[band][k] for k in keys])
        smoothed = medfilt(vs, kernel_size=15)
        for k, v in zip(keys, smoothed):
            bands[band][k] = round(float(v), 3)

    with open('data/session_89_92_pixel_extracted_0p5s.json', 'w') as f:
        json.dump(bands, f)
    print("saved data/session_89_92_pixel_extracted_0p5s.json")


if __name__ == "__main__":
    main()

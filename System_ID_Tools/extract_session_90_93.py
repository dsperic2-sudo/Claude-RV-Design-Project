#!/usr/bin/env python3
"""NOTE (2026-08-13): all 4 EEG bands in the merged workbook no longer come
from this script's own pipeline. The user supplied an external all-4-band
extraction (../EEG_Trace_Database/SysID_DataSet/90_93_EEG_FINAL_all4.csv),
verified clean (0 gridline-latch/shelf artifacts, band identity re-confirmed
against source at t=235-260s) and merged directly. This script's own output
below is kept for reference/reproducibility but is NOT what's in the workbook.

90_93: new session (calm + EEG both added 2026-08-13). Full phone
screenshot for both charts. 300s session (badge: active=0, neutral=16s,
calm=247s, ~37s calibration window). Calm calibrated via the standard 2-line
pattern, 9 ticks every 30s -- lines_y=[827,900], identical pixel positions
to 88_79 (same screenshot layout/resolution). Sanity-checked against the
badge: active=0s matches exactly; neutral=6.5s vs badge's 16s is lower but
calm=248s is close to the badge's 247s, and the trace visually matches
source closely -- same modest neutral-vs-badge gap pattern seen on 89_92,
treated as sub-pixel zone-boundary precision rather than a scale error.

EEG1 single full-screenshot chart, t=37-300s of the 300s session --
near-full coverage. detect_band_colors() warned and fell back for Theta
only (its detected color was much closer to reference Alpha than reference
Theta -- same cropped/shifted-legend-blob failure mode seen elsewhere).
Per the 85_94 lesson, did not trust the fallback -- sampled all 4 colors
directly from this image's own legend swatches instead (delta/alpha/beta
matched the auto-detector anyway; theta did not)."""
import json
import sys
sys.path.insert(0, '.')
import numpy as np
from pixel_extract_pipeline import reject_outliers, reject_single_sample_spikes
from pixel_color_tracker import calibrate_image, extract_band_traces

EEG_PATH = "../EEG_Trace_Database/SysID_DataSet/90_93_EEG.jpg"
EEG_TICKS = [60, 90, 120, 150, 180, 210, 240, 270, 300]
EEG_DB_TOP = 9.0
EEG_DB_BOTTOM = -3.0
GRID_END = 300.0

BAND_COLORS_90_93 = {
    'delta': (56.5, 169.6, 160.8),
    'theta': (69.1, 173.9, 211.9),
    'alpha': (67.9, 117.3, 198.3),
    'beta': (138.8, 98.0, 213.4),
}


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
    calib['band_colors'] = dict(BAND_COLORS_90_93)
    raw = extract_band_traces(calib)
    bands = {}
    for band in ['delta', 'theta', 'alpha', 'beta']:
        trace = reject_single_sample_spikes(reject_outliers(raw[band]))
        resampled = resample_canonical(trace)
        bands[band] = resampled
        ts = sorted(float(k) for k in resampled)
        print(f"{band}: {len(resampled)} pts, t_range=[{ts[0]},{ts[-1]}]")

    # NOTE (2026-08-13): applied proactively, same as the other recent
    # sessions -- measured this session's own Beta bump spacing (peak/
    # trough detection on the raw pixel trace): median ~11.4s, mean ~12.4s
    # between extrema, in the same range as the others -- applied
    # medfilt(kernel_size=15) directly.
    from scipy.signal import medfilt
    for band in ['delta', 'theta', 'alpha', 'beta']:
        keys = sorted(bands[band].keys(), key=lambda k: float(k))
        vs = np.array([bands[band][k] for k in keys])
        smoothed = medfilt(vs, kernel_size=15)
        for k, v in zip(keys, smoothed):
            bands[band][k] = round(float(v), 3)

    with open('data/session_90_93_pixel_extracted_0p5s.json', 'w') as f:
        json.dump(bands, f)
    print("saved data/session_90_93_pixel_extracted_0p5s.json")


if __name__ == "__main__":
    main()

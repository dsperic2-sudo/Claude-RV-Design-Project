#!/usr/bin/env python3
"""NOTE (2026-08-13): all 4 EEG bands in the merged workbook no longer come
from this script's own pipeline. After this script's savgol-based fix still
showed residual jitter on QC, the user supplied an external all-4-band
extraction (../EEG_Trace_Database/SysID_DataSet/88_79_EEG_corrected_all4.csv),
verified clean (0 gridline-latch/shelf artifacts, matches source at direct
pixel-crop comparison) and merged directly. This script's own output below is
kept for reference/reproducibility but is NOT what's in the workbook.

88_79: new session (calm + EEG both added 2026-08-13). Full phone
screenshot for both charts. 300s session (badge: active=0, neutral=53s,
calm=205s, ~42s calibration window). Calm calibrated via the standard
2-line (0/axis-border) pattern, ticks every 30s [60..300] (9 ticks,
confirmed evenly pixel-spaced, matching the established pattern for other
300s sessions in this dataset). Sanity-checked against the badge: extracted
zone dwell (active=0s, neutral=43.5s, calm=207s) matches the badge's
dominant-Calm/minor-Neutral/zero-Active shape closely.

EEG1 single chart, t=35-294s of the 300s session -- near-full coverage.
Unlike the recent cropped-PNG sessions, all 4 legend chips are fully visible
here and detect_band_colors() succeeded cleanly with no fallback warnings --
trusted directly rather than manually re-sampled."""
import json
import sys
sys.path.insert(0, '.')
import numpy as np
from pixel_extract_pipeline import reject_outliers, reject_single_sample_spikes
from pixel_color_tracker import calibrate_image, extract_band_traces

EEG_PATH = "../EEG_Trace_Database/SysID_DataSet/88_79_EEG.jpg"
EEG_TICKS = [60, 90, 120, 150, 180, 210, 240, 270]
EEG_DB_TOP = 15.0
EEG_DB_BOTTOM = -3.0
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

    # NOTE (2026-08-13, REPLACES the medfilt note below): medfilt(kernel=15)
    # was never QC'd against source before being merged -- once 74_80/72_97
    # exposed medfilt as a selection filter that produces multi-second flat
    # shelves at extrema, this session's own pipeline needed the same fix
    # rather than waiting for a QC pass to catch it. Replaced with the
    # scale-aware spatial-centerline approach from 72_97: a Savitzky-Golay
    # fit (polyorder=2) on the dense raw per-column trace before resampling,
    # window chosen empirically for THIS image's own pixel-to-time scale
    # (~0.260s/col here -- close to 74_80's ~0.377s/col, much denser than
    # 72_97's ~1.229s/col) rather than reusing a window from another session.
    # FFT/PSD check against a zero-processing ground-truth centerline (same
    # method as 72_97) showed this session's raw extraction already retains
    # 77-100% of ground-truth energy above 0.05 Hz across the 4 bands --
    # much higher fidelity to start with than 72_97's sparser image -- so
    # only a light window=5 (~1.3s) touch is applied, matching 72_97's
    # choice, for minimal single-column jitter suppression. Also dropped
    # reject_single_sample_spikes (same scale-unaware column-index-window
    # issue identified on 72_97); kept reject_outliers (time-scaled).
    from scipy.signal import savgol_filter
    bands = {}
    for band in ['delta', 'theta', 'alpha', 'beta']:
        band_raw = sorted(raw[band])
        ts = np.array([t for t, v in band_raw])
        vs = np.array([v for t, v in band_raw])
        vs_centerline = savgol_filter(vs, window_length=5, polyorder=2)
        trace = list(zip(ts.tolist(), vs_centerline.tolist()))
        trace = reject_outliers(trace)
        resampled = resample_canonical(trace)
        bands[band] = resampled
        rts = sorted(float(k) for k in resampled)
        print(f"{band}: {len(resampled)} pts, t_range=[{rts[0]},{rts[-1]}]")

    with open('data/session_88_79_pixel_extracted_0p5s.json', 'w') as f:
        json.dump(bands, f)
    print("saved data/session_88_79_pixel_extracted_0p5s.json")


if __name__ == "__main__":
    main()

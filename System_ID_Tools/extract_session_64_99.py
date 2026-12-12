#!/usr/bin/env python3
"""
Extraction for session 64_99: EEG1 only (corrected file -- the original
64_99_EEG1.jpg was a mistaken duplicate of 65_100_EEG1.jpg; this is the
user-supplied correct replacement, confirmed EEG1-style: full 4-band
"Todos" view, calibration crossover visible early ~1:00-3:00).
calm_relative/badge_pct/dwell REUSED from the already-digitized xlsx sheet
(calm-only tier), not re-extracted.

6 gridlines (28,22,17,11,6,0 dB) but only 5 auto-detected -- the "6 dB" line
is obscured by dense delta/theta crossings for most of its width (confirmed
by direct crop inspection, same failure mode as 83_96_EEG2beta.jpg's missing
4 dB line). Reconstructed from the other 4 gaps' shared ~25.2 px/dB spacing:
768 + (1045-768)*(5/11) = 894.

Uses extract_band_traces() (independent per-column nearest-color match), NOT
extract_band_traces_assigned() (joint Hungarian-algorithm tracker): the
tracked/assigned version lost delta's identity entirely before t=173.6s --
confirmed by direct inspection that this was a tracking failure, not a real
gap (delta and theta are visibly separable by color throughout, including
before 173.6s, when cropped and viewed directly). The likely cause is a
sharp delta/theta crossing spike around t=170-180s that broke bidirectional
tracking continuity backward through it. The simpler independent-per-column
matcher has no continuity dependency and recovered full 45.3-899.7s coverage
on all 4 bands.
"""
import json
import sys
sys.path.insert(0, '.')
import numpy as np
from pixel_extract_pipeline import reject_outliers, reject_single_sample_spikes
from pixel_color_tracker import extract_band_traces, find_horizontal_gridlines, find_x_ticks
from PIL import Image

EEG1_PATH = "../EEG_Trace_Database/SysID_DataSet/64_99_EEG1.jpg"
EEG1_TICKS = [120, 240, 360, 480, 600, 720, 840]
EEG1_DB_TOP = 28.0
EEG1_DB_BOTTOM = 0.0
GRIDLINE_OVERRIDE = [339, 491, 617, 768, 894, 1045]
GRID_END = 900.0  # matches the existing calm_relative sheet's coverage (up to 898s)


def calibrate_with_override(image_path, tick_time_values, db_top, db_bottom, gridlines_y):
    img = Image.open(image_path)
    arr = np.array(img).astype(int)
    ticks_x = find_x_ticks(arr, y_search_range=(gridlines_y[-1] + 2, gridlines_y[-1] + 35))
    if len(ticks_x) != len(tick_time_values):
        raise RuntimeError(f"Tick count mismatch: {ticks_x}")
    A = np.vstack([ticks_x, np.ones(len(ticks_x))]).T
    a, b = np.linalg.lstsq(A, tick_time_values, rcond=None)[0]
    resid = np.max(np.abs((a * np.array(ticks_x) + b) - np.array(tick_time_values)))
    if resid > 1.0:
        raise RuntimeError(f"Tick fit residual too large ({resid:.2f}s)")

    def t_from_x(x):
        return a * x + b

    y_top, y_bottom = gridlines_y[0], gridlines_y[-1]

    def db_from_y(y):
        return db_top + (y - y_top) * (db_bottom - db_top) / (y_bottom - y_top)

    row = arr[y_bottom].astype(int)
    r, g, bl = row[:, 0], row[:, 1], row[:, 2]
    mask = (r > 60) & (g > 60) & (bl > 60) & (np.abs(r - g) < 30) & (np.abs(g - bl) < 30)
    xs = np.where(mask)[0]
    plot_x_range = (int(xs.min()), int(xs.max()))
    plot_y_range = (max(0, y_top - 30), y_bottom)

    band_colors = detect_band_colors_local(arr)
    return dict(arr=arr, db_from_y=db_from_y, t_from_x=t_from_x,
                plot_x_range=plot_x_range, plot_y_range=plot_y_range,
                band_colors=band_colors, gridlines_y=gridlines_y)


def detect_band_colors_local(arr):
    from pixel_color_tracker import detect_band_colors
    colors = detect_band_colors(arr)
    if colors is None:
        raise RuntimeError("Could not auto-detect 4 legend colors")
    return colors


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
    calib = calibrate_with_override(EEG1_PATH, EEG1_TICKS, EEG1_DB_TOP, EEG1_DB_BOTTOM, GRIDLINE_OVERRIDE)
    raw = extract_band_traces(calib)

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

    with open('data/session_64_99_pixel_extracted_0p5s.json', 'w') as f:
        json.dump(bands, f)
    print("saved data/session_64_99_pixel_extracted_0p5s.json")


if __name__ == "__main__":
    main()

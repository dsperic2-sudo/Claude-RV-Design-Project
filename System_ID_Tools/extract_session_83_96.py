#!/usr/bin/env python3
"""
Extraction for session 83_96: EEG2 only, no EEG1, 15-minute session, badge 96.
Different person ("Natasha"), different spectral scale (-5 to 38 dB vs. the
usual ~2-26 dB), Spanish-language UI. Uses four SEPARATE single-band
screenshots (83_96_EEG2delta/theta/alpha/beta.jpg) rather than the combined
83_96_EEG2.jpg -- each has only one trace, so no multi-band disambiguation
(Hungarian assignment) is needed; a simple per-image auto-detected single
color match is more robust here than reusing the multi-band tracker.

Calibration common to all 4 band images: 6 gridlines (38,29,21,12,4,-5 dB,
unevenly-labeled but evenly pixel-spaced, ~18.7-18.9 px/dB) and 7 x-ticks at
exactly the 7 labeled times (2:00,4:00,...,14:00 = 120,240,...,840s -- a
direct 1:1 tick-to-label mapping, no interpolated minor ticks this time).

83_96_EEG2beta.jpg is a documented exception: the curve hovers directly on
the 4 dB gridline for most of the session, erasing enough of it that
automatic gridline detection only finds 5 of 6 lines. The missing line's
position is reconstructed from the other 3 bands' shared, confirmed
px-per-dB spacing (~18.8 px/dB) rather than guessed.
"""
import json
import sys
import numpy as np
from PIL import Image
sys.path.insert(0, '.')
from pixel_color_tracker import find_horizontal_gridlines, find_x_ticks
from pixel_extract_pipeline import reject_outliers, reject_single_sample_spikes
from calm_trace_tracker import calibrate_calm_trace, extract_calm_trace

DB_TOP = 38.0
DB_BOTTOM = -5.0
TICK_SECONDS = [120, 240, 360, 480, 600, 720, 840]  # 2:00..14:00, 1:1 with labels
GRID_END = 909.0  # 15 min 9 sec, per the source screenshot's own duration text

BAND_FILES = {
    'delta': '../EEG_Trace_Database/SysID_DataSet/83_96_EEG2delta.jpg',
    'theta': '../EEG_Trace_Database/SysID_DataSet/83_96_EEG2theta.jpg',
    'alpha': '../EEG_Trace_Database/SysID_DataSet/83_96_EEG2alpha.jpg',
    'beta': '../EEG_Trace_Database/SysID_DataSet/83_96_EEG2beta.jpg',
}
CALM_PATH = '../EEG_Trace_Database/SysID_DataSet/83_96.jpg'

# Reconstructed for beta (see module docstring): confirmed 5 lines
# [332, 500, 651, 820, 1141] are missing the 4th gap's "4 dB" line at ~971,
# using the other 3 bands' shared ~18.8 px/dB spacing applied to beta's own
# confirmed 820 (12 dB) and 1141 (-5 dB) anchors: 820 + (1141-820)*(8/17) = 971.
BETA_GRIDLINE_OVERRIDE = [332, 500, 651, 820, 971, 1141]


def detect_trace_color(arr, x_range, y_range):
    """Auto-detect this image's single trace color: the most common
    sufficiently-saturated, sufficiently-bright pixel color in the plot
    area (gridlines are low-saturation gray-lavender, text is white/gray;
    the trace itself is the only strongly-saturated content there)."""
    x0, x1 = x_range
    y0, y1 = y_range
    sub = arr[y0:y1, x0:x1].astype(int)
    r, g, b = sub[..., 0], sub[..., 1], sub[..., 2]
    sat = sub.max(axis=-1) - sub.min(axis=-1)
    bright = sub.max(axis=-1)
    mask = (sat > 30) & (bright > 80) & (bright < 250)
    pixels = sub[mask]
    if len(pixels) == 0:
        raise RuntimeError("No saturated trace-colored pixels found")
    return tuple(np.median(pixels, axis=0))


def calibrate_band_image(path, gridlines_override=None):
    img = Image.open(path)
    arr = np.array(img).astype(int)
    gridlines_y = gridlines_override or find_horizontal_gridlines(arr)
    if len(gridlines_y) != 6:
        raise RuntimeError(f"Expected 6 gridlines in {path}, got {gridlines_y}")
    ticks_x = find_x_ticks(arr, y_search_range=(gridlines_y[-1] + 2, gridlines_y[-1] + 35))
    if len(ticks_x) != len(TICK_SECONDS):
        raise RuntimeError(f"Tick count mismatch in {path}: {ticks_x}")

    A = np.vstack([ticks_x, np.ones(len(ticks_x))]).T
    a, b = np.linalg.lstsq(A, TICK_SECONDS, rcond=None)[0]
    resid = np.max(np.abs((a * np.array(ticks_x) + b) - np.array(TICK_SECONDS)))
    if resid > 1.0:
        raise RuntimeError(f"Tick fit residual too large ({resid:.2f}s) for {path}")

    y_top, y_bottom = gridlines_y[0], gridlines_y[-1]

    def db_from_y(y):
        return DB_TOP + (y - y_top) * (DB_BOTTOM - DB_TOP) / (y_bottom - y_top)

    def t_from_x(x):
        return a * x + b

    row = arr[y_bottom].astype(int)
    rr, gg, bb = row[:, 0], row[:, 1], row[:, 2]
    xmask = (rr > 60) & (gg > 60) & (bb > 60) & (np.abs(rr - gg) < 30) & (np.abs(gg - bb) < 30)
    xs = np.where(xmask)[0]
    plot_x_range = (int(xs.min()), int(xs.max()))
    plot_y_range = (max(0, y_top - 20), y_bottom)

    return dict(arr=arr, db_from_y=db_from_y, t_from_x=t_from_x,
                plot_x_range=plot_x_range, plot_y_range=plot_y_range,
                gridlines_y=gridlines_y)


def extract_single_band(calib, color_tolerance=60):
    arr = calib['arr']
    x0, x1 = calib['plot_x_range']
    y0, y1 = calib['plot_y_range']
    color = detect_trace_color(arr, (x0, x1), (y0, y1))
    sub = arr[y0:y1, x0:x1].astype(float)
    dist = np.sqrt(((sub - np.array(color).reshape(1, 1, 3)) ** 2).sum(axis=2))
    trace = []
    for col in range(sub.shape[1]):
        d = dist[:, col]
        rows = np.where(d < color_tolerance)[0]
        if len(rows) == 0:
            continue
        weights = 1.0 / (d[rows] + 1.0)
        y_center = float(np.average(rows, weights=weights)) + y0
        x_px = col + x0
        trace.append((calib['t_from_x'](x_px), calib['db_from_y'](y_center)))
    return trace, color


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
    bands = {}
    for name, path in BAND_FILES.items():
        override = BETA_GRIDLINE_OVERRIDE if name == 'beta' else None
        calib = calibrate_band_image(path, override)
        raw, color = extract_single_band(calib)
        raw = reject_single_sample_spikes(raw)
        raw = reject_outliers(raw)
        resampled = resample_canonical(raw)
        bands[name] = resampled
        ts = sorted(float(k) for k in resampled)
        print(f"{name}: detected color {tuple(round(c) for c in color)}, "
              f"{len(raw)} raw pts -> {len(resampled)} on canonical grid, "
              f"t_range=[{ts[0] if ts else None}, {ts[-1] if ts else None}]")

    calm_calib = calibrate_calm_trace(CALM_PATH, TICK_SECONDS)
    calm_trace = extract_calm_trace(calm_calib)
    calm_dict = resample_canonical(calm_trace)
    ts = sorted(float(k) for k in calm_dict)
    print(f"calm: {len(calm_trace)} raw pts -> {len(calm_dict)} on canonical grid, "
          f"t_range=[{ts[0] if ts else None}, {ts[-1] if ts else None}]")

    with open('data/session_83_96_pixel_extracted_0p5s.json', 'w') as f:
        json.dump(bands, f)
    with open('data/session_83_96_calm_relative_0p5s.json', 'w') as f:
        json.dump(calm_dict, f)
    print("saved data/session_83_96_pixel_extracted_0p5s.json and data/session_83_96_calm_relative_0p5s.json")


if __name__ == "__main__":
    main()

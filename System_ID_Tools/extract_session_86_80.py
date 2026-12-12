#!/usr/bin/env python3
"""86_80: EEG file has no EEG1/EEG2 suffix (just "86_80_EEG.jpg"); single chart
covers t=49.7-900s of a 900s session (calibration ends ~49s) -- EEG1-style
full capture. Two gridlines obscured by dense crossings (reconstructed from
the other 4 gaps' shared px/dB spacing, same pattern as 64_99/83_96). Legend
alpha/beta shifted (Beta's swatch cropped off), forced to standard reference
colors, same pattern as 76_93/84_44/80_92.
extract_band_traces_assigned (Hungarian) locked delta onto theta's
trajectory for extended stretches (most visibly t~772-899s) -- same failure
mode as 64_99/85_94, caught by the user comparing against source (delta
visibly runs well above theta there, e.g. t=820s: 13.4 dB vs the ~6.4 dB the
Hungarian tracker reported). Re-extracted all 4 bands with
extract_band_traces (independent per-column) instead.
calm_relative: auto tick detection fails (54 bird icons blanket the tick
row) -- tick positions read from label-text centers instead. Auto gridline
detection also fails by one pixel (416 vs 417 needed, axis-border row is
marginally short of the row-count threshold) -- gridlines passed manually.
plot_y_range narrowed top to 734 (avoid header-text contamination) and
widened bottom to 885 (this trace's real extent, past the standard margin)
-- same two fixes established on 85_94. The 0/+1 score reference lines were
also initially swapped (y=789 used as 0, a spurious y=742 as +1) -- corrected
to y=838=0, y=789=+1 after the user caught the result was badly off-scale."""
import json
import sys
sys.path.insert(0, '.')
import numpy as np
from pixel_extract_pipeline import reject_outliers, reject_single_sample_spikes
from pixel_color_tracker import extract_band_traces, find_x_ticks, detect_band_colors, BAND_COLORS
from calm_trace_tracker import extract_calm_trace
from PIL import Image

EEG_PATH = "../EEG_Trace_Database/SysID_DataSet/86_80_EEG.jpg"
CALM_PATH = "../EEG_Trace_Database/SysID_DataSet/86_80.jpg"
GRID_END = 900.0


def calibrate_eeg():
    img = Image.open(EEG_PATH)
    arr = np.array(img).astype(int)
    gridlines_y = [365, 496, 627, 785, 916, 1047]
    ticks_x = find_x_ticks(arr, y_search_range=(gridlines_y[-1] + 2, gridlines_y[-1] + 35))
    tick_t = [120, 240, 360, 480, 600, 720, 840]
    A = np.vstack([ticks_x, np.ones(len(ticks_x))]).T
    a, b = np.linalg.lstsq(A, tick_t, rcond=None)[0]

    def t_from_x(x):
        return a * x + b

    y_top, y_bottom = gridlines_y[0], gridlines_y[-1]

    def db_from_y(y):
        return 24.0 + (y - y_top) * (-2.0 - 24.0) / (y_bottom - y_top)

    row = arr[y_bottom].astype(int)
    r, g, bl = row[:, 0], row[:, 1], row[:, 2]
    mask = (r > 60) & (g > 60) & (bl > 60) & (np.abs(r - g) < 30) & (np.abs(g - bl) < 30)
    xs = np.where(mask)[0]
    plot_x_range = (int(xs.min()), int(xs.max()))
    plot_y_range = (max(0, y_top - 30), y_bottom)

    detected = detect_band_colors(arr)
    band_colors = dict(BAND_COLORS)
    band_colors['delta'] = detected['delta']
    band_colors['theta'] = detected['theta']

    return dict(arr=arr, db_from_y=db_from_y, t_from_x=t_from_x,
                plot_x_range=plot_x_range, plot_y_range=plot_y_range,
                gridlines_y=gridlines_y, band_colors=band_colors)


def calibrate_calm():
    img = Image.open(CALM_PATH)
    arr = np.array(img).astype(int)
    ticks_x = np.array([69.0, 145.5, 221.5, 298.0, 375.5, 451.5, 528.5])
    tick_t = np.array([120, 240, 360, 480, 600, 720, 840], dtype=float)
    A = np.vstack([ticks_x, np.ones_like(ticks_x)]).T
    (a, b), *_ = np.linalg.lstsq(A, tick_t, rcond=None)

    def t_from_x(x):
        return a * x + b

    # NOTE (2026-08-12 correction): originally used y_zero=789, y_plus1=742
    # (742 from find_active_neutral_boundary) -- gave a badly-off-scale
    # result (baseline ~-1.75, peak ~-0.25) that the user caught by eye
    # (peak should sit just below +1, baseline around -0.5). Direct visual
    # cross-check (crop of the trace against both known gridlines) showed
    # the peak nearly touching y=789 and the baseline sitting well below
    # y=838 -- i.e. 789 is the +1 boundary and 838 is the 0 boundary, the
    # reverse of what find_active_neutral_boundary's 742 result led to.
    # Discarded the 742 result; using the two auto-detected gridlines
    # directly, swapped, gives peak=+0.89 and baseline~-0.65 -- matches.
    y_zero, y_axis_bottom, y_plus1 = 838, 838, 789

    def score_from_y(y):
        return (y_zero - y) / (y_zero - y_plus1)

    row = arr[y_axis_bottom].astype(int)
    r, g, bl = row[:, 0], row[:, 1], row[:, 2]
    mask = (r > 60) & (g > 60) & (bl > 60) & (np.abs(r - g) < 30) & (np.abs(g - bl) < 30)
    xs = np.where(mask)[0]
    plot_x_range = (int(xs.min()), int(xs.max()))
    plot_y_range = (734, 885)

    return dict(arr=arr, score_from_y=score_from_y, t_from_x=t_from_x,
                plot_x_range=plot_x_range, plot_y_range=plot_y_range,
                lines_y=[789, 838], ticks_x=list(ticks_x))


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
    eeg_calib = calibrate_eeg()
    raw = extract_band_traces(eeg_calib)
    bands = {}
    for band in ['delta', 'theta', 'alpha', 'beta']:
        trace = reject_single_sample_spikes(reject_outliers(raw[band]))
        bands[band] = resample_canonical(trace)
        ts = sorted(float(k) for k in bands[band])
        print(f"{band}: {len(bands[band])} pts, t=[{ts[0]},{ts[-1]}]")
    with open('data/session_86_80_pixel_extracted_0p5s.json', 'w') as f:
        json.dump(bands, f)

    calm_calib = calibrate_calm()
    calm_raw = extract_calm_trace(calm_calib)
    calm = resample_canonical(calm_raw)
    ts = sorted(float(k) for k in calm)
    print(f"calm: {len(calm)} pts, t=[{ts[0]},{ts[-1]}]")
    with open('data/session_86_80_calm_relative_0p5s.json', 'w') as f:
        json.dump(calm, f)


if __name__ == "__main__":
    main()

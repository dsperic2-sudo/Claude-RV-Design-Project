#!/usr/bin/env python3
"""85_94: source files are a small cropped PNG chart (85_94_EEG1.png, not a full
phone screenshot), so the standard auto-detectors (tuned for that format) don't
work -- calibrated manually below. Despite the "EEG2" filename, this single
image covers t=51-896s of the 900s session (calibration ends ~44s) -- an
EEG1-style full capture, same pattern as 83_96. extract_band_traces_assigned
(Hungarian) loses delta/theta for 200+s stretches through the busy crossing
region; extract_band_traces (independent per-column) recovers full coverage,
verified against source -- same failure mode as 64_99, same fix.
calm_relative calibrated manually too (bird-icon markers blanket the tick row,
breaking automatic tick detection)."""
import json
import sys
sys.path.insert(0, '.')
import numpy as np
from pixel_extract_pipeline import reject_outliers, reject_single_sample_spikes
from pixel_color_tracker import extract_band_traces, extract_band_traces_tracked, BAND_COLORS
from calm_trace_tracker import extract_calm_trace
from PIL import Image

EEG_PATH = "../EEG_Trace_Database/SysID_DataSet/85_94_EEG1.png"
CALM_PATH = "../EEG_Trace_Database/SysID_DataSet/85_94.jpg"
GRID_END = 900.0


def calibrate_eeg():
    img = Image.open(EEG_PATH).convert('RGB')
    arr = np.array(img).astype(int)
    ticks_x = np.array([39, 95, 151, 206, 262, 318, 374], dtype=float)
    tick_t = np.array([120, 240, 360, 480, 600, 720, 840], dtype=float)
    A = np.vstack([ticks_x, np.ones_like(ticks_x)]).T
    (a, b), *_ = np.linalg.lstsq(A, tick_t, rcond=None)

    def t_from_x(x):
        return a * x + b

    y_top, y_bottom = 196, 418

    def db_from_y(y):
        return 17.0 + (y - y_top) * (0.0 - 17.0) / (y_bottom - y_top)

    # NOTE (2026-08-12 correction): detect_band_colors() fails on this cropped-PNG
    # format (returns garbage purple-ish colors for all 4 bands -- tuned for the
    # full-screenshot legend layout) and had been silently replaced with the
    # generic BAND_COLORS reference set, which does NOT match this image's actual
    # (noticeably darker/more muted) on-screen colors. Direct sampling of this
    # image's own legend swatches, cross-checked against clean isolated trace-line
    # pixels, showed delta/theta/alpha sitting much closer together in this image's
    # color space than the reference assumes (e.g. theta's true color here was
    # closer to the *reference* delta/alpha than to the reference theta) -- a real
    # risk of cross-band color misassignment. Measured directly from this image:
    band_colors = {
        'delta': (63.3, 161.3, 162.5),
        'theta': (76.8, 176.0, 200.5),
        'alpha': (76.2, 119.8, 182.5),
        'beta': (133.0, 104.9, 192.7),
    }

    return dict(arr=arr, db_from_y=db_from_y, t_from_x=t_from_x,
                plot_x_range=(6, 401), plot_y_range=(max(0, y_top - 40), y_bottom),
                gridlines_y=[y_top, y_bottom], band_colors=band_colors)


def calibrate_calm():
    img = Image.open(CALM_PATH)
    arr = np.array(img).astype(int)
    ticks_x = np.array([71.5, 147.5, 223.5, 299.5, 376.5, 453.0, 529.0])
    tick_t = np.array([120, 240, 360, 480, 600, 720, 840], dtype=float)
    A = np.vstack([ticks_x, np.ones_like(ticks_x)]).T
    (a, b), *_ = np.linalg.lstsq(A, tick_t, rcond=None)

    def t_from_x(x):
        return a * x + b

    y_zero, y_axis_bottom, y_plus1 = 789, 838, 742

    def score_from_y(y):
        return (y_zero - y) / (y_zero - y_plus1)

    row = arr[y_axis_bottom].astype(int)
    r, g, bl = row[:, 0], row[:, 1], row[:, 2]
    mask = (r > 60) & (g > 60) & (bl > 60) & (np.abs(r - g) < 30) & (np.abs(g - bl) < 30)
    xs = np.where(mask)[0]
    plot_x_range = (int(xs.min()), int(xs.max()))
    # This session's trace is unusually volatile and dips well past the
    # y_axis_bottom gridline (838) -- the default plot_y_range margin
    # (tuned for calmer sessions) silently truncated it, producing a huge
    # false "gap" (t=209-521s) that a naive resample bridged with a straight
    # line. Confirmed by direct pixel scan: real trace pixels exist down to
    # y=884; nothing below that except tick-label text. Widened accordingly.
    # The top margin also needed narrowing: the standard y_plus1-40 margin
    # (702) reaches up into the "Mind" header text/info-icon, which produced
    # a spurious square-wave artifact (bright text pixels in some columns
    # scored as if they were genuine high-score trace points, alternating
    # with the real low trace in neighboring columns). Direct pixel scan
    # confirmed text contamination down to y=733 and a clean gap from
    # y=734-741; narrowed the top bound to 734.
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
    # NOTE (2026-08-12 correction): the independent per-column tracker used for
    # all 4 bands repeatedly let Alpha's extracted value snap onto the nearby
    # Delta/Theta spike during two crossings (~2:15-2:30 and ~12:00), confirmed
    # by the user against the source: Alpha is visually a comparatively stable
    # ~8-9 dB trace there, while Delta/Theta make a genuine sharp joint spike.
    # Direct pixel inspection at the crossing (x=44, t~135s) showed the whole
    # column IS closer to Alpha's reference color than to Delta/Theta's for a
    # wide, ~30-row span -- not a borderline/ambiguous case a stricter
    # tolerance would fix, but the anti-aliased blend of two adjacent nearly-
    # parallel strokes reading as solidly alpha-colored. Re-extracted Alpha
    # only with extract_band_traces_tracked (continuity tracking: rejects any
    # candidate more than max_jump_db away from Alpha's own recent trajectory
    # rather than snapping to it), which resolves both flagged regions -- the
    # tracker treats the ambiguous span as a gap (720.0-728.6s) instead of a
    # false spike, and otherwise tracks the same low-jitter ~8-9 dB baseline
    # seen elsewhere. Delta/Theta/Beta are left on the independent tracker,
    # already verified against source and unaffected by this change -- their
    # own spike still shows normally.
    raw['alpha'] = extract_band_traces_tracked(eeg_calib, max_jump_db=2.5, history_len=5)['alpha']
    bands = {}
    for band in ['delta', 'theta', 'alpha', 'beta']:
        trace = reject_single_sample_spikes(reject_outliers(raw[band]))
        bands[band] = resample_canonical(trace)
        ts = sorted(float(k) for k in bands[band])
        print(f"{band}: {len(bands[band])} pts, t=[{ts[0]},{ts[-1]}]")
    with open('data/session_85_94_pixel_extracted_0p5s.json', 'w') as f:
        json.dump(bands, f)

    calm_calib = calibrate_calm()
    calm_raw = extract_calm_trace(calm_calib)
    calm = resample_canonical(calm_raw)
    ts = sorted(float(k) for k in calm)
    print(f"calm: {len(calm)} pts, t=[{ts[0]},{ts[-1]}]")
    with open('data/session_85_94_calm_relative_0p5s.json', 'w') as f:
        json.dump(calm, f)


if __name__ == "__main__":
    main()

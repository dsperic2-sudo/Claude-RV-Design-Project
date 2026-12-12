#!/usr/bin/env python3
"""NOTE (2026-08-13): beta_dB in the merged workbook no longer comes from this
script's own pipeline. After a 4th in-script correction still left a
gridline-latching bug (see build_consolidated_xlsx.py's README notes for the
full history), beta_dB was replaced with an externally-supplied extraction
(../EEG_Trace_Database/SysID_DataSet/72_97_beta.csv), verified clean (0
gridline-latch artifacts) and merged directly. This script's own beta output
below is kept for reference/reproducibility but is NOT what's in the workbook.

72_97: EEG source is a small cropped PNG chart (72_97_EEG.png, not a full
phone screenshot, same family as 85_94/86_80/87_85) -- standard auto-detectors
don't apply, calibrated manually below. Session covers t=51-524s (calm sheet
range); the EEG image's own ticks run 1:00-8:00 (60-480s) with the trace
continuing a little past the last tick, consistent with near-full-session
coverage from one image.

Only 3 of 4 band legend chips are visible (Delta/Theta/Alpha; no Beta chip --
same cropped-legend pattern as 76_93/84_44/80_92/87_85/74_80). Unlike 74_80,
here the chart shows only ONE upper purple-family trace (verified by direct
pixel sampling across several x columns), so there's no ambiguous second
5th-trace to leave out -- the single upper trace is Beta, color sampled
directly from it.

Learning applied from 85_94/87_85/74_80: did NOT trust detect_band_colors()
or generic BAND_COLORS (both known to misfire on this cropped-legend format).
Colors sampled directly from this image's own legend swatches (delta/theta/
alpha) and Beta's own trace pixels, refined by one pass of nearest-color
clustering over the whole plot.

Gridlines are heavily occluded almost everywhere by the busy traces (a
direct full-width scan found <=12/360 clean columns at any row) -- resolved
by combining two weak signals: (1) a handful of surviving clean columns at
y~=202 and y~=316 (~10dB apart, consistent spacing), and (2) the y-axis
label text centers (24/19/14/9/4/-1 at y~=135.5/189.5/245.5/301/359.5/417),
offset from the label center by a consistent ~+12-15px -- the same text-vs-
gridline offset established on 85_94's y-axis calibration. Both signals
agree closely (predicted 19dB line from labels: 189.5+13=202.5, matches the
directly-detected 202; predicted 4dB line: 359.5+13=372.5, matches the
directly-detected 372) -- gridlines_y=[145,202,259,316,373,430] for
dB=[24,19,14,9,4,-1], ~11.4 px/dB throughout."""
import json
import sys
sys.path.insert(0, '.')
import numpy as np
from pixel_extract_pipeline import reject_outliers, reject_single_sample_spikes
from pixel_color_tracker import extract_band_traces, find_x_ticks
from PIL import Image

EEG_PATH = "../EEG_Trace_Database/SysID_DataSet/72_97_EEG.png"
GRID_END = 530.0

BAND_COLORS_72_97 = {
    'delta': (63.4, 160.2, 164.1),
    'theta': (80.1, 175.6, 201.0),
    'alpha': (71.6, 123.3, 185.8),
    'beta': (146.8, 122.7, 197.8),
}


def calibrate_eeg():
    img = Image.open(EEG_PATH).convert('RGB')
    arr = np.array(img).astype(int)
    ticks_x = np.array([23, 72, 121, 169, 218, 267, 316, 365], dtype=float)
    tick_t = np.array([60, 120, 180, 240, 300, 360, 420, 480], dtype=float)
    A = np.vstack([ticks_x, np.ones_like(ticks_x)]).T
    (a, b), *_ = np.linalg.lstsq(A, tick_t, rcond=None)

    def t_from_x(x):
        return a * x + b

    gridlines_y = [145, 202, 259, 316, 373, 430]
    y_top, y_bottom = gridlines_y[0], gridlines_y[-1]

    def db_from_y(y):
        return 24.0 + (y - y_top) * (-1.0 - 24.0) / (y_bottom - y_top)

    return dict(arr=arr, db_from_y=db_from_y, t_from_x=t_from_x,
                plot_x_range=(6, 400), plot_y_range=(max(0, y_top - 30), y_bottom),
                gridlines_y=gridlines_y, band_colors=dict(BAND_COLORS_72_97))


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
    calib = calibrate_eeg()
    raw = extract_band_traces(calib)

    # NOTE (2026-08-13, SECOND correction -- window=41 was wrong for THIS
    # image's scale): reusing 74_80's savgol_filter(window=41 raw columns)
    # directly fixed the medfilt shelf artifact but over-smoothed. Root
    # cause the user identified: window size in raw COLUMNS only means the
    # same real-world timescale across images if pixels-per-second is the
    # same, and it isn't. 74_80's ticks run ~159px/60s (0.377s/col), so its
    # window=41 spans ~15.5s; 72_97's ticks run only ~49px/60s (1.229s/col),
    # so the SAME 41-column window spans ~50s -- more than 3x wider, and far
    # into the range that erases genuine 5-20s-scale structure visible in
    # this source image. Confirmed via FFT: comparing each candidate against
    # a zero-processing ground-truth centerline (raw per-column weighted
    # centroid, interpolated to this image's native ~1.229s pixel spacing,
    # PSD fraction above 0.05 Hz), window=41 retained only ~2-10% of that
    # band's ground-truth energy above 0.05 Hz across the 4 bands. Tested
    # smaller windows (raw/5/7/9 columns, per the user's suggested 5-9px
    # range for this image) -- window=5 (~6.1s) gave the best retention
    # (45-89% across bands) while still producing zero flat runs >=5
    # samples. Also found and fixed a second contributor while investigating:
    # reject_single_sample_spikes(kernel=5, spike_dev=1.2) operates on a
    # fixed COLUMN-INDEX window with a fixed dB threshold -- the same
    # scale-unaware pattern as the original window=41 bug -- and on this
    # sparse-pixel image was independently responsible for a large chunk of
    # the lost high-frequency content (0.193->0.12 fraction retained in one
    # isolated test), on top of whatever savgol window was chosen. Dropped
    # it for this session (savgol's own small window already handles
    # single-column noise); kept reject_outliers, which is time- rather than
    # index-scaled (window_s=3.0) and did not show the same problem.
    # Window size is being treated as a per-session empirical choice (test
    # a few small options, verify against source visually AND via this PSD-
    # retention check), not a fixed constant reused across images.
    # NOTE (2026-08-13, THIRD correction -- Alpha trace-identity switching,
    # NOT a smoothing problem): the user's QC pass on the shelf-fixed,
    # scale-corrected version found Alpha repeatedly dropping onto Delta/
    # Theta's trajectory across three windows (2:15-3:50, 4:30-5:05,
    # 5:20-6:35). Confirmed directly: extract_band_traces (independent
    # per-column) picks each column's nearest-color match with no memory of
    # where Alpha's own path has been, so at a crossing it can latch onto
    # Delta/Theta's much larger pixel presence for several columns -- e.g.
    # at t=270-285s independent Alpha reads 4.3-7.5 dB (matching Delta's
    # range there) before jumping back to 10+ once the crossing clears.
    # Fixed with the same continuity-tracked extraction already established
    # for this exact failure mode on 85_94/87_85 (extract_band_traces_
    # tracked, max_jump_db=2.5, history_len=5) -- anchors to Alpha's own
    # recent trajectory and rejects a candidate more than max_jump_db away
    # rather than snapping to the nearest color match, so a strong pull from
    # Delta/Theta's larger presence at a crossing can't drag Alpha's path
    # away from its own history. Verified: full coverage, zero gaps, and all
    # 3 flagged windows now hold Alpha smoothly in the 9.5-12.2 dB range
    # matching the user's "generally 8-11 dB" description, instead of
    # repeatedly dropping to 5-7 dB. Delta/Theta/Beta are unchanged, still
    # on the independent tracker per the user's explicit instruction not to
    # touch bands without independent evidence of the same error.
    from pixel_color_tracker import extract_band_traces_tracked
    raw['alpha'] = extract_band_traces_tracked(calib, max_jump_db=2.5, history_len=5)['alpha']

    # NOTE (2026-08-13, FOURTH correction -- Beta needle spikes, a second
    # trace-identity issue found independently of Alpha's): the user's QC
    # pass found rapid needle-like dips/rebounds in Beta at five windows
    # (1:00-1:30, ~2:00, ~2:50-3:05, ~4:35-5:35, ~7:00-7:40), and correctly
    # pointed out this image has TWO closely-spaced upper purple traces (the
    # module docstring's claim of only one was wrong -- re-confirmed by
    # direct pixel inspection: a paler and a more-saturated purple line that
    # visibly cross around t~280s, both wiggling independently, same pattern
    # as 74_80's two-purple-trace finding). Checked the RAW pre-smoothing
    # Beta path per the user's instruction: found genuine isolated single-
    # column glitches (e.g. t=281.21s read 22.63 -> 14.0 -> 20.8 across 3
    # consecutive raw columns -- a real pixel-selection error, not smoothing
    # noise). First tried the same continuity-tracked fix used for Alpha
    # (extract_band_traces_tracked) -- this FAILED BADLY for Beta: after a
    # legitimate short data gap around t=231-242s, the tracker re-seeded
    # onto a bad candidate near 14 dB (likely a gridline-adjacent color
    # coincidence) and then stayed locked there for the next ~60 seconds,
    # since every column had SOMETHING within max_jump_db of 14 that beat
    # jumping back to the real ~20 dB trace -- worse than the original
    # problem. Root cause of the original needle spikes, on reflection: the
    # existing pipeline order was savgol_filter THEN reject_outliers, so a
    # single severe raw outlier (14.0 amid a run of ~22s) gets smeared by
    # the polynomial fit into several neighboring points BEFORE
    # reject_outliers ever sees it, diluting it below reject_outliers' own
    # detection threshold. Reversed the order for Beta only: reject_outliers
    # first (on the true raw trace, where the single-column glitch is still
    # sharp and easily caught), THEN savgol_filter(window=5) for the same
    # minimal centerline cleanup used elsewhere. Verified: 0 flat runs >=5
    # samples, median adjacent-sample change 0.094 dB (in the same range as
    # the other bands), and all 5 flagged windows now show smooth genuine
    # peaks/valleys with no needle spikes. Delta/Theta/Alpha are unchanged.
    from scipy.signal import savgol_filter
    bands = {}
    for band in ['delta', 'theta', 'alpha', 'beta']:
        band_raw = sorted(raw[band])
        ts = np.array([t for t, v in band_raw])
        vs = np.array([v for t, v in band_raw])
        if band == 'beta':
            trace = reject_outliers(list(zip(ts.tolist(), vs.tolist())))
            ts2 = np.array([t for t, v in trace])
            vs2 = np.array([v for t, v in trace])
            vs_centerline = savgol_filter(vs2, window_length=5, polyorder=2)
            trace = list(zip(ts2.tolist(), vs_centerline.tolist()))
        else:
            vs_centerline = savgol_filter(vs, window_length=5, polyorder=2)
            trace = list(zip(ts.tolist(), vs_centerline.tolist()))
            trace = reject_outliers(trace)
        resampled = resample_canonical(trace)
        bands[band] = resampled
        rts = sorted(float(k) for k in resampled)
        print(f"{band}: {len(resampled)} pts, t_range=[{rts[0]},{rts[-1]}]")

    with open('data/session_72_97_pixel_extracted_0p5s.json', 'w') as f:
        json.dump(bands, f)
    print("saved data/session_72_97_pixel_extracted_0p5s.json")


if __name__ == "__main__":
    main()

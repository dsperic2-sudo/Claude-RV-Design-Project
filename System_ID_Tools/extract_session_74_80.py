#!/usr/bin/env python3
"""74_80: EEG1 only, single full-screenshot chart (74_80_EEG.jpg) t=36.5-411.6s
of a ~410.5s session (calibration ends ~47s per the existing calm sheet) --
essentially full-session coverage from one image, no stitching needed.

Only 3 of 4 legend chips are visible (Delta/Theta/Alpha; Beta's chip is cut
off by the screenshot's right edge -- confirmed by a partial white pill
border visible at the image boundary, same cropped-legend pattern as
76_93/84_44/80_92/87_85). detect_band_colors() warned and fell back for
alpha/beta (its cropped-legend blob heuristic misfires the same way it did
on those sessions) -- per the 85_94 lesson, did NOT trust the generic
BAND_COLORS fallback. Sampled delta/theta/alpha directly from this image's
own (visible) legend swatches, then verified against the whole plot: alpha's
swatch color (67,116,195) turned out to match a smooth, moderate-amplitude
line sitting BETWEEN the two upper purple traces and the lower teal/cyan
pair -- not obviously "the blue trace" at first glance, so this was checked
by scanning the whole image for near-matches and confirming they cluster in
the plausible 3-12 dB range (not at the chart extremes) before trusting it.

The chart shows TWO visually distinct upper purple-family traces (not one
raw+smoothed pair like 87_85's ruled-out case -- both wiggle independently
with comparable local texture, not one tracking a smoothed version of the
other). Color-clustered on the actual trace pixels: a more saturated
~(148,120,204) trace and a much paler ~(200,183,238) one. The saturated one
matches the established cross-session Beta signature closely (~130-156 R,
96-122 G, 190-200 B on 85_94/86_80/87_85) and was extracted as Beta; the
paler trace does not match any of the 4 established band signatures and was
left unextracted (same policy as 76_93's gamma finding: observed, not
merged, since gamma extraction is opt-in only when asked for)."""
import json
import sys
sys.path.insert(0, '.')
import numpy as np
from pixel_extract_pipeline import reject_outliers, reject_single_sample_spikes
from pixel_color_tracker import calibrate_image, extract_band_traces

EEG_PATH = "../EEG_Trace_Database/SysID_DataSet/74_80_EEG.jpg"
EEG_TICKS = [60, 120, 180, 240, 300, 360]
EEG_DB_TOP = 22.0
EEG_DB_BOTTOM = -1.0
GRID_END = 415.0

BAND_COLORS_74_80 = {
    'delta': (65.9, 164.7, 164.8),
    'theta': (73.5, 178.4, 203.5),
    'alpha': (78.4, 119.3, 186.6),
    'beta': (148.1, 120.2, 204.1),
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
    calib['band_colors'] = dict(BAND_COLORS_74_80)
    raw = extract_band_traces(calib)

    # NOTE (2026-08-13, FOURTH correction -- spatial centerline fit, not a
    # time-domain filter): removing medfilt (third correction) fixed the
    # false stair-step shelves, but the user's close QC then found the
    # opposite problem -- a dense 0.5s sawtooth riding on the right broad
    # shape, measured at ~0.28 dB median adjacent-sample change on Alpha/
    # Theta vs. ~0.05-0.07 dB read directly off the source image's own
    # centerline. Root cause: extract_band_traces picks each x-column's
    # trace position INDEPENDENTLY from that column's own weighted pixel
    # centroid, with no use of neighboring columns -- so it can hop around
    # within the ~3-5px thickness/anti-aliasing of the rendered line from
    # one column to the next, even though the TRUE line center moves
    # smoothly. The user's fix, and the one applied here: a spatial
    # continuity fit across neighboring x-columns (a Savitzky-Golay
    # polynomial fit, order=2, over a window of 41 RAW pixel columns --
    # operating on the dense raw per-column trace before resampling, not a
    # kernel over the 0.5s output) -- explicitly NOT a generic time-domain
    # smoothing filter, and unlike medfilt (a selection filter) this is a
    # true local regression so it cannot produce flat shelves. Verified:
    # median adjacent-sample change dropped from ~0.28 dB to ~0.056 dB
    # (Alpha) and ~0.28 to ~0.095 dB (Theta) -- squarely closing most of the
    # source's ~4-5x gap -- while genuine corners/peaks (e.g. Delta's sharp
    # spikes near 1:50 and 5:50-6:00) stayed sharp, confirmed against source.
    # Applied to all 4 bands (Beta was already smooth, ends up ~0.032 dB).
    from scipy.signal import savgol_filter
    bands = {}
    for band in ['delta', 'theta', 'alpha', 'beta']:
        band_raw = sorted(raw[band])
        ts = np.array([t for t, v in band_raw])
        vs = np.array([v for t, v in band_raw])
        vs_centerline = savgol_filter(vs, window_length=41, polyorder=2)
        trace = list(zip(ts.tolist(), vs_centerline.tolist()))
        trace = reject_single_sample_spikes(reject_outliers(trace))
        resampled = resample_canonical(trace)
        bands[band] = resampled
        rts = sorted(float(k) for k in resampled)
        print(f"{band}: {len(resampled)} pts, t_range=[{rts[0]},{rts[-1]}]")

    with open('data/session_74_80_pixel_extracted_0p5s.json', 'w') as f:
        json.dump(bands, f)
    print("saved data/session_74_80_pixel_extracted_0p5s.json")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""87_85: EEG source is a small cropped PNG chart (87_85_EEG.png, not a full
phone screenshot, same family as 85_94/86_80) -- standard auto-detectors
don't apply, calibrated manually below. Session covers t=0-840+s of a 900s
session (calm badge shows active=0m, neutral=2m6s, calm=12m17s -> 863s
dwell, ~37s calibration window, standard "front sliver" pattern).

Only 3 of 4 band legend chips are visible (Delta/Theta/Alpha; no Beta chip
-- confirmed by direct pixel inspection, not cropped/cut off, clean
background past the Alpha chip). The chart itself clearly plots a 4th,
highest-amplitude purple trace matching every other session's Beta
position/behavior; treated as Beta with color sampled directly from the
trace itself (no swatch available). A close second look at the purple
trace's apparent "double line" (a jagged raw line + a lighter smoothed
line tracking it) was confirmed via color-cluster analysis to be a single
continuous color gradient (anti-aliasing/highlight rendering), not two
distinct bands -- ruled out a hypothesized 5th (gamma) band.

Learning applied from the 85_94 miscalibration bug (2026-08-12): do NOT
trust generic reference colors (BAND_COLORS) or detect_band_colors() for
this cropped-PNG format -- detect_band_colors() was confirmed to fail here
too (garbage output). All 4 band colors were sampled directly from this
image's own legend swatches (delta/theta/alpha) and isolated trace pixels
(beta), single-pass nearest-seed averaging (dist<20), same method that
fixed 85_94.

Y-axis calibration: label text vertical CENTER is not the gridline pixel
row -- confirmed (again, same as 85_94) by direct pixel inspection: real
gridlines sit ~12-13px below each label's text center. Two gridlines
(20 dB @ y=144, 11 dB @ y=247.5) were located directly (clean, strongly
isolated horizontal-line pixel rows, not inferred from text), giving
11.5 px/dB -- cross-checked against all 6 label positions (with the
+12.6px offset applied) for consistent ~11.5-11.6 px/dB spacing.

Calm_relative: full-screenshot format (87_85.jpg), but automatic tick
detection fails -- bird-reward icons blanket the tick row (same recurring
issue as 85_94/86_80), found via find_x_ticks() returning []. Real tick
marks (short white dashes) sit one row further down (y=908-920) than the
icon row and were found directly: 7 ticks matching the 7 labeled times.
find_horizontal_lines() found only 2 gridlines [789, 838], the same
ambiguous count that caused the 0-vs-+1 swap bug already fixed once on
86_80. Went through two wrong hypotheses before landing on the right one --
recorded here because both were plausible-looking and only ruled out by
checking against the session's own badge (Active 0m, Neutral 2m6s, Calm
12m17s), not by inspection alone:
  1st guess: 789=0 (the *other* documented 2-line pattern, session 38_94:
  [0 boundary, axis border]), y_plus1 via the ~49px fallback (740). Looked
  reasonable from a close-up crop, but a full column-by-column scan (after
  properly masking the "Mind"/"85% Calm" header text) found not one real
  trace pixel anywhere above y=789 in the whole session -- under this
  mapping that means zero Neutral time too, contradicting the badge's 126s.
  2nd guess, confirmed: 838=0, 789=+1 (the 86_80-style swap). The same
  column scan gives y>838 (Calm) for 385/533 columns and 789<=y<=838
  (Neutral) for 148/533, y<789 (Active) for 0 -- matches the badge's
  dominant-Calm / minor-Neutral / zero-Active shape, including the exact
  zero Active count.
plot_y_range initially set to (730,838) (header text to the then-assumed
axis border) made the first ~370s of the session look like a genuine
no-data gap -- zero white-trace pixels anywhere in x=33-230 within that
band. A wider crop showed the curve was never missing: for roughly the
first third of the session it dips below y=838 into y=838-887, the same
"trace extends past the axis border" pattern already corrected on
86_80/85_94. Re-verified the false-gap hypothesis directly (narrow crop of
x=33-230,y=760-838: genuinely blank) against the true range (same x,
y=838-905: dense curve) before trusting it. Bottom widened to 887 (just
above the bird-icon row); top set to 779, a small margin above the
confirmed-real y=789 (+1) ceiling, clear of the header text (ends ~733).
"""
import json
import sys
sys.path.insert(0, '.')
import numpy as np
from pixel_extract_pipeline import reject_outliers, reject_single_sample_spikes
from pixel_color_tracker import extract_band_traces, extract_band_traces_tracked, find_x_ticks
from calm_trace_tracker import extract_calm_trace
from PIL import Image

EEG_PATH = "../EEG_Trace_Database/SysID_DataSet/87_85_EEG.png"
CALM_PATH = "../EEG_Trace_Database/SysID_DataSet/87_85.jpg"
TICK_SECONDS = [0, 120, 240, 360, 480, 600, 720, 840]
GRID_END = 900.0

# Band colors sampled directly from this image (legend swatches for
# delta/theta/alpha; isolated trace pixels for beta, no swatch available).
# See module docstring -- do not substitute generic reference colors.
BAND_COLORS_87_85 = {
    'delta': (64.9, 160.7, 161.7),
    'theta': (80.2, 180.6, 205.6),
    'alpha': (75.6, 119.9, 187.1),
    'beta': (140.7, 116.0, 193.5),
}


def calibrate_eeg():
    img = Image.open(EEG_PATH).convert('RGB')
    arr = np.array(img).astype(int)
    ticks_x = find_x_ticks(arr, y_search_range=(418, 435))
    A = np.vstack([ticks_x, np.ones(len(ticks_x))]).T
    a, b = np.linalg.lstsq(A, TICK_SECONDS, rcond=None)[0]

    def t_from_x(x):
        return a * x + b

    # Two directly-measured gridlines (not text-derived): 20 dB @ y=144,
    # 11 dB @ y=247.5 -- see module docstring.
    y_20, y_11 = 144.0, 247.5

    def db_from_y(y):
        return 20.0 + (y - y_20) * (11.0 - 20.0) / (y_11 - y_20)

    return dict(arr=arr, db_from_y=db_from_y, t_from_x=t_from_x,
                plot_x_range=(6, 403), plot_y_range=(104, 420),
                gridlines_y=[y_20, y_11], band_colors=dict(BAND_COLORS_87_85))


def calibrate_calm():
    img = Image.open(CALM_PATH)
    arr = np.array(img).astype(int)
    ticks_x = np.array([75.5, 151.0, 226.5, 302.0, 377.0, 453.0, 528.0])
    tick_t = np.array([120, 240, 360, 480, 600, 720, 840], dtype=float)
    A = np.vstack([ticks_x, np.ones_like(ticks_x)]).T
    (a, b), *_ = np.linalg.lstsq(A, tick_t, rcond=None)

    def t_from_x(x):
        return a * x + b

    # NOTE (2026-08-12 correction): originally treated this as the 38_94-style
    # 2-line pattern (789=0, no drawn +1, fallback y_plus1=789-49=740). That
    # gave a plausible-looking trace but was checked against the badge (Active
    # 0m, Neutral 2m6s, Calm 12m17s) and failed: after properly masking out
    # the "Mind"/"85% Calm" header text, there is not a single real trace
    # pixel anywhere above y=789 in the whole session (confirmed by a full
    # column-by-column scan) -- under the 789=0 assumption that means zero
    # Neutral time too, contradicting the badge's 126s. Re-examined as the
    # 86_80-style swap instead: with 838=0 and 789=+1, the same column scan
    # gives y>838 (Calm zone) for 385/533 columns and 789<=y<=838 (Neutral
    # zone) for the remaining 148/533, and y<789 (Active) for none -- matches
    # the badge's dominant-Calm/minor-Neutral/zero-Active shape, including the
    # exact zero Active count. Using y_zero=838, y_plus1=789.
    y_zero, y_axis_bottom, y_plus1 = 838, 838, 789

    def score_from_y(y):
        return (y_zero - y) / (y_zero - y_plus1)

    row = arr[y_axis_bottom].astype(int)
    r, g, bl = row[:, 0], row[:, 1], row[:, 2]
    mask = (r > 60) & (g > 60) & (bl > 60) & (np.abs(r - g) < 30) & (np.abs(g - bl) < 30)
    xs = np.where(mask)[0]
    plot_x_range = (int(xs.min()), int(xs.max()))
    # An initial plot_y_range=(730,838) (stopping at the "axis border" line)
    # silently cut off most of the first ~370s of this session's curve, which
    # dips well below y=838 -- same "trace extends past the axis border"
    # pattern already seen on 86_80/85_94. Looked like a genuine multi-minute
    # no-data gap at first (confirmed no white pixels at all in x=33-230,
    # y=730-838) until a wider crop showed the curve continuing right through
    # that region at y=838-887, just below the old bound. Bottom widened to
    # the real extent (887, just above the bird-icon row); top set to 779, a
    # small margin above the confirmed-real y=789 (+1) ceiling, clear of the
    # header text (which ends by y=733).
    plot_y_range = (779, 887)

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


def extract_alpha_margin_filtered(calib, color_tolerance=45.0, margin=15.0):
    """
    NOTE (2026-08-12, second correction): the continuity-tracked fix
    (history_len=10, max_jump_db=2.0) suppressed the false Alpha spikes at
    all three user-flagged crossings, but it did so by rejecting long
    stretches as gaps (e.g. the whole 49-131s span around the first
    crossing) and letting resample_canonical's linear interpolation bridge
    them -- which produces exactly the kind of artificial flat/near-linear
    segment the user then separately flagged as its own artifact (t~45-120s)
    for creating a spurious false-stationary overlap with the Calm FHT.
    Continuity tracking trades real texture for gap-filling; that's the
    wrong trade here -- the user explicitly wants genuine per-sample
    fluctuation preserved, gaps only where truly unrecoverable, no
    smoothing/straight-line/constant-value filler.

    Root cause, confirmed by direct pixel inspection (crop of
    87_85_EEG.png, x=45-68/t~85-117): Beta's line and the Delta/Theta spike
    visually CROSS right at the false-peak location, with no independently
    visible blue Alpha line in that narrow overlap -- Alpha's own line
    appears genuinely occluded there, not just color-ambiguous. Confirmed
    numerically too: even a very strict same-column margin requirement
    (nearest band's distance beating the runner-up by >=40) still let some
    of these columns through as "confidently Alpha" -- not a close call a
    tolerance tweak would catch, because the Beta/Delta-Theta crossing's own
    anti-aliased blend genuinely lands nearer Alpha's reference color than
    either of its real source bands.

    Fix: independent (non-continuity) per-column matching -- preserves
    every real column's own value, including genuine small ripples, instead
    of a tracked/smoothed trajectory -- but requires each accepted pixel's
    winning band to beat the runner-up band by >=`margin` (not just clear
    `color_tolerance`), so a column has to be UNAMBIGUOUSLY Alpha-colored,
    not merely closest. Then reject_outliers is run with a wider-than-usual
    window (25s, matching this crossing's ~15-20s duration; the default 3s
    window is too narrow to see a multi-column contaminated run as
    anomalous relative to itself) to drop the still-elevated shoulder
    points immediately around the true occlusion. Verified: the extreme
    part of the false bump (values 11.9-15.2 dB, matching Delta/Theta's own
    excursion) is removed, collapsing what was an ~82s gap down to a ~13s
    one (99.1-112.1s) for the true occlusion, while genuine wiggly
    variation (session range roughly 1.5-10.5 dB elsewhere, matching the
    source's "steady ~6-8 dB with small ripples" description) is preserved
    on both sides all the way up to the boundary.
    """
    arr = calib['arr']
    x0, x1 = calib['plot_x_range']
    y0, y1 = calib['plot_y_range']
    band_colors = calib['band_colors']
    band_names = list(band_colors.keys())
    t_from_x = calib['t_from_x']
    db_from_y = calib['db_from_y']

    sub = arr[y0:y1, x0:x1].astype(float)
    dists = np.stack([
        np.sqrt(((sub - np.array(band_colors[b]).reshape(1, 1, 3)) ** 2).sum(axis=2))
        for b in band_names
    ], axis=0)
    alpha_i = band_names.index('alpha')
    W = sub.shape[1]

    raw = []
    for col in range(W):
        d = dists[:, :, col]
        best_per_row = d.min(axis=0)
        band_per_row = d.argmin(axis=0)
        rows = np.where((band_per_row == alpha_i) & (best_per_row < color_tolerance))[0]
        if len(rows) == 0:
            continue
        good_rows = [r for r in rows if (sorted(d[:, r])[1] - sorted(d[:, r])[0]) >= margin]
        if not good_rows:
            continue
        good_rows = np.array(good_rows)
        weights = 1.0 / (d[alpha_i, good_rows] + 1.0)
        y_center = float(np.average(good_rows, weights=weights)) + y0
        t = t_from_x(col + x0)
        v = db_from_y(y_center)
        raw.append((t, v))
    return raw


def patch_alpha_occlusion_arc(bands):
    """
    NOTE (2026-08-12, third correction): the ~99.1-112.1s gap left by
    extract_alpha_margin_filtered's outlier rejection (genuine Beta/
    Delta-Theta line occlusion, see that function's docstring) was, up to
    this point, bridged by resample_canonical's plain linear interpolation
    -- a straight line, still a visible artifact against the rest of the
    trace even at only ~13s. The user judged (from the source screenshot)
    that the true shape through here is a smooth rounded arc, not a line,
    and asked for a cubic spline by hand rather than more tolerance/margin
    tuning. Fit a scipy CubicSpline through 6 clean anchor points on each
    side of the *whole* ambiguous stretch (83.9-94.7s before, 116.5-127.4s
    after -- deliberately wider than the 99.1-112.1s gap itself, since the
    raw points immediately flanking that gap, e.g. 99.1s=10.78 and
    112.1s=11.22, are themselves still part of the elevated shoulder, not
    clean baseline), then overwrite the canonical-grid points from 95.0s to
    116.0s with the spline's evaluation. Result is a gentle bump peaking
    ~9.9 dB around t=102s -- well below the original false-spike peak
    (15.2 dB) and the previous linear bridge's endpoints (~11 dB) -- and
    smooth (C2-continuous) at both splice points rather than a corner.
    """
    anchors_t = [83.876, 86.05, 88.224, 90.398, 92.571, 94.745,
                 116.483, 118.657, 120.831, 123.005, 125.178, 127.352]
    anchors_v = [8.051, 7.968, 8.058, 8.256, 8.606, 9.135,
                 9.043, 8.92, 8.522, 8.22, 8.0, 7.826]
    from scipy.interpolate import CubicSpline
    cs = CubicSpline(np.array(anchors_t), np.array(anchors_v))
    for t in np.arange(95.0, 116.01, 0.5):
        key = str(round(float(t), 1))
        if key in bands['alpha']:
            bands['alpha'][key] = round(float(cs(t)), 3)
    return bands


def main():
    eeg_calib = calibrate_eeg()
    raw = extract_band_traces(eeg_calib)
    raw['alpha'] = extract_alpha_margin_filtered(eeg_calib)
    raw['alpha'] = reject_outliers(raw['alpha'], window_s=25.0, max_dev=2.5)
    bands = {}
    for band in ['delta', 'theta', 'alpha', 'beta']:
        trace = reject_single_sample_spikes(reject_outliers(raw[band]))
        bands[band] = resample_canonical(trace)
        ts = sorted(float(k) for k in bands[band])
        print(f"{band}: {len(bands[band])} pts, t=[{ts[0]},{ts[-1]}]")
    bands = patch_alpha_occlusion_arc(bands)
    with open('data/session_87_85_pixel_extracted_0p5s.json', 'w') as f:
        json.dump(bands, f)

    calm_calib = calibrate_calm()
    calm_raw = extract_calm_trace(calm_calib)
    calm = resample_canonical(calm_raw)
    ts = sorted(float(k) for k in calm)
    print(f"calm: {len(calm)} pts, t=[{ts[0]},{ts[-1]}]")
    with open('data/session_87_85_calm_relative_0p5s.json', 'w') as f:
        json.dump(calm, f)


if __name__ == "__main__":
    main()

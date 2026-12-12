#!/usr/bin/env python3
"""
Pixel-based extraction for the "Mind" (calm score) trace chart -- a single
white line, distinct from the 4-color Brainwave Powerbands chart.

CALIBRATION: this chart has no numeric y-axis labels, but the project's
existing dataset schema (see SystemID_Signals_2026-07-30.xlsx README sheet)
defines calm_relative on a fixed -2..+2 scale: 0=neutral, negative=calm,
positive=active. The chart's own vertical Active/Neutral/Calm legend bar
(to the left of the curve) reveals exactly where those zone boundaries sit
in pixels: its color changes from light lavender (Active) to medium purple
(Neutral) exactly at the chart's TOP gridline, and from medium purple to
dark blue-purple (Calm) exactly at its BOTTOM gridline -- confirmed by
matching those two colors against the separate Active/Neutral/Calm legend
swatches printed below the chart. So:
    top gridline    = Active/Neutral boundary = score +1
    bottom gridline = Neutral/Calm boundary   = score  0
which gives two real calibration points for a linear pixel->score mapping,
the same way the Brainwave charts' gridlines calibrate dB. This is a
genuine calibration (not an arbitrary relative scale) even though the
chart never prints "+1" or "0" as text.

COVERAGE CAVEAT -- read this before comparing any computed percentage
against badge_pct:

FRONT of the trace (before this extraction's data starts, ~t=44-50s):
this is two different things stacked together. t=0 to ~t=38s is the
calibration phase, which the app never classifies into Active/Neutral/Calm
at all (excluded from dwell accounting and badge_pct by the app itself,
matching has_calibration_phase=True). Then there's a small extra sliver,
roughly ~38s to wherever this screenshot's window happens to start -- a
genuinely-trackable stretch that just isn't visible because of where the
chart was scrolled when captured. As a rule of thumb this sliver is 10
seconds or less.

This is specific to the calm/Mind trace. The Brainwave Powerbands charts
(EEG1/EEG2) do NOT have this problem -- EEG1 genuinely starts at t=0 and,
combined with EEG2's overlap, the pair gives complete coverage with no
missing front sliver. Don't carry this caveat over to the EEG extraction
pipeline; it only applies here, to the single-screenshot calm trace.

THIS MISSING FRONT SLIVER IS -- ALWAYS, BY CONSTRUCTION -- THE REASON A
PERCENTAGE COMPUTED FROM THE EXTRACTED TRACE WON'T EXACTLY MATCH badge_pct,
WHENEVER THE TWO DIFFER. Not "usually," not "mainly for high-scoring
sessions": always. The reasoning is mechanical, not probabilistic: badge_pct
is the app's own accounting over the full trackable session (everything
after calibration). The pixel-extracted trace covers everything in that
same window EXCEPT this sliver. Any Active/Neutral/Calm time that occurs
inside the visible portion of the trace is captured correctly and
contributes correctly to a computed percentage -- it cannot be a source of
mismatch, because it's measured, not missing. The only dwell time that
exists in badge_pct's calculation but NOT in the extracted trace is
whatever happened during this sliver. So a mismatch can only ever come
from there; there is no other place it could come from.

What DOES vary session to session is the SIZE of the resulting mismatch,
not its cause -- because the sliver's own content varies. In a session
that converges quickly and stays flat (e.g. "3_Ignitition", badge 94%,
Neutral dwell 8s: the visible trace enters right at the Active/Neutral
boundary and drops into Calm within ~10-15s), most or all of the session's
non-Calm dwell time is packed into that one sliver, so the mismatch can be
sizeable. In a session where the sliver itself settles into Calm almost
immediately, the mismatch will be tiny or negligible -- but it is still,
mechanically, the sliver that accounts for whatever mismatch exists.

TAIL of the trace: some screenshots are shifted left (toward the front) at
the cost of not reaching the session's actual end -- check each
screenshot's own last tick label rather than assuming it reaches the full
session length. Unlike the front gap, a truncated tail is NOT a blind
spot in the same sense: if the visible trace has already flattened into
Calm before the cutoff, the reasonable (and apparently badge_pct-consistent)
inference is that it continues flat through the rest of the session, not
that its state afterward is unknown.

Bottom line: if a calm percentage computed from the pixel-extracted trace
doesn't match badge_pct, the first thing to check is whether the missing
front sliver contains the session's post-calibration convergence -- that's
the usual explanation, not an extraction error.
"""
import numpy as np
from PIL import Image

WHITE_CURVE_COLOR = (235, 228, 240)  # approximate; brightness/saturation test matters more than exact RGB


def find_horizontal_lines(arr, x_range=None, y_range=None, min_count_frac=0.85, max_brightness=190):
    """
    Same approach as pixel_color_tracker's gridline finder: full-width
    grayish rows. Two things distinguish a genuine gridline from the white
    curve itself sitting flat for a long stretch (which happens often, since
    a high-scoring/near-100%-calm session's curve can be flat for most of
    the trace):
      - width: true gridlines span the full plot (~98-100%); a flat curve
        segment covers whatever fraction of the session it was flat for,
        which can still exceed a naive width threshold on a very calm
        session (confirmed on session 34_100, badge 100%: the flat curve
        spans ~89% of the width, above the 85% cutoff that sufficed for
        session 24_85's 60% case) -- so width alone isn't always enough;
      - brightness: the curve is near-pure white (min channel ~230+) even
        including anti-aliasing, while true gridlines are a much dimmer
        gray (min channel ~75-130 measured directly). max_brightness caps
        out the curve regardless of how much of the width it covers.
    """
    H, W = arr.shape[0], arr.shape[1]
    if x_range is None:
        x_range = (int(W * 0.12), int(W * 0.95))
    if y_range is None:
        y_range = (int(H * 0.45), H)
    x0, x1 = x_range
    min_count = min_count_frac * (x1 - x0)
    ys = []
    for y in range(*y_range):
        row = arr[y, x0:x1].astype(int)
        r, g, b = row[:, 0], row[:, 1], row[:, 2]
        mask = (r > 60) & (g > 60) & (b > 60) & (np.abs(r - g) < 30) & (np.abs(g - b) < 30) & (r < max_brightness)
        if mask.sum() > min_count:
            ys.append(y)
    if not ys:
        return ys
    merged = []
    cur = [ys[0]]
    for y in ys[1:]:
        if y - cur[-1] <= 20:
            cur.append(y)
        else:
            merged.append(cur[0])
            cur = [y]
    merged.append(cur[0])
    return merged


def find_x_ticks(arr, y_search_range, x_range=None, max_plausible_ticks=40):
    """
    Counts how many rows in the search window match each x-column, rather
    than picking a single "best" row -- ported from the same fix in
    pixel_color_tracker.py's find_x_ticks (confirmed necessary there on
    session 50_94: a single stray pixel at one row produced a phantom extra
    tick). This copy had the same "pick the best row" bug and hit the same
    failure mode on session 80_92, whose star/recovery icons (2 recoveries)
    sit right at the tick row and produced a spurious extra tick (161 and
    166 detected as separate ticks, only 5px apart -- a real tick mark
    persists across most of the search band, a one-row icon artifact
    doesn't). Requiring a column to appear in several rows before counting
    it as a tick filters the latter without a width threshold.
    """
    H, W = arr.shape[0], arr.shape[1]
    if x_range is None:
        x_range = (0, W)
    x0, x1 = x_range
    y0, y1 = y_search_range

    row_range = range(y0, min(y1, H))
    hit_counts = np.zeros(x1 - x0, dtype=int)
    for y in row_range:
        row = arr[y, x0:x1].astype(int)
        r, g, b = row[:, 0], row[:, 1], row[:, 2]
        mask = (r > 60) & (g > 60) & (b > 60) & (np.abs(r - g) < 30) & (np.abs(g - b) < 30)
        xs = np.where(mask)[0]
        if len(xs) > max_plausible_ticks:
            continue
        hit_counts[xs] += 1

    min_row_hits = min(3, len(row_range))
    persistent_xs = np.where(hit_counts >= min_row_hits)[0]
    if len(persistent_xs) == 0:
        return []
    groups = []
    cur = [persistent_xs[0]]
    for x in persistent_xs[1:]:
        if x - cur[-1] <= 3:
            cur.append(x)
        else:
            groups.append(int(np.mean(cur)))
            cur = [x]
    groups.append(int(np.mean(cur)))
    return groups


def find_active_neutral_boundary(arr, x0, y_zero, search_range=150, step_thresh=20):
    """
    The Active/Neutral boundary (score +1) is not always drawn as a
    full-width plot gridline -- confirmed on session 38_94, where only the
    Neutral/Calm (0) line and a lower axis-border line are actually drawn.
    It is still visible as a color change in the thin Active/Neutral/Calm
    legend bar a few px right of the plot's left edge: verified by matching
    each color block against the Active/Neutral/Calm legend swatches printed
    below the chart, the bar is a solid, nearly-constant color within each
    zone and steps to a distinctly different constant color at each zone
    boundary (confirmed step size ~30-35 in RGB distance vs <5 of pixel
    noise within a block). Starting from the known 0-line and walking
    upward, the first row-to-row jump above step_thresh is that boundary.
    Returns None if no such step is found within search_range (caller should
    fall back to a fixed spacing in that case).
    """
    x1 = x0 + 10
    prev = arr[y_zero - 6, x0:x1].astype(float).mean(axis=0)
    for y in range(y_zero - 7, y_zero - 7 - search_range, -1):
        cur = arr[y, x0:x1].astype(float).mean(axis=0)
        if np.sqrt(((cur - prev) ** 2).sum()) > step_thresh:
            return y + 1
        prev = cur
    return None


def calibrate_calm_trace(image_path, tick_time_values):
    """
    Calibrate the Mind/calm chart. Returns dict with:
    - score_from_y(y): pixel row -> calm score on the -2..+2 scale
                        (0=neutral/calm boundary, +1=active/neutral boundary)
    - t_from_x(x): pixel col -> time in seconds
    - plot_x_range, plot_y_range: pixel bounds to scan for the curve
    """
    img = Image.open(image_path)
    arr = np.array(img).astype(int)

    lines_y = find_horizontal_lines(arr)
    if len(lines_y) < 2:
        raise RuntimeError(
            f"Could not find the two zone-boundary gridlines in {image_path}: "
            f"{lines_y} (expected at least 2: active/neutral line, neutral/calm line)"
        )

    # lines_y is sorted top-to-bottom. When 3 lines are drawn, they are
    # [+1 boundary, 0 boundary, bottom axis border] -- confirmed by matching
    # the legend-bar color on either side of each line against the
    # Active/Neutral/Calm legend swatches (sessions 45, 24_85). When only 2
    # lines are drawn, they are NOT [+1, 0] as originally assumed here --
    # confirmed on session 38_94 by the same color-matching method plus
    # cross-checking against the visible curve position vs. the session's own
    # dwell-time badge: the chart simply doesn't draw a gridline at score +1
    # at all in that rendering. What IS drawn is [0 boundary, bottom axis
    # border]. Treating line[0] as +1 in that case silently shifted every
    # score by a full zone width (~48-49px) and could flip the sign of the
    # dominant zone for a mostly-Calm session.
    has_separate_axis_line = len(lines_y) >= 3
    if has_separate_axis_line:
        y_plus1 = lines_y[0]
        y_zero = lines_y[1]
        y_axis_bottom = lines_y[2]
    else:
        y_zero = lines_y[0]
        y_axis_bottom = lines_y[1]
        y_plus1 = None  # resolved below, once plot_x_range is known

    # Ticks sit close beneath whichever line we're using as the search
    # anchor -- confirmed on session 38_94 (no separate axis line) that the
    # true ticks are still only ~1-13px below y_zero, well within a modest
    # margin. Keep this margin narrow either way: widening it much further
    # starts overlapping bird-reward icon rows lower in the image, which are
    # themselves small enough to slip past the tick-count/width filters and
    # get mistaken for additional tick marks.
    ticks_x = find_x_ticks(arr, y_search_range=(y_axis_bottom + 2, y_axis_bottom + 25))
    if len(ticks_x) != len(tick_time_values):
        raise RuntimeError(
            f"Tick count mismatch in {image_path}: found {ticks_x}, "
            f"expected {len(tick_time_values)} values {tick_time_values}"
        )

    ticks_x_arr = np.array(ticks_x, dtype=float)
    tick_t_arr = np.array(tick_time_values, dtype=float)
    A = np.vstack([ticks_x_arr, np.ones_like(ticks_x_arr)]).T
    (a, b), *_ = np.linalg.lstsq(A, tick_t_arr, rcond=None)
    max_residual_s = float(np.max(np.abs((a * ticks_x_arr + b) - tick_t_arr)))
    if max_residual_s > 1.0:
        raise RuntimeError(f"Time-axis fit residual too large ({max_residual_s:.2f}s) for {image_path}")

    def t_from_x(x):
        return a * x + b

    # plot area: x-extent of the bottom axis line, y-extent from a bit above
    # the top (Active/Neutral) gridline down to the bottom axis border
    row = arr[y_axis_bottom].astype(int)
    r, g, bcol = row[:, 0], row[:, 1], row[:, 2]
    mask = (r > 60) & (g > 60) & (bcol > 60) & (np.abs(r - g) < 30) & (np.abs(g - bcol) < 30)
    xs = np.where(mask)[0]
    plot_x_range = (int(xs.min()), int(xs.max()))

    if y_plus1 is None:
        y_plus1 = find_active_neutral_boundary(arr, plot_x_range[0] + 2, y_zero)
        if y_plus1 is None:
            # Fallback: the +1-to-0 gap measured (via the same legend-bar
            # color match) on sessions with a real +1 gridline is ~48-49px;
            # use that rather than silently mis-scaling the whole trace.
            y_plus1 = y_zero - 49

    def score_from_y(y):
        return (y_zero - y) / (y_zero - y_plus1)

    # Margin above the top gridline lets the curve be tracked even where it
    # peaks slightly above that reference line -- but too generous a margin
    # reaches into the "97% Calm" header text above the chart (confirmed by
    # direct inspection: text pixels stop appearing by ~55px above y_plus1),
    # which is bright/white enough to falsely match the curve-detection
    # filter and produced a sharp spurious oscillation in an early version
    # of this extraction. Keep the margin comfortably inside that gap.
    # The bottom of the scan is the axis-border line itself: confirmed on
    # session 38_94 that the x-axis tick-label text ("1:00", "1:30", ...)
    # sits just below that line and is bright/white enough to pass the same
    # strict curve-color filter, producing sharp false square-wave spikes if
    # the scan reaches that far. Stopping exactly at the border line keeps
    # the label text out while still covering every legitimate Calm dip seen
    # so far (the border line sits well below the flattened-Calm resting
    # value in every session checked).
    scan_bottom = y_axis_bottom
    plot_y_range = (max(0, y_plus1 - 40), scan_bottom)

    return {
        'arr': arr,
        'score_from_y': score_from_y,
        't_from_x': t_from_x,
        'plot_x_range': plot_x_range,
        'plot_y_range': plot_y_range,
        'lines_y': lines_y,
        'ticks_x': ticks_x,
    }


def extract_calm_trace(calib, brightness_thresh=210, max_saturation=20, bar_margin_px=15):
    """
    Scan each pixel column for the curve, which is nearly PURE WHITE
    (min channel > 210, max-min < 20) -- much stricter than "any light,
    low-saturation pixel", because two other chart elements pass a looser
    test and corrupted the trace before this was tightened:
      - the horizontal reference gridlines, which are a grayish-lavender
        ~(196,187,206): bright enough and low-saturation enough to pass a
        loose white filter, but with min-channel ~187 (well under a true
        white curve's ~240) and a bit more saturated;
      - the vertical Active/Neutral/Calm gradient legend bar at the very
        left edge of the chart, similarly light lavender.
    Both were getting included in the weighted average alongside genuine
    curve pixels, dragging the estimated position toward gridline rows and
    producing sharp spurious spikes. `bar_margin_px` additionally skips the
    first few columns outright, since the legend bar spans a solid block of
    rows there, not just a thin line -- color filtering alone leaves it
    dominating the (few) qualifying pixels in those columns.
    Returns list of (time_s, relative_value).
    """
    arr = calib['arr']
    x0, x1 = calib['plot_x_range']
    y0, y1 = calib['plot_y_range']
    score_from_y = calib['score_from_y']
    t_from_x = calib['t_from_x']

    x0_scan = x0 + bar_margin_px
    trace = []
    sub = arr[y0:y1, x0_scan:x1].astype(int)
    H, W, _ = sub.shape
    for col in range(W):
        column = sub[:, col]
        brightness = column.min(axis=1)  # require ALL channels bright (true white)
        sat = column.max(axis=1) - column.min(axis=1)
        mask = (brightness > brightness_thresh) & (sat < max_saturation)
        rows = np.where(mask)[0]
        if len(rows) == 0:
            continue
        weights = column[rows].min(axis=1).astype(float)
        y_center = float(np.average(rows, weights=weights)) + y0
        x_px = col + x0_scan
        trace.append((t_from_x(x_px), score_from_y(y_center)))
    return trace


def resample_uniform(trace, t_start, t_end, dt):
    if len(trace) < 2:
        return {}
    trace_sorted = sorted(trace, key=lambda p: p[0])
    ts = np.array([p[0] for p in trace_sorted])
    vs = np.array([p[1] for p in trace_sorted])
    ts_unique, idx = np.unique(ts, return_index=True)
    vs_unique = vs[idx]
    grid = np.round(np.arange(t_start, t_end + 1e-9, dt), 2)
    valid = (grid >= ts_unique[0]) & (grid <= ts_unique[-1])
    result = {}
    if valid.sum() > 0:
        vals = np.interp(grid[valid], ts_unique, vs_unique)
        for t, v in zip(grid[valid], vals):
            result[round(float(t), 1)] = float(v)
    return result

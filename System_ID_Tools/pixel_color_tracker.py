#!/usr/bin/env python3
"""
Pixel-based color-tracking extraction for EEG Brainwave Powerbands screenshots.

Method:
1. Calibrate pixel->time (x-axis) and pixel->dB (y-axis) using detected
   gridlines and axis tick marks (measured directly from the image, not assumed).
2. For every pixel column, scan the column vertically and find pixels whose
   color matches each band's legend color within a tolerance.
3. Convert matched pixel y-position to a dB value -> gives a dense
   (~7.4 samples/sec) ground-truth trace per band, directly read from the
   actual rendered curve (no manual reading, no guessing).
4. Resample the dense trace onto a uniform time grid via linear interpolation
   between the real extracted points (not synthetic/estimated anchors).
"""
import numpy as np
from PIL import Image

# Fallback reference colors (measured from session 45's screenshots). Used only
# if per-image legend-dot auto-detection (detect_band_colors) fails to find
# all four dots -- normally each image supplies its OWN measured colors, since
# JPEG compression/lighting can shift slightly screenshot to screenshot.
BAND_COLORS = {
    'delta': (46.5, 180.9, 169.0),
    'theta': (72.5, 206.4, 249.9),
    'alpha': (69.0, 130.9, 223.6),
    'beta':  (156.5, 108.5, 247.7),
}
BAND_ORDER = ['delta', 'theta', 'alpha', 'beta']  # fixed left-to-right legend order in this app's UI

# 5th band, shown by this app on some charts as a "Gamma" pill after Beta.
# Not part of BAND_ORDER/detect_band_colors' 4-blob legend scan (most charts
# don't show it, and its own legend swatch has so far always been cropped
# off-frame in every session we've seen it in) -- calibrate_image adds it
# separately, on request, via include_gamma=True. Reference sampled directly
# from the one clearly-visible Gamma swatch found so far (80_92_EEG2.jpg).
GAMMA_COLOR = (177.5, 153.7, 222.9)

COLOR_TOLERANCE = 45.0  # max Euclidean RGB distance to count as a match (legacy, unused by extract_band_traces)
FADE_TOLERANCE = 95.0   # wider cap used by nearest-band classification, to survive edge/vignette fade


def detect_band_colors(arr, y_search_range=(150, 260)):
    """
    Auto-detect the four legend-dot colors directly from THIS image, rather
    than trusting a fixed constant measured from a different screenshot.
    JPEG compression and capture conditions can shift exact RGB values
    slightly between screenshots, so re-measuring per image is more robust
    than hardcoding one session's sample.

    Scans the legend row for small saturated color blobs (the dots), which
    are easy to tell apart from the background/white pill borders/text by
    requiring both a minimum color saturation and a minimum brightness.
    Returns a dict {band_name: (r,g,b)} using BAND_ORDER for the fixed
    left-to-right legend layout, or None if it couldn't confidently find
    exactly 4 blobs (caller should fall back to BAND_COLORS).
    """
    y0, y1 = y_search_range
    candidates = []  # (median_blob_width, y, blobs)
    for y in range(y0, y1):
        row = arr[y].astype(int)
        r, g, b = row[:, 0], row[:, 1], row[:, 2]
        sat = row.max(axis=1) - row.min(axis=1)
        bright = row.max(axis=1)
        mask = (sat > 40) & (bright > 90) & (bright < 250)
        xs = np.where(mask)[0]
        if len(xs) == 0:
            continue
        blobs = []
        cur = [xs[0]]
        for x in xs[1:]:
            if x - cur[-1] <= 3:
                cur.append(x)
            else:
                blobs.append(cur)
                cur = [x]
        blobs.append(cur)
        blobs = [bl for bl in blobs if 4 <= len(bl) <= 40]  # plausible dot width
        if len(blobs) == 4:
            widths = [len(bl) for bl in blobs]
            candidates.append((float(np.median(widths)), y, blobs))

    if not candidates:
        return None

    # The row cutting through the vertical CENTER of the circular dots has
    # the widest cross-section (edge rows are mostly anti-aliased boundary
    # pixels, which under-saturate the sampled color) -- so prefer max width,
    # not just the first row that happened to find 4 blobs.
    _, y, blobs = max(candidates, key=lambda c: c[0])
    best_row_blobs = (y, blobs)

    y, blobs = best_row_blobs
    blobs_sorted = sorted(blobs, key=lambda bl: np.mean(bl))
    colors = {}
    for band, bl in zip(BAND_ORDER, blobs_sorted):
        xs = np.array(bl)
        patch = arr[y - 2:y + 3, xs.min():xs.max() + 1].reshape(-1, 3).astype(float)
        colors[band] = tuple(patch.mean(axis=0))
    return colors


def find_horizontal_gridlines(arr, x_range=None, y_range=None, min_count_frac=0.65):
    """
    Return sorted list of y pixel rows that are full-width grayish gridlines.
    x_range/y_range default to fractions of THIS image's actual dimensions
    rather than fixed pixel constants -- screenshots from this app have been
    observed to vary in height even between two images of the same session
    (e.g. one EEG1/EEG2 pair was 1193px vs 1222px tall), so hardcoded pixel
    bounds silently break or mis-scan on a differently-sized capture.
    """
    H, W = arr.shape[0], arr.shape[1]
    if x_range is None:
        x_range = (int(W * 0.14), int(W * 0.98))
    if y_range is None:
        y_range = (int(H * 0.20), H)
    x0, x1 = x_range
    min_count = min_count_frac * (x1 - x0)
    ys = []
    for y in range(*y_range):
        row = arr[y, x0:x1].astype(int)
        r, g, b = row[:, 0], row[:, 1], row[:, 2]
        mask = (r > 60) & (g > 60) & (b > 60) & (np.abs(r - g) < 30) & (np.abs(g - b) < 30)
        if mask.sum() > min_count:
            ys.append(y)

    # Merge nearby rows into a single gridline. Real gridlines in this app
    # are on the order of ~100+ px apart, so a separate axis-border line
    # sitting just a few (up to ~20) px from the true bottom gridline is
    # clearly the SAME conceptual line, not a distinct dB value -- without
    # merging these, a spuriously tiny gap corrupts the "evenly spaced"
    # sanity check downstream (this is exactly what the bottom axis border
    # in session 54's screenshots turned out to be).
    if not ys:
        return ys
    merged = []
    cur = [ys[0]]
    for y in ys[1:]:
        if y - cur[-1] <= 20:
            cur.append(y)
        else:
            merged.append(cur[0])  # keep the first (topmost) of the group -- an
            cur = [y]               # axis-border duplicate sits just BELOW the
    merged.append(cur[0])           # true gridline, not centered on it
    return merged


def find_x_ticks(arr, y_search_range, x_range=None):
    """
    Return grouped x pixel centers of tick marks below the x-axis.
    y_search_range: (lo, hi) rows to scan for the tick-mark row -- ticks sit
    a few pixels below the bottom gridline, so the caller passes a small
    window relative to the ALREADY-DETECTED bottom gridline position rather
    than a fixed absolute row (which breaks the moment image height varies).

    Counts how many rows in that window match each x-column, rather than
    picking a single "best" row -- confirmed necessary on session 50_94: one
    stray JPEG-compression pixel matched the tick-color filter at exactly
    one row, sitting between two real ticks, and that row happened to have
    the most total matches, so the old "pick the best row" approach reported
    a phantom 6th tick. A real tick mark is a short VERTICAL line spanning
    most/all of the search band (confirmed: the genuine ticks in that same
    image persisted across all 18+ rows checked), while a single-row
    artifact like this only ever appears once. Requiring a column to appear
    in at least a few rows before counting it as a tick filters the latter
    without needing a width threshold (real single-pixel-wide anti-aliased
    ticks are still fine, since it's row-persistence being checked, not
    column-width).
    """
    H, W = arr.shape[0], arr.shape[1]
    if x_range is None:
        x_range = (0, W)
    x0, x1 = x_range
    y0, y1 = y_search_range
    # A continuous gridline/axis-border row (nearly full width) can fall
    # inside this window too (e.g. a border line just below the true 0 dB
    # gridline) and would otherwise win "most matches" over the real,
    # sparse tick marks -- cap out at a small absolute count so only
    # discrete short marks are considered, never a near-continuous line.
    max_plausible_ticks = 40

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


def calibrate_image(image_path, tick_time_values, db_scale_top, db_scale_bottom=0.0,
                     gridline_y_range=None, include_gamma=False):
    """
    Calibrate an EEG screenshot: returns dict with
    - db_from_y(y): function pixel-row -> dB value
    - t_from_x(x): function pixel-col -> time in seconds
    - plot_x_range, plot_y_range: pixel bounds of the plot area
    tick_time_values: list of time values (seconds) corresponding to the
                       detected tick marks, in left-to-right order.
    db_scale_top: the dB value of the TOP gridline, read directly off this
                  screenshot's y-axis label (e.g. "16 dB"). This is NOT
                  constant across sessions -- the app appears to autoscale
                  the y-axis to the data range, so session 45 used a 0-19
                  scale while session 54 uses 0-16. There's no OCR available
                  in this environment (network-restricted), so this must be
                  read visually from the image and passed in explicitly --
                  same as tick_time_values already is for the x-axis. A
                  wrong value here would silently corrupt every dB reading,
                  so it's a required argument, not a default.
    gridline_y_range: optional (y0, y1) passed straight to
                  find_horizontal_gridlines, to exclude a spurious extra line
                  above the topmost labeled gridline. Confirmed on session
                  39_87 (both EEG1 and EEG2): the plot renders 6 full-width
                  gridlines, but the topmost sits ~173px above the next one
                  while the remaining 5 are uniformly ~135px apart matching
                  the 5 visible integer labels (15,11,7,3,-1) exactly -- i.e.
                  that top line is the axis's rendered ceiling, not a 6th
                  labeled step in the same 4dB sequence. Passing db_scale_top
                  for the 5 reliable lines while that 6th one is still being
                  auto-detected corrupts the whole scale. Leave None for the
                  normal case (all detected gridlines are evenly spaced).
    db_scale_bottom: the dB value of the BOTTOM gridline. Defaults to 0.0
                  since most sessions bottom out there, but some (e.g.
                  session 24_85, scale -1..24) don't -- read this off the
                  screenshot's bottom label the same way as db_scale_top,
                  don't assume it's always zero.
    include_gamma: if True, adds a 'gamma' entry to the returned band_colors
                  (using GAMMA_COLOR, since its legend swatch is never
                  visible in practice) so extract_band_traces/_assigned pick
                  up a 5th trace. Off by default -- most existing extraction
                  scripts want exactly the 4 standard bands.
    """
    img = Image.open(image_path)
    arr = np.array(img).astype(int)

    gridlines_y = find_horizontal_gridlines(arr, y_range=gridline_y_range)

    if len(gridlines_y) < 2:
        raise RuntimeError(f"Could not find gridlines in {image_path}: {gridlines_y}")

    # tick marks sit a few pixels below the bottom (0 dB) gridline -- search
    # a small window below it rather than a fixed absolute row, since exact
    # offset/image height varies between screenshots.
    ticks_x = find_x_ticks(arr, y_search_range=(gridlines_y[-1] + 2, gridlines_y[-1] + 35))
    if len(ticks_x) != len(tick_time_values):
        raise RuntimeError(
            f"Tick count mismatch in {image_path}: found {ticks_x}, "
            f"expected {len(tick_time_values)} values {tick_time_values}"
        )

    # Sanity check: gridlines should be roughly evenly spaced. A skipped or
    # spuriously-detected gridline (e.g. from a legend outline bleeding into
    # the search band) would silently corrupt the whole dB calibration
    # downstream, so catch it here instead of producing bad data quietly.
    if len(gridlines_y) >= 3:
        gaps = np.diff(gridlines_y)
        if gaps.max() > 1.6 * gaps.min():
            raise RuntimeError(
                f"Gridlines in {image_path} are not evenly spaced ({gridlines_y}) "
                f"-- calibration likely corrupted, refusing to proceed."
            )

    # Sanity check: tick marks should be evenly spaced too (equal time steps).
    if len(ticks_x) >= 3:
        tgaps = np.diff(ticks_x)
        if tgaps.max() > 1.5 * tgaps.min():
            raise RuntimeError(
                f"Tick marks in {image_path} are not evenly spaced ({ticks_x}) "
                f"-- x-axis calibration likely corrupted, refusing to proceed."
            )

    # dB calibration: top gridline = db_scale_top, bottom gridline = db_scale_bottom (evenly spaced)
    y_top, y_bottom = gridlines_y[0], gridlines_y[-1]
    db_top, db_bottom = float(db_scale_top), float(db_scale_bottom)

    def db_from_y(y):
        return db_bottom + (y_bottom - y) * (db_top - db_bottom) / (y_bottom - y_top)

    def y_from_db(db):
        return y_bottom - (db - db_bottom) * (y_bottom - y_top) / (db_top - db_bottom)

    # Sanity check: with the correct db_scale_top, every intermediate
    # gridline's computed dB value should land close to an integer (that's
    # what's rendered as its label) -- allowing up to 0.45 slack since the
    # app rounds the evenly-spaced true value to the nearest integer label,
    # which can itself be up to 0.5 off. If db_scale_top was misread, the
    # error compounds across gridlines and exceeds this margin -- catch it
    # here instead of quietly extracting from a mis-scaled y-axis.
    for gy in gridlines_y[1:-1]:
        val = db_from_y(gy)
        if abs(val - round(val)) > 0.45:
            raise RuntimeError(
                f"Gridline at y={gy} in {image_path} evaluates to {val:.2f} dB with "
                f"db_scale_top={db_scale_top}, which doesn't land near an integer label "
                f"-- db_scale_top was likely misread from the screenshot."
            )

    # time calibration: linear fit through tick marks
    ticks_x_arr = np.array(ticks_x, dtype=float)
    tick_t_arr = np.array(tick_time_values, dtype=float)
    # least squares line: t = a*x + b
    A = np.vstack([ticks_x_arr, np.ones_like(ticks_x_arr)]).T
    (a, b), residuals, _, _ = np.linalg.lstsq(A, tick_t_arr, rcond=None)
    fit_check = a * ticks_x_arr + b
    max_residual_s = float(np.max(np.abs(fit_check - tick_t_arr))) if len(ticks_x_arr) else 0.0
    if max_residual_s > 1.0:
        raise RuntimeError(
            f"Time-axis calibration fit for {image_path} has {max_residual_s:.1f}s "
            f"residual error against the provided tick_time_values {tick_time_values} "
            f"-- check that the tick labels actually match this screenshot."
        )

    def t_from_x(x):
        return a * x + b

    # plot area: full width spanned by the bottom gridline
    row = arr[y_bottom].astype(int)
    r, g, bcol = row[:, 0], row[:, 1], row[:, 2]
    mask = (r > 60) & (g > 60) & (bcol > 60) & (np.abs(r - g) < 30) & (np.abs(g - bcol) < 30)
    xs = np.where(mask)[0]
    plot_x_range = (int(xs.min()), int(xs.max()))
    plot_y_range = (int(y_top) - 20, int(y_bottom) + 5)  # allow a bit above top gridline

    # Per-image legend color detection: more robust than a hardcoded palette
    # since JPEG artifacts/capture conditions vary screenshot to screenshot.
    # Validate each detected color by SELF-CONSISTENCY against this image's
    # own plot pixels (does some pixel in the actual curve area come close
    # to this color?) rather than by distance from the fixed reference
    # constant. The reference is only a rough guide from one other session's
    # screenshot -- on session 37_90 the reference theta/beta colors were
    # themselves ~45-60 units off from this image's true rendered colors
    # (compression/rendering drift), which silently made theta's best
    # achievable match sit right at the strict-match cutoff and meant NO
    # column in the whole image ever had all 4 bands cleanly resolved --
    # collapsing the bidirectional tracker's seed search and leaving it to
    # cold-start in an ambiguous region, where Delta drifted onto Beta's
    # curve. Self-consistency catches this: a genuinely-detected legend
    # color should match real curve pixels closely regardless of how far it
    # sits from another session's reference.
    detected = detect_band_colors(arr)
    band_colors = dict(BAND_COLORS)
    plot_sub = arr[plot_y_range[0]:plot_y_range[1], plot_x_range[0]:plot_x_range[1]].astype(float)
    for band in BAND_ORDER:
        ref = np.array(BAND_COLORS[band])
        candidate = np.array(detected[band]) if detected is not None else None
        if candidate is not None:
            # Identity cross-check: a genuinely-correct detection for THIS
            # band should be closer to this band's own reference color than
            # to any OTHER band's reference. Confirmed necessary on session
            # 42_32, where the legend's Beta pill was cropped out of the
            # screenshot -- detect_band_colors still found 4 blobs (silently
            # grabbing a wrong/duplicate one), and the "self-consistency"
            # check below passed anyway because the wrong color legitimately
            # matched a DIFFERENT band's real curve pixels (detected 'alpha'
            # was actually Theta's color, detected 'beta' was actually
            # Alpha's color -- both closely matched real pixels, just not the
            # ones for their claimed label). That silently swapped/dropped
            # bands with no warning. This check catches it before the
            # self-consistency test gets a chance to be fooled the same way.
            own_dist = np.sqrt(((candidate - ref) ** 2).sum())
            other_dists = {ob: np.sqrt(((candidate - np.array(BAND_COLORS[ob])) ** 2).sum())
                           for ob in BAND_ORDER if ob != band}
            closest_other = min(other_dists, key=other_dists.get)
            # Require a clear margin (30%), not just "marginally closer" --
            # confirmed on sessions 38_94/41_97 that Theta's own_dist (~49)
            # can sit only a few units above Alpha's reference distance
            # (~46) just from ordinary JPEG/compression drift, with the
            # detected color still being genuinely correct. Session 42_32's
            # actual misidentification was never marginal (55 vs 37, and
            # 95.6 vs 13.2 -- 1.5x-7x, not 1.08x), so a 30% margin catches
            # the real failure without flagging normal per-image drift.
            if other_dists[closest_other] * 1.3 < own_dist:
                print(f"WARNING: detected legend color for '{band}' in {image_path} "
                      f"({tuple(round(c) for c in candidate)}) is much closer to reference "
                      f"'{closest_other}' ({other_dists[closest_other]:.1f}) than to reference "
                      f"'{band}' ({own_dist:.1f}) -- likely a misidentified legend blob "
                      f"(e.g. a cropped-off pill shifting the detection). Falling back.")
            else:
                self_match = np.sqrt(((plot_sub - candidate) ** 2).sum(axis=2)).min()
                if self_match < 25:
                    band_colors[band] = tuple(candidate)
                    continue
                print(f"WARNING: detected legend color for '{band}' in {image_path} "
                      f"({tuple(round(c) for c in candidate)}) doesn't closely match any pixel "
                      f"in this image's own plot area (best={self_match:.1f}) -- falling back.")
        ref_match = np.sqrt(((plot_sub - ref) ** 2).sum(axis=2)).min()
        if ref_match >= 25:
            print(f"WARNING: reference color for '{band}' in {image_path} also doesn't "
                  f"closely match this image's plot area (best={ref_match:.1f}) -- "
                  f"extraction for this band may be unreliable.")

    if include_gamma:
        gamma_ref = np.array(GAMMA_COLOR)
        gamma_match = np.sqrt(((plot_sub - gamma_ref) ** 2).sum(axis=2)).min()
        if gamma_match >= 25:
            print(f"WARNING: GAMMA_COLOR reference doesn't closely match this image's plot "
                  f"area (best={gamma_match:.1f}) -- gamma extraction may be unreliable.")
        band_colors['gamma'] = GAMMA_COLOR

    return {
        'arr': arr,
        'db_from_y': db_from_y,
        'y_from_db': y_from_db,
        't_from_x': t_from_x,
        'plot_x_range': plot_x_range,
        'plot_y_range': plot_y_range,
        'gridlines_y': gridlines_y,
        'ticks_x': ticks_x,
        'band_colors': band_colors,
    }


def extract_band_traces(calib):
    """
    Scan every pixel column in the plot area.

    Primary pass: independent per-band strict matching (dist < COLOR_TOLERANCE).
    This is the clean, low-noise path used for the vast majority of columns.

    Fallback pass: a column that has NO strict match for a given band (e.g.
    the chart's edge/vignette fade desaturates the curve near x=max) is
    re-checked with nearest-band-wins classification out to FADE_TOLERANCE,
    but ONLY for that band in that column, and only if this band is in fact
    the closest of the four candidates at that pixel. This bridges genuine
    gaps without loosening the threshold everywhere else (which would just
    inject high-frequency color-noise into otherwise-clean traces like Alpha).
    """
    arr = calib['arr']
    x0, x1 = calib['plot_x_range']
    y0, y1 = calib['plot_y_range']
    db_from_y = calib['db_from_y']
    t_from_x = calib['t_from_x']

    band_colors = calib['band_colors']
    band_names = list(band_colors.keys())  # includes 'gamma' if calibrate_image(include_gamma=True)
    traces = {band: [] for band in band_names}

    sub = arr[y0:y1, x0:x1].astype(float)  # shape (H, W, 3)
    H, W, _ = sub.shape

    dists = np.stack([
        np.sqrt(((sub - np.array(band_colors[b]).reshape(1, 1, 3)) ** 2).sum(axis=2))
        for b in band_names
    ], axis=0)  # (4, H, W)

    strict_match = dists < COLOR_TOLERANCE                # (4, H, W)
    nearest_band_idx = np.argmin(dists, axis=0)            # (H, W)
    nearest_band_dist = np.min(dists, axis=0)               # (H, W)
    fallback_ok = nearest_band_dist < FADE_TOLERANCE

    for bi, band in enumerate(band_names):
        for col in range(W):
            rows = np.where(strict_match[bi, :, col])[0]
            dist_source = dists[bi]
            if len(rows) == 0:
                # fallback: pixels in this column whose closest band is `band`
                # (i.e. this band is genuinely the best explanation, just faded)
                rows = np.where(fallback_ok[:, col] & (nearest_band_idx[:, col] == bi))[0]
                if len(rows) == 0:
                    continue
            d = dist_source[rows, col]
            weights = 1.0 / (d + 1.0)
            y_center = float(np.average(rows, weights=weights)) + y0
            x_px = col + x0
            t = t_from_x(x_px)
            db = db_from_y(y_center)
            traces[band].append((t, db))

    return traces


def _cluster_rows(rows, dist_by_row, max_gap=2):
    """Group sorted row indices into contiguous clusters (gap <= max_gap px).
    Returns list of (centroid_y, avg_dist) per cluster."""
    if len(rows) == 0:
        return []
    clusters = []
    cur = [rows[0]]
    for r in rows[1:]:
        if r - cur[-1] <= max_gap:
            cur.append(r)
        else:
            clusters.append(cur)
            cur = [r]
    clusters.append(cur)

    result = []
    for c in clusters:
        c = np.array(c)
        d = dist_by_row[c]
        w = 1.0 / (d + 1.0)
        centroid = float(np.average(c, weights=w))
        avg_dist = float(np.mean(d))
        result.append((centroid, avg_dist))
    return result


def extract_band_traces_tracked(calib, max_jump_db=2.5, history_len=5, seed_db=None):
    """
    Column-by-column CONTINUITY TRACKING extraction (the pixel-level version
    of the reverse-tracker idea): rather than blindly taking the best color
    match in each column independently, follow each band's curve as a
    connected path. At each column, of all candidate color-matched clusters
    (strict first, relaxed-fade fallback if none), pick the one nearest to
    where the curve has recently been (median of last `history_len` accepted
    positions). This prevents a single anti-aliased/occlusion-blended pixel
    that happens to be close to another band's color from hijacking the
    trace for a column or two, which was the source of the high-frequency
    spike-and-reversal glitches seen with pure independent color matching.
    A candidate more than max_jump_db away from the recent trajectory is
    rejected outright (treated as a gap) rather than accepted as a jump.
    """
    arr = calib['arr']
    x0, x1 = calib['plot_x_range']
    y0, y1 = calib['plot_y_range']
    db_from_y = calib['db_from_y']
    t_from_x = calib['t_from_x']

    # px-per-dB from the calibration's own gridline spacing (for max_jump conversion).
    # Must use this image's ACTUAL dB range (db_from_y already encodes it via
    # db_scale_top/db_scale_bottom), not a hardcoded constant -- a fixed 19.0
    # here silently mis-scaled the jump tolerance for any session using a
    # different range (e.g. session 24_85's -1..24 is a 25 dB span, not 19),
    # making incorrect jumps too easy to accept during band crossings.
    gy = calib['gridlines_y']
    db_range = abs(db_from_y(gy[0]) - db_from_y(gy[-1]))
    px_per_db = (gy[-1] - gy[0]) / db_range
    max_jump_px = max_jump_db * px_per_db

    band_colors = calib['band_colors']
    band_names = list(band_colors.keys())  # includes 'gamma' if calibrate_image(include_gamma=True)
    traces = {band: [] for band in band_names}

    sub = arr[y0:y1, x0:x1].astype(float)
    H, W, _ = sub.shape

    dists = np.stack([
        np.sqrt(((sub - np.array(band_colors[b]).reshape(1, 1, 3)) ** 2).sum(axis=2))
        for b in band_names
    ], axis=0)  # (4, H, W)

    # Mutually-exclusive classification: each pixel is claimed by whichever
    # band it is CLOSEST to, never by more than one. This matters most right
    # where two curves cross or run close together -- an anti-aliased blend
    # pixel between e.g. Delta and Theta's lines can independently satisfy
    # BOTH bands' own color thresholds (their reference colors are only
    # ~89 apart in RGB space, well under double the strict tolerance), which
    # let both trackers lock onto the same pixel at a crossing and then
    # continuity kept them glued together afterward -- the "Delta and Theta
    # merge near 0:35" symptom. Requiring strict-tier acceptance to ALSO be
    # the nearest of the four bands (not just independently close enough)
    # forces each blended pixel to resolve to exactly one band.
    nearest_band_idx = np.argmin(dists, axis=0)
    nearest_band_dist = np.min(dists, axis=0)
    strict_match = np.zeros_like(dists, dtype=bool)
    for bi in range(len(band_names)):
        strict_match[bi] = (nearest_band_idx == bi) & (nearest_band_dist < COLOR_TOLERANCE)
    fallback_ok = nearest_band_dist < FADE_TOLERANCE

    from collections import deque

    for bi, band in enumerate(band_names):
        history = deque(maxlen=history_len)
        # seed history from a known-good reference (e.g. the other overlapping
        # image's already-validated trace) instead of blindly trusting
        # whichever cluster has the best raw color match in column 0. Without
        # this, an ambiguous/occluded first column can seed onto the WRONG
        # band's curve entirely, and continuity tracking will then dutifully
        # follow that wrong curve for the rest of the image since it looks
        # self-consistent from that point on.
        if seed_db is not None and band in seed_db and seed_db[band] is not None:
            seed_row = calib['y_from_db'](seed_db[band]) - y0
            history.append(seed_row)
        dist_source = dists[bi]

        for col in range(W):
            strict_rows = np.where(strict_match[bi, :, col])[0]
            clusters = _cluster_rows(strict_rows, dist_source[:, col])

            if not clusters:
                fb_rows = np.where(fallback_ok[:, col] & (nearest_band_idx[:, col] == bi))[0]
                clusters = _cluster_rows(fb_rows, dist_source[:, col])

            if not clusters:
                continue  # gap - leave for interpolation downstream

            if history:
                ref_y = float(np.median(history))
                # pick cluster nearest to established trajectory
                centroid, avg_dist = min(clusters, key=lambda c: abs(c[0] - ref_y))
                if abs(centroid - ref_y) > max_jump_px:
                    continue  # candidate too far from recent trajectory - reject as gap
            else:
                # no trajectory yet - seed with the single best color match
                centroid, avg_dist = min(clusters, key=lambda c: c[1])

            history.append(centroid)
            y_center = centroid + y0
            x_px = col + x0
            t = t_from_x(x_px)
            db = db_from_y(y_center)
            traces[band].append((t, db))

    return traces


def extract_band_traces_linear(calib, max_jump_db=2.5, trend_window=4, min_trend_points=2, seed_db=None):
    """
    Column-by-column tracking, like extract_band_traces_tracked, but biased
    toward the recent LINEAR trajectory (least-squares slope over the last
    `trend_window` accepted points) instead of just the flat median of recent
    positions. This matters specifically at gridline-number-label occlusions
    and close band crossings (see the 46_80/47_90 "lane switching" defects):
    a flat-median reference has no opinion about where a steeply-rising or
    -falling curve is headed next, so it will accept an equally-plausible but
    wrong candidate near its last few points just as readily as the right
    one. Projecting the established slope forward and preferring whichever
    candidate lands closest to that projection keeps the trace "straight
    ahead in its own lane" through a tangle, rather than hopping onto a
    neighboring band's curve that happens to sit near the flat median.

    Falls back to the flat-median behavior of extract_band_traces_tracked
    when fewer than `min_trend_points` history points are available (can't
    fit a meaningful slope yet, e.g. right after a seed or a long gap).
    """
    arr = calib['arr']
    x0, x1 = calib['plot_x_range']
    y0, y1 = calib['plot_y_range']
    db_from_y = calib['db_from_y']
    t_from_x = calib['t_from_x']

    gy = calib['gridlines_y']
    db_range = abs(db_from_y(gy[0]) - db_from_y(gy[-1]))
    px_per_db = (gy[-1] - gy[0]) / db_range
    max_jump_px = max_jump_db * px_per_db

    band_colors = calib['band_colors']
    band_names = list(band_colors.keys())
    traces = {band: [] for band in band_names}

    sub = arr[y0:y1, x0:x1].astype(float)
    H, W, _ = sub.shape

    dists = np.stack([
        np.sqrt(((sub - np.array(band_colors[b]).reshape(1, 1, 3)) ** 2).sum(axis=2))
        for b in band_names
    ], axis=0)

    nearest_band_idx = np.argmin(dists, axis=0)
    nearest_band_dist = np.min(dists, axis=0)
    strict_match = np.zeros_like(dists, dtype=bool)
    for bi in range(len(band_names)):
        strict_match[bi] = (nearest_band_idx == bi) & (nearest_band_dist < COLOR_TOLERANCE)
    fallback_ok = nearest_band_dist < FADE_TOLERANCE

    from collections import deque

    for bi, band in enumerate(band_names):
        history = deque(maxlen=trend_window)  # (col, y) accepted points, oldest first
        if seed_db is not None and band in seed_db and seed_db[band] is not None:
            seed_row = calib['y_from_db'](seed_db[band]) - y0
            history.append((-1, seed_row))
        dist_source = dists[bi]

        for col in range(W):
            strict_rows = np.where(strict_match[bi, :, col])[0]
            clusters = _cluster_rows(strict_rows, dist_source[:, col])

            if not clusters:
                fb_rows = np.where(fallback_ok[:, col] & (nearest_band_idx[:, col] == bi))[0]
                clusters = _cluster_rows(fb_rows, dist_source[:, col])

            if not clusters:
                continue  # gap - leave for interpolation downstream

            if len(history) >= min_trend_points:
                cols_h = np.array([c for c, _ in history], dtype=float)
                ys_h = np.array([y for _, y in history], dtype=float)
                slope, intercept = np.polyfit(cols_h, ys_h, 1)
                ref_y = slope * col + intercept
            elif history:
                ref_y = history[-1][1]  # flat fallback with only one point
            else:
                ref_y = None

            if ref_y is not None:
                centroid, avg_dist = min(clusters, key=lambda c: abs(c[0] - ref_y))
                if abs(centroid - ref_y) > max_jump_px:
                    continue  # too far from the projected trajectory - reject as gap
            else:
                centroid, avg_dist = min(clusters, key=lambda c: c[1])  # no trend yet - best color match

            history.append((col, centroid))
            y_center = centroid + y0
            x_px = col + x0
            t = t_from_x(x_px)
            db = db_from_y(y_center)
            traces[band].append((t, db))

    return traces


def _cluster_column(col, nearest_band_dist, nearest_band_idx, dists):
    """Group one column's matching pixels into (centroid_row, label_idx, avg_dist) clusters."""
    mask = nearest_band_dist[:, col] < FADE_TOLERANCE
    rows_here = np.where(mask)[0]
    if len(rows_here) == 0:
        return []
    clusters = []
    cur_rows = [rows_here[0]]
    cur_label = nearest_band_idx[rows_here[0], col]
    for r in rows_here[1:]:
        same_run = (r - cur_rows[-1] <= 2) and (nearest_band_idx[r, col] == cur_label)
        if same_run:
            cur_rows.append(r)
        else:
            cr = np.array(cur_rows)
            d = dists[cur_label, cr, col]
            w = 1.0 / (d + 1.0)
            clusters.append((float(np.average(cr, weights=w)), int(cur_label), float(np.mean(d))))
            cur_rows = [r]
            cur_label = nearest_band_idx[r, col]
    cr = np.array(cur_rows)
    d = dists[cur_label, cr, col]
    w = 1.0 / (d + 1.0)
    clusters.append((float(np.average(cr, weights=w)), int(cur_label), float(np.mean(d))))
    return clusters


def find_best_seed_column(nearest_band_dist, nearest_band_idx, dists, nb, margin=10):
    """
    Scan all columns for the one where all `nb` bands are most cleanly
    separated (each has exactly one strict-quality cluster, and those
    clusters are as far apart from each other as possible). This is the
    pixel-level version of the "start where curves are well separated"
    strategy: tracking outward (both directions) from the least-ambiguous
    point in the whole trace is far more robust than always starting at
    column 0, which for these charts is usually the densest, most tangled
    part of the whole recording (all bands starting from near-identical
    values during calibration).
    Returns the best column index, or None if no column has all bands
    cleanly separated with a single cluster each.
    """
    W = nearest_band_dist.shape[1]
    best_col, best_score = None, -1.0
    for col in range(margin, W - margin):
        clusters = _cluster_column(col, nearest_band_dist, nearest_band_idx, dists)
        strict = [c for c in clusters if c[2] < COLOR_TOLERANCE]
        # Require at least one strict cluster per band, but don't reject the
        # whole column just because a stray anti-aliasing/noise speck formed
        # an extra tiny cluster somewhere -- take the single best (lowest
        # color-distance) cluster per band and ignore the rest. Requiring
        # the raw cluster count to equal nb exactly was too brittle: on
        # session 37_90 it rejected every column in the whole image (none
        # had exactly 4 raw clusters even where the 4 bands were genuinely
        # well separated), silently falling back to a cold start at column
        # 0 -- which landed in an ambiguous region and let Delta's tracker
        # drift onto Beta's curve over the following ~90s.
        best_by_label = {}
        for centroid, label, avg_dist in strict:
            if label not in best_by_label or avg_dist < best_by_label[label][1]:
                best_by_label[label] = (centroid, avg_dist)
        if len(best_by_label) != nb:
            continue  # some band has no plausible cluster at all in this column
        rows = sorted(c[0] for c in best_by_label.values())
        min_gap = min(rows[i + 1] - rows[i] for i in range(len(rows) - 1))
        if min_gap > best_score:
            best_score = min_gap
            best_col = col
    return best_col


def _run_assignment_pass(column_order, initial_histories, dists, nearest_band_idx, nearest_band_dist,
                          nb, history_len, max_jump_px, lam, skip_cost):
    """
    Run the joint per-column Hungarian assignment over `column_order` (an
    explicit sequence of column indices -- lets the caller go forward,
    backward, or start from any anchor point), starting from
    `initial_histories` (list of deques, one per band, already containing a
    seed point). Returns per-band list of (col, row) accepted positions.
    """
    from scipy.optimize import linear_sum_assignment

    histories = initial_histories
    results = [[] for _ in range(nb)]

    def predict(bi, col, is_forward):
        hist = histories[bi]
        if not hist:
            return None
        last_col, last_row = hist[-1]
        if len(hist) == 1:
            return last_row
        cols = np.array([c for c, r in hist], dtype=float)
        rows = np.array([r for c, r in hist], dtype=float)
        slope, intercept = np.polyfit(cols, rows, 1)
        max_extrapolate_cols = 15
        if is_forward:
            eval_col = min(col, last_col + max_extrapolate_cols)
        else:
            eval_col = max(col, last_col - max_extrapolate_cols)
        return slope * eval_col + intercept

    is_forward = len(column_order) < 2 or column_order[1] >= column_order[0]
    for col in column_order:
        clusters = _cluster_column(col, nearest_band_dist, nearest_band_idx, dists)
        if not clusters:
            continue

        nc = len(clusters)
        cost = np.full((nb, nc + nb), skip_cost, dtype=float)
        for bi in range(nb):
            pred = predict(bi, col, is_forward)
            stale_cols = abs(col - histories[bi][-1][0]) if histories[bi] else 0
            jump_tol = max_jump_px * (1.0 + 0.06 * max(0, stale_cols - 20))
            for ci, (centroid, label, avg_dist) in enumerate(clusters):
                color_cost = dists[bi, int(round(centroid)), col]
                if color_cost >= FADE_TOLERANCE:
                    continue
                if pred is not None:
                    jump = abs(centroid - pred)
                    if jump > jump_tol:
                        continue
                    cont_cost = min(jump, max_jump_px)
                else:
                    cont_cost = 0.0
                cost[bi, ci] = color_cost + lam * cont_cost
            cost[bi, nc + bi] = skip_cost

        row_ind, col_ind = linear_sum_assignment(cost)
        for bi, ci in zip(row_ind, col_ind):
            if ci >= nc or cost[bi, ci] >= skip_cost:
                continue
            centroid = clusters[ci][0]
            histories[bi].append((col, centroid))
            results[bi].append((col, centroid))

    return results


def extract_band_traces_assigned(calib, seed_db=None, history_len=4, max_jump_db=2.0, skip_cost=250.0):
    """
    Joint multi-band tracking via per-column optimal assignment (Hungarian
    algorithm), instead of tracking each band independently.

    Why: when two curves genuinely cross or run close together for several
    columns (e.g. Delta/Alpha near 0:35, or Delta/Theta right after), a
    single anti-aliased/blended pixel run can be the best available match for
    MORE THAN ONE band at once. An independent per-band tracker resolves that
    ambiguity band-by-band and greedily -- so it can lock onto the wrong
    curve for one band and then (via continuity) never recover. Solving all
    4 bands' assignments jointly per column finds the globally cheapest
    explanation instead, which respects that different bands have DIFFERENT
    slopes through a crossing even though their positions briefly coincide.

    Starting point: if `seed_db` is given (this image overlaps an
    already-validated image, e.g. EEG2 overlapping EEG1), track forward from
    column 0 using that trusted seed. Otherwise, automatically find the
    column where all 4 bands are most cleanly separated and track OUTWARD
    from there in both directions -- the pixel-level version of "start where
    the curves are well separated, then follow them back into the tangled
    calibration region" -- since starting cold at column 0 (usually the
    densest, most ambiguous part of the whole recording) is what caused
    residual identity confusion in the first ~15s of session 45.

    Cost per (band, cluster) = color distance from the cluster's pixels to
    that band's reference color (rejected outright if this exceeds
    FADE_TOLERANCE) plus a small trajectory-continuity penalty based on
    linear extrapolation of the band's recent path, so it correctly threads
    through crossings. A dummy "skip" column per band allows leaving a band
    unassigned in a given column (gap) rather than forcing a bad match.
    """
    from collections import deque

    arr = calib['arr']
    x0, x1 = calib['plot_x_range']
    y0, y1 = calib['plot_y_range']
    db_from_y = calib['db_from_y']
    t_from_x = calib['t_from_x']

    # See extract_band_traces_tracked's identical comment: must use this
    # image's actual dB range, not a hardcoded constant.
    gy = calib['gridlines_y']
    db_range = abs(db_from_y(gy[0]) - db_from_y(gy[-1]))
    px_per_db = (gy[-1] - gy[0]) / db_range
    max_jump_px = max_jump_db * px_per_db
    lam = 0.7

    band_colors = calib['band_colors']
    band_names = list(band_colors.keys())  # includes 'gamma' if calibrate_image(include_gamma=True)
    nb = len(band_names)
    traces = {band: [] for band in band_names}

    sub = arr[y0:y1, x0:x1].astype(float)
    H, W, _ = sub.shape

    dists = np.stack([
        np.sqrt(((sub - np.array(band_colors[b]).reshape(1, 1, 3)) ** 2).sum(axis=2))
        for b in band_names
    ], axis=0)  # (4, H, W)

    # Exclude low-saturation pixels (gridlines, axis-label text like "9",
    # "14 dB") from ever being claimed as a band match. All 4 true band
    # colors are strongly saturated (max-min channel spread ~100-140); text
    # and gridlines are near-white/gray (spread well under that). Without
    # this, anti-aliased label-text pixels near the plot's left edge (where
    # a gridline's numeric label sits close to the earliest data columns)
    # can land within FADE_TOLERANCE of some band's color by coincidence and
    # get tracked as if they were real curve data -- confirmed on session
    # 24_85, where the "9" label's text pixels were mistaken for Delta at
    # t=1.6-3.9s, producing a spurious ~10dB reading where the true value
    # was ~1.5dB.
    sat = sub.max(axis=2) - sub.min(axis=2)
    low_sat_mask = sat < 60
    dists[:, low_sat_mask] = 1e6

    nearest_band_idx = np.argmin(dists, axis=0)
    nearest_band_dist = np.min(dists, axis=0)

    common_args = dict(dists=dists, nearest_band_idx=nearest_band_idx,
                        nearest_band_dist=nearest_band_dist, nb=nb,
                        history_len=history_len, max_jump_px=max_jump_px,
                        lam=lam, skip_cost=skip_cost)

    if seed_db is not None:
        histories = [deque(maxlen=history_len) for _ in range(nb)]
        for bi, band in enumerate(band_names):
            if seed_db.get(band) is not None:
                seed_row = calib['y_from_db'](seed_db[band]) - y0
                histories[bi].append((-1, seed_row))
        results = _run_assignment_pass(list(range(W)), histories, **common_args)
    else:
        seed_col = find_best_seed_column(nearest_band_dist, nearest_band_idx, dists, nb)
        if seed_col is None:
            seed_col = 0  # no cleanly-separated column found anywhere - fall back to cold start
        seed_clusters = _cluster_column(seed_col, nearest_band_dist, nearest_band_idx, dists)
        # keep only the single best (lowest-distance) STRICT cluster per band
        # -- the raw column can contain several weaker/fallback-tier clusters
        # sharing a label, and seeding history with more than one of them at
        # the SAME column index degenerates the slope fit (all-identical x).
        best_by_label = {}
        for centroid, label, avg_dist in seed_clusters:
            if avg_dist >= COLOR_TOLERANCE:
                continue
            if label not in best_by_label or avg_dist < best_by_label[label][1]:
                best_by_label[label] = (centroid, avg_dist)
        seed_histories = [deque(maxlen=history_len) for _ in range(nb)]
        seed_points = [None] * nb  # (col, centroid) at the anchor itself, recorded once
        for label, (centroid, avg_dist) in best_by_label.items():
            seed_histories[label].append((seed_col, centroid))
            seed_points[label] = (seed_col, centroid)

        # seed_col itself is already captured via seed_points -- the two
        # directional passes only need to cover columns strictly beyond it,
        # otherwise seed_col gets appended to history a second time with an
        # identical column index, which degenerates the slope fit (and
        # visibly corrupted Alpha/Delta the first time this was tried).
        fwd_cols = list(range(seed_col + 1, W))
        bwd_cols = list(range(seed_col - 1, -1, -1))
        fwd_hist = [deque(h, maxlen=history_len) for h in seed_histories]
        bwd_hist = [deque(h, maxlen=history_len) for h in seed_histories]
        fwd_results = _run_assignment_pass(fwd_cols, fwd_hist, **common_args) if fwd_cols else [[] for _ in range(nb)]
        bwd_results = _run_assignment_pass(bwd_cols, bwd_hist, **common_args) if bwd_cols else [[] for _ in range(nb)]
        results = [
            bwd_results[bi][::-1] + ([seed_points[bi]] if seed_points[bi] else []) + fwd_results[bi]
            for bi in range(nb)
        ]

    for bi, band in enumerate(band_names):
        for col, centroid in results[bi]:
            y_center = centroid + y0
            x_px = col + x0
            t = t_from_x(x_px)
            db = db_from_y(y_center)
            traces[band].append((t, db))

    return traces


def resample_uniform(trace, t_start, t_end, dt):
    """Linearly interpolate a (time,value) trace onto a uniform grid."""
    if len(trace) < 2:
        return []
    trace_sorted = sorted(trace, key=lambda p: p[0])
    ts = np.array([p[0] for p in trace_sorted])
    vs = np.array([p[1] for p in trace_sorted])
    # de-duplicate / ensure strictly increasing t for np.interp
    ts_unique, idx = np.unique(ts, return_index=True)
    vs_unique = vs[idx]

    grid = np.arange(t_start, t_end + 1e-9, dt)
    grid = grid[(grid >= ts_unique[0]) & (grid <= ts_unique[-1])]
    vals = np.interp(grid, ts_unique, vs_unique)
    return list(zip(grid.tolist(), vals.tolist()))


if __name__ == "__main__":
    eeg1_path = "C:/Users/PC/eric/IH-SYNC/Claude_RV+Design_Project/EEG_Trace_Database/45_97_EEG1.jpg"
    eeg2_path = "C:/Users/PC/eric/IH-SYNC/Claude_RV+Design_Project/EEG_Trace_Database/45_97_EEG2.jpg"

    calib1 = calibrate_image(eeg1_path, [0, 30, 60, 90, 120], db_scale_top=19)
    calib2 = calibrate_image(eeg2_path, [60, 90, 120, 150, 180], db_scale_top=19)

    print("EEG1 calibration:")
    print("  gridlines_y:", calib1['gridlines_y'])
    print("  ticks_x:", calib1['ticks_x'])
    print("  plot_x_range:", calib1['plot_x_range'], "plot_y_range:", calib1['plot_y_range'])
    print("  t at left edge:", calib1['t_from_x'](calib1['plot_x_range'][0]))
    print("  t at right edge:", calib1['t_from_x'](calib1['plot_x_range'][1]))

    print("EEG2 calibration:")
    print("  gridlines_y:", calib2['gridlines_y'])
    print("  ticks_x:", calib2['ticks_x'])
    print("  plot_x_range:", calib2['plot_x_range'], "plot_y_range:", calib2['plot_y_range'])
    print("  t at left edge:", calib2['t_from_x'](calib2['plot_x_range'][0]))
    print("  t at right edge:", calib2['t_from_x'](calib2['plot_x_range'][1]))

    traces1 = extract_band_traces(calib1)
    traces2 = extract_band_traces(calib2)

    for band in BAND_COLORS:
        print(f"EEG1 {band}: {len(traces1[band])} matched columns")
        print(f"EEG2 {band}: {len(traces2[band])} matched columns")

#!/usr/bin/env python3
"""Reference QC overlay plot generator -- LOCKED STYLE, 2026-08-19.

This is the standard visual-verification plot for checking that a session's
extracted CSV dotted trace sits inside the true color "tube" of the original
EEG screenshot. It replaced an earlier matplotlib imshow+plot approach that
had two bugs discovered during 58_81's QC:

1. Cropping the source image with calib['plot_x_range'] (the image's full
   plot-area pixel bounds) but telling imshow's `extent` it spanned only the
   requested [tlo, thi] silently stretched the image, causing the dotted CSV
   line to drift further from the true tube the longer the plotted range ran
   past the calibration anchors. Fix: crop with x_from_t(tlo)/x_from_t(thi),
   which are guaranteed to match the axis extent exactly.
2. Solid filled marker dots, once alignment is correct, paint directly over
   the tube pixels and hide the very tube they're supposed to be verified
   against -- making a CORRECT plot look uninformative ("dots but no tube
   visible"). Fix: draw hollow (outline-only) markers directly onto the
   source image pixels with PIL, bypassing any chart-library resampling
   entirely, so the true tube color always remains visible under/around each
   marker.

Multi-session images (EEG1 covering the early portion, EEG2 covering the
later portion, with a t-overlap in the middle) are fused into one continuous
image by cropping each to its own non-overlapping half at a chosen SPLIT
time and pasting them side by side -- not by drawing both on a shared
matplotlib axes, which is what caused bug #1 above.

Usage:
    python3 qc_reference_plot.py <session_id> [--split T] [--out PATH]

Example:
    python3 qc_reference_plot.py 58_81
    # looks for data/session_58_81_full_table_0p5s.csv and
    # EEG1/EEG2 source images in EEG_Trace_Database/SysID_DataSet/ or the
    # top-level folder, and writes 58_81_QC_reference.png
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, '.')
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont

from pixel_color_tracker import calibrate_image, find_x_ticks, detect_band_colors


def calibrate_image_override(image_path, tick_time_values, db_top, db_bottom, gridlines_y, include_gamma=False):
    """Same contract as calibrate_image(), but with a manually-supplied
    gridlines_y list instead of auto-detection -- for images where a
    gridline is obscured (e.g. by dense band crossings) and auto-detect
    only finds N-1 of N lines. gridlines_y must be given top-to-bottom,
    same convention as calibrate_image's own output."""
    img = Image.open(image_path)
    arr = np.array(img).astype(int)
    ticks_x = find_x_ticks(arr, y_search_range=(gridlines_y[-1] + 2, gridlines_y[-1] + 35))
    if len(ticks_x) != len(tick_time_values):
        raise RuntimeError(f"Tick count mismatch: found {ticks_x}, expected {tick_time_values}")
    ticks_x_arr = np.array(ticks_x, dtype=float)
    tick_t_arr = np.array(tick_time_values, dtype=float)
    A = np.vstack([ticks_x_arr, np.ones_like(ticks_x_arr)]).T
    (a, b), *_ = np.linalg.lstsq(A, tick_t_arr, rcond=None)
    resid = float(np.max(np.abs((a * ticks_x_arr + b) - tick_t_arr)))
    if resid > 1.0:
        raise RuntimeError(f"Tick fit residual too large ({resid:.2f}s)")

    def t_from_x(x):
        return a * x + b

    y_top, y_bottom = gridlines_y[0], gridlines_y[-1]
    db_top_f, db_bottom_f = float(db_top), float(db_bottom)

    def db_from_y(y):
        return db_bottom_f + (y_bottom - y) * (db_top_f - db_bottom_f) / (y_bottom - y_top)

    def y_from_db(db):
        return y_bottom - (db - db_bottom_f) * (y_bottom - y_top) / (db_top_f - db_bottom_f)

    row = arr[y_bottom].astype(int)
    r, g, bl = row[:, 0], row[:, 1], row[:, 2]
    mask = (r > 60) & (g > 60) & (bl > 60) & (np.abs(r - g) < 30) & (np.abs(g - bl) < 30)
    xs = np.where(mask)[0]
    plot_x_range = (int(xs.min()), int(xs.max()))
    plot_y_range = (max(0, y_top - 30), y_bottom)

    band_colors = detect_band_colors(arr)
    if band_colors is None:
        raise RuntimeError(f"Could not auto-detect legend colors in {image_path}")
    if include_gamma:
        from pixel_color_tracker import GAMMA_COLOR
        band_colors = dict(band_colors)
        band_colors['gamma'] = GAMMA_COLOR

    return dict(arr=arr, db_from_y=db_from_y, y_from_db=y_from_db, t_from_x=t_from_x,
                plot_x_range=plot_x_range, plot_y_range=plot_y_range,
                band_colors=band_colors, gridlines_y=gridlines_y, ticks_x=ticks_x)

AXIS_STRIP_H = 26
TICK_H = 6


def _load_font(size=14):
    for name in ('arial.ttf', 'DejaVuSans.ttf', 'C:/Windows/Fonts/arial.ttf'):
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            continue
    return ImageFont.load_default()


def _nice_step(t_range):
    for step in (5, 10, 15, 20, 25, 30):
        if t_range / step <= 16:
            return step
    return 30


def add_time_axis(img, x_from_t_combined, t_lo, t_hi):
    """Append a labeled time-axis strip below img and tick marks at its top edge."""
    font = _load_font(14)
    step = _nice_step(t_hi - t_lo)
    out = Image.new('RGB', (img.width, img.height + AXIS_STRIP_H), (20, 18, 28))
    out.paste(img, (0, 0))
    draw = ImageDraw.Draw(out)
    t = (t_lo // step) * step
    while t <= t_hi:
        if t >= t_lo:
            xc = x_from_t_combined(t)
            draw.line([(xc, img.height - TICK_H), (xc, img.height + TICK_H)], fill=(255, 255, 255), width=1)
            label = f'{int(t)}'
            bbox = draw.textbbox((0, 0), label, font=font)
            tw = bbox[2] - bbox[0]
            draw.text((xc - tw / 2, img.height + TICK_H + 1), label, fill=(255, 255, 255), font=font)
        t += step
    return out

BAND_COLORS = {
    'delta_dB': (255, 255, 0),   # yellow (was springgreen)
    'theta_dB': (255, 255, 255), # white
    'alpha_dB': (0, 255, 255),   # cyan
    'beta_dB': (255, 0, 255),    # magenta
}

SEARCH_DIRS = ['../EEG_Trace_Database/SysID_DataSet', '.', 'EEG_Trace_Database/SysID_DataSet']


def find_image(session_id, tag):
    """tag is 'EEG1' or 'EEG2'."""
    for d in SEARCH_DIRS:
        p = Path(d) / f'{session_id}_{tag}.jpg'
        if p.exists():
            return str(p)
    return None


def make_xy(calib):
    t_from_x = calib['t_from_x']
    y_from_db = calib['y_from_db']
    _t0, _t1 = t_from_x(0.0), t_from_x(1000.0)
    _a = (_t1 - _t0) / 1000.0
    _b = _t0

    def x_from_t(t):
        return (t - _b) / _a

    return x_from_t, y_from_db


def draw_markers(img, draw, x_from_t, y_from_db, df, t_lo, t_hi, stride=2, r=1.3):
    sub = df[(df.t_s >= t_lo) & (df.t_s <= t_hi)]
    for i, (_, row) in enumerate(sub.iterrows()):
        if i % stride != 0:
            continue
        xc = x_from_t(row['t_s'])
        for col, rgb in BAND_COLORS.items():
            v = row.get(col)
            if v is None or pd.isna(v):
                continue
            yc = y_from_db(v)
            draw.ellipse([xc - r, yc - r, xc + r, yc + r], outline=rgb, width=1)


def build_qc_plot(session_id, csv_path=None, eeg1_ticks=None, eeg2_ticks=None,
                   db_top=18, db_bottom=0, split=None, out_path=None, stride=2,
                   eeg1_gridlines=None, eeg2_gridlines=None):
    """Build the fused, hollow-marker QC reference plot for one session.

    eeg1_ticks / eeg2_ticks: x-axis tick second-values as they appear on each
    source image (required if that image exists -- these vary per session
    and must be read off the image, same as any other calibration step).
    split: t value at which to switch from the EEG1 crop to the EEG2 crop,
    must fall inside the EEG1/EEG2 overlap. Defaults to the midpoint of the
    overlap if both images are present.
    eeg1_gridlines / eeg2_gridlines: optional manual list of gridline pixel
    y-positions (top-to-bottom), for images where auto-detection finds fewer
    than expected because one gridline is obscured (e.g. by dense band
    crossings). Use calibrate_image's own error message / a raw pixel
    inspection to find the missing line's position.
    """
    def _calib(path, ticks, gridlines):
        if gridlines is not None:
            return calibrate_image_override(path, ticks, db_top, db_bottom, gridlines, include_gamma=True)
        return calibrate_image(path, ticks, db_scale_top=db_top, db_scale_bottom=db_bottom, include_gamma=True)
    csv_path = csv_path or f'data/session_{session_id}_full_table_0p5s.csv'
    df = pd.read_csv(csv_path)

    eeg1_path = find_image(session_id, 'EEG1')
    eeg2_path = find_image(session_id, 'EEG2')
    if not eeg1_path and not eeg2_path:
        raise FileNotFoundError(f'No EEG1/EEG2 source image found for session {session_id}')

    crops = []

    if eeg1_path and eeg2_path:
        if eeg1_ticks is None or eeg2_ticks is None:
            raise ValueError('Both EEG1 and EEG2 images present -- eeg1_ticks and eeg2_ticks are required')
        calib1 = _calib(eeg1_path, eeg1_ticks, eeg1_gridlines)
        calib2 = _calib(eeg2_path, eeg2_ticks, eeg2_gridlines)
        x1, y1 = make_xy(calib1)
        x2, y2 = make_xy(calib2)

        t_min1, t_max1 = x1(calib1['plot_x_range'][0]), df.t_s.max()
        overlap_lo = max(df.t_s.min(), x2(calib2['plot_x_range'][0]))
        overlap_hi = min(x1(calib1['plot_x_range'][1]), df.t_s.max())
        if split is None:
            split = (overlap_lo + overlap_hi) / 2.0

        img1 = Image.open(eeg1_path).convert('RGB')
        draw1 = ImageDraw.Draw(img1)
        draw_markers(img1, draw1, x1, y1, df, df.t_s.min(), split, stride=stride)
        y0f, y1f = int(round(y1(db_top + 0.5))), int(round(y1(db_bottom - 0.5)))
        x0f, x1f = int(round(x1(df.t_s.min()))), int(round(x1(split)))
        cropA = img1.crop((x0f, y0f, x1f, y1f))

        img2 = Image.open(eeg2_path).convert('RGB')
        draw2 = ImageDraw.Draw(img2)
        draw_markers(img2, draw2, x2, y2, df, split, df.t_s.max(), stride=stride)
        y0f2, y1f2 = int(round(y2(db_top + 0.5))), int(round(y2(db_bottom - 0.5)))
        x0f2, x1f2 = int(round(x2(split))), int(round(x2(df.t_s.max())))
        cropB = img2.crop((x0f2, y0f2, x1f2, y1f2))

        h = max(cropA.height, cropB.height)
        if cropA.height != h:
            cropA = cropA.resize((cropA.width, h))
        if cropB.height != h:
            cropB = cropB.resize((cropB.width, h))

        fused = Image.new('RGB', (cropA.width + cropB.width, h))
        fused.paste(cropA, (0, 0))
        fused.paste(cropB, (cropA.width, 0))

        def x_from_t_combined(t, _split=split, _x0f=x0f, _x0f2=x0f2, _w=cropA.width):
            if t <= _split:
                return x1(t) - _x0f
            return _w + (x2(t) - _x0f2)

        fused = add_time_axis(fused, x_from_t_combined, df.t_s.min(), df.t_s.max())
        crops.append(fused)

    else:
        path = eeg1_path or eeg2_path
        ticks = eeg1_ticks if eeg1_path else eeg2_ticks
        if ticks is None:
            raise ValueError('ticks are required for the single available image')
        gridlines = eeg1_gridlines if eeg1_path else eeg2_gridlines
        calib = _calib(path, ticks, gridlines)
        x, y = make_xy(calib)
        img = Image.open(path).convert('RGB')
        draw = ImageDraw.Draw(img)
        draw_markers(img, draw, x, y, df, df.t_s.min(), df.t_s.max(), stride=stride)
        y0f, y1f = int(round(y(db_top + 0.5))), int(round(y(db_bottom - 0.5)))
        x0f, x1f = int(round(x(df.t_s.min()))), int(round(x(df.t_s.max())))
        single_crop = img.crop((x0f, y0f, x1f, y1f))

        def x_from_t_combined(t, _x0f=x0f):
            return x(t) - _x0f

        single_crop = add_time_axis(single_crop, x_from_t_combined, df.t_s.min(), df.t_s.max())
        crops.append(single_crop)

    fused = crops[0]
    out_path = out_path or f'{session_id}_QC_reference.png'
    fused.save(out_path)
    return out_path, fused.size


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('session_id')
    ap.add_argument('--eeg1-ticks', type=int, nargs='+', default=None)
    ap.add_argument('--eeg2-ticks', type=int, nargs='+', default=None)
    ap.add_argument('--db-top', type=float, default=18)
    ap.add_argument('--db-bottom', type=float, default=0)
    ap.add_argument('--split', type=float, default=None)
    ap.add_argument('--out', type=str, default=None)
    ap.add_argument('--eeg1-gridlines', type=int, nargs='+', default=None,
                     help='Manual gridline pixel y-positions (top-to-bottom), for images where one gridline is obscured.')
    ap.add_argument('--eeg2-gridlines', type=int, nargs='+', default=None)
    args = ap.parse_args()

    out_path, size = build_qc_plot(
        args.session_id,
        eeg1_ticks=args.eeg1_ticks,
        eeg2_ticks=args.eeg2_ticks,
        db_top=args.db_top,
        db_bottom=args.db_bottom,
        split=args.split,
        out_path=args.out,
        eeg1_gridlines=args.eeg1_gridlines,
        eeg2_gridlines=args.eeg2_gridlines,
    )
    print(f'wrote {out_path}, size {size}')

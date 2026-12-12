#!/usr/bin/env python3
"""Continuous-line variant of qc_reference_plot.py -- LOCKED STYLE, 2026-08-22.

Same fused hollow-marker QC image as qc_reference_plot.py, except each band's
CSV points are connected by straight line segments (drawn directly on the
source image, on top of the true color tube) instead of separate hollow dots.

Why: individual dots blend into a tube even when the recorded value has
jumped onto a neighboring band's line, because each dot only has to be
"close enough" to look plausible in isolation. A connected line can't hide
that the same way -- a jump between bands shows up as a visible kink/spike
in the line's own shape, the same signature that's obvious in a bare
line-only plot of the CSV with no image behind it at all, but now seen
directly against the true tube so you can tell in one image whether a kink
is a real feature (line still tracks the tube through the kink) or a
channel jump (line clearly leaves the tube at the kink).

Usage: identical CLI/API to qc_reference_plot.py (same build_qc_plot_continuous
signature as build_qc_plot). Gamma is included by default when a gamma_pilot
CSV exists for the session.

    python3 qc_reference_plot_continuous.py <session_id> [--split T] [--out PATH]
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, '.')
import pandas as pd
from PIL import Image, ImageDraw

from pixel_color_tracker import calibrate_image
from qc_reference_plot import (
    calibrate_image_override, add_time_axis, BAND_COLORS, SEARCH_DIRS,
    find_image, make_xy,
)

GAMMA_COLOR = (0, 255, 120)  # not part of the original 4-band locked palette


def draw_lines(img, draw, x_from_t, y_from_db, df, t_lo, t_hi, width=1):
    sub = df[(df.t_s >= t_lo) & (df.t_s <= t_hi)].sort_values('t_s')
    cols = dict(BAND_COLORS)
    if 'gamma_dB' in df.columns:
        cols['gamma_dB'] = GAMMA_COLOR
    # draw order matters where lines overlap -- later draws paint over earlier
    # ones. alpha_dB goes last (on top) since it's the band most often close
    # to gamma/beta and easiest to lose under them otherwise; adjust this
    # order if a different band turns out to need priority on a session.
    DRAW_ORDER = ['delta_dB', 'theta_dB', 'beta_dB', 'gamma_dB', 'alpha_dB']
    cols = {k: cols[k] for k in DRAW_ORDER if k in cols}
    for col, rgb in cols.items():
        if col not in sub.columns:
            continue
        pts = []
        for _, row in sub.iterrows():
            v = row.get(col)
            if v is None or pd.isna(v):
                if len(pts) >= 2:
                    draw.line(pts, fill=rgb, width=width, joint='curve')
                pts = []
                continue
            pts.append((x_from_t(row['t_s']), y_from_db(v)))
        if len(pts) >= 2:
            draw.line(pts, fill=rgb, width=width, joint='curve')


def _merge_gamma(df, session_id):
    gamma_path = Path('data/gamma_pilot') / f'session_{session_id}_gamma_0p5s.csv'
    if gamma_path.exists():
        g = pd.read_csv(gamma_path)
        df = df.merge(g[['t_s', 'gamma_dB']], on='t_s', how='left')
    return df


def build_qc_plot_continuous(session_id, csv_path=None, eeg1_ticks=None, eeg2_ticks=None,
                              db_top=18, db_bottom=0, split=None, out_path=None,
                              line_width=1, eeg1_gridlines=None, eeg2_gridlines=None):
    """Same contract as qc_reference_plot.build_qc_plot, but draws connected
    lines instead of hollow dots, and auto-merges gamma_pilot data if present."""
    def _calib(path, ticks, gridlines):
        if gridlines is not None:
            return calibrate_image_override(path, ticks, db_top, db_bottom, gridlines, include_gamma=True)
        return calibrate_image(path, ticks, db_scale_top=db_top, db_scale_bottom=db_bottom, include_gamma=True)

    csv_path = csv_path or f'data/session_{session_id}_full_table_0p5s.csv'
    df = pd.read_csv(csv_path)
    df = _merge_gamma(df, session_id)

    eeg1_path = find_image(session_id, 'EEG1')
    eeg2_path = find_image(session_id, 'EEG2')
    if not eeg1_path and not eeg2_path:
        raise FileNotFoundError(f'No EEG1/EEG2 source image found for session {session_id}')

    if eeg1_path and eeg2_path:
        if eeg1_ticks is None or eeg2_ticks is None:
            raise ValueError('Both EEG1 and EEG2 images present -- eeg1_ticks and eeg2_ticks are required')
        calib1 = _calib(eeg1_path, eeg1_ticks, eeg1_gridlines)
        calib2 = _calib(eeg2_path, eeg2_ticks, eeg2_gridlines)
        x1, y1 = make_xy(calib1)
        x2, y2 = make_xy(calib2)

        overlap_lo = max(df.t_s.min(), x2(calib2['plot_x_range'][0]))
        overlap_hi = min(x1(calib1['plot_x_range'][1]), df.t_s.max())
        if split is None:
            split = (overlap_lo + overlap_hi) / 2.0

        img1 = Image.open(eeg1_path).convert('RGB')
        draw1 = ImageDraw.Draw(img1)
        draw_lines(img1, draw1, x1, y1, df, df.t_s.min(), split, width=line_width)
        y0f, y1f = int(round(y1(db_top + 0.5))), int(round(y1(db_bottom - 0.5)))
        x0f, x1f = int(round(x1(df.t_s.min()))), int(round(x1(split)))
        cropA = img1.crop((x0f, y0f, x1f, y1f))

        img2 = Image.open(eeg2_path).convert('RGB')
        draw2 = ImageDraw.Draw(img2)
        draw_lines(img2, draw2, x2, y2, df, split, df.t_s.max(), width=line_width)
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
        draw_lines(img, draw, x, y, df, df.t_s.min(), df.t_s.max(), width=line_width)
        y0f, y1f = int(round(y(db_top + 0.5))), int(round(y(db_bottom - 0.5)))
        x0f, x1f = int(round(x(df.t_s.min()))), int(round(x(df.t_s.max())))
        single_crop = img.crop((x0f, y0f, x1f, y1f))

        def x_from_t_combined(t, _x0f=x0f):
            return x(t) - _x0f

        fused = add_time_axis(single_crop, x_from_t_combined, df.t_s.min(), df.t_s.max())

    out_path = out_path or f'{session_id}_QC_continuous.png'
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
    ap.add_argument('--line-width', type=int, default=1)
    ap.add_argument('--eeg1-gridlines', type=int, nargs='+', default=None)
    ap.add_argument('--eeg2-gridlines', type=int, nargs='+', default=None)
    args = ap.parse_args()

    out_path, size = build_qc_plot_continuous(
        args.session_id,
        eeg1_ticks=args.eeg1_ticks,
        eeg2_ticks=args.eeg2_ticks,
        db_top=args.db_top,
        db_bottom=args.db_bottom,
        split=args.split,
        out_path=args.out,
        line_width=args.line_width,
        eeg1_gridlines=args.eeg1_gridlines,
        eeg2_gridlines=args.eeg2_gridlines,
    )
    print(f'wrote {out_path}, size {size}')

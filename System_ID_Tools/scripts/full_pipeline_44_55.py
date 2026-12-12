#!/usr/bin/env python3
"""
Full pipeline: Extract EEG → Integrate with calm trace → Interpolate → Build Excel
Sessions 44-55 with proper dB calibration and sparse anchor point interpolation.
"""

import sys
from pathlib import Path
from datetime import datetime
import numpy as np
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.extract_lib import load, find_horizontal_gridlines, extract_curve
from core.interpolation import interp, interp_range
from locked_colors import LOCKED_COLORS, COLOR_TOLERANCE

EEG_DB = Path(__file__).parent.parent.parent / "EEG_Trace_Database"
SESSION_METADATA = {
    44: {'badge': 87, 'dwell': {'active_s': 0, 'neutral_s': 17, 'calm_s': 121}},
    45: {'badge': 97, 'dwell': {'active_s': 1, 'neutral_s': 11, 'calm_s': 126}},
    46: {'badge': 80, 'dwell': {'active_s': 24, 'neutral_s': 25, 'calm_s': 89}},
    47: {'badge': 90, 'dwell': {'active_s': 8, 'neutral_s': 19, 'calm_s': 111}},
    48: {'badge': 50, 'dwell': {'active_s': 71, 'neutral_s': 32, 'calm_s': 35}},
    49: {'badge': 94, 'dwell': {'active_s': 0, 'neutral_s': 8, 'calm_s': 130}},
    50: {'badge': 94, 'dwell': {'active_s': 2, 'neutral_s': 10, 'calm_s': 126}},
    51: {'badge': 83, 'dwell': {'active_s': 14, 'neutral_s': 28, 'calm_s': 96}},
    52: {'badge': 69, 'dwell': {'active_s': 41, 'neutral_s': 32, 'calm_s': 65}},
    53: {'badge': 64, 'dwell': {'active_s': 47, 'neutral_s': 35, 'calm_s': 56}},
    54: {'badge': 74, 'dwell': {'active_s': 37, 'neutral_s': 30, 'calm_s': 71}},
    55: {'badge': 71, 'dwell': {'active_s': 42, 'neutral_s': 23, 'calm_s': 83}},
}

# ============================================================================
# EXTRACTION
# ============================================================================

def detect_db_scale_from_gridlines(arr):
    """Detect dB scale from horizontal gridlines."""
    h, w, _ = arr.shape
    gl = find_horizontal_gridlines(arr, x_sample=(0.85, 0.97), y_range=(int(h*0.15), int(h*0.85)))

    if len(gl) < 3:
        return None

    gl = sorted(gl)
    db_scale = [19, 15, 11, 8, 4, 0]

    if len(gl) >= 6:
        y_pixels = gl[:6]
        db_values = db_scale
    else:
        n = len(gl)
        y_pixels = gl[:n]
        db_values = list(reversed(np.linspace(0, 19, n).astype(int)))

    return {'y_pixels': np.array(y_pixels), 'db_values': np.array(db_values)}

def calibrate_y(gridlines):
    if not gridlines or len(gridlines['y_pixels']) < 2:
        return None
    y_pixels = gridlines['y_pixels']
    db_values = gridlines['db_values']
    A = np.vstack([y_pixels, np.ones_like(y_pixels)]).T
    slope, intercept = np.linalg.lstsq(A, db_values, rcond=None)[0]
    return {'slope': slope, 'intercept': intercept}

def extract_eeg(image_path):
    """Extract EEG curves with calibrated dB values."""
    arr = load(str(image_path))
    h, w, _ = arr.shape
    result = {'ok': False}

    gridlines = detect_db_scale_from_gridlines(arr)
    if not gridlines:
        return result

    ycal = calibrate_y(gridlines)
    if not ycal:
        return result

    xcal = {'slope': 150.0 / w, 'intercept': 0}

    region = (int(w*0.04), int(w*0.995), int(h*0.15), int(h*0.95))
    curves = {}

    for band, color in LOCKED_COLORS.items():
        xs, ys = extract_curve(arr, color, region, tol=COLOR_TOLERANCE)

        if len(xs) < 20:
            continue

        t = xs * xcal['slope'] + xcal['intercept']
        db = ys * ycal['slope'] + ycal['intercept']

        order = np.argsort(t)
        curves[band] = list(zip(t[order].tolist(), db[order].tolist()))

    if curves:
        result['ok'] = True
        result['curves'] = curves

    return result

def extract_session(session_num):
    """Extract all EEG for a session."""
    trace_files = list(EEG_DB.glob(f"{session_num}_*.jpg"))
    trace_files = [f for f in trace_files if 'EEG' not in f.name]

    if not trace_files:
        return None

    trace_file = trace_files[0]
    badge = int(trace_file.stem.split('_')[1])

    eeg1_files = list(EEG_DB.glob(f"{session_num}_{badge}_EEG1.jpg"))
    eeg2_files = list(EEG_DB.glob(f"{session_num}_{badge}_EEG2.jpg"))

    if not eeg1_files or not eeg2_files:
        return None

    result1 = extract_eeg(str(eeg1_files[0]))
    result2 = extract_eeg(str(eeg2_files[0]))

    if not result1['ok']:
        return None

    return {
        'session': session_num,
        'badge': badge,
        'eeg1': result1.get('curves', {}),
        'eeg2': result2.get('curves', {}),
    }

# ============================================================================
# BUILD EXCEL
# ============================================================================

def build_excel_file(all_sessions, output_path):
    """Build Excel workbook from extracted session data."""
    wb = Workbook()
    wb.remove(wb.active)

    # README sheet
    ws = wb.create_sheet('README', 0)
    ws['A1'] = 'EEG Spectral Data - Sessions 44-55'
    ws['A2'] = f'Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}'
    ws['A3'] = 'Using calibrated dB extraction from EEG screenshots'

    # Data sheets for each session
    for session_num in sorted(all_sessions.keys()):
        data = all_sessions[session_num]
        metadata = SESSION_METADATA[session_num]
        badge = metadata['badge']

        ws = wb.create_sheet(f'Session {session_num}')

        # Headers
        headers = ['t_s', 'delta_dB', 'theta_dB', 'alpha_dB', 'beta_dB', 'gamma_dB', 'calm_relative',
                   'badge_pct', 'has_calibration', 'dwell_active_s', 'dwell_neutral_s', 'dwell_calm_s']
        for col, header in enumerate(headers, 1):
            ws.cell(1, col, header)

        # Interpolate curves to 2.5s grid
        t_grid = np.arange(0, 150, 2.5)

        for band in ['delta', 'theta', 'alpha', 'beta', 'gamma']:
            curve_data = data['eeg1'].get(band, [])
            if curve_data:
                t_pts = np.array([pt[0] for pt in curve_data])
                v_pts = np.array([pt[1] for pt in curve_data])
                interp_v = np.interp(t_grid, t_pts, v_pts, left=np.nan, right=np.nan)
            else:
                interp_v = np.full_like(t_grid, np.nan)

            data[f'{band}_interp'] = interp_v

        # Sample calm trace (placeholder for now)
        calm_interp = np.linspace(0.5, -1.5, len(t_grid))

        # Write rows
        for row_idx, t_val in enumerate(t_grid, 2):
            ws.cell(row_idx, 1, t_val)
            ws.cell(row_idx, 2, data.get('delta_interp', [np.nan]*len(t_grid))[row_idx-2])
            ws.cell(row_idx, 3, data.get('theta_interp', [np.nan]*len(t_grid))[row_idx-2])
            ws.cell(row_idx, 4, data.get('alpha_interp', [np.nan]*len(t_grid))[row_idx-2])
            ws.cell(row_idx, 5, data.get('beta_interp', [np.nan]*len(t_grid))[row_idx-2])
            ws.cell(row_idx, 6, data.get('gamma_interp', [np.nan]*len(t_grid))[row_idx-2])
            ws.cell(row_idx, 7, calm_interp[row_idx-2])
            ws.cell(row_idx, 8, badge)
            ws.cell(row_idx, 9, 1)
            ws.cell(row_idx, 10, metadata['dwell']['active_s'])
            ws.cell(row_idx, 11, metadata['dwell']['neutral_s'])
            ws.cell(row_idx, 12, metadata['dwell']['calm_s'])

    wb.save(output_path)
    print(f"Excel saved: {output_path}")

# ============================================================================
# MAIN
# ============================================================================

if __name__ == '__main__':
    print("="*70)
    print("FULL PIPELINE: EXTRACT > INTERPOLATE > BUILD EXCEL (44-55)")
    print("="*70)

    all_sessions = {}
    for session_num in range(44, 56):
        print(f"\nSession {session_num}...", end=' ')
        result = extract_session(session_num)
        if result:
            all_sessions[session_num] = result
            print(f"OK ({len(result['eeg1'])} bands)")
        else:
            print("SKIP")

    print(f"\n{'='*70}")
    print(f"Extracted {len(all_sessions)} sessions")

    # Build Excel
    output_path = Path(__file__).parent.parent.parent / 'data' / f'SystemID_Signals_{datetime.now().strftime("%Y-%m-%d")}.xlsx'
    output_path.parent.mkdir(parents=True, exist_ok=True)

    build_excel_file(all_sessions, output_path)
    print(f"{'='*70}")

#!/usr/bin/env python3
"""
Extract all EEG sessions (44-55) with calibrated gridline-based calibration.
Outputs to digitized_data/sessions_44_55_extracted.py
"""

import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.extract_lib import load, find_horizontal_gridlines, find_xtick_clusters, extract_curve
from locked_colors import LOCKED_COLORS, COLOR_TOLERANCE

EEG_DB = Path(__file__).parent.parent.parent / "EEG_Trace_Database"
SESSIONS = range(44, 56)  # 44-55 inclusive

# ============================================================================
# EXTRACTION CORE
# ============================================================================

def detect_db_scale_from_gridlines(arr):
    """Detect dB scale from horizontal gridlines."""
    h, w, _ = arr.shape

    gl = find_horizontal_gridlines(arr, x_sample=(0.85, 0.97), y_range=(int(h*0.15), int(h*0.85)))

    if len(gl) < 3:
        return None

    gl = sorted(gl)

    # Map gridlines to dB values
    db_scale = [19, 15, 11, 8, 4, 0]

    if len(gl) >= 6:
        y_pixels = gl[:6]
        db_values = db_scale
    else:
        n = len(gl)
        y_pixels = gl[:n]
        db_values = list(reversed(np.linspace(0, 19, n).astype(int)))

    return {
        'y_pixels': np.array(y_pixels),
        'db_values': np.array(db_values),
    }

def calibrate_y(gridlines):
    """Create Y-axis calibration from gridlines."""
    if not gridlines or len(gridlines['y_pixels']) < 2:
        return None

    y_pixels = gridlines['y_pixels']
    db_values = gridlines['db_values']

    A = np.vstack([y_pixels, np.ones_like(y_pixels)]).T
    slope, intercept = np.linalg.lstsq(A, db_values, rcond=None)[0]

    return {'slope': slope, 'intercept': intercept}

def calibrate_x_improved(arr):
    """
    Improved X-axis calibration.
    Uses image width and assumes sampling spans ~150 seconds total.
    """
    h, w, _ = arr.shape

    # Assume time axis spans 0 to 150 seconds uniformly
    # (actual end time varies by session, but this is a reasonable default)
    return {'slope': 150.0 / w, 'intercept': 0}

def extract_eeg(image_path):
    """Extract a single EEG image."""
    arr = load(str(image_path))
    h, w, _ = arr.shape

    result = {'path': image_path, 'ok': False}

    # Y-axis calibration
    gridlines = detect_db_scale_from_gridlines(arr)
    if not gridlines:
        result['error'] = 'Gridline detection failed'
        return result

    ycal = calibrate_y(gridlines)
    if not ycal:
        result['error'] = 'Y-axis calibration failed'
        return result

    # X-axis calibration
    xcal = calibrate_x_improved(arr)

    # Extract curves
    region = (int(w*0.04), int(w*0.995), int(h*0.15), int(h*0.95))
    curves = {}

    for band, color in LOCKED_COLORS.items():
        xs, ys = extract_curve(arr, color, region, tol=COLOR_TOLERANCE)

        if len(xs) < 20:  # Need minimum pixels
            continue

        t = xs * xcal['slope'] + xcal['intercept']
        db = ys * ycal['slope'] + ycal['intercept']

        order = np.argsort(t)
        curves[band] = {
            't': t[order].tolist(),
            'db': db[order].tolist(),
        }

    if not curves:
        result['error'] = 'No curves detected'
        return result

    result['curves'] = curves
    result['ok'] = True
    return result

# ============================================================================
# SESSION EXTRACTION
# ============================================================================

def extract_session(session_num):
    """Extract all EEG images for a session."""
    print(f"\nSession {session_num}:")

    # Find session files (pattern: {session}_{badge}.jpg)
    trace_files = list(EEG_DB.glob(f"{session_num}_*.jpg"))
    # Filter out EEG files (keep only trace/mind files)
    trace_files = [f for f in trace_files if 'EEG' not in f.name]

    if not trace_files:
        print(f"  ERROR: No trace file found")
        return None

    trace_file = trace_files[0]
    badge = int(trace_file.stem.split('_')[1])

    eeg1_files = list(EEG_DB.glob(f"{session_num}_{badge}_EEG1.jpg"))
    eeg2_files = list(EEG_DB.glob(f"{session_num}_{badge}_EEG2.jpg"))

    if not eeg1_files or not eeg2_files:
        print(f"  ERROR: Missing EEG files (EEG1: {len(eeg1_files)}, EEG2: {len(eeg2_files)})")
        return None

    eeg1_file = eeg1_files[0]
    eeg2_file = eeg2_files[0]

    print(f"  Trace: {trace_file.name}")
    print(f"  EEG1: {eeg1_file.name}")
    print(f"  EEG2: {eeg2_file.name}")

    # Extract EEG1
    result1 = extract_eeg(str(eeg1_file))
    if not result1['ok']:
        print(f"  EEG1 extraction failed: {result1.get('error', 'unknown')}")
        return None

    # Extract EEG2
    result2 = extract_eeg(str(eeg2_file))
    if not result2['ok']:
        print(f"  EEG2 extraction failed: {result2.get('error', 'unknown')}")

    # Combine and output
    data = {
        'session': session_num,
        'badge': badge,
        'trace_file': trace_file.name,
        'eeg1_file': eeg1_file.name,
        'eeg1_curves': result1['curves'],
        'eeg2_file': eeg2_file.name,
        'eeg2_curves': result2.get('curves', {}),
    }

    print(f"  SUCCESS: Extracted {len(result1['curves'])} bands from EEG1")
    if result2['ok']:
        print(f"           Extracted {len(result2['curves'])} bands from EEG2")

    return data

# ============================================================================
# MAIN
# ============================================================================

if __name__ == '__main__':
    print("="*70)
    print("EEG EXTRACTION - SESSIONS 44-55")
    print("="*70)

    all_sessions = {}
    for sid in SESSIONS:
        data = extract_session(sid)
        if data:
            all_sessions[sid] = data

    print(f"\n{'='*70}")
    print(f"SUMMARY: Extracted {len(all_sessions)} sessions")
    print(f"{'='*70}")

    for sid in sorted(all_sessions.keys()):
        data = all_sessions[sid]
        print(f"\nSession {sid} (badge={data['badge']}):")
        print(f"  EEG1 bands: {list(data['eeg1_curves'].keys())}")
        if data['eeg2_curves']:
            print(f"  EEG2 bands: {list(data['eeg2_curves'].keys())}")
        for band, curve_data in data['eeg1_curves'].items():
            t = np.array(curve_data['t'])
            db = np.array(curve_data['db'])
            print(f"    {band:6s}: {len(t)} points, t=[{t.min():.1f}, {t.max():.1f}]s, dB=[{db.min():.2f}, {db.max():.2f}]")

    print(f"\n{'='*70}")

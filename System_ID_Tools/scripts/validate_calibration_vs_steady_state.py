#!/usr/bin/env python3
"""
Validate band ordering across calibration and steady-state phases.

Calibration phase: 0-60 seconds (transient, ordering may vary)
Steady-state phase: 60+ seconds (stable, consistent ordering)
"""

import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.extract_lib import load, find_horizontal_gridlines, extract_curve
from locked_colors import LOCKED_COLORS, COLOR_TOLERANCE

EEG_DB = Path(__file__).parent.parent.parent / "EEG_Trace_Database"

def detect_db_scale_from_gridlines(arr):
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

def extract_curves_with_stats(image_path, t_min=0, t_max=150):
    """Extract curves and compute statistics for a time window."""
    arr = load(str(image_path))
    h, w, _ = arr.shape
    result = {}

    gridlines = detect_db_scale_from_gridlines(arr)
    if not gridlines:
        return result

    ycal = calibrate_y(gridlines)
    if not ycal:
        return result

    xcal = {'slope': 150.0 / w, 'intercept': 0}
    region = (int(w*0.04), int(w*0.995), int(h*0.15), int(h*0.95))

    for band, color in LOCKED_COLORS.items():
        xs, ys = extract_curve(arr, color, region, tol=COLOR_TOLERANCE)

        if len(xs) < 20:
            continue

        t = xs * xcal['slope'] + xcal['intercept']
        db = ys * ycal['slope'] + ycal['intercept']

        # Filter to time window
        mask = (t >= t_min) & (t <= t_max)
        db_filtered = db[mask]

        if len(db_filtered) > 0:
            result[band] = {
                'mean': np.mean(db_filtered),
                'std': np.std(db_filtered),
                'min': np.min(db_filtered),
                'max': np.max(db_filtered),
                'n_points': len(db_filtered)
            }

    return result

def validate_session(session_num):
    """Validate one session's band ordering in both phases."""
    trace_files = list(EEG_DB.glob(f"{session_num}_*.jpg"))
    trace_files = [f for f in trace_files if 'EEG' not in f.name]

    if not trace_files:
        return None

    trace_file = trace_files[0]
    badge = int(trace_file.stem.split('_')[1])

    eeg1_files = list(EEG_DB.glob(f"{session_num}_{badge}_EEG1.jpg"))
    if not eeg1_files:
        return None

    # Calibration phase: 0-60 seconds
    cal_stats = extract_curves_with_stats(str(eeg1_files[0]), t_min=0, t_max=60)
    # Steady-state phase: 60-150 seconds
    ss_stats = extract_curves_with_stats(str(eeg1_files[0]), t_min=60, t_max=150)

    if not cal_stats or not ss_stats:
        return None

    return {
        'session': session_num,
        'calibration': cal_stats,
        'steady_state': ss_stats,
    }

def format_order(stats):
    """Get ordering string from stats."""
    if not stats:
        return "N/A"
    order = [b for b, _ in sorted(stats.items(), key=lambda x: x[1]['mean'], reverse=True)]
    return ' > '.join(order)

# ============================================================================
# MAIN
# ============================================================================

if __name__ == '__main__':
    print("="*80)
    print("BAND ORDERING: CALIBRATION vs STEADY-STATE PHASES")
    print("="*80)
    print()

    results = {}
    for session_num in range(44, 56):
        result = validate_session(session_num)
        if result:
            results[session_num] = result

    print("Calibration Phase (0-60s) vs Steady-State Phase (60-150s)\n")

    for session_num in sorted(results.keys()):
        result = results[session_num]

        cal_stats = result['calibration']
        ss_stats = result['steady_state']

        cal_order = format_order(cal_stats)
        ss_order = format_order(ss_stats)

        print(f"Session {session_num}:")
        print(f"  Calibration (0-60s):     {cal_order}")
        print(f"  Steady-state (60-150s):  {ss_order}")

        # Show some values
        print(f"  Gamma:  cal={cal_stats.get('gamma', {}).get('mean', 0):.2f} dB -> ss={ss_stats.get('gamma', {}).get('mean', 0):.2f} dB")
        print(f"  Delta:  cal={cal_stats.get('delta', {}).get('mean', 0):.2f} dB (std={cal_stats.get('delta', {}).get('std', 0):.2f})", end="")
        print(f" -> ss={ss_stats.get('delta', {}).get('mean', 0):.2f} dB (std={ss_stats.get('delta', {}).get('std', 0):.2f})")
        print()

    print("="*80)
    print("\nExpected steady-state ordering (60-150s):")
    print("  beta > gamma > alpha > theta > delta")
    print("  (with delta having significantly higher variance)")
    print("="*80)

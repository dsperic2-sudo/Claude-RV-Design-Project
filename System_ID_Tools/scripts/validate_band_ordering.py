#!/usr/bin/env python3
"""
Validate that extracted bands match expected ordering:
  gamma on top (highest dB)
  beta near gamma
  alpha in middle
  delta/theta at bottom
  delta more variable than theta
"""

import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.extract_lib import load, find_horizontal_gridlines, extract_curve
from locked_colors import LOCKED_COLORS, COLOR_TOLERANCE

EEG_DB = Path(__file__).parent.parent.parent / "EEG_Trace_Database"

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

def extract_curves_with_stats(image_path):
    """Extract curves and compute statistics."""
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

        # Filter to post-calibration (after ~10-15 seconds)
        mask = t > 10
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
    """Validate one session's band ordering."""
    trace_files = list(EEG_DB.glob(f"{session_num}_*.jpg"))
    trace_files = [f for f in trace_files if 'EEG' not in f.name]

    if not trace_files:
        return None

    trace_file = trace_files[0]
    badge = int(trace_file.stem.split('_')[1])

    eeg1_files = list(EEG_DB.glob(f"{session_num}_{badge}_EEG1.jpg"))
    if not eeg1_files:
        return None

    stats = extract_curves_with_stats(str(eeg1_files[0]))

    if not stats:
        return None

    # Check ordering
    expected_order = ['gamma', 'beta', 'alpha', 'delta', 'theta']
    actual_means = sorted(stats.items(), key=lambda x: x[1]['mean'], reverse=True)

    checks = {
        'session': session_num,
        'stats': stats,
        'actual_order': [band for band, _ in actual_means],
        'expected_order': expected_order,
    }

    # Validate key patterns
    if len(stats) >= 5:
        # Check: gamma > beta > alpha
        checks['gamma_top'] = stats['gamma']['mean'] > stats['beta']['mean'] > stats['alpha']['mean']
        # Check: delta has higher std than theta
        checks['delta_more_variable'] = stats['delta']['std'] > stats['theta']['std']
        # Check: delta and theta near bottom (low mean)
        checks['delta_theta_low'] = stats['delta']['mean'] < stats['alpha']['mean']
    else:
        checks['gamma_top'] = None
        checks['delta_more_variable'] = None
        checks['delta_theta_low'] = None

    return checks

# ============================================================================
# MAIN
# ============================================================================

if __name__ == '__main__':
    print("="*80)
    print("BAND ORDERING VALIDATION")
    print("="*80)
    print("\nExpected pattern (top to bottom):")
    print("  1. gamma (highest dB)")
    print("  2. beta (near gamma)")
    print("  3. alpha (middle)")
    print("  4. delta (bottom, high variance)")
    print("  5. theta (bottom, low variance)")
    print()

    results = {}
    for session_num in range(44, 56):
        result = validate_session(session_num)
        if result:
            results[session_num] = result

    print("\nDetailed results:\n")
    for session_num in sorted(results.keys()):
        result = results[session_num]
        print(f"Session {session_num}:")

        # Show mean values in descending order
        stats = result['stats']
        print(f"  Band means (post-calibration, descending):")
        for band, data in sorted(stats.items(), key=lambda x: x[1]['mean'], reverse=True):
            print(f"    {band:6s}: mean={data['mean']:7.2f} dB, std={data['std']:5.2f} (n={data['n_points']})")

        # Show validation checks
        print(f"  Checks:")
        print(f"    gamma > beta > alpha? {result.get('gamma_top', 'N/A')}")
        print(f"    delta more variable than theta? {result.get('delta_more_variable', 'N/A')}")
        print(f"    delta/theta at bottom (below alpha)? {result.get('delta_theta_low', 'N/A')}")

        actual = result['actual_order']
        expected = result['expected_order']
        if actual == expected:
            print(f"  Ordering CORRECT: {' > '.join(actual)}")
        else:
            print(f"  Ordering ISSUE:")
            print(f"    Expected: {' > '.join(expected)}")
            print(f"    Got:      {' > '.join(actual)}")
        print()

    # Summary
    print("="*80)
    print("SUMMARY:")
    gamma_top_count = sum(1 for r in results.values() if r.get('gamma_top') is True)
    delta_var_count = sum(1 for r in results.values() if r.get('delta_more_variable') is True)
    delta_low_count = sum(1 for r in results.values() if r.get('delta_theta_low') is True)

    total = len(results)
    print(f"  gamma > beta > alpha: {gamma_top_count}/{total} sessions")
    print(f"  delta std > theta std: {delta_var_count}/{total} sessions")
    print(f"  delta/theta below alpha: {delta_low_count}/{total} sessions")
    print("="*80)

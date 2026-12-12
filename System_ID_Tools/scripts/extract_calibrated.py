#!/usr/bin/env python3
"""
Extract EEG signals using gridline-based calibration.

Uses detected horizontal gridlines to establish dB scale,
then extracts curves by color.
"""

import sys
from pathlib import Path
import numpy as np
from PIL import Image
import cv2

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.extract_lib import load, find_horizontal_gridlines, find_xtick_clusters, extract_curve

# Colors observed in session 44 images (different from the locked_colors.py reference)
ACTUAL_COLORS = {
    'delta': (59, 202, 246),    # Brighter cyan
    'theta': (59, 202, 246),    # Nearly identical to delta in these images
    'alpha': (58, 128, 226),    # Blue
    'beta': (108, 74, 169),     # Purple
}

# Try both locked and actual colors
LOCKED_COLORS = {
    'delta': (0, 220, 255),
    'theta': (0, 200, 255),
    'alpha': (0, 100, 255),
    'beta': (180, 0, 180),
}

COLOR_TOLERANCE = 100  # Increased to match color variations

EEG_DB = Path(__file__).parent.parent.parent / "EEG_Trace_Database"

# ============================================================================
# CALIBRATION
# ============================================================================

def detect_db_scale_from_gridlines(arr):
    """
    Detect dB scale by analyzing horizontal gridlines.

    Returns: {
        'y_pixels': [pixel_y for each gridline],
        'db_values': [db value for each gridline],
        'spacing': average pixel spacing between gridlines
    }

    Assumes gridlines are evenly spaced and represent:
    [19, 15, 11, 8, 4, 0] dB from top to bottom
    """
    h, w, _ = arr.shape

    # Sample right side (0.85-0.97 of width) where gridlines are clearer
    gl = find_horizontal_gridlines(
        arr,
        x_sample=(0.85, 0.97),
        y_range=(int(h*0.15), int(h*0.85)),
        min_run=200
    )

    print(f"    Found {len(gl)} candidate gridlines")

    if len(gl) < 2:
        print(f"    WARNING: Too few gridlines ({len(gl)}), using fallback")
        return None

    # Sort by y position
    gl = sorted(gl)
    print(f"    Gridline y-positions: {gl[:6]}")

    # Typical dB values (reversed because pixel_y increases downward)
    db_scale = [19, 15, 11, 8, 4, 0]

    # If we have ~6 gridlines, map them directly
    if len(gl) >= 6:
        y_pixels = gl[:6]
        db_values = db_scale
        spacing = np.mean(np.diff(y_pixels))
        print(f"    Matched 6 gridlines to dB scale: {list(zip(y_pixels, db_values))}")
    elif len(gl) >= 3:
        # Use only the detected gridlines
        y_pixels = gl[:len(gl)]
        # Estimate dB values based on position
        n = len(gl)
        db_values = list(reversed(np.linspace(0, 19, n).astype(int)))
        spacing = np.mean(np.diff(y_pixels)) if len(y_pixels) > 1 else 50

        print(f"    Partial mapping ({n} gridlines): {list(zip(y_pixels, db_values))}")
    else:
        return None

    return {
        'y_pixels': np.array(y_pixels),
        'db_values': np.array(db_values),
        'spacing': spacing
    }

def calibrate_from_gridlines(gridlines):
    """Create linear calibration from gridline data."""
    if not gridlines or len(gridlines['y_pixels']) < 2:
        return None

    y_pixels = gridlines['y_pixels']
    db_values = gridlines['db_values']

    # Linear regression
    A = np.vstack([y_pixels, np.ones_like(y_pixels)]).T
    slope, intercept = np.linalg.lstsq(A, db_values, rcond=None)[0]

    return {
        'slope': slope,
        'intercept': intercept,
        'r_squared': np.corrcoef(y_pixels, db_values)[0, 1]**2
    }

def extract_eeg_calibrated(image_path):
    """Extract EEG with gridline-based calibration."""
    print(f"\n  {Path(image_path).name}")

    arr = load(str(image_path))
    h, w, _ = arr.shape
    result = {'path': image_path, 'ok': False, 'notes': [], 'h': h, 'w': w}

    # Step 1: Detect gridlines and dB scale
    print(f"    Detecting gridlines...")
    gridlines = detect_db_scale_from_gridlines(arr)

    if not gridlines:
        result['notes'].append('Gridline detection failed')
        return result

    # Step 2: Calibrate Y-axis
    print(f"    Calibrating Y-axis...")
    ycal = calibrate_from_gridlines(gridlines)

    if not ycal:
        result['notes'].append('Y-axis calibration failed')
        return result

    print(f"    Y-axis: slope={ycal['slope']:.6f}, intercept={ycal['intercept']:.2f}")
    print(f"    R²={ycal['r_squared']:.4f}")
    result['ycal'] = ycal

    # Step 3: X-axis calibration
    print(f"    Calibrating X-axis...")
    xticks = find_xtick_clusters(arr, y_band=(int(h*0.90), int(h*0.99)), min_gap=20)
    if not xticks:
        xticks = find_xtick_clusters(arr, y_band=(int(h*0.85), int(h*0.97)), min_gap=20)

    xcal = {}
    if xticks and len(xticks) >= 2:
        x_pixels = np.array([t[0] for t in xticks])
        # Assume uniform time grid (0 to 150 seconds typical for sessions)
        t_values = np.linspace(0, 120, len(x_pixels))

        A = np.vstack([x_pixels, np.ones_like(x_pixels)]).T
        slope, intercept = np.linalg.lstsq(A, t_values, rcond=None)[0]
        xcal = {'slope': slope, 'intercept': intercept}

        print(f"    X-axis: slope={slope:.6f}, intercept={intercept:.2f}")
        print(f"    Time range: {intercept:.1f}s to {slope*w + intercept:.1f}s")
    else:
        print(f"    WARNING: Weak X-axis calibration, using fallback")
        xcal = {'slope': 120.0/w, 'intercept': 0}

    result['xcal'] = xcal

    # Step 4: Extract curves by color
    print(f"    Extracting curves...")
    region = (int(w*0.04), int(w*0.995), int(h*0.15), int(h*0.95))
    curves = {}

    for band, color in ACTUAL_COLORS.items():
        xs, ys = extract_curve(arr, color, region, tol=COLOR_TOLERANCE)

        if len(xs) < 8:
            print(f"      {band}: insufficient pixels ({len(xs)})")
            continue

        # Convert pixels to (time, dB)
        t = xs * xcal['slope'] + xcal['intercept']
        db = ys * ycal['slope'] + ycal['intercept']

        # Sort by time
        order = np.argsort(t)
        t_sorted = t[order]
        db_sorted = db[order]

        curves[band] = {
            't': t_sorted,
            'db': db_sorted,
            'n_points': len(xs)
        }

        print(f"      {band}: {len(xs)} pixels -> {len(t_sorted)} points")
        print(f"        Time: [{t_sorted.min():.1f}, {t_sorted.max():.1f}]s")
        print(f"        dB: [{db_sorted.min():.2f}, {db_sorted.max():.2f}]")

    if 'delta' not in curves:
        result['notes'].append('No delta curve found')
        return result

    result['curves'] = curves
    result['ok'] = True
    return result

# ============================================================================
# MAIN
# ============================================================================

if __name__ == '__main__':
    print("="*70)
    print("CALIBRATED EEG EXTRACTION")
    print("="*70)

    # Test on session 44 files
    test_files = [
        EEG_DB / "44_87_EEG1.jpg",
        EEG_DB / "44_87_EEG2.jpg",
    ]

    results = {}
    for test_file in test_files:
        if test_file.exists():
            result = extract_eeg_calibrated(str(test_file))
            results[test_file.name] = result
        else:
            print(f"\n  {test_file.name}: NOT FOUND")

    print(f"\n{'='*70}")
    print("SUMMARY")
    print(f"{'='*70}")

    for fname, result in results.items():
        status = "SUCCESS" if result['ok'] else "FAILED"
        print(f"\n{fname}: {status}")

        if result['ok']:
            for band, data in result.get('curves', {}).items():
                print(f"  {band:6s}: {data['n_points']:3d} points, "
                      f"t=[{data['t'].min():6.1f}, {data['t'].max():6.1f}]s, "
                      f"dB=[{data['db'].min():6.2f}, {data['db'].max():6.2f}]")
        else:
            print(f"  Notes: {result.get('notes', [])}")

    print(f"\n{'='*70}")

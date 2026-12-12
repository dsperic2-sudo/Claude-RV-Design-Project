#!/usr/bin/env python3
"""
Extract EEG signals using easyocr for dB label detection.

Uses easyocr to read dB values from the far-left margin,
then uses color-based curve detection to extract signal values.
"""

import sys
from pathlib import Path
import numpy as np
from PIL import Image
import cv2

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.extract_lib import load, find_horizontal_gridlines, find_xtick_clusters, extract_curve

try:
    import easyocr
    READER = easyocr.Reader(['en'], gpu=False)
    print("[OCR] easyocr loaded successfully")
except Exception as e:
    print(f"[ERROR] Failed to load easyocr: {e}")
    sys.exit(1)

# ============================================================================
# CONFIGURATION
# ============================================================================

EEG_DB = Path(__file__).parent.parent.parent / "EEG_Trace_Database"

# Locked colors from the reference image analysis
LOCKED_COLORS = {
    'delta': (0, 220, 255),      # Bright Cyan
    'theta': (0, 200, 255),      # Bright Cyan (slightly more blue)
    'alpha': (0, 100, 255),      # Blue
    'beta': (180, 0, 180),       # Purple/Magenta
}
COLOR_TOLERANCE = 40

# ============================================================================
# EASYOCR-BASED EXTRACTION
# ============================================================================

def extract_db_labels(arr):
    """
    Extract dB labels from far-left margin using easyocr.

    Returns dict: {pixel_y: db_value}
    """
    h, w, _ = arr.shape

    # Crop left margin (0-120 pixels wide, full height)
    left_margin = arr[:, :120]

    # Convert to uint8 for easyocr
    left_margin_uint8 = left_margin.astype(np.uint8)

    print(f"    Reading dB labels from left margin ({left_margin_uint8.shape})...")

    try:
        results = READER.readtext(left_margin_uint8, detail=1)
    except Exception as e:
        print(f"    ERROR reading text: {e}")
        return {}

    db_labels = {}

    for (bbox, text, confidence) in results:
        text_clean = text.strip()

        # Extract dB number (e.g., "19", "15", "0")
        import re
        match = re.search(r'(\d+)', text_clean)
        if not match:
            continue

        db_value = int(match.group(1))

        # Get vertical position (center of bounding box)
        # bbox is [(x1,y1), (x2,y2), (x3,y3), (x4,y4)]
        y_coords = [pt[1] for pt in bbox]
        pixel_y = int(np.mean(y_coords))

        print(f"      Found: '{text_clean}' -> {db_value} dB at pixel_y={pixel_y} (conf={confidence:.2f})")
        db_labels[pixel_y] = db_value

    return db_labels

def calibrate_y_axis_from_db_labels(db_labels):
    """
    Create y-axis calibration from easyocr-extracted dB labels.

    Returns: {slope, intercept}
    """
    if len(db_labels) < 2:
        print(f"    ERROR: Need at least 2 dB labels, got {len(db_labels)}")
        return None

    pixel_ys = np.array(sorted(db_labels.keys()))
    db_values = np.array([db_labels[py] for py in pixel_ys])

    # Linear regression: db_value = slope * pixel_y + intercept
    # Note: pixel_y increases downward, db_value decreases upward (inverted)
    A = np.vstack([pixel_ys, np.ones_like(pixel_ys)]).T
    slope, intercept = np.linalg.lstsq(A, db_values, rcond=None)[0]

    print(f"    Y-axis calibration: slope={slope:.6f}, intercept={intercept:.2f}")
    print(f"      (at pixel_y=0: {intercept:.2f} dB)")
    print(f"      (at pixel_y=500: {slope*500+intercept:.2f} dB)")

    return {'slope': slope, 'intercept': intercept, 'db_labels': db_labels}

def extract_eeg_with_easyocr(image_path):
    """Extract EEG curves with easyocr-based dB calibration."""
    print(f"\n  Processing: {Path(image_path).name}")

    arr = load(str(image_path))
    h, w, _ = arr.shape
    result = {'path': image_path, 'w': w, 'h': h, 'ok': False, 'notes': []}

    # Step 1: Extract dB labels from left margin
    db_labels = extract_db_labels(arr)
    if not db_labels:
        result['notes'].append('No dB labels found in left margin')
        return result

    # Step 2: Calibrate Y-axis
    ycal = calibrate_y_axis_from_db_labels(db_labels)
    if ycal is None:
        result['notes'].append('Y-axis calibration failed')
        return result

    result['ycal'] = ycal

    # Step 3: Find gridlines and X-axis
    print(f"    Detecting gridlines...")
    gl = find_horizontal_gridlines(arr, x_sample=(0.85, 0.97), y_range=(int(h*0.15), int(h*0.85)))
    if len(gl) < 2:
        result['notes'].append(f'Gridline detection weak: {len(gl)} gridlines')

    print(f"    Found {len(gl)} gridlines")
    result['gridlines'] = gl

    # X-axis calibration
    print(f"    Calibrating X-axis...")
    xticks = find_xtick_clusters(arr, y_band=(int(h*0.90), int(h*0.99)), min_gap=20)
    if not xticks:
        xticks = find_xtick_clusters(arr, y_band=(int(h*0.85), int(h*0.97)), min_gap=20)

    xcal = {}
    if xticks and len(xticks) >= 2:
        # Simple calibration: assume first tick is 0s, last tick is ~120s or more
        # For now, use uniform spacing
        x_pixels = [t[0] for t in xticks]
        x_pixels = np.array(x_pixels)
        t_values = np.linspace(0, 120, len(x_pixels))

        A = np.vstack([x_pixels, np.ones_like(x_pixels)]).T
        slope, intercept = np.linalg.lstsq(A, t_values, rcond=None)[0]
        xcal = {'slope': slope, 'intercept': intercept}
        print(f"    X-axis: slope={slope:.6f}, intercept={intercept:.2f}")
    else:
        result['notes'].append('X-axis calibration weak')
        xcal = {'slope': 1.0/100, 'intercept': 0}  # Fallback

    result['xcal'] = xcal

    # Step 4: Extract curves by color
    print(f"    Extracting curves...")
    region = (int(w*0.04), int(w*0.995), int(h*0.20), max(gl) + 40 if gl else int(h*0.95))
    curves = {}

    for band, color in LOCKED_COLORS.items():
        xs, ys = extract_curve(arr, color, region, tol=COLOR_TOLERANCE)

        if len(xs) < 8:
            print(f"      {band}: insufficient pixels ({len(xs)})")
            continue

        # Convert pixels to (time, dB)
        t = xs * xcal['slope'] + xcal['intercept']
        db = ys * ycal['slope'] + ycal['intercept']

        order = np.argsort(t)
        curves[band] = {
            't': t[order],
            'db': db[order],
            'n_points': len(t)
        }
        print(f"      {band}: {len(xs)} points, t=[{t.min():.1f}, {t.max():.1f}]s, dB=[{db.min():.1f}, {db.max():.1f}]")

    if 'delta' not in curves or 'theta' not in curves:
        result['notes'].append('Missing delta or theta curve')
        return result

    result['curves'] = curves
    result['ok'] = True
    return result

# ============================================================================
# MAIN
# ============================================================================

if __name__ == '__main__':
    print("="*70)
    print("EASYOCR-BASED EEG EXTRACTION")
    print("="*70)

    # Test on session 44 EEG1
    test_file = EEG_DB / "44_87_EEG1.jpg"

    if not test_file.exists():
        print(f"ERROR: Test file not found: {test_file}")
        sys.exit(1)

    result = extract_eeg_with_easyocr(str(test_file))

    print(f"\n{'='*70}")
    print("RESULT SUMMARY")
    print(f"{'='*70}")
    print(f"Success: {result['ok']}")
    print(f"Notes: {result.get('notes', [])}")

    if result['ok']:
        for band, data in result.get('curves', {}).items():
            print(f"\n{band}:")
            print(f"  Points: {data['n_points']}")
            print(f"  Time range: {data['t'].min():.1f}s to {data['t'].max():.1f}s")
            print(f"  dB range: {data['db'].min():.1f} to {data['db'].max():.1f}")
            print(f"  First 5 points: {list(zip(data['t'][:5], data['db'][:5]))}")

    print(f"\n{'='*70}")

#!/usr/bin/env python3
"""
Extract EEG signals using easyocr (with SSL certificate bypass).
"""

import sys
from pathlib import Path
import ssl
import urllib.request

# Bypass SSL certificate verification for model downloads
ssl._create_default_https_context = ssl._create_unverified_context

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.extract_lib import load, find_horizontal_gridlines, find_xtick_clusters, extract_curve

print("[OCR] Loading easyocr...")
try:
    import easyocr
    READER = easyocr.Reader(['en'], gpu=False)
    print("[OCR] easyocr loaded successfully")
except Exception as e:
    print(f"[ERROR] Failed to load easyocr: {e}")
    sys.exit(1)

# Locked colors
LOCKED_COLORS = {
    'delta': (0, 220, 255),
    'theta': (0, 200, 255),
    'alpha': (0, 100, 255),
    'beta': (180, 0, 180),
}
COLOR_TOLERANCE = 40

EEG_DB = Path(__file__).parent.parent.parent / "EEG_Trace_Database"

# ============================================================================
# EXTRACTION
# ============================================================================

def extract_db_labels(arr):
    """Extract dB labels from far-left margin."""
    h, w, _ = arr.shape
    left_margin = arr[:, :120].astype(np.uint8)

    print(f"    Reading dB labels with easyocr...")
    try:
        results = READER.readtext(left_margin, detail=1)
    except Exception as e:
        print(f"    ERROR: {e}")
        return {}

    db_labels = {}
    import re

    for (bbox, text, confidence) in results:
        text_clean = text.strip()
        match = re.search(r'(\d+)', text_clean)
        if not match:
            continue

        db_value = int(match.group(1))
        y_coords = [pt[1] for pt in bbox]
        pixel_y = int(np.mean(y_coords))

        print(f"      '{text_clean}' -> {db_value} dB at y={pixel_y}")
        db_labels[pixel_y] = db_value

    return db_labels

def extract_eeg_with_easyocr(image_path):
    """Extract EEG."""
    print(f"\n  {Path(image_path).name}")

    arr = load(str(image_path))
    h, w, _ = arr.shape
    result = {'path': image_path, 'ok': False, 'notes': []}

    # Extract dB labels
    db_labels = extract_db_labels(arr)
    if not db_labels:
        result['notes'].append('No dB labels found')
        return result

    # Calibrate Y-axis
    pixel_ys = np.array(sorted(db_labels.keys()))
    db_values = np.array([db_labels[py] for py in pixel_ys])

    A = np.vstack([pixel_ys, np.ones_like(pixel_ys)]).T
    slope, intercept = np.linalg.lstsq(A, db_values, rcond=None)[0]

    print(f"    Y-axis: slope={slope:.6f}, intercept={intercept:.2f}")
    ycal = {'slope': slope, 'intercept': intercept}

    # X-axis (fallback)
    xcal = {'slope': 1.0/100, 'intercept': 0}

    # Extract curves
    print(f"    Extracting curves...")
    region = (int(w*0.04), int(w*0.995), int(h*0.20), int(h*0.95))
    curves = {}

    for band, color in LOCKED_COLORS.items():
        xs, ys = extract_curve(arr, color, region, tol=COLOR_TOLERANCE)

        if len(xs) < 8:
            continue

        t = xs * xcal['slope'] + xcal['intercept']
        db = ys * ycal['slope'] + ycal['intercept']
        order = np.argsort(t)

        curves[band] = {
            't': t[order],
            'db': db[order],
        }
        print(f"      {band}: {len(xs)} points, dB=[{db.min():.1f}, {db.max():.1f}]")

    if 'delta' not in curves:
        result['notes'].append('No delta curve')
        return result

    result['curves'] = curves
    result['ok'] = True
    return result

# ============================================================================

if __name__ == '__main__':
    print("="*70)
    print("EASYOCR EXTRACTION (SSL Bypass)")
    print("="*70)

    test_file = EEG_DB / "44_87_EEG1.jpg"

    if not test_file.exists():
        print(f"ERROR: {test_file} not found")
        sys.exit(1)

    result = extract_eeg_with_easyocr(str(test_file))

    print(f"\n{'='*70}")
    if result['ok']:
        print("SUCCESS - OCR extracted dB labels and curves!")
        for band, data in result.get('curves', {}).items():
            print(f"\n{band}: {len(data['t'])} points")
            if len(data['t']) > 0:
                print(f"  dB range: {data['db'].min():.2f} to {data['db'].max():.2f}")
    else:
        print(f"FAILED: {result.get('notes', [])}")
    print("="*70)

#!/usr/bin/env python3
"""
Extract EEG curves by line detection instead of color matching.

1. Find bright pixels (curves) on dark background
2. Cluster into separate line segments
3. Identify 5 distinct curves
4. Verify by color
5. Extract anchor points and create time series
"""

import sys
from pathlib import Path
import numpy as np
from scipy import ndimage
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent.parent))
from core.extract_lib import load, find_horizontal_gridlines, find_xtick_clusters
from locked_colors import LOCKED_COLORS

EEG_DB = Path(__file__).parent.parent.parent / "EEG_Trace_Database"

def extract_by_line_detection(image_path):
    """Extract curves using line detection."""
    print(f"\nAnalyzing: {Path(image_path).name}")

    arr = load(str(image_path))
    h, w, _ = arr.shape

    # Step 1: Identify bright pixels (curves on dark background)
    print("  Step 1: Detecting bright pixels...")

    # Convert to grayscale brightness
    brightness = arr.mean(axis=2)

    # Find dark background (typical value ~40-60)
    bg_brightness = np.percentile(brightness, 10)
    print(f"    Background brightness: {bg_brightness:.1f}")

    # Bright pixels are curves (threshold at significantly above background)
    bright_mask = brightness > (bg_brightness + 50)
    bright_pixels = np.where(bright_mask)

    print(f"    Found {len(bright_pixels[0])} bright pixels total")

    if len(bright_pixels[0]) == 0:
        print("    ERROR: No bright pixels found!")
        return None

    # Step 2: Cluster bright pixels by proximity (vertical position)
    print("  Step 2: Clustering into curves...")

    # Label connected components
    labeled_array, num_features = ndimage.label(bright_mask)
    print(f"    Found {num_features} connected components")

    # Find center Y of each component (representative curve position)
    curve_data = {}
    for component_id in range(1, min(num_features + 1, 100)):  # Limit to 100 components
        component_mask = labeled_array == component_id
        component_pixels = np.where(component_mask)

        # Skip tiny components (noise)
        if len(component_pixels[0]) < 50:
            continue

        # Get center Y position
        center_y = np.mean(component_pixels[0])
        center_x = np.mean(component_pixels[1])
        pixel_count = len(component_pixels[0])

        curve_data[component_id] = {
            'center_y': center_y,
            'center_x': center_x,
            'pixel_count': pixel_count,
            'pixels_y': component_pixels[0],
            'pixels_x': component_pixels[1],
            'component_mask': component_mask,
        }

    print(f"    Found {len(curve_data)} significant curve components")

    # Sort by center Y position (top to bottom)
    sorted_curves = sorted(curve_data.items(), key=lambda x: x[1]['center_y'])

    print(f"    Curves by vertical position (Y):")
    for i, (comp_id, data) in enumerate(sorted_curves):
        print(f"      Curve {i}: Y={data['center_y']:.0f}, pixels={data['pixel_count']}, X_range=[{data['pixels_x'].min()}, {data['pixels_x'].max()}]")

    # Step 3: Identify which curve is which band (should be 5 curves)
    print("  Step 3: Identifying bands...")

    if len(sorted_curves) < 5:
        print(f"    WARNING: Found only {len(sorted_curves)} curves, expected 5")
    elif len(sorted_curves) > 5:
        print(f"    WARNING: Found {len(sorted_curves)} curves, expected 5 - will use top 5")
        sorted_curves = sorted_curves[:5]

    # Based on vertical ordering (top to bottom should be: gamma, beta, alpha, theta, delta)
    band_order = ['gamma', 'beta', 'alpha', 'theta', 'delta']
    curves_by_band = {}

    for i, (comp_id, data) in enumerate(sorted_curves):
        if i < len(band_order):
            band_name = band_order[i]
        else:
            band_name = f"unknown_{i}"

        curves_by_band[band_name] = data
        print(f"    Curve {i} -> {band_name}: Y={data['center_y']:.0f}")

    # Step 4: Verify by color
    print("  Step 4: Color verification...")

    for band_name, data in curves_by_band.items():
        pixels_y = data['pixels_y'].astype(int)
        pixels_x = data['pixels_x'].astype(int)

        # Sample colors of this curve
        curve_pixels = arr[pixels_y, pixels_x, :]
        avg_color = np.mean(curve_pixels, axis=0).astype(int)

        if band_name in LOCKED_COLORS:
            expected_color = LOCKED_COLORS[band_name]
            dist = np.sqrt(np.sum((avg_color - expected_color) ** 2))
            print(f"    {band_name:6s}: RGB{tuple(avg_color)} (expected {expected_color}, dist={dist:.1f})")
        else:
            print(f"    {band_name:6s}: RGB{tuple(avg_color)}")

    # Step 5: Extract anchor points for each curve
    print("  Step 5: Extracting anchor points...")

    # Calibrate axes
    gl = find_horizontal_gridlines(arr, x_sample=(0.85, 0.97), y_range=(int(h*0.15), int(h*0.85)))
    if len(gl) < 2:
        print("    ERROR: Can't calibrate Y-axis (gridlines)")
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

    A = np.vstack([y_pixels, np.ones_like(y_pixels)]).T
    ycal_coeffs = np.linalg.lstsq(A, db_values, rcond=None)[0]

    # X-axis calibration
    xcal = {'slope': 150.0 / w, 'intercept': 0}

    # Extract anchor points by sampling X positions
    result = {
        'band_data': {},
        'ycal': ycal_coeffs,
        'xcal': xcal,
    }

    for band_name, data in curves_by_band.items():
        pixels_y = data['pixels_y']
        pixels_x = data['pixels_x']

        # Sort by X position
        sort_idx = np.argsort(pixels_x)
        x_sorted = pixels_x[sort_idx]
        y_sorted = pixels_y[sort_idx]

        # Sample at regular X intervals (e.g., every 50 pixels)
        sample_interval = max(1, len(x_sorted) // 30)  # ~30 anchor points

        anchor_points = []
        for i in range(0, len(x_sorted), sample_interval):
            x_pix = x_sorted[i]
            y_pix = y_sorted[i]

            # Convert to time and dB
            t_sec = x_pix * xcal['slope'] + xcal['intercept']
            db_val = y_pix * ycal_coeffs[0] + ycal_coeffs[1]

            anchor_points.append((t_sec, db_val))

        result['band_data'][band_name] = {
            'anchor_points': anchor_points,
            'pixel_count': len(x_sorted),
        }

        print(f"    {band_name:6s}: {len(anchor_points)} anchor points, t=[{anchor_points[0][0]:.1f}, {anchor_points[-1][0]:.1f}]s, dB=[{anchor_points[0][1]:.2f}, {anchor_points[-1][1]:.2f}]")

    return result

# ============================================================================
# MAIN
# ============================================================================

if __name__ == '__main__':
    print("="*70)
    print("LINE DETECTION BASED EEG EXTRACTION")
    print("="*70)

    # Test on session 47
    eeg1_path = EEG_DB / "47_90_EEG1.jpg"
    eeg2_path = EEG_DB / "47_90_EEG2.jpg"

    print("\n" + "="*70)
    print("EEG1 EXTRACTION")
    print("="*70)
    result1 = extract_by_line_detection(str(eeg1_path))

    print("\n" + "="*70)
    print("EEG2 EXTRACTION")
    print("="*70)
    result2 = extract_by_line_detection(str(eeg2_path))

    # Validate band ordering for EEG2
    if result2:
        print("\n" + "="*70)
        print("BAND ORDERING VALIDATION (EEG2)")
        print("="*70)
        print("Expected: gamma > beta > alpha > theta/delta (bottom)")

        # Get mean values from anchor points
        means = {}
        for band, data in result2['band_data'].items():
            if data['anchor_points']:
                mean_db = np.mean([pt[1] for pt in data['anchor_points']])
                means[band] = mean_db

        sorted_by_power = sorted(means.items(), key=lambda x: x[1], reverse=True)
        print("Actual ordering (by power):")
        for i, (band, power) in enumerate(sorted_by_power):
            print(f"  {i+1}. {band:6s}: {power:7.2f} dB")

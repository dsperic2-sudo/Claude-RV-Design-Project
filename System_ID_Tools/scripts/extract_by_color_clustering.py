#!/usr/bin/env python3
"""
Extract EEG curves by color-based clustering.

1. Find pixels that match curve colors (cyan, blue, purple)
2. Cluster them into separate curves
3. Extract time series with calibration
"""

import sys
from pathlib import Path
import numpy as np
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).parent.parent))
from core.extract_lib import load, find_horizontal_gridlines
from locked_colors import LOCKED_COLORS

EEG_DB = Path(__file__).parent.parent.parent / "EEG_Trace_Database"

def extract_by_color_clustering(image_path):
    """Extract curves using color-based clustering."""
    print(f"\nAnalyzing: {Path(image_path).name}")

    arr = load(str(image_path))
    h, w, _ = arr.shape

    print(f"  Image size: {w} x {h}")

    # Step 1: Create color mask for curve pixels
    # Curves are colored (not white/gray), so look for saturation
    print("  Step 1: Detecting colored pixels...")

    r, g, b = arr[:,:,0], arr[:,:,1], arr[:,:,2]

    # Calculate saturation: high saturation = colored, low saturation = white/gray
    max_rgb = np.maximum(np.maximum(r, g), b)
    min_rgb = np.minimum(np.minimum(r, g), b)
    saturation = (max_rgb - min_rgb) / (max_rgb + 0.001)  # Avoid division by zero

    # Curves should have moderate to high saturation and moderate brightness
    # (not too dark like background, not too bright like white UI)
    brightness = (r.astype(float) + g.astype(float) + b.astype(float)) / 3

    # Select pixels that are:
    # - Moderately saturated (curves are colored)
    # - Not too dark (not background)
    # - Not too bright/white (not UI elements)
    color_mask = (saturation > 0.05) & (brightness > 60) & (brightness < 240)

    colored_pixels = np.where(color_mask)
    print(f"    Found {len(colored_pixels[0])} colored pixels")

    if len(colored_pixels[0]) < 100:
        print("    ERROR: Too few colored pixels found!")
        return None

    # Step 2: Cluster colored pixels into curves
    print("  Step 2: Clustering into curves...")

    labeled_array, num_features = ndimage.label(color_mask)
    print(f"    Found {num_features} connected components")

    # Analyze each component
    curve_components = {}
    for comp_id in range(1, min(num_features + 1, 200)):
        component_mask = labeled_array == comp_id
        component_pixels = np.where(component_mask)

        # Skip tiny components
        if len(component_pixels[0]) < 100:
            continue

        center_y = np.mean(component_pixels[0])
        center_x = np.mean(component_pixels[1])
        pixel_count = len(component_pixels[0])
        x_span = component_pixels[1].max() - component_pixels[1].min()

        # Skip very narrow components (likely artifacts)
        if x_span < 50:
            continue

        # Get average color
        comp_pixels = arr[component_pixels]
        avg_color = np.mean(comp_pixels, axis=0).astype(int)

        curve_components[comp_id] = {
            'center_y': center_y,
            'center_x': center_x,
            'pixel_count': pixel_count,
            'x_span': x_span,
            'avg_color': avg_color,
            'pixels_y': component_pixels[0],
            'pixels_x': component_pixels[1],
        }

    print(f"    Found {len(curve_components)} significant curve components")

    # Sort by center Y (top to bottom)
    sorted_curves = sorted(curve_components.items(), key=lambda x: x[1]['center_y'])

    # Select top 5 curves
    if len(sorted_curves) < 5:
        print(f"    WARNING: Found only {len(sorted_curves)} curves, expected 5")
    else:
        sorted_curves = sorted_curves[:5]

    print("  Step 3: Mapping to bands...")

    band_order = ['gamma', 'beta', 'alpha', 'theta', 'delta']
    identified_curves = {}

    for i, (comp_id, data) in enumerate(sorted_curves):
        band_name = band_order[i] if i < len(band_order) else f"unknown_{i}"
        identified_curves[band_name] = data
        color = data['avg_color']
        print(f"    {band_name:6s} (Y={data['center_y']:.0f}): RGB({color[0]}, {color[1]}, {color[2]}), {data['pixel_count']} pixels, X_span={data['x_span']}")

    # Step 4: Calibrate axes
    print("  Step 4: Calibrating axes...")

    gl = find_horizontal_gridlines(arr, x_sample=(0.85, 0.97), y_range=(int(h*0.15), int(h*0.85)))
    if len(gl) < 2:
        print("    ERROR: Can't calibrate Y-axis")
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
    ycal = np.linalg.lstsq(A, db_values, rcond=None)[0]

    xcal = {'slope': 150.0 / w, 'intercept': 0}

    print(f"    Y-axis: dB = {ycal[0]:.6f} * pixel_y + {ycal[1]:.2f}")
    print(f"    X-axis: t_sec = {xcal['slope']:.6f} * pixel_x + {xcal['intercept']:.2f}")

    # Step 5: Extract anchor points
    print("  Step 5: Extracting anchor points...")

    result = {'band_data': {}, 'ycal': ycal, 'xcal': xcal}

    for band_name, data in identified_curves.items():
        pixels_y = data['pixels_y']
        pixels_x = data['pixels_x']

        # Sort by X
        sort_idx = np.argsort(pixels_x)
        x_sorted = pixels_x[sort_idx]
        y_sorted = pixels_y[sort_idx]

        # Sample anchor points
        n_samples = min(50, len(x_sorted) // 5)
        if n_samples < 5:
            n_samples = min(10, len(x_sorted))

        sample_indices = np.linspace(0, len(x_sorted)-1, n_samples, dtype=int)

        anchor_points = []
        for idx in sample_indices:
            x_pix = float(x_sorted[idx])
            y_pix = float(y_sorted[idx])

            t_sec = x_pix * xcal['slope'] + xcal['intercept']
            db_val = y_pix * ycal[0] + ycal[1]

            anchor_points.append((t_sec, db_val))

        result['band_data'][band_name] = {
            'anchor_points': anchor_points,
            'pixel_count': len(x_sorted),
        }

        db_vals = [pt[1] for pt in anchor_points]
        print(f"    {band_name:6s}: {len(anchor_points):2d} anchors, t=[{anchor_points[0][0]:.1f}, {anchor_points[-1][0]:.1f}]s, dB=[{min(db_vals):.2f}, {max(db_vals):.2f}]")

    return result

# ============================================================================
# MAIN
# ============================================================================

if __name__ == '__main__':
    print("="*70)
    print("COLOR-BASED CLUSTERING EEG EXTRACTION")
    print("="*70)

    eeg1_path = EEG_DB / "47_90_EEG1.jpg"
    eeg2_path = EEG_DB / "47_90_EEG2.jpg"

    print("\nEEG1:")
    result1 = extract_by_color_clustering(str(eeg1_path))

    print("\n" + "="*70)
    print("EEG2:")
    print("="*70)
    result2 = extract_by_color_clustering(str(eeg2_path))

    # Validate EEG2 ordering
    if result2:
        print("\n" + "="*70)
        print("BAND ORDERING VALIDATION (EEG2)")
        print("="*70)

        means = {}
        for band, data in result2['band_data'].items():
            if data['anchor_points']:
                mean_db = np.mean([pt[1] for pt in data['anchor_points']])
                means[band] = mean_db

        sorted_by_power = sorted(means.items(), key=lambda x: x[1], reverse=True)
        print("Expected: gamma > beta > alpha > theta/delta (bottom)")
        print("Actual ordering:")
        for i, (band, power) in enumerate(sorted_by_power):
            print(f"  {i+1}. {band:6s}: {power:7.2f} dB")

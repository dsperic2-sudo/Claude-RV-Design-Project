#!/usr/bin/env python3
"""
Detailed debugging of extraction process.
Shows what pixels are found for each color, and diagnostic info.
"""

import sys
from pathlib import Path
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.extract_lib import load, find_horizontal_gridlines, extract_curve, find_xtick_clusters
from locked_colors import LOCKED_COLORS, COLOR_TOLERANCE

EEG_DB = Path(__file__).parent.parent.parent / "EEG_Trace_Database"

def debug_session_47():
    """Debug extraction for session 47 EEG1."""
    eeg1_path = EEG_DB / "47_90_EEG1.jpg"

    print(f"Analyzing: {eeg1_path}")
    print(f"File exists: {eeg1_path.exists()}")

    arr = load(str(eeg1_path))
    h, w, _ = arr.shape

    print(f"\nImage dimensions: {w} x {h}")
    print(f"RGB ranges: R=[{arr[:,:,0].min()}, {arr[:,:,0].max()}], "
          f"G=[{arr[:,:,1].min()}, {arr[:,:,1].max()}], "
          f"B=[{arr[:,:,2].min()}, {arr[:,:,2].max()}]")

    # ===== GRIDLINE CALIBRATION DEBUG =====
    print(f"\n{'='*70}")
    print("GRIDLINE DETECTION (Y-axis calibration)")
    print(f"{'='*70}")

    gl = find_horizontal_gridlines(arr, x_sample=(0.85, 0.97), y_range=(int(h*0.15), int(h*0.85)))
    print(f"Found {len(gl)} gridlines at Y positions: {gl[:6]}")

    if len(gl) >= 2:
        diffs = np.diff(sorted(gl))
        print(f"Gridline spacing: {diffs[:5]} (avg={np.mean(diffs):.1f})")

    # ===== X-AXIS CALIBRATION DEBUG =====
    print(f"\n{'='*70}")
    print("X-AXIS DETECTION (Time calibration)")
    print(f"{'='*70}")

    xticks = find_xtick_clusters(arr, y_band=(int(h*0.90), int(h*0.99)), min_gap=20)
    if xticks:
        print(f"Found {len(xticks)} X-tick clusters")
        for i, tick in enumerate(xticks[:5]):
            print(f"  Tick {i}: {tick}")
    else:
        print("No X-ticks found!")

    # ===== COLOR DETECTION DEBUG =====
    print(f"\n{'='*70}")
    print("COLOR DETECTION & CURVE EXTRACTION")
    print(f"{'='*70}")
    print(f"Color tolerance: {COLOR_TOLERANCE}")

    region = (int(w*0.04), int(w*0.995), int(h*0.15), int(h*0.95))
    print(f"Curve region: x=[{region[0]}, {region[1]}], y=[{region[2]}, {region[3]}]")

    for band, color in LOCKED_COLORS.items():
        print(f"\n{band.upper()} - Target RGB{color}:")

        xs, ys = extract_curve(arr, color, region, tol=COLOR_TOLERANCE)

        print(f"  Found {len(xs)} pixels")

        if len(xs) > 0:
            # Find actual colors in detected pixels
            actual_colors = arr[ys.astype(int), xs.astype(int), :]
            avg_color = np.mean(actual_colors, axis=0).astype(int)
            print(f"  Actual avg color: RGB{tuple(avg_color)}")

            # Statistics
            print(f"  X range: {xs.min():.0f} to {xs.max():.0f}")
            print(f"  Y range: {ys.min():.0f} to {ys.max():.0f}")

            # Sample some pixels
            if len(xs) > 0:
                print(f"  Sample pixels:")
                indices = np.linspace(0, len(xs)-1, min(5, len(xs)), dtype=int)
                for idx in indices:
                    x, y = xs[idx], ys[idx]
                    r, g, b = arr[int(y), int(x), :]
                    dist = np.sqrt((r-color[0])**2 + (g-color[1])**2 + (b-color[2])**2)
                    print(f"    ({x:.0f}, {y:.0f}): RGB({r},{g},{b}) dist={dist:.1f}")

    # ===== COMPARE ALL BANDS =====
    print(f"\n{'='*70}")
    print("PIXEL COUNT COMPARISON")
    print(f"{'='*70}")

    pixel_counts = {}
    for band, color in LOCKED_COLORS.items():
        xs, ys = extract_curve(arr, color, region, tol=COLOR_TOLERANCE)
        pixel_counts[band] = len(xs)

    for band in sorted(pixel_counts.keys(), key=lambda b: pixel_counts[b], reverse=True):
        print(f"  {band:6s}: {pixel_counts[band]:5d} pixels")

    # ===== RECOMMENDATION =====
    print(f"\n{'='*70}")
    print("DIAGNOSTIC QUESTIONS")
    print(f"{'='*70}")
    print("""
1. Do you see clear separation between the 5 curves in the actual image?
2. Are any curves missing or very faint?
3. What color do delta/theta actually appear to be?
4. What color do alpha actually appear to be?
5. What color do beta/gamma actually appear to be?
6. Are the dB values in a different range than 0-20?
""")

if __name__ == '__main__':
    debug_session_47()

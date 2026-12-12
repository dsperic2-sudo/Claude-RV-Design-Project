#!/usr/bin/env python3
"""Sample delta and theta colors directly from EEG2 image."""

import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))
from core.extract_lib import load, extract_curve
from locked_colors import LOCKED_COLORS, COLOR_TOLERANCE

EEG_DB = Path(__file__).parent.parent.parent / "EEG_Trace_Database"

# Use session 54 EEG2 which the user zoomed in on
eeg2_path = EEG_DB / "54_74_EEG2.jpg"

arr = load(str(eeg2_path))
h, w, _ = arr.shape

# Sample the curve region
region = (int(w*0.04), int(w*0.995), int(h*0.15), int(h*0.95))
x0, x1, y0, y1 = region

curve_area = arr[y0:y1, x0:x1, :]

print(f"EEG2 image: {w} x {h}")
print(f"Curve region: x=[{x0}, {x1}], y=[{y0}, {y1}]")
print()

# Look for all distinct curve colors (non-background)
bright_mask = curve_area.mean(axis=2) > 80
curve_pixels = curve_area[bright_mask]

print(f"Found {len(curve_pixels)} bright pixels in curve region")
print()

# Cluster colors
color_clusters = {}
for pixel in curve_pixels:
    r, g, b = int(pixel[0]), int(pixel[1]), int(pixel[2])
    # Quantize to 10-value buckets to group similar colors
    key = (r//10*10, g//10*10, b//10*10)

    if key not in color_clusters:
        color_clusters[key] = []
    color_clusters[key].append((r, g, b))

# Sort by frequency and show top colors
sorted_clusters = sorted(color_clusters.items(), key=lambda x: len(x[1]), reverse=True)

print("Top 10 distinct curve colors (by frequency):")
for i, ((rq, gq, bq), samples) in enumerate(sorted_clusters[:10], 1):
    avg_r = int(np.mean([s[0] for s in samples]))
    avg_g = int(np.mean([s[1] for s in samples]))
    avg_b = int(np.mean([s[2] for s in samples]))

    print(f"  {i}. RGB({avg_r:3d}, {avg_g:3d}, {avg_b:3d}): {len(samples):5d} pixels")

    # Analyze this color
    saturation = (max(avg_r, avg_g, avg_b) - min(avg_r, avg_g, avg_b))
    brightness = (avg_r + avg_g + avg_b) / 3

    print(f"     Saturation={saturation:3d}, Brightness={brightness:6.1f}", end="")

    # Try to identify
    if saturation < 30:
        print(" -> LOW saturation (grayish) - likely THETA or GAMMA")
    elif avg_b > avg_g and avg_g > avg_r:
        print(" -> High B > G > R - likely cyan (DELTA)")
    else:
        print(" -> [other]")

print()
print("="*60)
print("ANALYSIS:")
print("User said: theta=close to gamma (grayish), delta=greener cyan")
print("  - Low saturation (< 30): probably theta")
print("  - Bright cyan (high B, high G, lower R): probably delta")
print()
print("Based on above, likely candidates:")
print("  delta: one of the bright cyans")
print("  theta: one of the low-saturation grays")

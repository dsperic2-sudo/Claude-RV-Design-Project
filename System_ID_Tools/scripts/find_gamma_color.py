#!/usr/bin/env python3
"""Find the gamma band color in EEG images."""

import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))
from core.extract_lib import load
from locked_colors import LOCKED_COLORS, COLOR_TOLERANCE

EEG_DB = Path(__file__).parent.parent.parent / "EEG_Trace_Database"

def find_all_curve_colors(image_path):
    """Sample all distinct curve colors in the image."""
    arr = load(str(image_path))
    h, w, _ = arr.shape

    # Sample the middle curve region
    x0, x1 = int(w*0.04), int(w*0.99)
    y0, y1 = int(h*0.20), int(h*0.90)
    sample = arr[y0:y1, x0:x1, :]

    print(f"\n{Path(image_path).name}")
    print(f"  Curve region: x=[{x0}, {x1}], y=[{y0}, {y1}]")

    # Find all non-background pixels (bright pixels, not black background)
    bright = sample.mean(axis=2) > 50
    curve_pixels = sample[bright]

    if len(curve_pixels) == 0:
        print("  No curve pixels found")
        return

    # Find unique colors by clustering
    unique_colors = {}
    for pixel in curve_pixels:
        r, g, b = int(pixel[0]), int(pixel[1]), int(pixel[2])
        key = (r//10*10, g//10*10, b//10*10)  # Quantize to 10-dB buckets

        if key not in unique_colors:
            unique_colors[key] = {'count': 0, 'samples': []}

        unique_colors[key]['count'] += 1
        if len(unique_colors[key]['samples']) < 5:
            unique_colors[key]['samples'].append((r, g, b))

    # Sort by frequency
    sorted_colors = sorted(unique_colors.items(), key=lambda x: x[1]['count'], reverse=True)

    print(f"  Top curve colors found:")
    for (r_q, g_q, b_q), data in sorted_colors[:10]:
        samples = data['samples']
        avg_r = int(np.mean([s[0] for s in samples]))
        avg_g = int(np.mean([s[1] for s in samples]))
        avg_b = int(np.mean([s[2] for s in samples]))

        print(f"    RGB({avg_r:3d}, {avg_g:3d}, {avg_b:3d}): {data['count']:6d} pixels")

        # Try to identify which band this is
        for band, (lr, lg, lb) in LOCKED_COLORS.items():
            dist = np.sqrt((avg_r - lr)**2 + (avg_g - lg)**2 + (avg_b - lb)**2)
            if dist < 80:
                print(f"              -> Likely {band} (dist={dist:.1f})")
                break
        else:
            print(f"              -> Unknown band (doesn't match delta/theta/alpha/beta)")

if __name__ == '__main__':
    test_files = [
        EEG_DB / "44_87_EEG1.jpg",
    ]

    for test_file in test_files:
        if test_file.exists():
            find_all_curve_colors(str(test_file))

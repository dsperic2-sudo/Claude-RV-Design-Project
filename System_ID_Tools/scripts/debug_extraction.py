#!/usr/bin/env python3
"""Debug color detection in EEG images."""

import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))
from core.extract_lib import load
from locked_colors import LOCKED_COLORS, COLOR_TOLERANCE

# Add gamma to test
TEST_COLORS = {
    **LOCKED_COLORS,
    'gamma': (200, 0, 200),  # Test gamma magenta
}

EEG_DB = Path(__file__).parent.parent.parent / "EEG_Trace_Database"

def debug_colors(image_path):
    """Analyze what colors are present in the image."""
    arr = load(str(image_path))
    h, w, _ = arr.shape

    print(f"\n{Path(image_path).name}")
    print(f"  Image size: {w} x {h}")
    print(f"  RGB ranges:")
    print(f"    R: [{arr[:,:,0].min()}, {arr[:,:,0].max()}]")
    print(f"    G: [{arr[:,:,1].min()}, {arr[:,:,1].max()}]")
    print(f"    B: [{arr[:,:,2].min()}, {arr[:,:,2].max()}]")

    # Sample the middle area where curves should be
    x0, x1 = int(w*0.04), int(w*0.99)
    y0, y1 = int(h*0.20), int(h*0.90)

    sample = arr[y0:y1, x0:x1, :]
    print(f"\n  Curve region: x=[{x0}, {x1}], y=[{y0}, {y1}]")
    print(f"  Sample area RGB ranges:")
    print(f"    R: [{sample[:,:,0].min()}, {sample[:,:,0].max()}]")
    print(f"    G: [{sample[:,:,1].min()}, {sample[:,:,1].max()}]")
    print(f"    B: [{sample[:,:,2].min()}, {sample[:,:,2].max()}]")

    # Look for colors matching our bands
    print(f"\n  Locked colors and detection:")
    for band, color in LOCKED_COLORS.items():
        r, g, b = color
        dr = abs(sample[:,:,0] - r)
        dg = abs(sample[:,:,1] - g)
        db = abs(sample[:,:,2] - b)
        dist = np.sqrt(dr**2 + dg**2 + db**2)

        matches = (dist <= COLOR_TOLERANCE).sum()
        if matches > 0:
            min_dist = dist[dist < 256].min()
            print(f"    {band:6s} {color}: {matches:6d} pixels (closest: {min_dist:.1f})")
        else:
            min_dist = dist.min()
            print(f"    {band:6s} {color}: {matches:6d} pixels (closest: {min_dist:.1f}) -- NOT FOUND")

        # Show closest colors to each band
        if matches == 0:
            closest_idx = np.unravel_index(dist.argmin(), dist.shape)
            closest_color = (
                int(sample[closest_idx[0], closest_idx[1], 0]),
                int(sample[closest_idx[0], closest_idx[1], 1]),
                int(sample[closest_idx[0], closest_idx[1], 2])
            )
            print(f"             Closest actual color: {closest_color}")

if __name__ == '__main__':
    test_files = [
        EEG_DB / "44_87_EEG1.jpg",
        EEG_DB / "44_87_EEG2.jpg",
    ]

    for test_file in test_files:
        if test_file.exists():
            debug_colors(str(test_file))
        else:
            print(f"\n{test_file.name}: NOT FOUND")

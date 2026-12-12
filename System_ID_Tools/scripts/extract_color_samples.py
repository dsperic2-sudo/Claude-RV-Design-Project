#!/usr/bin/env python3
"""Extract RGB values from color sample PNG files."""

from pathlib import Path
import numpy as np
from PIL import Image

base_path = Path(__file__).parent.parent.parent

color_files = {
    'gamma': '1_gamma.png',
    'beta': '2_beta.png',
    'alpha': '3_alpha.png',
    'delta': '4_delta.png',
    'theta': '5_theta.png',
}

print("Extracting RGB values from color samples:\n")

colors = {}

for band, filename in color_files.items():
    filepath = base_path / filename

    if not filepath.exists():
        print(f"ERROR: {filename} not found")
        continue

    img = Image.open(filepath).convert('RGB')
    arr = np.array(img)

    # Find the main color (not white/black background)
    # Average the middle area to get the dominant color
    h, w = arr.shape[:2]

    # Sample the main color area (avoiding edges)
    y_start = max(0, h // 4)
    y_end = min(h, 3 * h // 4)
    x_start = max(0, w // 4)
    x_end = min(w, 3 * w // 4)

    sample_area = arr[y_start:y_end, x_start:x_end, :]

    # Average the color
    avg_r = int(np.mean(sample_area[:, :, 0]))
    avg_g = int(np.mean(sample_area[:, :, 1]))
    avg_b = int(np.mean(sample_area[:, :, 2]))

    colors[band] = (avg_r, avg_g, avg_b)
    print(f"  {band:6s}: RGB({avg_r:3d}, {avg_g:3d}, {avg_b:3d})")

print("\n" + "="*60)
print("LOCKED_COLORS dictionary:")
print("="*60)
print("\nLOCKED_COLORS = {")
for band in ['delta', 'theta', 'alpha', 'beta', 'gamma']:
    if band in colors:
        rgb = colors[band]
        print(f"    '{band}': {rgb},")
print("}")

print("\n" + "="*60)
print("Color ordering by brightness (dB value):")
print("="*60)

sorted_by_brightness = sorted(colors.items(), key=lambda x: sum(x[1])/3, reverse=True)
for band, rgb in sorted_by_brightness:
    brightness = sum(rgb) / 3
    saturation = max(rgb) - min(rgb)
    print(f"  {band:6s}: RGB{rgb} brightness={brightness:6.1f}, saturation={saturation:3d}")

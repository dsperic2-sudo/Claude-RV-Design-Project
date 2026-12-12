#!/usr/bin/env python3
"""Extract exact delta and theta colors from the zoom image."""

import sys
from pathlib import Path
import numpy as np
from PIL import Image

def analyze_zoom_image(image_path):
    """Analyze colors in the zoomed EEG2 image."""
    img = Image.open(image_path).convert('RGB')
    arr = np.array(img)
    h, w, _ = arr.shape

    print(f"Image size: {w} x {h}")

    # Sample top curve area (delta - the brighter cyan curve at top ~1/3 of image)
    delta_region = arr[0:int(h*0.35), :, :]
    # Sample bottom curve area (theta - the muted curve at bottom ~1/3 of image)
    theta_region = arr[int(h*0.65):h, :, :]

    print("\nDelta (top, brighter cyan curve):")
    # Find non-background pixels (not dark)
    delta_bright = delta_region.mean(axis=2) > 100
    delta_pixels = delta_region[delta_bright]

    if len(delta_pixels) > 0:
        # Cluster by quantized color
        delta_colors = {}
        for pixel in delta_pixels:
            r, g, b = int(pixel[0]), int(pixel[1]), int(pixel[2])
            key = (r//5*5, g//5*5, b//5*5)
            if key not in delta_colors:
                delta_colors[key] = 0
            delta_colors[key] += 1

        # Top 5 colors
        top_delta = sorted(delta_colors.items(), key=lambda x: x[1], reverse=True)[:5]
        print("  Top colors:")
        for (r, g, b), count in top_delta:
            print(f"    RGB({r:3d}, {g:3d}, {b:3d}): {count:5d} pixels")

    print("\nTheta (bottom, muted grayish curve):")
    # Find non-background pixels
    theta_bright = theta_region.mean(axis=2) > 100
    theta_pixels = theta_region[theta_bright]

    if len(theta_pixels) > 0:
        # Cluster by quantized color
        theta_colors = {}
        for pixel in theta_pixels:
            r, g, b = int(pixel[0]), int(pixel[1]), int(pixel[2])
            key = (r//5*5, g//5*5, b//5*5)
            if key not in theta_colors:
                theta_colors[key] = 0
            theta_colors[key] += 1

        # Top 5 colors
        top_theta = sorted(theta_colors.items(), key=lambda x: x[1], reverse=True)[:5]
        print("  Top colors:")
        for (r, g, b), count in top_theta:
            print(f"    RGB({r:3d}, {g:3d}, {b:3d}): {count:5d} pixels")

    # Recommendations
    print("\n" + "="*60)
    print("RECOMMENDED COLOR UPDATES:")
    if len(top_delta) > 0:
        delta_color = top_delta[0][0]
        print(f"  delta: {delta_color}")
    if len(top_theta) > 0:
        theta_color = top_theta[0][0]
        print(f"  theta: {theta_color}")

if __name__ == '__main__':
    zoom_path = Path(__file__).parent.parent.parent / '54_74_EEG2-zoom.png'

    if not zoom_path.exists():
        print(f"ERROR: {zoom_path} not found")
        sys.exit(1)

    analyze_zoom_image(str(zoom_path))

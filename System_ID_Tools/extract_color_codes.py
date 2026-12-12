#!/usr/bin/env python3
"""
Extract and lock color codes from Muse EEG spectral diagrams.
Uses 45_97_EEG1.jpg and 45_97_EEG2.jpg as reference.

Output: Locked color dictionary for all future extractions.
"""

from PIL import Image
import numpy as np
from collections import defaultdict

def sample_color_swatches(image_path, power_bands_region=None):
    """
    Find and sample the color swatches below "Power bands" label.

    Expected layout:
    - "Power bands" text label
    - Four colored ovals horizontally: [Delta] [Theta] [Alpha] [Beta]

    Returns dict: {band_name: (R, G, B)}
    """

    img = Image.open(image_path).convert('RGB')
    img_array = np.array(img)

    print(f"\nImage: {image_path}")
    print(f"  Size: {img.size}")
    print(f"  Mode: {img.mode}")

    # If region not specified, scan the typical area below center
    # "Power bands" is usually around y=50-100, color ovals below at y=120-180
    if power_bands_region is None:
        power_bands_region = (10, 40, img.width - 10, 200)

    x1, y1, x2, y2 = power_bands_region
    region = img_array[y1:y2, x1:x2]

    # Find dominant color clusters in this region
    # Reshape to 2D for clustering
    pixels = region.reshape(-1, 3).astype(float)

    # Simple clustering: find 4 most common non-white colors
    # Filter out white/light gray (R>200, G>200, B>200)
    mask = (pixels[:, 0] < 200) | (pixels[:, 1] < 200) | (pixels[:, 2] < 200)
    colored_pixels = pixels[mask]

    if len(colored_pixels) == 0:
        print(f"  WARNING: No colored pixels found in region")
        return {}

    # Simple clustering using K-means (more memory efficient)
    try:
        from sklearn.cluster import KMeans

        # Use K-means with 4 clusters (one per band)
        kmeans = KMeans(n_clusters=4, random_state=42, n_init=10)
        kmeans.fit(colored_pixels)

        band_names = ['delta', 'theta', 'alpha', 'beta']
        band_colors = {}

        for i, center in enumerate(kmeans.cluster_centers_):
            if i < len(band_names):
                band_colors[band_names[i]] = tuple(map(int, center))
                print(f"    {band_names[i]:6s}: RGB{band_colors[band_names[i]]}")

        return band_colors

    except ImportError:
        print("  WARNING: sklearn not available. Falling back to histogram method...")

        # Fallback: use histogram to find dominant colors
        # Quantize to 8-bit and find most common colors
        quantized = (colored_pixels / 32).astype(int) * 32  # Quantize to 32-level bins
        unique_colors, counts = np.unique(quantized.astype(int).reshape(-1, 3),
                                         return_counts=True, axis=0)

        # Get top 4 colors by frequency
        top_indices = np.argsort(counts)[-4:][::-1]

        band_names = ['delta', 'theta', 'alpha', 'beta']
        band_colors = {}

        for i, idx in enumerate(top_indices):
            if i < len(band_names):
                color = unique_colors[idx]
                band_colors[band_names[i]] = tuple(map(int, color))
                print(f"    {band_names[i]:6s}: RGB{band_colors[band_names[i]]}")

        return band_colors

def manual_color_entry():
    """
    Prompt user to manually enter color codes if auto-detection fails.
    """
    print("\nManual Color Entry Mode")
    print("Enter RGB values (0-255) for each band:")

    colors = {}
    for band in ['delta', 'theta', 'alpha', 'beta']:
        while True:
            try:
                rgb_str = input(f"  {band.upper()} (R,G,B): ")
                r, g, b = map(int, rgb_str.split(','))
                if all(0 <= c <= 255 for c in [r, g, b]):
                    colors[band] = (r, g, b)
                    break
                else:
                    print("    Values must be 0-255")
            except:
                print("    Invalid input. Format: R,G,B (e.g., 0,255,255)")

    return colors

def save_locked_colors(colors, output_file='locked_colors.py'):
    """
    Save locked color codes to a Python file for use in extraction.
    """

    code = '''# LOCKED COLOR CODES for Muse EEG Spectral Diagrams
# Extracted from 45_97_EEG1.jpg and 45_97_EEG2.jpg
# These colors are used for all curve extraction

LOCKED_COLORS = {
    'delta': %s,    # Teal-green
    'theta': %s,    # Cyan (light blue)
    'alpha': %s,    # Blue
    'beta': %s,     # Orange/Red
}

# Color tolerance for matching (pixels within this distance are considered part of curve)
COLOR_TOLERANCE = 30

# Band configuration
BANDS = ['delta', 'theta', 'alpha', 'beta']
IGNORE_BANDS = ['gamma']  # Magenta, not used

''' % (colors['delta'], colors['theta'], colors['alpha'], colors['beta'])

    with open(output_file, 'w') as f:
        f.write(code)

    print(f"\nLocked colors saved to: {output_file}")
    print(code)

if __name__ == '__main__':
    print("="*70)
    print("MUSE EEG COLOR CODE EXTRACTION & LOCKING")
    print("="*70)

    eeg_db_path = r"C:\Users\PC\eric\IH-SYNC\Claude_RV+Design_Project\EEG_Trace_Database"

    ref_images = [
        f"{eeg_db_path}\\45_97_EEG1.jpg",
        f"{eeg_db_path}\\45_97_EEG2.jpg",
    ]

    all_colors = {}

    for img_path in ref_images:
        try:
            colors = sample_color_swatches(img_path)
            if colors:
                # Merge with previous (average them if we have both)
                for band, rgb in colors.items():
                    if band in all_colors:
                        # Average the two readings
                        prev = all_colors[band]
                        all_colors[band] = tuple(
                            int((prev[i] + rgb[i]) / 2) for i in range(3)
                        )
                    else:
                        all_colors[band] = rgb
        except FileNotFoundError as e:
            print(f"  ERROR: {e}")

    # If auto-detection didn't work, ask for manual entry
    if not all_colors or len(all_colors) < 4:
        print("\nAuto-detection incomplete. Falling back to manual entry...")
        all_colors = manual_color_entry()

    # Save locked colors
    if all_colors and len(all_colors) == 4:
        save_locked_colors(all_colors,
                          output_file=f"{eeg_db_path}\\..\\System_ID_Tools\\locked_colors.py")
        print("\n✓ Color codes locked successfully!")
        print("  Use these colors for all future extractions.")
    else:
        print("\n✗ Failed to extract/verify all 4 colors. Please try manual entry.")

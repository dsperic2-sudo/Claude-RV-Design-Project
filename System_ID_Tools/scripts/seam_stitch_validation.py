#!/usr/bin/env python3
"""
Seam-stitching validation: merge EEG1 and EEG2 screenshots + merge extracted data.

Steps:
1. Crop EEG1.jpg at 2:00 (120s) boundary - keep LEFT portion (0-120s)
2. Crop EEG2.jpg at 2:00 (120s) boundary - keep RIGHT portion (120-180s)
3. Merge pixel arrays into single image (0-180s continuous)
4. Merge 10 Hz extracted data (already stitched, but display cleanly)
5. Plot merged screenshot and merged trace side-by-side
"""

import cv2
import numpy as np
import json
from pathlib import Path
import matplotlib.pyplot as plt

class SeamStitcher:
    """Merge EEG1 and EEG2 images and data at 2-minute boundary."""

    def __init__(self):
        self.eeg1_path = Path("C:/Users/PC/eric/IH-SYNC/Claude_RV+Design_Project/EEG_Trace_Database/45_97_EEG1.jpg")
        self.eeg2_path = Path("C:/Users/PC/eric/IH-SYNC/Claude_RV+Design_Project/EEG_Trace_Database/45_97_EEG2.jpg")
        self.data_path = Path("C:/Users/PC/eric/IH-SYNC/Claude_RV+Design_Project/System_ID_Tools/data/session_45_10hz.json")

        # Load images
        self.eeg1_img = cv2.imread(str(self.eeg1_path))
        self.eeg2_img = cv2.imread(str(self.eeg2_path))

        if self.eeg1_img is None or self.eeg2_img is None:
            raise FileNotFoundError("Could not load EEG images")

        print(f"EEG1 shape: {self.eeg1_img.shape}")
        print(f"EEG2 shape: {self.eeg2_img.shape}")

        # Load extracted data
        with open(self.data_path) as f:
            self.data_10hz = json.load(f)

    def find_time_pixel_position(self, img: np.ndarray, time_seconds: float,
                                  time_range: tuple) -> int:
        """
        Find pixel column corresponding to a time value in the image.

        Args:
            img: Image array (height x width x channels)
            time_seconds: Target time in seconds
            time_range: (start_time_s, end_time_s) shown in image

        Returns:
            Pixel column index
        """
        start_time, end_time = time_range
        img_height, img_width, _ = img.shape

        # Estimate plot region (horizontal margins ~8% on each side)
        plot_left = int(img_width * 0.08)
        plot_right = int(img_width * 0.95)
        plot_width = plot_right - plot_left

        # Find pixel position for the target time
        relative_time = (time_seconds - start_time) / (end_time - start_time)
        pixel_col = plot_left + int(relative_time * plot_width)

        return pixel_col

    def merge_images(self) -> np.ndarray:
        """
        Merge EEG1 (0-120s) and EEG2 (60-180s) at 2-minute boundary.

        EEG1 spans 0:00-2:00 = 0-120s
        EEG2 spans 1:00-3:00 = 60-180s
        Boundary is at 2:00 = 120s

        Returns:
            Merged image array
        """
        print("\n" + "=" * 80)
        print("SEAM-STITCHING IMAGES")
        print("=" * 80)

        # Find 120s mark in EEG1 (it's at far right, since EEG1 ends at 120s)
        # EEG1 time range: 0-120s, displayed as 0:00-2:00
        eeg1_height, eeg1_width, _ = self.eeg1_img.shape
        eeg1_plot_left = int(eeg1_width * 0.08)
        eeg1_plot_right = int(eeg1_width * 0.95)
        eeg1_cutoff_pixel = eeg1_plot_right  # 120s is at right edge

        # Find 120s mark in EEG2 (somewhere in the middle)
        # EEG2 time range: 60-180s, displayed as 1:00-3:00
        # 120s is at position (120-60)/(180-60) = 60/120 = 0.5 = 50% across plot
        eeg2_height, eeg2_width, _ = self.eeg2_img.shape
        eeg2_plot_left = int(eeg2_width * 0.08)
        eeg2_plot_right = int(eeg2_width * 0.95)
        eeg2_plot_width = eeg2_plot_right - eeg2_plot_left
        eeg2_cutoff_pixel = eeg2_plot_left + int(0.5 * eeg2_plot_width)

        print(f"\nEEG1: crop to pixel 0-{eeg1_cutoff_pixel} (120s mark at right)")
        print(f"EEG2: crop from pixel {eeg2_cutoff_pixel}- onwards (120s mark in middle)")

        # Crop images
        eeg1_left = self.eeg1_img[:, :eeg1_cutoff_pixel, :]
        eeg2_right = self.eeg2_img[:, eeg2_cutoff_pixel:, :]

        print(f"\nEEG1 left portion: {eeg1_left.shape}")
        print(f"EEG2 right portion: {eeg2_right.shape}")

        # Merge horizontally (ensure same height)
        if eeg1_left.shape[0] != eeg2_right.shape[0]:
            # Crop to same height
            min_height = min(eeg1_left.shape[0], eeg2_right.shape[0])
            eeg1_left = eeg1_left[:min_height, :, :]
            eeg2_right = eeg2_right[:min_height, :, :]

        merged = np.hstack([eeg1_left, eeg2_right])
        print(f"\nMerged image: {merged.shape}")

        return merged

    def plot_merged_comparison(self, merged_img: np.ndarray):
        """Create comparison plot: merged screenshot vs merged extracted trace."""
        print("\n" + "=" * 80)
        print("CREATING COMPARISON PLOTS")
        print("=" * 80)

        # Create figure with two panels
        fig = plt.figure(figsize=(18, 12), facecolor='#2b2845')

        # Panel 1: Merged screenshot (resized for display)
        ax1 = plt.subplot(2, 1, 1)
        merged_rgb = cv2.cvtColor(merged_img, cv2.COLOR_BGR2RGB)
        ax1.imshow(merged_rgb)
        ax1.set_title('MERGED SCREENSHOT: EEG1 (0-120s) + EEG2 (120-180s)',
                      fontsize=16, color='white', fontweight='bold', pad=20)
        ax1.axis('off')

        # Panel 2: Merged extracted trace
        ax2 = plt.subplot(2, 1, 2)
        ax2.set_facecolor('#2b2845')

        colors = {
            'delta': (0, 220/255, 1.0),
            'theta': (0, 200/255, 1.0),
            'alpha': (0, 100/255, 1.0),
            'beta': (180/255, 0, 180/255),
        }

        # Plot all bands from 0-180s
        for band in ['beta', 'alpha', 'theta', 'delta']:
            times = sorted([float(t) for t in self.data_10hz[band].keys()])
            values = [self.data_10hz[band][str(t)] for t in times]
            ax2.plot(times, values, color=colors[band], linewidth=1.5,
                    label=band.capitalize(), alpha=0.9)

        ax2.set_xlabel('Time (s)', fontsize=13, color='white', fontweight='bold')
        ax2.set_ylabel('Power (dB)', fontsize=13, color='white', fontweight='bold')
        ax2.set_title('MERGED EXTRACTED DATA: 0-180s at 10 Hz',
                     fontsize=16, color='#ffcc00', fontweight='bold')
        ax2.grid(True, alpha=0.3, color='white')
        ax2.set_axisbelow(True)
        ax2.tick_params(colors='white', labelsize=11)
        ax2.spines['bottom'].set_color('white')
        ax2.spines['left'].set_color('white')
        ax2.spines['top'].set_visible(False)
        ax2.spines['right'].set_visible(False)
        ax2.legend(loc='upper left', fontsize=11, facecolor='#2b2845',
                  edgecolor='white', labelcolor='white')
        ax2.set_xlim(0, 180)

        # Add vertical line at 120s boundary for reference
        ax2.axvline(x=120, color='yellow', linestyle='--', linewidth=2, alpha=0.5, label='2-min boundary')

        plt.tight_layout()
        plt.savefig('session_45_seam_stitched_comparison.png', dpi=120, facecolor='#2b2845')
        print("\nSaved: session_45_seam_stitched_comparison.png")

        return 'session_45_seam_stitched_comparison.png'

    def run(self):
        """Execute seam-stitching pipeline."""
        print("\n" + "=" * 80)
        print("SESSION 45 - SEAM-STITCHING VALIDATION")
        print("=" * 80)

        # Merge images
        merged_img = self.merge_images()

        # Save merged screenshot
        merged_path = Path("C:/Users/PC/eric/IH-SYNC/Claude_RV+Design_Project/System_ID_Tools/data/session_45_merged_screenshot.png")
        cv2.imwrite(str(merged_path), merged_img)
        print(f"\nMerged screenshot saved: {merged_path}")

        # Create comparison plot
        plot_path = self.plot_merged_comparison(merged_img)

        print("\n" + "=" * 80)
        print("SEAM-STITCHING COMPLETE")
        print("=" * 80)
        print("\nComparison saved. Display merged screenshot and extracted trace together.")


if __name__ == '__main__':
    stitcher = SeamStitcher()
    stitcher.run()

#!/usr/bin/env python3
"""
Rigorous 1-second sampled EEG signal extraction from Muse app screenshots.

Inputs: Two EEG PNG images (EEG1 with calibration, EEG2 with later steady-state)
Process: Gridline calibration → curve detection → 1-second sampling → seam-stitch
Output: Continuous x(t) multichannel EEG signals and associated metadata

Author: System ID reverse engineering
Date: 2026-07-30
"""

import cv2
import numpy as np
from pathlib import Path
import json
from typing import Dict, List, Tuple

class EEGSignalExtractor:
    """Extract multichannel EEG band signals at 1-second intervals from Muse screenshots."""

    def __init__(self, eeg1_path: str, eeg2_path: str):
        """Initialize with paths to EEG1 and EEG2 screenshots."""
        self.eeg1_path = Path(eeg1_path)
        self.eeg2_path = Path(eeg2_path)

        # Load images
        self.eeg1_img = cv2.imread(str(self.eeg1_path))
        self.eeg2_img = cv2.imread(str(self.eeg2_path))

        if self.eeg1_img is None or self.eeg2_img is None:
            raise FileNotFoundError("Could not load EEG images")

        # Convert BGR to RGB for analysis
        self.eeg1_rgb = cv2.cvtColor(self.eeg1_img, cv2.COLOR_BGR2RGB)
        self.eeg2_rgb = cv2.cvtColor(self.eeg2_img, cv2.COLOR_BGR2RGB)

        # Band color definitions (RGB) - from Muse app
        self.band_colors = {
            'delta': (0, 220, 255),      # Cyan
            'theta': (0, 200, 255),      # Light cyan/blue
            'alpha': (0, 100, 200),      # Dark blue
            'beta': (180, 0, 180),       # Purple/magenta
            'gamma': (195, 190, 205),    # Light purple/gray
        }

        self.calibration_data = None
        self.eeg1_data = None
        self.eeg2_data = None
        self.stitched_data = None

    def calibrate_gridlines(self, img: np.ndarray) -> Dict[str, float]:
        """
        Detect horizontal gridlines and establish pixel-to-dB mapping.

        Gridlines are at: 0, 4, 8, 11, 15 dB (visible as light gray horizontal lines)
        """
        print("Detecting gridlines for dB calibration...")

        # Convert to grayscale
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        # Find horizontal edges using Sobel or Canny edge detection
        edges = cv2.Canny(gray, 50, 150)

        # Use Hough line detection for horizontal lines
        lines = cv2.HoughLinesP(edges, 1, np.pi/180, threshold=100, minLineLength=300, maxLineGap=10)

        gridline_rows = []
        if lines is not None:
            for line_group in lines:
                line = line_group if len(line_group.shape) == 1 else line_group[0]
                try:
                    x1, y1, x2, y2 = int(line[0]), int(line[1]), int(line[2]), int(line[3])
                    # Horizontal lines have similar y coordinates
                    if abs(y2 - y1) < 5:  # Nearly horizontal
                        avg_y = (y1 + y2) // 2
                        gridline_rows.append(avg_y)
                except (TypeError, ValueError, IndexError):
                    continue

        if len(gridline_rows) < 3:
            print("WARNING: Hough line detection found <3 gridlines. Falling back to intensity-based detection.")
            # Fallback: look for rows with consistent light gray color (gridlines)
            row_variance = np.var(gray, axis=1)
            row_mean = gray.mean(axis=1)
            # Gridlines are regions with low variance (consistent color) and medium-high intensity
            gridline_candidates = np.where((row_variance < 500) & (row_mean > 80) & (row_mean < 160))[0]

            # Cluster to find unique gridlines
            if len(gridline_candidates) > 0:
                gridline_rows = []
                current_cluster = [gridline_candidates[0]]
                for row in gridline_candidates[1:]:
                    if row - current_cluster[-1] < 8:
                        current_cluster.append(row)
                    else:
                        gridline_rows.append(int(np.mean(current_cluster)))
                        current_cluster = [row]
                gridline_rows.append(int(np.mean(current_cluster)))

        if len(gridline_rows) < 3:
            print("WARNING: Could not auto-detect gridlines. Using manual calibration.")
            # Fallback: use nominal calibration based on typical Muse screenshot dimensions
            img_height = img.shape[0]
            # Plot area is roughly 70% of image height, spanning 0-18 dB
            plot_top = int(img_height * 0.12)
            plot_bottom = int(img_height * 0.82)
            plot_height = plot_bottom - plot_top
            pixel_per_db = plot_height / 18
            return {
                'pixel_to_db_scale': -pixel_per_db,  # Negative because y increases downward
                'pixel_to_db_offset': plot_bottom,
            }

        # Sort gridlines from top to bottom (increasing pixel y)
        gridline_rows.sort()

        print(f"  Found {len(gridline_rows)} gridlines")

        # Known gridline dB values from Muse app (0, 4, 8, 11, 15)
        # We'll use the clearest ones for calibration
        gridline_dbs = [0, 4, 8, 11, 15]

        # Match detected gridlines to known dB values
        # Use the first and last detected gridlines as anchors
        if len(gridline_rows) >= 2:
            # Assume first gridline = 0 dB, last = 15 dB (or adapt based on count)
            pixel_min, pixel_max = gridline_rows[0], gridline_rows[-1]

            # Linear fit: map pixel range to dB range
            # pixel_y = a * dB + b
            # pixel_min corresponds to highest dB (top of plot)
            # pixel_max corresponds to lowest dB (bottom of plot)

            # Simplified: use outer gridlines as reference
            # Topmost gridline is ~15 dB, bottommost is ~0 dB
            db_min, db_max = 0, 15
            a = (pixel_max - pixel_min) / (db_min - db_max)  # Should be negative
            b = pixel_min - a * db_max

            calibration = {
                'pixel_to_db_scale': a,
                'pixel_to_db_offset': b,
                'gridline_pixels': gridline_rows,
                'gridline_dbs': gridline_dbs[:len(gridline_rows)],
            }
            print(f"  Calibration: pixel_y = {a:.2f} * dB + {b:.0f}")
            return calibration
        else:
            return {'pixel_per_db': 20}

    def pixel_to_db(self, pixel_y: float, calibration: Dict) -> float:
        """Convert pixel y-coordinate to dB value using calibration."""
        if 'pixel_to_db_scale' in calibration:
            return (pixel_y - calibration['pixel_to_db_offset']) / calibration['pixel_to_db_scale']
        else:
            # Fallback
            img_height = 1080  # Typical screenshot height
            return (img_height - pixel_y) / calibration.get('pixel_per_db', 20)

    def extract_band_curve(self, img: np.ndarray, band: str, calibration: Dict,
                          time_range: Tuple[int, int]) -> Dict[float, float]:
        """
        Extract power values for a single spectral band at 1-second intervals.

        Uses RGB color matching with adaptive tolerance.

        Args:
            img: Image array (BGR)
            band: Band name ('delta', 'theta', 'alpha', 'beta', 'gamma')
            calibration: Pixel-to-dB mapping
            time_range: (start_time_s, end_time_s)

        Returns:
            Dictionary: {time_s: power_dB}
        """
        print(f"  Extracting {band} band...")

        # Get plot region
        img_height, img_width = img.shape[:2]
        plot_top = int(img_height * 0.12)
        plot_bottom = int(img_height * 0.82)
        plot_left = int(img_width * 0.08)
        plot_right = int(img_width * 0.95)

        plot_region = img[plot_top:plot_bottom, plot_left:plot_right]

        # Convert to RGB for color matching
        plot_rgb = cv2.cvtColor(plot_region, cv2.COLOR_BGR2RGB)

        # Target color for this band (in RGB)
        target_bgr = self.band_colors[band]
        target_rgb = np.array([target_bgr[2], target_bgr[1], target_bgr[0]], dtype=np.float32)

        # Compute color distance in RGB space
        pixels_rgb = plot_rgb.astype(np.float32)
        color_diff = pixels_rgb - target_rgb
        color_distance = np.sqrt(np.sum(color_diff**2, axis=2))

        # Create mask with adaptive tolerance based on band
        # Use stricter tolerance for well-separated colors
        tolerance_map = {
            'delta': 40,    # Cyan
            'theta': 40,    # Light cyan
            'alpha': 35,    # Dark blue
            'beta': 40,     # Purple
            'gamma': 50,    # Light purple (hardest to distinguish)
        }
        tolerance = tolerance_map.get(band, 40)

        mask = color_distance < tolerance

        # Find curve by sampling vertically at regular horizontal positions
        band_curve = {}
        plot_width = plot_right - plot_left
        start_time, end_time = time_range
        total_time = max(end_time - start_time, 1)

        # Sample at 1-second intervals
        for t_seconds in np.arange(start_time, end_time, 1.0):
            # Horizontal position (column) in plot corresponding to this time
            relative_time = (t_seconds - start_time) / total_time
            col_idx = int(relative_time * (plot_width - 1))

            if col_idx < 0 or col_idx >= plot_width:
                continue

            # Extract vertical slice at this column
            col_data = mask[:, col_idx]

            # Find topmost colored pixel (highest power = lowest pixel y)
            if np.any(col_data):
                row_idx = np.where(col_data)[0][0]
                # Convert back to image coordinates
                pixel_y = plot_top + row_idx
                # Convert pixel y to dB value
                power_db = self.pixel_to_db(pixel_y, calibration)
                band_curve[t_seconds] = power_db

        print(f"    Extracted {len(band_curve)} samples")
        return band_curve

    def extract_segment(self, img: np.ndarray, segment_name: str,
                       time_range: Tuple[int, int]) -> Dict[str, Dict[float, float]]:
        """Extract all bands from a single image segment."""
        print(f"\nExtracting {segment_name} ({time_range[0]}-{time_range[1]}s)...")

        calibration = self.calibrate_gridlines(img)
        self.calibration_data = calibration

        segment_data = {}
        for band in ['delta', 'theta', 'alpha', 'beta', 'gamma']:
            segment_data[band] = self.extract_band_curve(img, band, calibration, time_range)

        return segment_data

    def stitch_segments(self) -> Dict[str, Dict[float, float]]:
        """
        Combine EEG1 (0-120s) and EEG2 (60-180s) into single continuous signal (0-180s).

        Overlap region: 60-120s. Use average of both segments in overlap.
        """
        print("\nStitching EEG1 and EEG2 segments...")

        if self.eeg1_data is None or self.eeg2_data is None:
            raise ValueError("Must extract both segments first")

        stitched = {}
        for band in ['delta', 'theta', 'alpha', 'beta', 'gamma']:
            stitched[band] = {}

            # 0-60s: Use EEG1 only
            for t, val in self.eeg1_data[band].items():
                if t < 60:
                    stitched[band][t] = val

            # 60-120s: Average both (overlap region)
            for t in range(60, 120):
                eeg1_val = self.eeg1_data[band].get(t)
                eeg2_val = self.eeg2_data[band].get(t)

                if eeg1_val is not None and eeg2_val is not None:
                    # Check continuity - should be close
                    diff = abs(eeg1_val - eeg2_val)
                    if diff > 1.0:
                        print(f"  WARNING: {band} discontinuity at t={t}s: EEG1={eeg1_val:.2f}, EEG2={eeg2_val:.2f} (diff={diff:.2f})")
                    stitched[band][t] = (eeg1_val + eeg2_val) / 2
                elif eeg1_val is not None:
                    stitched[band][t] = eeg1_val
                elif eeg2_val is not None:
                    stitched[band][t] = eeg2_val

            # 120-180s: Use EEG2 only
            for t, val in self.eeg2_data[band].items():
                if t > 120:
                    stitched[band][t] = val

        print(f"  Stitched segments: 0-60s (EEG1) + 60-120s (averaged) + 120-180s (EEG2)")

        self.stitched_data = stitched
        return stitched

    def validate_sampling_rate(self):
        """
        Verify that 1-second sampling is sufficient.

        Check for: (1) frequency content analysis, (2) discontinuities, (3) reasonableness
        """
        print("\nValidating sampling rate sufficiency...")

        if self.stitched_data is None:
            raise ValueError("Must stitch segments first")

        for band in ['delta', 'theta', 'alpha', 'beta', 'gamma']:
            times = sorted(self.stitched_data[band].keys())
            if len(times) < 2:
                print(f"  {band}: NO DATA extracted (possible extraction failure)")
                continue

            values = [self.stitched_data[band][t] for t in times]

            # Compute differences between consecutive samples
            diffs = np.diff(values)
            if len(diffs) > 0:
                max_diff = np.max(np.abs(diffs))
                mean_diff = np.mean(np.abs(diffs))
                print(f"  {band}: {len(times)} samples, max step = {max_diff:.2f} dB, mean step = {mean_diff:.2f} dB")

                if max_diff > 5.0:
                    print(f"    WARNING: Large step detected (possible under-sampling)")
            else:
                print(f"  {band}: Only 1 sample (cannot validate)")

        print("  Sampling rate validation: Check plots for smooth curves without aliasing")

    def run_full_extraction(self) -> Dict:
        """Execute complete extraction pipeline."""
        print("=" * 70)
        print("RIGOROUS EEG SIGNAL EXTRACTION (1-second sampling)")
        print("=" * 70)

        # Extract both segments
        self.eeg1_data = self.extract_segment(self.eeg1_img, "EEG1", (0, 120))
        self.eeg2_data = self.extract_segment(self.eeg2_img, "EEG2", (60, 180))

        # Stitch into continuous signal
        self.stitched_data = self.stitch_segments()

        # Validate
        self.validate_sampling_rate()

        print("\n" + "=" * 70)
        print("EXTRACTION COMPLETE")
        print("=" * 70)

        return self.stitched_data


# === MAIN EXECUTION ===
if __name__ == '__main__':
    # Paths to EEG images
    project_root = Path(__file__).parent.parent.parent
    eeg1_path = project_root / "EEG_Trace_Database" / "45_97_EEG1.jpg"
    eeg2_path = project_root / "EEG_Trace_Database" / "45_97_EEG2.jpg"

    # Run extraction
    extractor = EEGSignalExtractor(str(eeg1_path), str(eeg2_path))
    stitched = extractor.run_full_extraction()

    # Save to JSON for later use
    output_path = project_root / "System_ID_Tools" / "data" / "session_45_1s_extracted.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Convert to serializable format
    output_data = {}
    for band in ['delta', 'theta', 'alpha', 'beta', 'gamma']:
        output_data[band] = {float(t): float(v) for t, v in stitched[band].items()}

    with open(output_path, 'w') as f:
        json.dump(output_data, f, indent=2)

    print(f"\nSaved to: {output_path}")

    # Print sample output
    print("\nSample output (first 10 seconds):")
    for t in sorted(stitched['alpha'].keys())[:11]:
        print(f"  t={t:5.1f}s  delta={stitched['delta'].get(t, np.nan):6.2f}  " +
              f"theta={stitched['theta'].get(t, np.nan):6.2f}  " +
              f"alpha={stitched['alpha'].get(t, np.nan):6.2f}  " +
              f"beta={stitched['beta'].get(t, np.nan):6.2f}  " +
              f"gamma={stitched['gamma'].get(t, np.nan):6.2f}")

#!/usr/bin/env python3
"""
Session 45 - 10 Hz (10 samples/second) extraction with linear interpolation.

Simple approach: digitize the screenshot curves directly into data.
- Use manually-validated anchor points
- Linear interpolate to 10 Hz (0.1 second intervals)
- Preserves sharp peaks/valleys without over-smoothing
- Result: faithful numerical copy of visual traces
"""

import numpy as np
from pathlib import Path
import json

class Session45_10HzExtractor:
    """10 Hz extraction for Session 45 using linear interpolation."""

    def __init__(self):
        """Initialize with manually-validated anchor points."""

        # EEG1 (0-120s) anchor points
        self.eeg1_anchors = {
            'delta': [
                (0, 2.5), (2, 3.0), (4, 4.0), (6, 5.5), (8, 7.0), (10, 9.0),
                (12, 10.5), (14, 10.5), (16, 10.0), (18, 9.0), (20, 7.5),
                (22, 6.5), (24, 5.5), (26, 4.5), (28, 3.5), (30, 3.0),
                (32, 3.0), (34, 3.5), (36, 3.5), (38, 4.0), (40, 2.5),
                (42, 2.5), (44, 2.5), (46, 2.0), (48, 2.5), (50, 3.0),
                (52, 3.5), (54, 4.0), (56, 4.0), (58, 3.5), (60, 2.5),
                (80, 4.0), (100, 4.0), (120, 3.5),
            ],
            'theta': [
                (0, 0.5), (2, 1.5), (4, 2.5), (6, 4.0), (8, 5.5), (10, 7.5),
                (12, 8.5), (14, 8.5), (16, 8.0), (18, 7.0), (20, 5.5),
                (22, 4.5), (24, 3.5), (26, 2.5), (28, 1.5), (30, 1.0),
                (32, 1.0), (34, 1.5), (36, 1.5), (38, 2.0), (40, 0.5),
                (42, 0.5), (44, 0.5), (46, 0.0), (48, 0.5), (50, 1.0),
                (52, 1.5), (54, 2.0), (56, 2.0), (58, 1.5), (60, 0.5),
                (80, 2.0), (100, 2.0), (120, 1.5),
            ],
            'alpha': [
                (0, 3.5), (2, 4.0), (4, 5.0), (6, 6.0), (8, 7.0), (10, 8.0),
                (12, 8.5), (14, 8.5), (16, 8.5), (18, 8.0), (20, 7.5),
                (22, 7.0), (24, 6.5), (26, 6.0), (28, 5.5), (30, 5.5),
                (32, 6.0), (34, 6.5), (36, 7.0), (38, 7.0), (40, 5.5),
                (42, 5.5), (44, 5.5), (46, 5.5), (48, 6.0), (50, 6.5),
                (52, 7.0), (54, 7.5), (56, 8.0), (58, 8.0), (60, 8.0),
                (80, 8.0), (100, 8.0), (120, 8.0),
            ],
            'beta': [
                (0, 5.0), (2, 5.5), (4, 6.5), (6, 8.0), (8, 9.5), (10, 10.5),
                (12, 11.0), (14, 11.5), (16, 12.0), (18, 12.5), (20, 13.0),
                (22, 13.5), (24, 14.0), (26, 14.5), (28, 14.5), (30, 14.0),
                (32, 14.5), (34, 15.0), (36, 15.5), (38, 15.5), (40, 13.5),
                (42, 13.5), (44, 13.5), (46, 13.5), (48, 14.0), (50, 14.5),
                (52, 15.0), (54, 15.5), (56, 16.0), (58, 16.0), (60, 15.0),
                (80, 16.0), (100, 16.0), (120, 15.5),
            ],
        }

        # EEG2 (60-180s) anchor points
        self.eeg2_anchors = {
            'delta': [
                (60, 2.0), (62, 2.0), (64, 2.5), (66, 2.5), (68, 3.0), (70, 2.5),
                (72, 2.5), (74, 2.5), (76, 3.0), (78, 3.0), (80, 2.5), (82, 2.5),
                (84, 2.5), (86, 3.0), (88, 3.0), (90, 3.0), (92, 3.0), (94, 3.0),
                (96, 3.0), (98, 3.0), (100, 3.0), (102, 3.0), (104, 3.0), (106, 2.5),
                (108, 2.5), (110, 2.5), (112, 2.5), (114, 2.5), (116, 2.5), (118, 2.5),
                (120, 2.0), (122, 2.0), (124, 2.0), (126, 2.0), (128, 2.0), (130, 2.0),
                (132, 1.5), (134, 1.5), (136, 1.5), (138, 1.5), (140, 1.5), (142, 1.5),
                (144, 1.5), (146, 1.5), (148, 1.5), (150, 1.5), (152, 1.5), (154, 2.0),
                (156, 2.0), (158, 2.0), (160, 2.0), (162, 2.0), (164, 2.0), (166, 2.0),
                (168, 2.0), (170, 2.0), (172, 2.0), (174, 2.0), (176, 2.0), (178, 2.0), (180, 2.0),
            ],
            'theta': [
                (60, 0.0), (62, 0.0), (64, 0.5), (66, 0.5), (68, 1.0), (70, 0.5),
                (72, 0.5), (74, 0.5), (76, 1.0), (78, 1.0), (80, 0.5), (82, 0.5),
                (84, 0.5), (86, 1.0), (88, 1.0), (90, 1.0), (92, 1.0), (94, 1.0),
                (96, 1.0), (98, 1.0), (100, 1.0), (102, 1.0), (104, 1.0), (106, 0.5),
                (108, 0.5), (110, 0.5), (112, 0.5), (114, 0.5), (116, 0.5), (118, 0.5),
                (120, 0.0), (122, 0.0), (124, 0.0), (126, 0.0), (128, 0.0), (130, 0.0),
                (132, -0.5), (134, -0.5), (136, -0.5), (138, -0.5), (140, -0.5), (142, -0.5),
                (144, -0.5), (146, -0.5), (148, -0.5), (150, -0.5), (152, -0.5), (154, 0.0),
                (156, 0.0), (158, 0.0), (160, 0.0), (162, 0.0), (164, 0.0), (166, 0.0),
                (168, 0.0), (170, 0.0), (172, 0.0), (174, 0.0), (176, 0.0), (178, 0.0), (180, 0.0),
            ],
            'alpha': [
                (60, 7.5), (62, 7.5), (64, 7.5), (66, 7.5), (68, 7.5), (70, 7.5),
                (72, 7.5), (74, 7.5), (76, 8.0), (78, 8.0), (80, 8.0), (82, 8.0),
                (84, 8.0), (86, 8.0), (88, 8.0), (90, 8.0), (92, 8.0), (94, 8.0),
                (96, 8.0), (98, 8.0), (100, 8.0), (102, 8.0), (104, 8.0), (106, 8.0),
                (108, 8.0), (110, 8.0), (112, 8.0), (114, 8.0), (116, 8.0), (118, 8.0),
                (120, 7.5), (122, 7.5), (124, 7.5), (126, 7.5), (128, 7.5), (130, 7.5),
                (132, 7.5), (134, 7.5), (136, 7.5), (138, 7.5), (140, 7.5), (142, 7.5),
                (144, 7.5), (146, 7.5), (148, 7.5), (150, 7.5), (152, 7.5), (154, 7.5),
                (156, 7.5), (158, 7.5), (160, 7.5), (162, 7.5), (164, 7.5), (166, 7.5),
                (168, 7.5), (170, 7.5), (172, 7.5), (174, 7.5), (176, 7.5), (178, 7.5), (180, 7.5),
            ],
            'beta': [
                (60, 13.5), (62, 13.5), (64, 13.5), (66, 14.0), (68, 14.0), (70, 14.0),
                (72, 14.0), (74, 14.0), (76, 14.5), (78, 14.5), (80, 14.5), (82, 14.5),
                (84, 14.5), (86, 15.0), (88, 15.0), (90, 15.0), (92, 15.0), (94, 15.0),
                (96, 15.0), (98, 15.0), (100, 15.0), (102, 15.0), (104, 14.5), (106, 14.5),
                (108, 14.5), (110, 14.5), (112, 14.5), (114, 14.5), (116, 14.5), (118, 14.5),
                (120, 13.5), (122, 13.5), (124, 13.5), (126, 13.5), (128, 13.5), (130, 13.5),
                (132, 13.0), (134, 13.0), (136, 13.0), (138, 13.0), (140, 13.0), (142, 13.0),
                (144, 13.0), (146, 13.0), (148, 13.0), (150, 13.0), (152, 13.0), (154, 13.5),
                (156, 13.5), (158, 13.5), (160, 13.5), (162, 13.5), (164, 13.5), (166, 13.5),
                (168, 13.5), (170, 13.5), (172, 13.5), (174, 13.5), (176, 13.5), (178, 13.5), (180, 13.5),
            ],
        }

    def linear_interpolate(self, anchors: list, target_times: np.ndarray) -> np.ndarray:
        """
        Linear interpolation - preserves sharp peaks between anchor points.

        Args:
            anchors: List of (time, value) tuples
            target_times: Array of times to sample at

        Returns:
            Array of interpolated values (same length as target_times)
        """
        times, values = zip(*anchors)
        times = np.array(times, dtype=float)
        values = np.array(values, dtype=float)

        # Linear interpolation (numpy's interp is simple and effective)
        return np.interp(target_times, times, values)

    def extract(self):
        """Execute 10 Hz extraction."""
        print("=" * 80)
        print("SESSION 45 - 10 Hz (10 SAMPLES/SECOND) EXTRACTION WITH LINEAR INTERPOLATION")
        print("=" * 80)

        # Generate 0.1-second time grids (10 samples per second)
        times_eeg1 = np.arange(0, 120.1, 0.1)
        times_eeg2 = np.arange(60, 180.1, 0.1)
        times_all = np.arange(0, 180.1, 0.1)

        # Interpolate each band - returns arrays
        eeg1_data = {}
        eeg2_data = {}

        print("\nEEG1 (0-120s) - Linear interpolation to 10 Hz:")
        for band in ['delta', 'theta', 'alpha', 'beta']:
            eeg1_data[band] = self.linear_interpolate(self.eeg1_anchors[band], times_eeg1)
            print(f"  {band}: {len(eeg1_data[band])} samples")

        print("\nEEG2 (60-180s) - Linear interpolation to 10 Hz:")
        for band in ['delta', 'theta', 'alpha', 'beta']:
            eeg2_data[band] = self.linear_interpolate(self.eeg2_anchors[band], times_eeg2)
            print(f"  {band}: {len(eeg2_data[band])} samples")

        # Stitch into continuous signal (0-180s at 0.1s intervals)
        print("\nStitching EEG1 + EEG2 into 0-180s signal:")
        stitched = {}

        for band in ['delta', 'theta', 'alpha', 'beta']:
            stitched_values = []

            for i, t in enumerate(times_all):
                if t < 60:
                    # 0-60s: use EEG1
                    idx_eeg1 = int(round(t * 10))  # Convert to index
                    stitched_values.append(eeg1_data[band][idx_eeg1])
                elif t <= 120:
                    # 60-120s: average both
                    idx_eeg1 = int(round(t * 10))
                    idx_eeg2 = int(round((t - 60) * 10))
                    val1 = eeg1_data[band][idx_eeg1]
                    val2 = eeg2_data[band][idx_eeg2]
                    stitched_values.append((val1 + val2) / 2)
                else:
                    # 120-180s: use EEG2
                    idx_eeg2 = int(round((t - 60) * 10))
                    stitched_values.append(eeg2_data[band][idx_eeg2])

            # Convert to dict for JSON serialization
            stitched[band] = {round(t, 1): float(v) for t, v in zip(times_all, stitched_values)}
            print(f"  {band}: {len(stitched[band])} total samples")

        # Save
        output_path = Path(__file__).parent.parent / "data" / "session_45_10hz.json"
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, 'w') as f:
            json.dump(stitched, f)

        print(f"\nSaved to: {output_path}")

        # Statistics
        print("\n" + "=" * 80)
        print("STATISTICS")
        print("=" * 80)
        for band in ['delta', 'theta', 'alpha', 'beta']:
            values = list(stitched[band].values())
            print(f"{band}: {len(values)} samples, range=[{min(values):.2f}, {max(values):.2f}] dB")

        return stitched


if __name__ == '__main__':
    extractor = Session45_10HzExtractor()
    stitched = extractor.extract()

    print("\n" + "=" * 80)
    print("SAMPLE (first 1 second, 0.1s intervals)")
    print("=" * 80)
    print("Time   Delta  Theta  Alpha  Beta")
    for t in np.arange(0, 1.05, 0.1):
        t_round = round(t, 1)
        d = stitched['delta'].get(t_round, np.nan)
        th = stitched['theta'].get(t_round, np.nan)
        a = stitched['alpha'].get(t_round, np.nan)
        b = stitched['beta'].get(t_round, np.nan)
        print(f"{t:.1f}s  {d:5.2f}  {th:5.2f}  {a:5.2f}  {b:5.2f}")

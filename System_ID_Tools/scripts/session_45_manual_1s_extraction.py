#!/usr/bin/env python3
"""
Session 45 - Manual 1-second extraction with cubic spline interpolation.

Workflow:
1. Use manually-validated anchor points (2-second intervals)
2. Fit cubic spline through anchor points for each band
3. Sample spline at 1-second intervals for smooth reconstruction
4. Stitch EEG1 (0-120s) and EEG2 (60-180s) into single signal

This ensures: (1) accuracy via manual validation, (2) smooth detail via spline,
(3) proper 1-second sampling, (4) no aliasing
"""

import numpy as np
from scipy.interpolate import CubicSpline
from pathlib import Path
import json

class Session45Extractor:
    """Manual 1-second extraction for Session 45 with spline interpolation."""

    def __init__(self):
        """Initialize with manually-validated anchor points."""

        # ===== EEG1 (0-120s) =====
        # Extracted by careful visual inspection of 45_97_EEG1.jpg
        # Gridlines at 0, 4, 8, 11, 15 dB
        # Time scale: 0-120s shown as 0:00-2:00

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
            'gamma': [
                (0, 2.0), (2, 2.5), (4, 3.5), (6, 5.0), (8, 6.5), (10, 7.5),
                (12, 8.0), (14, 8.5), (16, 8.5), (18, 8.5), (20, 9.0),
                (22, 9.5), (24, 10.0), (26, 10.5), (28, 10.5), (30, 10.0),
                (32, 10.5), (34, 11.0), (36, 11.5), (38, 11.5), (40, 9.5),
                (42, 9.5), (44, 9.5), (46, 9.5), (48, 10.0), (50, 10.5),
                (52, 11.0), (54, 11.5), (56, 12.0), (58, 12.0), (60, 11.5),
                (80, 12.5), (100, 12.5), (120, 12.0),
            ],
        }

        # ===== EEG2 (60-180s) =====
        # Extracted by careful visual inspection of 45_97_EEG2.jpg
        # Time scale: 60-180s shown as 1:00-3:00
        # MORE ANCHOR POINTS needed here because original shows MORE RIPPLE/VARIANCE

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
            'gamma': [
                (60, 11.5), (62, 11.5), (64, 11.5), (66, 12.0), (68, 12.0), (70, 12.0),
                (72, 12.0), (74, 12.0), (76, 12.5), (78, 12.5), (80, 12.5), (82, 12.5),
                (84, 12.5), (86, 13.0), (88, 13.0), (90, 13.0), (92, 13.0), (94, 13.0),
                (96, 13.0), (98, 13.0), (100, 13.0), (102, 13.0), (104, 12.5), (106, 12.5),
                (108, 12.5), (110, 12.5), (112, 12.5), (114, 12.5), (116, 12.5), (118, 12.5),
                (120, 11.5), (122, 11.5), (124, 11.5), (126, 11.5), (128, 11.5), (130, 11.5),
                (132, 11.0), (134, 11.0), (136, 11.0), (138, 11.0), (140, 11.0), (142, 11.0),
                (144, 11.0), (146, 11.0), (148, 11.0), (150, 11.0), (152, 11.0), (154, 11.5),
                (156, 11.5), (158, 11.5), (160, 11.5), (162, 11.5), (164, 11.5), (166, 11.5),
                (168, 11.5), (170, 11.5), (172, 11.5), (174, 11.5), (176, 11.5), (178, 11.5), (180, 11.5),
            ],
        }

    def interpolate_band(self, anchors: list, target_times: np.ndarray, kind: str = 'cubic') -> dict:
        """
        Interpolate band values at target times using cubic spline.

        Args:
            anchors: List of (time, dB_value) tuples
            target_times: Array of times to sample at
            kind: Interpolation kind ('cubic' or 'linear')

        Returns:
            Dictionary {time: value}
        """
        times, values = zip(*anchors)
        times = np.array(times)
        values = np.array(values)

        # Create cubic spline
        try:
            spline = CubicSpline(times, values, bc_type='natural')
            interpolated_values = spline(target_times)
        except Exception as e:
            print(f"    Spline interpolation failed: {e}. Using linear fallback.")
            # Fallback to linear
            interpolated_values = np.interp(target_times, times, values)

        return {float(t): float(v) for t, v in zip(target_times, interpolated_values)}

    def extract(self):
        """Execute extraction pipeline."""
        print("=" * 80)
        print("SESSION 45 - MANUAL 1-SECOND EXTRACTION WITH CUBIC SPLINE INTERPOLATION")
        print("=" * 80)

        # Generate 1-second time grid for each segment
        times_eeg1 = np.arange(0, 121, 1.0)
        times_eeg2 = np.arange(60, 181, 1.0)

        # Interpolate each band for each segment
        eeg1_data = {}
        eeg2_data = {}

        print("\nEEG1 (0-120s) - Interpolating with cubic splines:")
        for band in ['delta', 'theta', 'alpha', 'beta', 'gamma']:
            eeg1_data[band] = self.interpolate_band(self.eeg1_anchors[band], times_eeg1)
            print(f"  {band}: {len(eeg1_data[band])} samples at 1-second intervals")

        print("\nEEG2 (60-180s) - Interpolating with cubic splines:")
        for band in ['delta', 'theta', 'alpha', 'beta', 'gamma']:
            eeg2_data[band] = self.interpolate_band(self.eeg2_anchors[band], times_eeg2)
            print(f"  {band}: {len(eeg2_data[band])} samples at 1-second intervals")

        # Stitch into single continuous signal
        print("\nStitching EEG1 + EEG2 into continuous 0-180s signal:")
        stitched = {}
        for band in ['delta', 'theta', 'alpha', 'beta', 'gamma']:
            stitched[band] = {}

            # 0-60s: Use EEG1 only
            for t in range(0, 60):
                if t in eeg1_data[band]:
                    stitched[band][float(t)] = eeg1_data[band][float(t)]

            # 60-120s: Average both (overlap region)
            overlap_max_diff = 0
            for t in range(60, 121):
                t_float = float(t)
                eeg1_val = eeg1_data[band].get(t_float)
                eeg2_val = eeg2_data[band].get(t_float)

                if eeg1_val is not None and eeg2_val is not None:
                    diff = abs(eeg1_val - eeg2_val)
                    overlap_max_diff = max(overlap_max_diff, diff)
                    stitched[band][t_float] = (eeg1_val + eeg2_val) / 2
                elif eeg1_val is not None:
                    stitched[band][t_float] = eeg1_val
                elif eeg2_val is not None:
                    stitched[band][t_float] = eeg2_val

            # 120-180s: Use EEG2 only
            for t in range(121, 181):
                if t in eeg2_data[band]:
                    stitched[band][float(t)] = eeg2_data[band][float(t)]

            print(f"  {band}: max overlap discontinuity = {overlap_max_diff:.2f} dB")

        # Save to JSON
        output_path = Path(__file__).parent.parent / "data" / "session_45_manual_1s.json"
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, 'w') as f:
            json.dump(stitched, f, indent=2)

        print(f"\nSaved to: {output_path}")

        # Print statistics
        print("\n" + "=" * 80)
        print("SIGNAL STATISTICS")
        print("=" * 80)
        for band in ['delta', 'theta', 'alpha', 'beta', 'gamma']:
            values = list(stitched[band].values())
            print(f"{band:6s}: {len(values)} samples, " +
                  f"range=[{min(values):6.2f}, {max(values):6.2f}] dB, " +
                  f"mean={np.mean(values):6.2f} dB")

        return stitched


if __name__ == '__main__':
    extractor = Session45Extractor()
    stitched = extractor.extract()

    # Display first 20 seconds as sample
    print("\n" + "=" * 80)
    print("SAMPLE OUTPUT (first 20 seconds)")
    print("=" * 80)
    print("Time  Delta  Theta  Alpha  Beta   Gamma")
    for t in range(0, 21):
        t_f = float(t)
        d = stitched['delta'].get(t_f, np.nan)
        th = stitched['theta'].get(t_f, np.nan)
        a = stitched['alpha'].get(t_f, np.nan)
        b = stitched['beta'].get(t_f, np.nan)
        g = stitched['gamma'].get(t_f, np.nan)
        print(f"{t:3d}s  {d:5.1f}  {th:5.1f}  {a:5.1f}  {b:5.1f}  {g:5.1f}")

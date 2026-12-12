#!/usr/bin/env python3
"""
Manual extraction for Session 45 (45_97_EEG1.jpg and 45_97_EEG2.jpg)

Visually extracted from EEG images showing Brainwave Powerbands.
Badge: 97%, Dwell: active=1s, neutral=11s, calm=126s
"""

# ANCHOR POINTS FOR SESSION 45, EEG1
# Extracted by careful visual inspection of 45_97_EEG1.jpg

session_45_eeg1 = {
    'delta': [
        (0, 2.5),      # Start: ~2.5 dB
        (5, 7.0),      # Rising: ~7 dB
        (10, 11.0),    # Peak: ~11 dB
        (15, 10.5),    # Slight drop: ~10.5 dB
        (20, 8.0),     # Drop: ~8 dB
        (30, 3.0),     # Mid-calibration: ~3 dB (significant drop)
        (40, 2.5),     # Low: ~2.5 dB
        (50, 3.5),     # Rising: ~3.5 dB
        (60, 2.0),     # End calibration: ~2 dB
        (75, 3.5),     # Steady state start: ~3.5 dB
        (90, 3.0),     # Steady state: ~3 dB
        (105, 4.0),    # Steady state: ~4 dB
        (120, 3.5),    # Steady state: ~3.5 dB
        (135, 4.0),    # End: ~4 dB
    ],
    'theta': [
        (0, 0.5),      # Start: ~0.5 dB (2 dB below delta)
        (5, 5.0),      # Rising: ~5 dB
        (10, 9.0),     # Peak: ~9 dB
        (15, 8.5),     # Slight drop: ~8.5 dB
        (20, 6.0),     # Drop: ~6 dB
        (30, 1.0),     # Mid-calibration: ~1 dB
        (40, 0.5),     # Low: ~0.5 dB
        (50, 1.5),     # Rising: ~1.5 dB
        (60, 0.0),     # End calibration: ~0 dB
        (75, 1.5),     # Steady state start: ~1.5 dB
        (90, 1.0),     # Steady state: ~1 dB
        (105, 2.0),    # Steady state: ~2 dB
        (120, 1.5),    # Steady state: ~1.5 dB
        (135, 2.0),    # End: ~2 dB
    ],
    'alpha': [
        (0, 3.5),      # Start: ~3.5 dB
        (5, 6.0),      # Rising: ~6 dB
        (10, 8.5),     # Peak: ~8.5 dB
        (15, 8.0),     # Stable: ~8 dB
        (20, 7.5),     # Continues: ~7.5 dB
        (30, 6.0),     # Mid-calibration: ~6 dB (notable dip)
        (40, 5.5),     # Low: ~5.5 dB
        (50, 7.0),     # Rising: ~7 dB
        (60, 8.0),     # End calibration: ~8 dB
        (75, 8.5),     # Steady state start: ~8.5 dB
        (90, 8.0),     # Steady state: ~8 dB
        (105, 8.5),    # Steady state: ~8.5 dB
        (120, 8.0),    # Steady state: ~8 dB
        (135, 8.0),    # End: ~8 dB
    ],
    'beta': [
        (0, 5.0),      # Start: ~5 dB
        (5, 6.5),      # Rising: ~6.5 dB
        (10, 9.0),     # Rising: ~9 dB
        (15, 11.0),    # Steep rise: ~11 dB
        (20, 12.0),    # Continues: ~12 dB
        (30, 12.5),    # Mid-calibration: ~12.5 dB
        (40, 13.0),    # Continues: ~13 dB
        (50, 13.5),    # Approaching: ~13.5 dB
        (60, 14.0),    # End calibration: ~14 dB
        (75, 15.0),    # Steady state start: ~15 dB
        (90, 16.0),    # Steady state: ~16 dB
        (105, 15.5),   # Steady state: ~15.5 dB (slight dip)
        (120, 16.0),   # Steady state: ~16 dB
        (135, 14.0),   # End: ~14 dB (dips at end)
    ],
    'gamma': [
        (0, 2.0),      # Start: ~2 dB
        (5, 4.0),      # Rising: ~4 dB
        (10, 7.0),     # Rising: ~7 dB
        (15, 9.0),     # Steep rise: ~9 dB
        (20, 10.0),    # Continues: ~10 dB
        (30, 10.5),    # Mid-calibration: ~10.5 dB
        (40, 11.0),    # Continues: ~11 dB
        (50, 11.5),    # Approaching: ~11.5 dB
        (60, 12.0),    # End calibration: ~12 dB
        (75, 13.0),    # Steady state start: ~13 dB
        (90, 14.0),    # Steady state: ~14 dB
        (105, 13.5),   # Steady state: ~13.5 dB (slight dip)
        (120, 14.0),   # Steady state: ~14 dB
        (135, 12.0),   # End: ~12 dB (dips at end)
    ],
}

# ANCHOR POINTS FOR SESSION 45, EEG2
# EEG2 typically shows calibration phase only (0-60 seconds)

session_45_eeg2 = {
    'delta': [
        (0, 2.0),      # Start
        (5, 6.5),      # Rising
        (10, 10.5),    # Peak
        (15, 10.0),    # Slight drop
        (20, 7.5),     # Continues down
        (30, 2.5),     # Mid-calibration
        (40, 2.0),     # Low
        (50, 3.0),     # Rising
        (60, 1.5),     # End of EEG2
    ],
    'theta': [
        (0, 0.0),      # Start (2 dB below delta)
        (5, 4.5),      # Rising
        (10, 8.5),     # Peak
        (15, 8.0),     # Slight drop
        (20, 5.5),     # Continues down
        (30, 0.5),     # Mid-calibration
        (40, 0.0),     # Low
        (50, 1.0),     # Rising
        (60, -0.5),    # End of EEG2
    ],
    'alpha': [
        (0, 3.0),      # Start
        (5, 5.5),      # Rising
        (10, 8.0),     # Peak
        (15, 7.5),     # Stable
        (20, 7.0),     # Continues
        (30, 5.5),     # Mid-calibration
        (40, 5.0),     # Low
        (50, 6.5),     # Rising
        (60, 7.5),     # End of EEG2
    ],
    'beta': [
        (0, 4.5),      # Start
        (5, 6.0),      # Rising
        (10, 8.5),     # Rising
        (15, 10.5),    # Steep rise
        (20, 11.5),    # Continues
        (30, 12.0),    # Mid-calibration
        (40, 12.5),    # Continues
        (50, 13.0),    # Approaching
        (60, 13.5),    # End of EEG2
    ],
    'gamma': [
        (0, 1.5),      # Start
        (5, 3.5),      # Rising
        (10, 6.5),     # Rising
        (15, 8.5),     # Steep rise
        (20, 9.5),     # Continues
        (30, 10.0),    # Mid-calibration
        (40, 10.5),    # Continues
        (50, 11.0),    # Approaching
        (60, 11.5),    # End of EEG2
    ],
}

if __name__ == '__main__':
    print("Session 45 Anchor Points Extracted")
    print("=" * 60)
    print("\nEEG1 Anchor Points Summary:")
    for band, points in session_45_eeg1.items():
        print(f"  {band:6s}: {len(points)} points, t=[{points[0][0]}, {points[-1][0]}]s, dB=[{min(p[1] for p in points):.2f}, {max(p[1] for p in points):.2f}]")

    print("\nEEG2 Anchor Points Summary:")
    for band, points in session_45_eeg2.items():
        print(f"  {band:6s}: {len(points)} points, t=[{points[0][0]}, {points[-1][0]}]s, dB=[{min(p[1] for p in points):.2f}, {max(p[1] for p in points):.2f}]")

    print("\nData ready for interpolation and Excel generation.")

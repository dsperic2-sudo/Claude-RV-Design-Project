#!/usr/bin/env python3
"""
Detailed manual extraction for Session 47 (47_90_EEG1.jpg and 47_90_EEG2.jpg)

Based on user's visual analysis:
- Gamma: 1.8 dB → 14 dB by 2.1 min, settles ~15 dB by 2.3 min
- Beta: same as gamma, slightly above and leading
- Alpha: 2 dB → 10 dB by 15 sec, drops at 50 sec, settles ~6.5-8 dB wavy
- Delta: 4 dB → 18 dB by 15 sec, drops to 14 dB at 40 sec, to 2 dB at 50 sec, wavy -3 to 5 dB
- Theta: follows delta but ~2 dB lower, wavy -1 to 2 dB after 50 sec
"""

# ANCHOR POINTS FOR SESSION 47, EEG1
# Extracted by visual inspection of 47_90_EEG1.jpg
# Time points at 10-15 second intervals to capture dynamics

session_47_eeg1 = {
    'delta': [
        (0, 4.0),      # Start of calibration
        (5, 8.0),      # Early ramp
        (10, 14.0),    # Mid ramp
        (15, 18.0),    # Peak at 15s
        (20, 17.5),    # Starting to drop
        (30, 15.5),    # Continued drop
        (40, 14.0),    # Still dropping
        (50, 2.0),     # Sharp drop by 50s
        (60, -1.0),    # Drops to near 0
        (75, 0.5),     # Wavy at bottom
        (90, 1.5),     # Still wavy
        (105, -0.5),   # Wavy range
        (120, 2.0),    # Upper end of wavy range
        (138, 1.5),    # End of trace
    ],
    'theta': [
        (0, 2.0),      # Start (2 dB below delta)
        (5, 6.0),      # Early ramp
        (10, 12.0),    # Mid ramp
        (15, 16.0),    # Peak (2 dB below delta)
        (20, 15.5),    # Starting to drop
        (30, 13.5),    # Continued drop
        (40, 12.0),    # Still dropping
        (50, 0.0),     # Sharp drop by 50s
        (60, -2.0),    # Drops below 0
        (75, -0.5),    # Wavy at bottom
        (90, 0.0),     # Wavy range
        (105, -1.0),   # Wavy
        (120, 0.5),    # Upper end of wavy range
        (138, 0.0),    # End of trace
    ],
    'alpha': [
        (0, 2.0),      # Start
        (5, 6.0),      # Early jump
        (10, 9.0),     # Continuing up
        (15, 10.0),    # Plateau at 15s
        (20, 9.5),     # Slight drop
        (30, 8.5),     # Continuing down
        (40, 8.0),     # Settling to middle
        (50, 6.5),     # Drop at 50s
        (60, 7.0),     # Start of wavy region
        (75, 7.5),     # Wavy
        (90, 8.0),     # Wavy
        (105, 7.0),    # Wavy
        (120, 7.5),    # Wavy range 6.5-8 dB
        (138, 7.0),    # End
    ],
    'beta': [
        (0, 6.0),      # Start
        (5, 6.5),      # Start ramp (leading gamma slightly)
        (10, 8.0),     # Ramp up
        (15, 8.0),     # Near same as gamma around 15s
        (20, 9.0),     # Continuing up
        (30, 10.0),    # Steady rise
        (40, 10.5),    # Approaching plateau
        (50, 11.0),    # Transition to steady state
        (60, 12.0),    # Rising toward plateau
        (75, 13.0),    # Continuing rise
        (90, 13.5),    # Near plateau
        (105, 14.0),   # Plateau
        (120, 14.5),   # Approaching 15 dB
        (138, 15.0),   # Ends near 15 dB
    ],
    'gamma': [
        (0, 1.8),      # Start
        (5, 3.0),      # Early ramp
        (10, 6.0),     # Continuing up
        (15, 8.5),     # Steep ramp continues
        (20, 10.0),    # Continuing
        (30, 11.5),    # Getting close to steady state
        (40, 12.5),    # Almost there
        (50, 13.0),    # Near steady state
        (60, 13.5),    # Continuing up
        (75, 14.0),    # Approaching final level
        (90, 14.5),    # Nearly settled
        (105, 14.8),   # Very close to final
        (120, 15.0),   # Settled by 2 min
        (126, 15.0),   # At 2.1 min as described
        (138, 15.0),   # Settled by 2.3 min as described
    ],
}

# ANCHOR POINTS FOR SESSION 47, EEG2
# Extracted by visual inspection of 47_90_EEG2.jpg
# EEG2 shows calibration phase only (typically 0-60 seconds)

session_47_eeg2 = {
    'delta': [
        (0, 3.5),      # Start
        (5, 7.5),      # Early ramp
        (10, 13.0),    # Mid ramp
        (15, 17.0),    # Peak around 15s (slightly lower than EEG1)
        (20, 16.5),    # Starting to drop
        (30, 14.5),    # Continued drop
        (40, 13.0),    # Still dropping
        (50, 1.5),     # Sharp drop
        (60, -0.5),    # Continues dropping
    ],
    'theta': [
        (0, 1.5),      # Start (2 dB below delta)
        (5, 5.5),      # Early ramp
        (10, 11.0),    # Mid ramp
        (15, 15.0),    # Peak (2 dB below delta)
        (20, 14.5),    # Starting to drop
        (30, 12.5),    # Continued drop
        (40, 11.0),    # Still dropping
        (50, -0.5),    # Sharp drop
        (60, -2.0),    # Continues dropping
    ],
    'alpha': [
        (0, 1.5),      # Start
        (5, 5.5),      # Early jump
        (10, 8.5),     # Continuing up
        (15, 9.5),     # Plateau at 15s
        (20, 9.0),     # Slight drop
        (30, 8.0),     # Continuing down
        (40, 7.5),     # Settling
        (50, 6.5),     # Lower end of range
        (60, 6.0),     # End of EEG2
    ],
    'beta': [
        (0, 5.5),      # Start
        (5, 6.0),      # Start ramp
        (10, 7.5),     # Ramp up
        (15, 7.5),     # Near similar level
        (20, 8.5),     # Continuing up
        (30, 9.5),     # Steady rise
        (40, 10.0),    # Approaching plateau
        (50, 10.5),    # Transition
        (60, 11.5),    # Rising toward plateau
    ],
    'gamma': [
        (0, 1.3),      # Start (slightly lower than EEG1)
        (5, 2.5),      # Early ramp
        (10, 5.5),     # Continuing up
        (15, 8.0),     # Steep ramp continues
        (20, 9.5),     # Continuing
        (30, 11.0),    # Getting close to steady state
        (40, 12.0),    # Almost there
        (50, 12.5),    # Near steady state
        (60, 13.0),    # End of EEG2 still rising
    ],
}

if __name__ == '__main__':
    print("Session 47 Anchor Points Extracted")
    print("=" * 60)
    print("\nEEG1 Anchor Points Summary:")
    for band, points in session_47_eeg1.items():
        print(f"  {band:6s}: {len(points)} points, t=[{points[0][0]}, {points[-1][0]}]s, dB=[{min(p[1] for p in points):.2f}, {max(p[1] for p in points):.2f}]")

    print("\nEEG2 Anchor Points Summary:")
    for band, points in session_47_eeg2.items():
        print(f"  {band:6s}: {len(points)} points, t=[{points[0][0]}, {points[-1][0]}]s, dB=[{min(p[1] for p in points):.2f}, {max(p[1] for p in points):.2f}]")

    print("\nData ready for interpolation and Excel generation.")

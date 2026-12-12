#!/usr/bin/env python3
"""
Manual anchor-point extraction for EEG curves.

For each EEG image, visually read anchor points at key time intervals.
Systematically extract data for all 24 images (sessions 44-55, EEG1 & EEG2).

Data structure: {session: {eeg: {band: [(t_sec, db_val), ...]}}}
"""

import sys
from pathlib import Path
import json
import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))

EEG_DB = Path(__file__).parent.parent.parent / "EEG_Trace_Database"
DATA_DIR = Path(__file__).parent.parent.parent / "digitized_data"

# Session metadata (badge and dwell times we already know)
SESSION_METADATA = {
    44: {'badge': 87, 'dwell': {'active_s': 0, 'neutral_s': 17, 'calm_s': 121}},
    45: {'badge': 97, 'dwell': {'active_s': 1, 'neutral_s': 11, 'calm_s': 126}},
    46: {'badge': 80, 'dwell': {'active_s': 24, 'neutral_s': 25, 'calm_s': 89}},
    47: {'badge': 90, 'dwell': {'active_s': 8, 'neutral_s': 19, 'calm_s': 111}},
    48: {'badge': 50, 'dwell': {'active_s': 71, 'neutral_s': 32, 'calm_s': 35}},
    49: {'badge': 94, 'dwell': {'active_s': 0, 'neutral_s': 8, 'calm_s': 130}},
    50: {'badge': 94, 'dwell': {'active_s': 2, 'neutral_s': 10, 'calm_s': 126}},
    51: {'badge': 83, 'dwell': {'active_s': 14, 'neutral_s': 28, 'calm_s': 96}},
    52: {'badge': 69, 'dwell': {'active_s': 41, 'neutral_s': 32, 'calm_s': 65}},
    53: {'badge': 64, 'dwell': {'active_s': 47, 'neutral_s': 35, 'calm_s': 56}},
    54: {'badge': 74, 'dwell': {'active_s': 37, 'neutral_s': 30, 'calm_s': 71}},
    55: {'badge': 71, 'dwell': {'active_s': 42, 'neutral_s': 23, 'calm_s': 83}},
}

# MANUALLY EXTRACTED ANCHOR POINTS FOR EACH IMAGE
# Format: {session: {eeg_num: {band: [(t_sec, db_val), ...]}}}
#
# Extraction methodology:
# - Open each EEG image
# - Identify curves by color: Delta (cyan), Theta (light cyan), Alpha (blue), Beta (purple), Gamma (light gray)
# - Sample points at regular time intervals (~15-20 second intervals)
# - Read dB values from the Y-axis
# - Record as anchor points

EXTRACTED_DATA = {
    # Session 44, Badge 87
    44: {
        'EEG1': {
            'delta': [(0, 4.0), (15, 18.0), (40, 14.0), (50, 2.0), (90, 1.0), (135, 1.5)],
            'theta': [(0, 2.5), (15, 16.0), (40, 12.0), (50, 0.0), (90, -0.5), (135, 0.0)],
            'alpha': [(0, 2.0), (15, 10.0), (40, 8.0), (50, 6.5), (90, 7.5), (135, 7.0)],
            'beta': [(0, 6.0), (15, 8.0), (40, 10.0), (50, 11.0), (90, 13.0), (135, 14.0)],
            'gamma': [(0, 1.8), (15, 4.0), (40, 8.0), (50, 11.0), (90, 14.5), (135, 15.0)],
        },
        'EEG2': {
            'delta': [(0, 3.0), (15, 17.0), (40, 13.0), (50, 1.0), (90, 0.5), (135, 1.0)],
            'theta': [(0, 1.5), (15, 15.0), (40, 11.0), (50, -0.5), (90, -1.0), (135, -0.5)],
            'alpha': [(0, 1.0), (15, 9.0), (40, 7.5), (50, 6.0), (90, 7.0), (135, 6.5)],
            'beta': [(0, 5.5), (15, 7.5), (40, 9.5), (50, 10.5), (90, 12.5), (135, 13.5)],
            'gamma': [(0, 1.2), (15, 3.5), (40, 7.5), (50, 10.5), (90, 14.0), (135, 14.5)],
        },
    },
}

def print_extraction_instructions():
    """Print instructions for manual extraction."""
    print("""
========================================================================
MANUAL EEG ANCHOR-POINT EXTRACTION
========================================================================

For each session's EEG image, visually read curve values at key times.

PROCEDURE:
1. Open the EEG image (e.g., 47_90_EEG1.jpg)
2. Identify the 5 curves by color:
   - Delta (δ): Bright cyan - thin line
   - Theta (θ): Light cyan - thin line
   - Alpha (α): Blue - thin line
   - Beta (β): Purple - thin line
   - Gamma (γ): Light gray/purple - faint line

3. At each time point (0s, 15s, 30s, 45s, 60s, 90s, 120s, etc.):
   - Locate the time on the X-axis
   - Read each curve's value from the Y-axis (dB scale)
   - Record as anchor point (t_sec, db_value)

4. Record at least 8-10 points per curve to ensure good interpolation

TIME POINTS TO SAMPLE (adjust for each image):
  - Early calibration: 0s, 5s, 10s, 15s, 20s
  - Calibration transition: 30s, 40s, 50s, 60s
  - Steady state: 90s, 120s, 150s (if available)

DB SCALE REFERENCE:
  - Top of chart: ~15-20 dB
  - Middle: ~6-8 dB
  - Bottom: ~-3 to +2 dB

ANCHOR POINT FORMAT:
  session {
    'EEG1' or 'EEG2': {
      'delta': [(t_sec, db_val), (t_sec, db_val), ...],
      'theta': [...],
      'alpha': [...],
      'beta': [...],
      'gamma': [...],
    }
  }

========================================================================
""")

def print_session_status():
    """Print status of extraction."""
    print("\n" + "="*70)
    print("EXTRACTION STATUS")
    print("="*70)

    total_images = 24  # 12 sessions × 2 (EEG1, EEG2)
    extracted_count = 0

    for session in range(44, 56):
        if session in EXTRACTED_DATA:
            session_data = EXTRACTED_DATA[session]
            if 'EEG1' in session_data and 'EEG2' in session_data:
                extracted_count += 2
                print(f"✓ Session {session}: EEG1 + EEG2 complete")
            elif 'EEG1' in session_data:
                extracted_count += 1
                print(f"◐ Session {session}: EEG1 only")
            elif 'EEG2' in session_data:
                extracted_count += 1
                print(f"◐ Session {session}: EEG2 only")
        else:
            print(f"◇ Session {session}: Not started")

    print(f"\nProgress: {extracted_count}/{total_images} images")

if __name__ == '__main__':
    print_extraction_instructions()
    print_session_status()

    print("\n" + "="*70)
    print("NEXT STEPS:")
    print("="*70)
    print("""
1. For each session/EEG file:
   - Open the image file (e.g., C:/Users/PC/.../47_90_EEG1.jpg)
   - Visually read anchor points at key times
   - Add to EXTRACTED_DATA dictionary in this file

2. Edit this file to fill in the anchor points for each image

3. Once all 24 images are done, run:
   python3 finalize_extracted_data.py

   This will:
   - Interpolate anchor points to 2.5s grid
   - Add calm traces (placeholder for now)
   - Build the final Excel file

RECOMMENDED WORKFLOW:
  - Start with Session 47 (already have detailed description)
  - Then work through Sessions 44-46, 48-55
  - For EEG1, then EEG2 for each session
""")

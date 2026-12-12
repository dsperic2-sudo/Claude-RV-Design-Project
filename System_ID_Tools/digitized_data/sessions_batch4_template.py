"""
TEMPLATE: Sessions 44-50 digitized data (July 29, 2026)

INSTRUCTIONS:
1. Open each screenshot in EEG_Trace_Database (e.g., 44_87_EEG1.jpg)
2. Manually identify anchor points for each band (delta, theta, alpha, beta)
   - Use gridline crossings, peaks/troughs as reference points
   - Estimate value at each point (±1 dB acceptable)
   - Record as tuple: (time_seconds, value_dB)
3. For calm trace: extract from trace screenshot (e.g., 44_87.jpg)
   - Typically starts around t=45-55s
   - Negative = calm, positive = active
   - Use center line as zero reference
4. Extract badge from filename or trace image
5. Extract dwell from trace image (Active, Neutral, Calm time labels)
6. Fill in session dict below with all extracted values

SCHEMA:
  s44_delta = [(0, value), (5, value), ..., (end, value)]  # time in seconds, value in dB
  s44_theta = [(0, value), ...]
  s44_alpha = [(0, value), ...]
  s44_beta = [(0, value), ...]
  s44_calm = [(45, value), (55, value), ...]  # typically starts late
  s44_badge = 87  # percentage from image or filename
  s44_dwell = {'active_s': 0, 'neutral_s': 17, 'calm_s': 121}  # totals to session length
  s44_files = {'trace': '44_87.jpg', 'eeg1': '44_87_EEG1.jpg', 'eeg2': '44_87_EEG2.jpg'}

SANITY CHECK:
  badge_pct = floor(100 * calm_s / (active_s + neutral_s + calm_s))
  Should match the badge from image exactly!
"""

# ============================================================================
# SESSION 44
# ============================================================================

s44_delta = [
    # TODO: Fill in anchor points for delta band
    # Example: (0, 10), (5, 8), (10, 9), ..., (end_time, value)
]

s44_theta = [
    # TODO: Fill in anchor points for theta band
]

s44_alpha = [
    # TODO: Fill in anchor points for alpha band
]

s44_beta = [
    # TODO: Fill in anchor points for beta band
]

s44_calm = [
    # TODO: Fill in calm trace points (typically starts t=45-55s)
    # Example: (45, -0.3), (55, -1.0), ..., (end_time, value)
]

s44_badge = 87  # TODO: Update with actual value from image/filename

s44_dwell = {
    'active_s': 0,      # TODO: Extract from trace image
    'neutral_s': 17,    # TODO: Extract from trace image
    'calm_s': 121,      # TODO: Extract from trace image
}

s44_files = {
    'trace': '44_87.jpg',        # Trace/calm image
    'eeg1': '44_87_EEG1.jpg',    # EEG spectral (calibration + main)
    'eeg2': '44_87_EEG2.jpg',    # EEG spectral (tail view)
}


# ============================================================================
# SESSION 45
# ============================================================================

s45_delta = [
    # TODO: Fill in
]

s45_theta = [
    # TODO: Fill in
]

s45_alpha = [
    # TODO: Fill in
]

s45_beta = [
    # TODO: Fill in
]

s45_calm = [
    # TODO: Fill in
]

s45_badge = None  # TODO: Update

s45_dwell = {
    'active_s': None,   # TODO
    'neutral_s': None,  # TODO
    'calm_s': None,     # TODO
}

s45_files = {
    'trace': '45_*.jpg',        # TODO: Check actual filename
    'eeg1': '45_*_EEG1.jpg',    # TODO: Check actual filename
    'eeg2': '45_*_EEG2.jpg',    # TODO: Check actual filename
}


# ============================================================================
# SESSION 46 (and similarly for 47-50)
# ============================================================================

# TODO: Repeat for sessions 46, 47, 48, 49, 50


# ============================================================================
# INTEGRATION INSTRUCTIONS
# ============================================================================
"""
After filling in all sessions above:

1. Rename this file (optional):
   - sessions_batch4_template.py → sessions_batch4.py (or keep current name)

2. Update build_full_signal_file.py:
   - Add import at top:
     from digitized_data.sessions_batch4_template import (
         s44_delta, s44_theta, s44_alpha, s44_beta, s44_calm, s44_badge, s44_dwell, s44_files,
         s45_delta, s45_theta, s45_alpha, s45_beta, s45_calm, s45_badge, s45_dwell, s45_files,
         ... and so on for 46-50
     )

   - Add S() calls for each session (see build_full_signal_file.py for pattern):
     S("44_87", s44_files, s44_badge, delta=s44_delta, theta=s44_theta,
       alpha=s44_alpha, beta=s44_beta, calm=s44_calm, has_calib=True, dwell=s44_dwell)
     S("45_XX", s45_files, s45_badge, ..., dwell=s45_dwell)
     ... repeat for 46-50

3. Run build:
   cd scripts/
   python3 build_full_signal_file.py

4. Output file: SystemID_Signals_2026-07-29.xlsx (or date-stamped variant)
   Move to data/ directory if script writes to current dir.

5. Verify output:
   - Open xlsx file
   - Check that each session has a separate sheet
   - Verify columns are present and populated
   - Spot-check a few badge calculations
"""

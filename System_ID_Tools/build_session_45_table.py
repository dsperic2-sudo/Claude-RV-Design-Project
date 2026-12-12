#!/usr/bin/env python3
"""
Merge session 45's pixel-extracted EEG bands + calm_relative trace into one
row-per-timestamp table matching the existing xlsx schema:
legacy_sid, source_trace, source_eeg1, source_eeg2, t_s, delta_dB, theta_dB,
alpha_dB, beta_dB, calm_relative, badge_pct, has_calibration_phase,
dwell_active_s, dwell_neutral_s, dwell_calm_s.

NOTE on calm_relative: the existing xlsx sheet's calm_relative column is a
smooth synthetic placeholder (a simple dip-and-recover curve, no ripples)
predating the pixel-extraction work -- NOT a real measurement. This script
replaces it with the actual pixel-tracked trace from 45_97.jpg, calibrated
to the dataset's documented -2..+2 scale (0=neutral, negative=calm,
positive=active) using the chart's own Active/Neutral/Calm zone-boundary
gridlines as the two reference points -- see calm_trace_tracker.py's module
docstring for how those boundaries were identified.

calm_relative is blank before t=50s, but that gap is two different things:
t=0-38s is the calibration phase, which the app itself never classifies
into Active/Neutral/Calm (excluded from dwell accounting and badge_pct,
not an extraction limitation); only ~38-46s is a genuine small scroll gap
(generally 10 seconds or less as a rule of thumb). This gap is specific to
the calm/Mind trace, which only gets ONE screenshot per session -- the
Brainwave Powerbands charts (delta/theta/alpha/beta, columns above) do NOT
have this problem: EEG1 genuinely starts at t=0 and, combined with EEG2's
overlap, gives complete coverage with no missing front sliver.

IMPORTANT: whenever a calm percentage computed from calm_relative does not
exactly match badge_pct, this missing scroll-gap sliver is -- always, by
construction -- the reason, not a possible contributing factor among
others. badge_pct is the app's own accounting over the full trackable
(post-calibration) session; the extracted trace covers that same window
except for this sliver. Any Active/Neutral/Calm time within the VISIBLE
trace is measured correctly and cannot itself cause a mismatch. The only
dwell time counted in badge_pct but absent from calm_relative is whatever
happened during this sliver, so that's the only place a discrepancy can
originate. What varies session to session is the SIZE of the mismatch
(depending on what that sliver's own content was), not its cause. See
calm_trace_tracker.py's module docstring for a worked example (session
"3_Ignitition", badge 94%, 8s Neutral dwell visibly spent converging into
Calm right at the start of that screenshot's window).
"""
import json
import csv

EEG_PATH = "C:/Users/PC/eric/IH-SYNC/Claude_RV+Design_Project/System_ID_Tools/data/session_45_pixel_extracted_0p5s.json"
CALM_PATH = "C:/Users/PC/eric/IH-SYNC/Claude_RV+Design_Project/System_ID_Tools/data/session_45_calm_relative_0p5s.json"
OUT_CSV = "C:/Users/PC/eric/IH-SYNC/Claude_RV+Design_Project/System_ID_Tools/data/session_45_full_table_0p5s.csv"

with open(EEG_PATH) as f:
    eeg = json.load(f)
with open(CALM_PATH) as f:
    calm = json.load(f)

# constants from the reference sheet's row for this session
LEGACY_SID = "45_97"
SOURCE_TRACE = "45_97.jpg"
SOURCE_EEG1 = "45_97_EEG1.jpg"
SOURCE_EEG2 = "45_97_EEG2.jpg"
BADGE_PCT = 97
HAS_CALIBRATION_PHASE = True
DWELL_ACTIVE_S = 0
DWELL_NEUTRAL_S = 4
DWELL_CALM_S = 134

all_times = sorted(set(float(t) for t in eeg['delta'].keys()))

header = ['legacy_sid', 'source_trace', 'source_eeg1', 'source_eeg2', 't_s',
          'delta_dB', 'theta_dB', 'alpha_dB', 'beta_dB', 'calm_relative',
          'badge_pct', 'has_calibration_phase', 'dwell_active_s',
          'dwell_neutral_s', 'dwell_calm_s']

rows = []
for t in all_times:
    key = str(t)
    row = [
        LEGACY_SID, SOURCE_TRACE, SOURCE_EEG1, SOURCE_EEG2, t,
        round(eeg['delta'].get(key), 3) if key in eeg['delta'] else None,
        round(eeg['theta'].get(key), 3) if key in eeg['theta'] else None,
        round(eeg['alpha'].get(key), 3) if key in eeg['alpha'] else None,
        round(eeg['beta'].get(key), 3) if key in eeg['beta'] else None,
        round(calm.get(key), 3) if key in calm else None,
        BADGE_PCT, HAS_CALIBRATION_PHASE, DWELL_ACTIVE_S, DWELL_NEUTRAL_S, DWELL_CALM_S,
    ]
    rows.append(row)

with open(OUT_CSV, 'w', newline='') as f:
    writer = csv.writer(f)
    writer.writerow(header)
    writer.writerows(rows)

print(f"Saved {len(rows)} rows: {OUT_CSV}")
print(f"calm_relative populated for {sum(1 for r in rows if r[9] is not None)} of {len(rows)} rows "
      f"(t={all_times[0]}-{all_times[-1]}s; calm trace covers t>=50s only)")

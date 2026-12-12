#!/usr/bin/env python3
"""Merge session 87_85's pixel-extracted EEG bands + calm_relative trace into
one row-per-timestamp table matching the existing xlsx schema. Same pattern
as build_session_45_table.py. Badge/dwell figures read directly from the
87_85.jpg screenshot: 85% Calm, Active 0m, Neutral 2m6s, Calm 12m17s."""
import json
import csv

EEG_PATH = "data/session_87_85_pixel_extracted_0p5s.json"
CALM_PATH = "data/session_87_85_calm_relative_0p5s.json"
OUT_CSV = "data/session_87_85_full_table_0p5s.csv"

with open(EEG_PATH) as f:
    eeg = json.load(f)
with open(CALM_PATH) as f:
    calm = json.load(f)

LEGACY_SID = "87_85"
SOURCE_TRACE = "87_85.jpg"
SOURCE_EEG1 = "87_85_EEG.png"
SOURCE_EEG2 = ""
BADGE_PCT = 85
HAS_CALIBRATION_PHASE = True
DWELL_ACTIVE_S = 0
DWELL_NEUTRAL_S = 126
DWELL_CALM_S = 737

all_times = sorted(set(float(t) for t in eeg['delta'].keys()) | set(float(t) for t in calm.keys()))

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
print(f"calm_relative populated for {sum(1 for r in rows if r[9] is not None)} of {len(rows)} rows")
print(f"EEG populated for {sum(1 for r in rows if r[5] is not None)} of {len(rows)} rows")

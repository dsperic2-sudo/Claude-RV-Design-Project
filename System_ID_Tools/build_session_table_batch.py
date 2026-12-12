#!/usr/bin/env python3
"""Reusable per-session table builder for the SysID_DataSet batch -- merges
pixel-extracted EEG bands + calm_relative trace into one row-per-timestamp
table matching the project's xlsx schema. See calm_trace_tracker.py's module
docstring for the calm_relative calibration and front-sliver caveats.
"""
import json
import csv


def build_session_table(session_id, source_trace, source_eeg1, source_eeg2,
                         eeg_json_path, calm_json_path, out_csv_path,
                         badge_pct, has_calibration_phase,
                         dwell_active_s, dwell_neutral_s, dwell_calm_s):
    with open(eeg_json_path) as f:
        eeg = json.load(f)
    with open(calm_json_path) as f:
        calm = json.load(f)

    all_times = sorted(set(float(t) for t in eeg['delta'].keys()))
    header = ['legacy_sid', 'source_trace', 'source_eeg1', 'source_eeg2', 't_s',
              'delta_dB', 'theta_dB', 'alpha_dB', 'beta_dB', 'calm_relative',
              'badge_pct', 'has_calibration_phase', 'dwell_active_s',
              'dwell_neutral_s', 'dwell_calm_s']

    rows = []
    for t in all_times:
        key = str(t)
        row = [
            session_id, source_trace, source_eeg1, source_eeg2, t,
            round(eeg['delta'].get(key), 3) if key in eeg['delta'] else None,
            round(eeg['theta'].get(key), 3) if key in eeg['theta'] else None,
            round(eeg['alpha'].get(key), 3) if key in eeg['alpha'] else None,
            round(eeg['beta'].get(key), 3) if key in eeg['beta'] else None,
            round(calm.get(key), 3) if key in calm else None,
            badge_pct, has_calibration_phase, dwell_active_s, dwell_neutral_s, dwell_calm_s,
        ]
        rows.append(row)

    with open(out_csv_path, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)

    n_calm = sum(1 for r in rows if r[9] is not None)
    print(f"Saved {len(rows)} rows: {out_csv_path}")
    print(f"calm_relative populated for {n_calm} of {len(rows)} rows "
          f"(t={all_times[0]}-{all_times[-1]}s)")
    return rows


def build_session_table_calm_only(session_id, source_trace, calm_json_path, out_csv_path,
                                   badge_pct, has_calibration_phase,
                                   dwell_active_s, dwell_neutral_s, dwell_calm_s):
    """Same schema as build_session_table, for sessions with no EEG capture at
    all -- delta/theta/alpha/beta_dB columns are left blank rather than
    fabricated, per project data discipline. Time axis comes from the
    calm_relative trace itself since there's no EEG series to derive it from."""
    with open(calm_json_path) as f:
        calm = json.load(f)

    all_times = sorted(float(t) for t in calm.keys())
    header = ['legacy_sid', 'source_trace', 'source_eeg1', 'source_eeg2', 't_s',
              'delta_dB', 'theta_dB', 'alpha_dB', 'beta_dB', 'calm_relative',
              'badge_pct', 'has_calibration_phase', 'dwell_active_s',
              'dwell_neutral_s', 'dwell_calm_s']

    rows = []
    for t in all_times:
        key = str(t)
        row = [
            session_id, source_trace, '', '', t,
            None, None, None, None,
            round(calm.get(key), 3) if key in calm else None,
            badge_pct, has_calibration_phase, dwell_active_s, dwell_neutral_s, dwell_calm_s,
        ]
        rows.append(row)

    with open(out_csv_path, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)

    print(f"Saved {len(rows)} rows: {out_csv_path} (calm-only, no EEG)")
    return rows

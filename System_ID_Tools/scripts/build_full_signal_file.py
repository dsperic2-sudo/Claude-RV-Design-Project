#!/usr/bin/env python3
"""
Build full signal Excel file from digitized session data.

USAGE: python3 build_full_signal_file.py

OUTPUT: SystemID_Signals_YYYY-MM-DD.xlsx in current directory
  Move to ../data/ if desired.

TO ADD SESSIONS 44-50:
1. Fill in digitized_data/sessions_batch4_template.py
2. Import here:
   from digitized_data.sessions_batch4_template import (
       s44_delta, s44_theta, s44_alpha, s44_beta, s44_calm, s44_badge, s44_dwell, s44_files,
       ... and 45-50
   )
3. Add S() calls for each new session (see examples below)
4. Re-run this script
"""

import sys
from pathlib import Path
from datetime import datetime

# Add parent directory to path so we can import from core, data_models, etc.
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.interpolation import interp, interp_range
import pandas as pd

# ============================================================================
# SESSION DATA REGISTRY
# ============================================================================

SESSIONS = {}

def S(sid, files, badge, delta, theta, alpha, beta, calm, has_calib, dwell=None):
    """Register a session with all its data."""
    SESSIONS[sid] = {
        'files': files,
        'badge': badge,
        'delta': delta,
        'theta': theta,
        'alpha': alpha,
        'beta': beta,
        'calm': calm,
        'has_calib': has_calib,
        'dwell': dwell,
    }

# ============================================================================
# EXAMPLE: Sessions from previous batches (July 28, 2026)
# ============================================================================
# Uncomment or import from digitized_data/*.py modules as appropriate

# For now, showing the structure. In actual use, import from digitized_data modules:
# from digitized_data.sessions_batch3 import (s23_delta, s23_theta, ..., s23_files, s23_dwell)
# from digitized_data.sessions_batch4_template import (s44_delta, s44_theta, ..., s44_files, s44_dwell)

# Example structure (replace with actual imports):
"""
S("44_87",
  dict(trace="44_87.jpg", eeg1="44_87_EEG1.jpg", eeg2="44_87_EEG2.jpg"),
  badge=87,
  delta=s44_delta,           # List of (t_sec, value_dB) tuples
  theta=s44_theta,
  alpha=s44_alpha,
  beta=s44_beta,
  calm=s44_calm,             # Typically starts t=45-55s
  has_calib=True,
  dwell={'active_s': 0, 'neutral_s': 17, 'calm_s': 121})
"""

# ============================================================================
# EXCEL GENERATION
# ============================================================================

def build_xlsx(sessions_dict, output_file):
    """
    Build Excel workbook from session data.

    Args:
        sessions_dict: Dict of {sid: {files, badge, delta, theta, alpha, beta, calm, has_calib, dwell}}
        output_file: Path to write xlsx file

    Returns:
        Path to output file
    """
    dt = 2.5  # Grid spacing (seconds)

    with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
        # README sheet
        readme_rows = [
            ["Dataset", f"SystemID_Signals_{datetime.now().strftime('%Y-%m-%d')}"],
            ["Purpose", "Fine-grain input/output signal data: delta(t), theta(t), alpha(t), beta(t) as inputs, calm(t) as output"],
            ["Method", "Visual digitization from Muse app screenshots, gridline-anchored"],
            ["calm_relative", "Arbitrary relative scale: ~-2=deep Calm, 0=Neutral, ~+2=high Active. Sign: negative=calm."],
            ["badge_pct", "Calm badge percentage; formula: floor(100*calm_s/(active_s+neutral_s+calm_s))"],
            ["Sessions", ", ".join(sessions_dict.keys())],
        ]
        pd.DataFrame(readme_rows, columns=["Field", "Value"]).to_excel(
            writer, sheet_name="README", index=False
        )

        # Data sheets (one per session)
        for sid, data in sessions_dict.items():
            print(f"Processing {sid}...", flush=True)

            # Determine time range
            t_end_delta = data['delta'][-1][0] if data['delta'] else 0
            t_end_theta = data['theta'][-1][0] if data['theta'] else 0
            t_end_alpha = data['alpha'][-1][0] if data['alpha'] else 0
            t_end_beta = data['beta'][-1][0] if data['beta'] else 0
            t_end = max(t_end_delta, t_end_theta, t_end_alpha, t_end_beta)

            t0_delta = data['delta'][0][0] if data['delta'] else 0

            # Interpolate each band to uniform 2.5s grid
            d_series = [(t, v) for t, v in interp(data['delta'], dt, t_end) if t >= t0_delta]
            t_series = [(t, v) for t, v in interp(data['theta'], dt, t_end) if t >= t0_delta]
            a_series = [(t, v) for t, v in interp(data['alpha'], dt, t_end) if t >= t0_delta]
            b_series = [(t, v) for t, v in interp(data['beta'], dt, t_end) if t >= t0_delta]

            # Build EEG DataFrame
            df_eeg = pd.DataFrame({
                "t_s": [t for t, _ in d_series],
                "delta_dB": [round(v, 2) for _, v in d_series],
                "theta_dB": [round(v, 2) for _, v in t_series],
            })

            # Add alpha
            df_alpha = pd.DataFrame({
                "t_s": [t for t, _ in a_series],
                "alpha_dB": [round(v, 2) for _, v in a_series],
            })
            df = pd.merge(df_eeg, df_alpha, on="t_s", how="outer")

            # Add beta
            df_beta = pd.DataFrame({
                "t_s": [t for t, _ in b_series],
                "beta_dB": [round(v, 2) for _, v in b_series],
            })
            df = pd.merge(df, df_beta, on="t_s", how="outer")

            # Add calm trace (use interp_range since it starts late)
            if data['calm']:
                calm_start = data['calm'][0][0]
                calm_end = data['calm'][-1][0]
                calm_interp = interp_range(
                    data['calm'], dt,
                    t_start=calm_start,
                    t_end=max(calm_end, t_end)
                )
                df_calm = pd.DataFrame({
                    "t_s": [t for t, _ in calm_interp],
                    "calm_relative": [round(v, 3) for _, v in calm_interp],
                })
                df = pd.merge(df, df_calm, on="t_s", how="outer")

            df = df.sort_values("t_s").reset_index(drop=True)

            # Add metadata columns
            df.insert(0, "legacy_sid", sid)
            col_idx = 1
            for k, v in data['files'].items():
                df.insert(col_idx, f"source_{k}", v)
                col_idx += 1

            df["badge_pct"] = data['badge']
            df["has_calibration_phase"] = data['has_calib']

            if data['dwell']:
                df["dwell_active_s"] = data['dwell'].get('active_s', None)
                df["dwell_neutral_s"] = data['dwell'].get('neutral_s', None)
                df["dwell_calm_s"] = data['dwell'].get('calm_s', None)

            # Write sheet
            df.to_excel(writer, sheet_name=sid, index=False)

    return Path(output_file)

# ============================================================================
# MAIN
# ============================================================================

if __name__ == '__main__':
    if not SESSIONS:
        print("No sessions registered!")
        print("\nTo add sessions:")
        print("1. Import digitized data from digitized_data/*.py")
        print("2. Call S() for each session")
        print("3. Run this script")
        sys.exit(1)

    output_file = f"SystemID_Signals_{datetime.now().strftime('%Y-%m-%d')}.xlsx"
    result = build_xlsx(SESSIONS, output_file)

    print(f"\n✓ Wrote {result}")
    print(f"  Sessions: {len(SESSIONS)}")
    print(f"  Move to ../data/ if desired")

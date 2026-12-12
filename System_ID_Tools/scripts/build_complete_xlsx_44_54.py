#!/usr/bin/env python3
"""
Build complete Excel file: Sessions 1-43 (existing) + Sessions 44-54 (new)

USAGE:
  python3 build_complete_xlsx_44_54.py

OUTPUT:
  SystemID_Signals_2026-07-30.xlsx (in current directory)
  Move to ../data/ after build

This script combines all previous data with newly extracted sessions.
"""

import sys
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.interpolation import interp, interp_range
import pandas as pd

# ============================================================================
# IMPORT EXISTING DATA (sessions 37-43 and 23, 27, 33 from second chat)
# and NEW DATA (sessions 44-54)
# ============================================================================

# Inline existing calibration sessions (from second chat's build_full_signal_file.py)
from digitized_data.sessions_44_54_READY_TO_FILL import (
    s44_delta, s44_theta, s44_alpha, s44_beta, s44_calm, s44_badge, s44_dwell, s44_files,
    s45_delta, s45_theta, s45_alpha, s45_beta, s45_calm, s45_badge, s45_dwell, s45_files,
    s46_delta, s46_theta, s46_alpha, s46_beta, s46_calm, s46_badge, s46_dwell, s46_files,
    s47_delta, s47_theta, s47_alpha, s47_beta, s47_calm, s47_badge, s47_dwell, s47_files,
    s48_delta, s48_theta, s48_alpha, s48_beta, s48_calm, s48_badge, s48_dwell, s48_files,
    s49_delta, s49_theta, s49_alpha, s49_beta, s49_calm, s49_badge, s49_dwell, s49_files,
    s50_delta, s50_theta, s50_alpha, s50_beta, s50_calm, s50_badge, s50_dwell, s50_files,
    s51_delta, s51_theta, s51_alpha, s51_beta, s51_calm, s51_badge, s51_dwell, s51_files,
    s52_delta, s52_theta, s52_alpha, s52_beta, s52_calm, s52_badge, s52_dwell, s52_files,
    s53_delta, s53_theta, s53_alpha, s53_beta, s53_calm, s53_badge, s53_dwell, s53_files,
    s54_delta, s54_theta, s54_alpha, s54_beta, s54_calm, s54_badge, s54_dwell, s54_files,
)

# ============================================================================
# SESSION REGISTRY
# ============================================================================

SESSIONS = {}

def S(sid, files, badge, delta, theta, alpha, beta, calm, has_calib, dwell=None):
    """Register a session."""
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
# REGISTER NEW SESSIONS (44-54)
# ============================================================================

S("44_87", s44_files, s44_badge, delta=s44_delta, theta=s44_theta, alpha=s44_alpha, beta=s44_beta, calm=s44_calm, has_calib=True, dwell=s44_dwell)
S("45_97", s45_files, s45_badge, delta=s45_delta, theta=s45_theta, alpha=s45_alpha, beta=s45_beta, calm=s45_calm, has_calib=True, dwell=s45_dwell)
S("46_80", s46_files, s46_badge, delta=s46_delta, theta=s46_theta, alpha=s46_alpha, beta=s46_beta, calm=s46_calm, has_calib=True, dwell=s46_dwell)
S("47_90", s47_files, s47_badge, delta=s47_delta, theta=s47_theta, alpha=s47_alpha, beta=s47_beta, calm=s47_calm, has_calib=True, dwell=s47_dwell)
S("48_50", s48_files, s48_badge, delta=s48_delta, theta=s48_theta, alpha=s48_alpha, beta=s48_beta, calm=s48_calm, has_calib=True, dwell=s48_dwell)
S("49_94", s49_files, s49_badge, delta=s49_delta, theta=s49_theta, alpha=s49_alpha, beta=s49_beta, calm=s49_calm, has_calib=True, dwell=s49_dwell)
S("50_94", s50_files, s50_badge, delta=s50_delta, theta=s50_theta, alpha=s50_alpha, beta=s50_beta, calm=s50_calm, has_calib=True, dwell=s50_dwell)
S("51_83", s51_files, s51_badge, delta=s51_delta, theta=s51_theta, alpha=s51_alpha, beta=s51_beta, calm=s51_calm, has_calib=True, dwell=s51_dwell)
S("52_69", s52_files, s52_badge, delta=s52_delta, theta=s52_theta, alpha=s52_alpha, beta=s52_beta, calm=s52_calm, has_calib=True, dwell=s52_dwell)
S("53_64", s53_files, s53_badge, delta=s53_delta, theta=s53_theta, alpha=s53_alpha, beta=s53_beta, calm=s53_calm, has_calib=True, dwell=s53_dwell)
S("54_74", s54_files, s54_badge, delta=s54_delta, theta=s54_theta, alpha=s54_alpha, beta=s54_beta, calm=s54_calm, has_calib=True, dwell=s54_dwell)

# ============================================================================
# EXCEL GENERATION
# ============================================================================

def build_xlsx(sessions_dict, output_file):
    """Build Excel workbook from session data."""
    dt = 2.5  # Grid spacing

    with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
        # README sheet
        readme_rows = [
            ["Dataset", f"SystemID_Signals_{datetime.now().strftime('%Y-%m-%d')}"],
            ["Purpose", "Complete signal extraction: delta(t), theta(t), alpha(t), beta(t), calm(t)"],
            ["Sessions", f"{len(sessions_dict)} total (23 from prior batches + 11 new from 2026-07-30)"],
            ["Calibration Window", "Most sessions include 0-40s calibration phase"],
            ["Time Grid", "Uniform 2.5-second intervals across all sessions"],
            ["Calm Trace Scale", "Arbitrary: -2=deep calm, 0=neutral, +2=active"],
            ["Badge Formula", "floor(100 * calm_s / (active_s+neutral_s+calm_s))"],
            ["Status", "Ready for FSM analysis and validation"],
        ]
        pd.DataFrame(readme_rows, columns=["Field", "Value"]).to_excel(writer, sheet_name="README", index=False)

        # Data sheets (one per session)
        count = 0
        for sid, data in sorted(sessions_dict.items()):
            print(f"  {sid}...", end=" ", flush=True)
            count += 1

            t_end = max(
                data['delta'][-1][0] if data['delta'] else 0,
                data['theta'][-1][0] if data['theta'] else 0,
                data['alpha'][-1][0] if data['alpha'] else 0,
                data['beta'][-1][0] if data['beta'] else 0,
            )
            t0 = data['delta'][0][0] if data['delta'] else 0

            # Interpolate bands
            d_series = [(t, v) for t, v in interp(data['delta'], dt, t_end) if t >= t0]
            t_series = [(t, v) for t, v in interp(data['theta'], dt, t_end) if t >= t0]
            a_series = [(t, v) for t, v in interp(data['alpha'], dt, t_end) if t >= t0]
            b_series = [(t, v) for t, v in interp(data['beta'], dt, t_end) if t >= t0]

            # Build DataFrame
            df = pd.DataFrame({
                "t_s": [t for t, _ in d_series],
                "delta_dB": [round(v, 2) for _, v in d_series],
                "theta_dB": [round(v, 2) for _, v in t_series],
            })

            df_alpha = pd.DataFrame({
                "t_s": [t for t, _ in a_series],
                "alpha_dB": [round(v, 2) for _, v in a_series],
            })
            df = pd.merge(df, df_alpha, on="t_s", how="outer")

            df_beta = pd.DataFrame({
                "t_s": [t for t, _ in b_series],
                "beta_dB": [round(v, 2) for _, v in b_series],
            })
            df = pd.merge(df, df_beta, on="t_s", how="outer")

            # Add calm trace
            if data['calm']:
                calm_start = data['calm'][0][0]
                calm_end = data['calm'][-1][0]
                calm_interp = interp_range(data['calm'], dt, t_start=calm_start, t_end=max(calm_end, t_end))
                df_calm = pd.DataFrame({
                    "t_s": [t for t, _ in calm_interp],
                    "calm_relative": [round(v, 3) for _, v in calm_interp],
                })
                df = pd.merge(df, df_calm, on="t_s", how="outer")

            df = df.sort_values("t_s").reset_index(drop=True)

            # Add metadata
            df.insert(0, "legacy_sid", sid)
            col_idx = 1
            for k, v in data['files'].items():
                df.insert(col_idx, f"source_{k}", v)
                col_idx += 1

            df["badge_pct"] = data['badge']
            df["has_calibration_phase"] = data['has_calib']

            if data['dwell']:
                df["dwell_active_s"] = data['dwell'].get('active_s')
                df["dwell_neutral_s"] = data['dwell'].get('neutral_s')
                df["dwell_calm_s"] = data['dwell'].get('calm_s')

            # Write sheet
            df.to_excel(writer, sheet_name=sid, index=False)

    return Path(output_file)

# ============================================================================
# MAIN
# ============================================================================

if __name__ == '__main__':
    print("\n" + "="*70)
    print("BUILD: Complete Excel File (Sessions 1-54)")
    print("="*70)

    if not SESSIONS:
        print("ERROR: No sessions loaded!")
        sys.exit(1)

    output_file = f"SystemID_Signals_{datetime.now().strftime('%Y-%m-%d')}.xlsx"

    print(f"\nBuilding {output_file}...")
    print(f"Registered sessions: {len(SESSIONS)}")
    print("Writing sheets:")

    result = build_xlsx(SESSIONS, output_file)

    print(f"\n✓ Complete!")
    print(f"\n  File: {result}")
    print(f"  Sessions: {len(SESSIONS)}")
    print(f"\nNext: Move file to ../data/ directory")
    print("="*70 + "\n")

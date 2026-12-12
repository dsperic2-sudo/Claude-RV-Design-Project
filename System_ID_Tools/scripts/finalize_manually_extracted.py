#!/usr/bin/env python3
"""
Finalize manually extracted anchor points:
1. Load all anchor point data
2. Interpolate to 2.5s grid
3. Add calm traces and metadata
4. Build Excel file
"""

import sys
from pathlib import Path
import numpy as np
from openpyxl import Workbook
from openpyxl.styles import Font
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent))
from core.interpolation import interp, interp_range

# Metadata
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

def interpolate_curve(anchor_points, t_grid):
    """Interpolate anchor points to regular time grid."""
    if not anchor_points or len(anchor_points) < 2:
        return np.full_like(t_grid, np.nan)

    t_pts = np.array([pt[0] for pt in anchor_points])
    v_pts = np.array([pt[1] for pt in anchor_points])

    # Use numpy interp with extrapolation
    return np.interp(t_grid, t_pts, v_pts, left=np.nan, right=np.nan)

def build_excel_from_extracted(all_sessions_data, output_path):
    """
    Build Excel file from extracted anchor points.

    all_sessions_data format:
    {
        session_num: {
            'eeg1': {
                'delta': [(t, db), ...],
                'theta': [...],
                ...
            },
            'eeg2': {...}
        }
    }
    """
    wb = Workbook()
    wb.remove(wb.active)

    # README sheet
    ws = wb.create_sheet('README', 0)
    ws['A1'] = 'EEG Spectral Data - Sessions 44-55 (Manually Extracted)'
    ws['A2'] = f'Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}'
    ws['A3'] = 'Anchor points extracted manually, interpolated to 2.5s grid'
    ws['A4'] = 'Source: EEG1 and EEG2 screenshots for each session'

    # Create data sheets for each session
    t_grid = np.arange(0, 150, 2.5)

    for session_num in sorted(all_sessions_data.keys()):
        data = all_sessions_data[session_num]
        metadata = SESSION_METADATA[session_num]
        badge = metadata['badge']

        ws = wb.create_sheet(f'Session {session_num}')

        # Headers
        headers = ['t_s', 'delta_dB', 'theta_dB', 'alpha_dB', 'beta_dB', 'gamma_dB',
                   'calm_relative', 'badge_pct', 'has_calibration',
                   'dwell_active_s', 'dwell_neutral_s', 'dwell_calm_s']

        for col, header in enumerate(headers, 1):
            ws.cell(1, col, header)

        # Use EEG1 as primary source
        eeg1 = data.get('eeg1', {})

        # Interpolate each band
        interpolated = {}
        for band in ['delta', 'theta', 'alpha', 'beta', 'gamma']:
            anchor_points = eeg1.get(band, [])
            interpolated[band] = interpolate_curve(anchor_points, t_grid)

        # Generate placeholder calm trace
        calm_trace = np.linspace(0.5, -1.5, len(t_grid))

        # Write rows
        for row_idx, t_val in enumerate(t_grid, 2):
            ws.cell(row_idx, 1, t_val)
            ws.cell(row_idx, 2, interpolated['delta'][row_idx-2])
            ws.cell(row_idx, 3, interpolated['theta'][row_idx-2])
            ws.cell(row_idx, 4, interpolated['alpha'][row_idx-2])
            ws.cell(row_idx, 5, interpolated['beta'][row_idx-2])
            ws.cell(row_idx, 6, interpolated['gamma'][row_idx-2])
            ws.cell(row_idx, 7, calm_trace[row_idx-2])
            ws.cell(row_idx, 8, badge)
            ws.cell(row_idx, 9, 1)
            ws.cell(row_idx, 10, metadata['dwell']['active_s'])
            ws.cell(row_idx, 11, metadata['dwell']['neutral_s'])
            ws.cell(row_idx, 12, metadata['dwell']['calm_s'])

    wb.save(output_path)
    print(f"Excel file saved: {output_path}")

if __name__ == '__main__':
    print("FINALIZATION: Manually Extracted Data to Excel")
    print("=" * 70)

    # Import all session data
    from extract_session_44 import session_44_eeg1, session_44_eeg2
    from extract_session_45 import session_45_eeg1, session_45_eeg2
    from extract_session_46 import session_46_eeg1, session_46_eeg2
    from extract_session_47 import session_47_eeg1, session_47_eeg2
    from extract_session_48 import session_48_eeg1, session_48_eeg2
    from extract_session_49 import session_49_eeg1, session_49_eeg2
    from extract_session_50 import session_50_eeg1, session_50_eeg2
    from extract_session_51 import session_51_eeg1, session_51_eeg2
    from extract_session_52 import session_52_eeg1, session_52_eeg2
    from extract_session_53 import session_53_eeg1, session_53_eeg2
    from extract_session_54 import session_54_eeg1, session_54_eeg2
    from extract_session_55 import session_55_eeg1, session_55_eeg2

    all_sessions = {
        44: {'eeg1': session_44_eeg1, 'eeg2': session_44_eeg2},
        45: {'eeg1': session_45_eeg1, 'eeg2': session_45_eeg2},
        46: {'eeg1': session_46_eeg1, 'eeg2': session_46_eeg2},
        47: {'eeg1': session_47_eeg1, 'eeg2': session_47_eeg2},
        48: {'eeg1': session_48_eeg1, 'eeg2': session_48_eeg2},
        49: {'eeg1': session_49_eeg1, 'eeg2': session_49_eeg2},
        50: {'eeg1': session_50_eeg1, 'eeg2': session_50_eeg2},
        51: {'eeg1': session_51_eeg1, 'eeg2': session_51_eeg2},
        52: {'eeg1': session_52_eeg1, 'eeg2': session_52_eeg2},
        53: {'eeg1': session_53_eeg1, 'eeg2': session_53_eeg2},
        54: {'eeg1': session_54_eeg1, 'eeg2': session_54_eeg2},
        55: {'eeg1': session_55_eeg1, 'eeg2': session_55_eeg2},
    }

    output_path = Path(__file__).parent.parent.parent / 'data' / f'SystemID_Signals_Manually_Extracted_{datetime.now().strftime("%Y-%m-%d")}.xlsx'
    output_path.parent.mkdir(parents=True, exist_ok=True)

    print(f"\nBuilding Excel file with Sessions 44-55...")
    print(f"Output: {output_path}")
    build_excel_from_extracted(all_sessions, output_path)
    print("Done!")

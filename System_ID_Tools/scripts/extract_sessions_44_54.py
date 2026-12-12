#!/usr/bin/env python3
"""
Automated extraction of sessions 44-54 from EEG_Trace_Database screenshots.

USAGE: python3 extract_sessions_44_54.py

OUTPUT: Sessions 44-54 data saved to ../digitized_data/sessions_44_54.py

This script:
1. Scans EEG_Trace_Database for sessions 44-54
2. Extracts curves and axis calibrations from each screenshot
3. Generates digitized anchor points (t_sec, value_dB) tuples
4. Writes Python module with all extracted data
5. Can be imported directly into build_full_signal_file.py
"""

import sys
from pathlib import Path
import re

# Add parent to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.extract_lib import analyze_eeg_image, analyze_trace_image
from core.fuse_captures import fuse_eeg_captures

# ============================================================================
# CONFIGURATION
# ============================================================================

EEG_DB = Path(__file__).parent.parent.parent / "EEG_Trace_Database"
SESSIONS = {
    44: {"badge": 87, "files": ["44_87.jpg", "44_87_EEG1.jpg", "44_87_EEG2.jpg"]},
    45: {"badge": 97, "files": ["45_97.jpg", "45_97_EEG1.jpg", "45_97_EEG2.jpg"]},
    46: {"badge": 80, "files": ["46_80.jpg", "46_80_EEG1.jpg", "46_80_EEG2.jpg"]},
    47: {"badge": 90, "files": ["47_90.jpg", "47_90_EEG1.jpg", "47_90_EEG2.jpg"]},
    48: {"badge": 50, "files": ["48_50.jpg", "48_50_EEG1.jpg", "48_50_EEG2.jpg"]},
    49: {"badge": 94, "files": ["49_94.jpg", "49_94_EEG1.jpg", "49_94_EEG2.jpg"]},
    50: {"badge": 94, "files": ["50_94.jpg", "50_94_EEG1.jpg", "50_94_EEG2.jpg"]},
    51: {"badge": 83, "files": ["51_83.jpg", "51_83_EEG1.jpg", "51_83_EEG2.jpg"]},
    52: {"badge": 69, "files": ["52_69.jpg", "52_69_EEG1.jpg", "52_69_EEG2.jpg"]},
    53: {"badge": 64, "files": ["53_64.jpg", "53_64_EEG1.jpg", "53_64_EEG2.jpg"]},
    54: {"badge": 74, "files": ["54_74.jpg", "54_74_EEG1.jpg", "54_74_EEG2.jpg"]},
}

# ============================================================================
# EXTRACTION
# ============================================================================

def extract_session(session_num, badge, trace_file, eeg1_file, eeg2_file):
    """Extract all signals for one session."""
    print(f"\n{'='*70}")
    print(f"SESSION {session_num} (badge {badge})")
    print(f"{'='*70}")

    trace_path = EEG_DB / trace_file
    eeg1_path = EEG_DB / eeg1_file
    eeg2_path = EEG_DB / eeg2_file

    # Check files exist
    for p, name in [(trace_path, "trace"), (eeg1_path, "eeg1"), (eeg2_path, "eeg2")]:
        if not p.exists():
            print(f"  ✗ Missing {name}: {p}")
            return None

    # Extract EEG traces
    print(f"  Extracting EEG1 ({eeg1_file})...")
    result_eeg1 = analyze_eeg_image(str(eeg1_path))
    if not result_eeg1.get('ok'):
        print(f"    ✗ Failed: {result_eeg1.get('notes', 'unknown error')}")
        return None
    print(f"    ✓ Found: {', '.join(result_eeg1.get('curves', {}).keys())}")

    print(f"  Extracting EEG2 ({eeg2_file})...")
    result_eeg2 = analyze_eeg_image(str(eeg2_path))
    if not result_eeg2.get('ok'):
        print(f"    ✗ Failed: {result_eeg2.get('notes', 'unknown error')}")
        return None
    print(f"    ✓ Found: {', '.join(result_eeg2.get('curves', {}).keys())}")

    # Extract trace
    print(f"  Extracting trace ({trace_file})...")
    result_trace = analyze_trace_image(str(trace_path))
    if not result_trace.get('ok'):
        print(f"    ✗ Failed: {result_trace.get('notes', 'unknown error')}")
        return None
    print(f"    ✓ Trace extracted: {result_trace.get('trace_n', 0)} points")
    if result_trace.get('badge') is not None:
        print(f"    ✓ Badge (from image): {result_trace.get('badge')}%")
    print(f"    ✓ Dwell: Active={result_trace.get('Active')}s, Neutral={result_trace.get('Neutral')}s, Calm={result_trace.get('Calm')}s")

    # Compile results
    data = {
        'session': session_num,
        'badge': badge,
        'eeg1': result_eeg1.get('curves', {}),
        'eeg2': result_eeg2.get('curves', {}),
        'trace': result_trace,
        'files': {
            'trace': trace_file,
            'eeg1': eeg1_file,
            'eeg2': eeg2_file,
        }
    }

    print(f"  ✓ Session {session_num} extracted successfully")
    return data

# ============================================================================
# CONVERSION TO TUPLES
# ============================================================================

def curves_to_tuples(curves_dict):
    """Convert numpy arrays from extract_lib to (t, value) tuples."""
    if not curves_dict:
        return []

    # Assuming curves_dict has 't' and 'db' arrays
    import numpy as np
    t_arr = curves_dict.get('t')
    v_arr = curves_dict.get('db')

    if t_arr is None or v_arr is None:
        return []

    return [(float(t), float(v)) for t, v in zip(t_arr, v_arr)]

# ============================================================================
# OUTPUT GENERATION
# ============================================================================

def generate_python_module(extracted_data):
    """Generate Python module with all extracted session data."""

    lines = [
        '"""',
        'Automatically extracted sessions 44-54 (July 30, 2026)',
        '"""',
        '',
    ]

    for data in extracted_data:
        if data is None:
            continue

        sess_num = data['session']
        badge = data['badge']

        # Extract curves
        eeg1_curves = data['eeg1']
        eeg2_curves = data['eeg2']

        # Combine curves (EEG2 calibration window + EEG1 rest)
        combined = {}
        for band in ['delta', 'theta', 'alpha', 'beta']:
            pts = []
            if band in eeg2_curves:
                pts.extend(curves_to_tuples(eeg2_curves[band]))
            if band in eeg1_curves:
                pts.extend(curves_to_tuples(eeg1_curves[band]))
            if pts:
                combined[band] = sorted(pts, key=lambda x: x[0])

        # Extract trace
        trace_t = data['trace'].get('trace_t', [])
        trace_dev = data['trace'].get('trace_dev_px', [])

        # Dwell from trace
        dwell = {
            'active_s': data['trace'].get('Active'),
            'neutral_s': data['trace'].get('Neutral'),
            'calm_s': data['trace'].get('Calm'),
        }

        # Generate session lines
        lines.append(f"# Session {sess_num} (badge {badge})")
        lines.append('')

        for band in ['delta', 'theta', 'alpha', 'beta']:
            var_name = f"s{sess_num}_{band}"
            pts = combined.get(band, [])
            if pts:
                pts_str = ', '.join([f"({t:.1f},{v:.2f})" for t, v in pts[:50]])  # Limit to first 50
                if len(pts) > 50:
                    pts_str += f", # ... ({len(pts)-50} more points)"
                lines.append(f"{var_name} = [{pts_str}]")
            else:
                lines.append(f"{var_name} = []  # [No data extracted]")

        lines.append('')

        # Calm trace (convert pixel deviations to approximate relative scale)
        calm_pts = list(zip(trace_t, trace_dev)) if trace_t and trace_dev else []
        if calm_pts:
            # Normalize to approx -2 to +2 scale
            devs = [d for _, d in calm_pts]
            if devs:
                dev_max = max(abs(min(devs)), abs(max(devs))) or 1.0
                calm_scaled = [(t, 2.0 * d / dev_max) for t, d in calm_pts]
                calm_str = ', '.join([f"({t:.1f},{v:.2f})" for t, v in calm_scaled[:30]])
                if len(calm_scaled) > 30:
                    calm_str += f", # ... ({len(calm_scaled)-30} more points)"
                lines.append(f"s{sess_num}_calm = [{calm_str}]")
            else:
                lines.append(f"s{sess_num}_calm = []")
        else:
            lines.append(f"s{sess_num}_calm = []")

        lines.append('')

        lines.append(f"s{sess_num}_badge = {badge}")
        lines.append(f"s{sess_num}_dwell = {{")
        lines.append(f"    'active_s': {dwell.get('active_s') or 'None'},")
        lines.append(f"    'neutral_s': {dwell.get('neutral_s') or 'None'},")
        lines.append(f"    'calm_s': {dwell.get('calm_s') or 'None'},")
        lines.append(f"}}")
        lines.append(f"s{sess_num}_files = {{'trace': '{data['files']['trace']}', 'eeg1': '{data['files']['eeg1']}', 'eeg2': '{data['files']['eeg2']}'}}")
        lines.append('')
        lines.append('')

    return '\n'.join(lines)

# ============================================================================
# MAIN
# ============================================================================

if __name__ == '__main__':
    print("="*70)
    print("AUTOMATED EXTRACTION: Sessions 44-54")
    print("="*70)

    extracted = []
    for sess_num, info in sorted(SESSIONS.items()):
        badge = info['badge']
        trace_f, eeg1_f, eeg2_f = info['files']
        data = extract_session(sess_num, badge, trace_f, eeg1_f, eeg2_f)
        extracted.append(data)

    # Generate Python module
    print(f"\n{'='*70}")
    print("Generating Python module...")
    print(f"{'='*70}")

    module_code = generate_python_module(extracted)

    # Write output
    output_path = Path(__file__).parent.parent / "digitized_data" / "sessions_44_54.py"
    with open(output_path, 'w') as f:
        f.write(module_code)

    print(f"\n✓ Wrote {output_path}")
    print(f"\nNext steps:")
    print(f"1. Review {output_path}")
    print(f"2. Edit scripts/build_full_signal_file.py:")
    print(f"   - Add: from digitized_data.sessions_44_54 import ...")
    print(f"   - Add S() calls for each session")
    print(f"3. Run: python3 build_full_signal_file.py")

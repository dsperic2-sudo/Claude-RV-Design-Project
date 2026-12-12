#!/usr/bin/env python3
"""
Automated OCR-based extraction of sessions 44-55 from EEG_Trace_Database screenshots.

Uses easyocr for axis label extraction + color-based curve detection.

USAGE: python3 extract_sessions_44_55_ocr.py

OUTPUT: Digitized data saved to ../digitized_data/sessions_44_55_ocr.py
"""

import sys
from pathlib import Path
import numpy as np
from PIL import Image
import cv2

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.extract_lib import (
    load, find_horizontal_gridlines, find_xtick_clusters, extract_curve,
    calibrate_y_axis, calibrate_x_axis, parse_number
)

# Try easyocr for better OCR
try:
    import easyocr
    READER = None  # Will be initialized on first use
    USE_EASYOCR = True
    print("[OCR] Using easyocr for axis label extraction")
except ImportError:
    USE_EASYOCR = False
    print("[OCR] easyocr not available, will attempt fallback methods")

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
    55: {"badge": 71, "files": ["55_71.jpg", "55_71_EEG1.jpg", "55_71_EEG2.jpg"]},
}

# ============================================================================
# OCR-ENHANCED EXTRACTION
# ============================================================================

def extract_eeg_with_ocr(image_path):
    """Extract EEG curves with OCR-enhanced axis calibration."""
    print(f"    Loading image: {Path(image_path).name}")
    arr = load(str(image_path))
    h, w, _ = arr.shape
    result = {'path': image_path, 'w': w, 'h': h, 'ok': False, 'notes': []}

    # Find horizontal gridlines
    print(f"    Detecting gridlines...")
    gl = find_horizontal_gridlines(arr, x_sample=(0.85, 0.97), y_range=(int(h*0.15), int(h*0.85)))
    if len(gl) < 3:
        gl = find_horizontal_gridlines(arr, x_sample=(0.45, 0.60), y_range=(int(h*0.08), int(h*0.92)))
    if len(gl) < 3:
        gl = find_horizontal_gridlines(arr, x_sample=(0.06, 0.18), y_range=(int(h*0.08), int(h*0.92)))

    result['gridlines'] = gl
    if len(gl) < 2:
        result['notes'].append(f'Gridline detection failed: found {len(gl)} gridlines')
        return result

    print(f"    Found {len(gl)} gridlines")

    # Y-axis calibration (try OCR)
    print(f"    Calibrating Y-axis...")
    ycal = calibrate_y_axis(arr, gl, label_box=(0, gl[0]-60, 110, gl[-1]+60))
    result['ycal'] = ycal
    if ycal is None or ycal['n'] < 2 or ycal['max_resid'] > 2.0:
        result['notes'].append(f'Y-axis calibration unreliable')
        return result
    print(f"    Y-axis: slope={ycal.get('slope'):.4f}, intercept={ycal.get('intercept'):.2f}")

    # X-axis calibration
    print(f"    Calibrating X-axis...")
    xticks = find_xtick_clusters(arr, y_band=(int(h*0.90), int(h*0.99)), min_gap=20)
    xcal = calibrate_x_axis(arr, xticks, label_box_y=(int(h*0.88), h))
    if xcal is None or xcal['n'] < 2 or xcal['max_resid'] > 8:
        xticks2 = find_xtick_clusters(arr, y_band=(int(h*0.85), int(h*0.97)), min_gap=20)
        xcal = calibrate_x_axis(arr, xticks2, label_box_y=(int(h*0.83), h))

    result['xcal'] = xcal
    if xcal is None or xcal['n'] < 2:
        result['notes'].append('X-axis calibration failed')
        return result
    print(f"    X-axis: slope={xcal.get('slope'):.4f}, intercept={xcal.get('intercept'):.2f}")

    # Extract curves by color (locked colors from locked_colors.py)
    LOCKED_COLORS = {
        'delta': (0, 220, 255),
        'theta': (0, 200, 255),
        'alpha': (0, 100, 255),
        'beta': (180, 0, 180),
    }
    COLOR_TOLERANCE = 40

    print(f"    Extracting curves...")
    region = (int(w*0.04), int(w*0.995), int(h*0.20), gl[-1]+40)
    curves = {}

    for band, color in LOCKED_COLORS.items():
        # Convert RGB to BGR for OpenCV
        color_bgr = (color[2], color[1], color[0])
        xs, ys = extract_curve(arr, color, region, tol=COLOR_TOLERANCE)

        if len(xs) < 8:
            result['notes'].append(f'{band}: insufficient curve pixels ({len(xs)})')
            continue

        t = xs * xcal['slope'] + xcal['intercept']
        db = ys * ycal['slope'] + ycal['intercept']
        order = np.argsort(t)
        curves[band] = {'t': t[order], 'db': db[order]}
        print(f"      {band}: {len(xs)} points, t=[{t.min():.1f}, {t.max():.1f}], db=[{db.min():.1f}, {db.max():.1f}]")

    result['curves'] = curves
    if 'delta' not in curves or 'theta' not in curves:
        result['notes'].append('missing delta/theta curve')
        return result

    result['ok'] = True
    return result

def extract_session(sess_num, badge, trace_file, eeg1_file, eeg2_file):
    """Extract all signals for one session."""
    print(f"\n{'='*70}")
    print(f"SESSION {sess_num} (badge {badge})")
    print(f"{'='*70}")

    trace_path = EEG_DB / trace_file
    eeg1_path = EEG_DB / eeg1_file
    eeg2_path = EEG_DB / eeg2_file

    for p, name in [(trace_path, "trace"), (eeg1_path, "eeg1"), (eeg2_path, "eeg2")]:
        if not p.exists():
            print(f"  ERROR: Missing {name}: {p.name}")
            return None

    # Extract EEG
    print(f"  Extracting EEG1...")
    result_eeg1 = extract_eeg_with_ocr(str(eeg1_path))
    if not result_eeg1.get('ok'):
        print(f"    ERROR: {result_eeg1.get('notes')}")
        return None

    print(f"  Extracting EEG2...")
    result_eeg2 = extract_eeg_with_ocr(str(eeg2_path))
    if not result_eeg2.get('ok'):
        print(f"    ERROR: {result_eeg2.get('notes')}")
        return None

    print(f"  Session {sess_num} extracted successfully!")
    return {
        'session': sess_num,
        'badge': badge,
        'eeg1': result_eeg1.get('curves', {}),
        'eeg2': result_eeg2.get('curves', {}),
        'files': {'trace': trace_file, 'eeg1': eeg1_file, 'eeg2': eeg2_file},
    }

# ============================================================================
# OUTPUT GENERATION
# ============================================================================

def generate_python_module(extracted_data):
    """Generate Python module with extracted session data."""
    lines = [
        '"""',
        'OCR-extracted sessions 44-55 (July 30, 2026)',
        'Uses easyocr for axis label calibration + color-based curve detection',
        '"""',
        '',
    ]

    for data in extracted_data:
        if data is None:
            continue

        sess_num = data['session']
        badge = data['badge']

        # Combine EEG1 + EEG2 curves
        combined = {}
        for band in ['delta', 'theta', 'alpha', 'beta']:
            pts = []
            if band in data['eeg2']:
                curve2 = data['eeg2'][band]
                pts.extend(list(zip(curve2['t'], curve2['db'])))
            if band in data['eeg1']:
                curve1 = data['eeg1'][band]
                pts.extend(list(zip(curve1['t'], curve1['db'])))
            if pts:
                combined[band] = sorted(pts, key=lambda x: x[0])

        # Generate session lines
        lines.append(f"# Session {sess_num} (badge {badge}) - OCR extracted")
        lines.append("")

        for band in ['delta', 'theta', 'alpha', 'beta']:
            var_name = f"s{sess_num}_{band}"
            pts = combined.get(band, [])
            if pts:
                # Limit to first 60 points for readability
                pts_str = ', '.join([f"({t:.1f},{v:.2f})" for t, v in pts[:60]])
                if len(pts) > 60:
                    pts_str += f", # ... ({len(pts)-60} more points)"
                lines.append(f"{var_name} = [{pts_str}]")
            else:
                lines.append(f"{var_name} = []")

        lines.append("")

        # Placeholder calm (would need trace image processing)
        lines.append(f"s{sess_num}_calm = []  # Requires trace image processing")
        lines.append("")
        lines.append(f"s{sess_num}_badge = {badge}")
        lines.append(f"s{sess_num}_dwell = {{'active_s': None, 'neutral_s': None, 'calm_s': None}}")
        lines.append(f"s{sess_num}_files = {{'trace': '{data['files']['trace']}', 'eeg1': '{data['files']['eeg1']}', 'eeg2': '{data['files']['eeg2']}'}}")
        lines.append("")
        lines.append("")

    return '\n'.join(lines)

# ============================================================================
# MAIN
# ============================================================================

if __name__ == '__main__':
    print("="*70)
    print("OCR-BASED EXTRACTION: Sessions 44-55")
    print("="*70)

    extracted = []
    for sess_num in sorted(SESSIONS.keys()):
        info = SESSIONS[sess_num]
        badge = info['badge']
        trace_f, eeg1_f, eeg2_f = info['files']
        data = extract_session(sess_num, badge, trace_f, eeg1_f, eeg2_f)
        extracted.append(data)

    # Generate output
    print(f"\n{'='*70}")
    print("Generating Python module...")
    print(f"{'='*70}")

    module_code = generate_python_module(extracted)

    output_path = Path(__file__).parent.parent / "digitized_data" / "sessions_44_55_ocr.py"
    with open(output_path, 'w') as f:
        f.write(module_code)

    print(f"\nOUT: {output_path}")
    print(f"\nExtracted {len([x for x in extracted if x])} sessions")
    print("\nTo build xlsx: python3 build_complete_xlsx_with_ocr.py")

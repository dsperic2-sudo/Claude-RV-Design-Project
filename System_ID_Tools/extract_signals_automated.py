#!/usr/bin/env python3
"""
Automated Signal Extraction from Muse EEG Screenshots
======================================================
Extracts delta(t), theta(t), alpha(t), beta(t), calm(t) from:
- EEG1 & EEG2 spectral screenshots (via swatch-based color detection + OCR)
- Trace screenshot (calm line + badge/dwell metadata)

Output: Appends to SystemID_Signals_2026-07-29.xlsx (or specified file)
Format: Uniform 2.5s time grid, same schema as v2
"""

import sys
import os
from pathlib import Path
from PIL import Image
import numpy as np
import pytesseract
import pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils.dataframe import dataframe_to_rows
import cv2

# ============================================================================
# COLOR DETECTION: Legend Swatch Sampling
# ============================================================================

def extract_legend_swatches(image_path, region_of_interest=(10, 10, 200, 100)):
    """
    Sample the legend area to determine band colors dynamically.
    Returns dict: {band_name: (B, G, R)} in OpenCV format
    """
    img = cv2.imread(image_path)
    if img is None:
        raise FileNotFoundError(f"Cannot read image: {image_path}")

    x1, y1, x2, y2 = region_of_interest
    legend_area = img[y1:y2, x1:x2]

    # Cluster dominant colors in the legend area
    # Expected swatches: delta (teal), theta (cyan), alpha (blue), beta (orange/red)
    swatches = {}

    # Define approximate color ranges (HSV) for each band
    # These will be refined per-image based on actual swatch detection
    color_ranges = {
        'delta': {'lower': np.array([80, 50, 50]), 'upper': np.array([100, 255, 255])},    # teal-green
        'theta': {'lower': np.array([85, 100, 100]), 'upper': np.array([100, 255, 255])},  # cyan (light blue)
        'alpha': {'lower': np.array([100, 50, 50]), 'upper': np.array([120, 255, 255])},   # blue
        'beta':  {'lower': np.array([0, 100, 100]), 'upper': np.array([30, 255, 255])},    # orange/red
    }

    hsv = cv2.cvtColor(legend_area, cv2.COLOR_BGR2HSV)

    for band, ranges in color_ranges.items():
        mask = cv2.inRange(hsv, ranges['lower'], ranges['upper'])
        if mask.sum() > 0:
            # Get mean color of pixels matching this range
            mean_bgr = cv2.mean(legend_area, mask=mask)[:3]
            swatches[band] = mean_bgr

    return swatches

def extract_curve_by_color(image_path, band_color, color_tolerance=30):
    """
    Detect and extract timeseries for a specific band by color matching.
    Returns list of (x_pixel, y_pixel) coordinates of curve points.
    """
    img = cv2.imread(image_path)
    if img is None:
        raise FileNotFoundError(f"Cannot read image: {image_path}")

    # Create mask for pixels close to band_color (in BGR space)
    bgr_color = np.array(band_color, dtype=np.uint8)
    lower = np.maximum(bgr_color - color_tolerance, 0)
    upper = np.minimum(bgr_color + color_tolerance, 255)

    mask = cv2.inRange(img, lower, upper)

    # Find contours/connected components
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    # Extract the largest contour as the curve
    if not contours:
        return []

    largest_contour = max(contours, key=cv2.contourArea)

    # Simplify contour and extract points
    epsilon = 0.02 * cv2.arcLength(largest_contour, False)
    approx = cv2.approxPolyDP(largest_contour, epsilon, False)

    points = [(pt[0][0], pt[0][1]) for pt in approx]
    return sorted(points, key=lambda p: p[0])  # Sort by x (time)

# ============================================================================
# AXIS CALIBRATION: OCR + Manual Fallback
# ============================================================================

def extract_axis_labels_ocr(image_path, axis='y', region=None):
    """
    Use OCR to read axis labels (dB values for Y, time for X).
    Returns dict: {pixel_position: label_value}
    """
    img_pil = Image.open(image_path)

    if region:
        x1, y1, x2, y2 = region
        img_pil = img_pil.crop((x1, y1, x2, y2))

    try:
        text = pytesseract.image_to_string(img_pil)
    except:
        # OCR not available; return empty (user will need to calibrate manually)
        return {}

    # Parse text to extract numeric labels
    labels = {}
    for line in text.split('\n'):
        line = line.strip()
        try:
            # Try to extract number (e.g., "10 dB", "5", "2:30")
            val = float(line.split()[0])
            labels[val] = val
        except:
            pass

    return labels

def calibrate_axes_manual(eeg1_path, eeg2_path, user_input=None):
    """
    Manual calibration: user specifies known reference points.
    Example: "EEG1 y-axis: 0dB at pixel 100, 20dB at pixel 50; x: 0s at pixel 10, 120s at pixel 1000"

    Returns dicts: {axis_name: (pixel_min, pixel_max, value_min, value_max)}
    """
    # Simplified: assume standard Muse layouts
    # EEG1 and EEG2 may have different scales; will need to detect per-image

    calibration = {
        'eeg1_y': None,  # (pixel_y_at_min_dB, pixel_y_at_max_dB, min_dB, max_dB)
        'eeg1_x': None,  # (pixel_x_start, pixel_x_end, time_start, time_end)
        'eeg2_y': None,
        'eeg2_x': None,
    }

    # TODO: Parse user_input or detect automatically via gridline/label detection
    # For now, return None (will prompt user to provide calibration)

    return calibration

# ============================================================================
# CURVE EXTRACTION & INTERPOLATION
# ============================================================================

def pixels_to_values(pixel_coords, axis_calib):
    """
    Convert pixel (x, y) coordinates to (time_s, value_dB) using axis calibration.
    axis_calib: dict with 'x' and 'y' keys, each containing (pixel_min, pixel_max, value_min, value_max)
    """
    values = []

    x_cal = axis_calib.get('x')
    y_cal = axis_calib.get('y')

    if not x_cal or not y_cal:
        raise ValueError("Axis calibration incomplete")

    px_x_min, px_x_max, t_min, t_max = x_cal
    px_y_min, px_y_max, val_min, val_max = y_cal

    for px_x, px_y in pixel_coords:
        # Linear interpolation
        t = t_min + (px_x - px_x_min) / (px_x_max - px_x_min) * (t_max - t_min)
        val = val_max + (px_y - px_y_min) / (px_y_max - px_y_min) * (val_min - val_max)  # Y inverted
        values.append((t, val))

    return values

def interpolate_to_grid(timeseries, dt=2.5):
    """
    Linearly interpolate sparse (t, value) tuples onto uniform dt=2.5s grid.
    """
    if not timeseries:
        return []

    timeseries = sorted(timeseries, key=lambda x: x[0])
    t_min, t_max = timeseries[0][0], timeseries[-1][0]

    # Create uniform grid
    t_grid = np.arange(t_min, t_max + dt, dt)

    # Interpolate
    times = np.array([x[0] for x in timeseries])
    values = np.array([x[1] for x in timeseries])

    interp_values = np.interp(t_grid, times, values)

    return list(zip(t_grid, interp_values))

# ============================================================================
# SESSION DATA EXTRACTION
# ============================================================================

def extract_session(session_id, trace_path, eeg1_path, eeg2_path,
                    user_calibration=None, user_metadata=None):
    """
    Extract delta, theta, alpha, beta, calm from three screenshots for one session.

    Args:
        session_id: string like "44_87"
        trace_path, eeg1_path, eeg2_path: full file paths
        user_calibration: dict with manual axis calibrations (or None for auto-detect)
        user_metadata: dict with badge_pct, dwell times, etc. from trace image

    Returns:
        dict with keys: delta, theta, alpha, beta, calm, t_s, metadata
    """

    # Step 1: Detect legend colors from EEG images
    print(f"  Extracting legend colors from {os.path.basename(eeg1_path)}...")
    swatches_eeg1 = extract_legend_swatches(eeg1_path)
    swatches_eeg2 = extract_legend_swatches(eeg2_path)

    # Step 2: Extract curves for each band (EEG1 and EEG2 separately)
    print(f"  Extracting band curves...")
    bands = ['delta', 'theta', 'alpha', 'beta']
    eeg1_curves = {}
    eeg2_curves = {}

    for band in bands:
        if band in swatches_eeg1:
            eeg1_curves[band] = extract_curve_by_color(eeg1_path, swatches_eeg1[band])
        if band in swatches_eeg2:
            eeg2_curves[band] = extract_curve_by_color(eeg2_path, swatches_eeg2[band])

    # Step 3: Calibrate axes (AUTO or USER-PROVIDED)
    print(f"  Calibrating axes...")
    if user_calibration:
        eeg1_calib = user_calibration.get('eeg1')
        eeg2_calib = user_calibration.get('eeg2')
    else:
        # AUTO-DETECT: Try to find gridlines and axis labels
        # For now, return empty and prompt user
        print(f"    WARNING: Automatic axis calibration not yet implemented.")
        print(f"    Please provide manual calibration for {session_id}")
        return None

    # Step 4: Convert pixels to values
    print(f"  Converting pixels to time-series...")
    results = {'t_s': []}
    for band in bands:
        results[band] = []

    # Process EEG2 (calibration window, 0-45s typically)
    for band in bands:
        if band in eeg2_curves and eeg2_calib:
            timeseries = pixels_to_values(eeg2_curves[band], eeg2_calib)
            results[band].extend(timeseries)

    # Process EEG1 (rest of session, typically 40-170s)
    # Skip overlapping time range to avoid duplication
    for band in bands:
        if band in eeg1_curves and eeg1_calib:
            timeseries = pixels_to_values(eeg1_curves[band], eeg1_calib)
            # Filter out times already in EEG2 (roughly 0-45s)
            timeseries = [(t, v) for t, v in timeseries if t > 45]
            results[band].extend(timeseries)

    # Step 5: Extract calm trace from trace image
    print(f"  Extracting calm trace...")
    # Similar process: detect white/light curve, calibrate to Y-axis
    # For now, placeholder
    results['calm'] = []

    # Step 6: Extract metadata from trace image (badge, dwell)
    print(f"  Extracting metadata...")
    results['metadata'] = user_metadata or {}

    # Step 7: Interpolate all series to uniform 2.5s grid
    print(f"  Interpolating to 2.5s grid...")
    for band in bands:
        if results[band]:
            results[band] = interpolate_to_grid(results[band], dt=2.5)

    # Collect all times
    all_times = set()
    for band in bands:
        all_times.update([t for t, v in results[band]])
    results['t_s'] = sorted(all_times)

    return results

# ============================================================================
# XLSX OUTPUT
# ============================================================================

def append_to_xlsx(output_path, sessions_data):
    """
    Append session data to existing xlsx file (or create new one).
    Format: One sheet per session, columns as per schema.
    """

    # Load existing workbook if it exists
    if os.path.exists(output_path):
        wb = load_workbook(output_path)
        print(f"Appending to existing file: {output_path}")
    else:
        wb = Workbook()
        print(f"Creating new file: {output_path}")
        # Remove default sheet
        if 'Sheet' in wb.sheetnames:
            del wb['Sheet']

    # Add/update sheets for each session
    for session_id, data in sessions_data.items():
        print(f"  Writing sheet: {session_id}")

        if session_id in wb.sheetnames:
            ws = wb[session_id]
            ws.delete_rows(2, ws.max_row)  # Keep header, delete old data
        else:
            ws = wb.create_sheet(session_id)

        # Build DataFrame
        rows = []
        for t in data['t_s']:
            row = {
                'session_id': session_id,
                'source_eeg2': data['metadata'].get('eeg2_file', ''),
                'source_eeg1': data['metadata'].get('eeg1_file', ''),
                'source_trace': data['metadata'].get('trace_file', ''),
                't_s': t,
                'delta_dB': next((v for tv, v in data['delta'] if tv == t), None),
                'theta_dB': next((v for tv, v in data['theta'] if tv == t), None),
                'alpha_dB': next((v for tv, v in data['alpha'] if tv == t), None),
                'beta_dB': next((v for tv, v in data['beta'] if tv == t), None),
                'calm_relative': next((v for tv, v in data['calm'] if tv == t), None),
                'badge_pct': data['metadata'].get('badge_pct', ''),
                'has_calibration_phase': data['metadata'].get('has_calib', ''),
            }
            rows.append(row)

        df = pd.DataFrame(rows)

        # Write to sheet
        ws.append([df.columns.tolist()])
        for row in dataframe_to_rows(df, index=False, header=False):
            ws.append(row)

    wb.save(output_path)
    print(f"Saved: {output_path}")

# ============================================================================
# MAIN
# ============================================================================

if __name__ == '__main__':
    print("Automated Signal Extraction Pipeline")
    print("=" * 60)

    # TODO: Main workflow
    # 1. Scan EEG_Trace_Database for sessions 44-50
    # 2. For each session, prompt user for axis calibration
    # 3. Extract signals
    # 4. Append to xlsx

    print("\nThis script requires:")
    print("  - PIL (pillow)")
    print("  - numpy")
    print("  - opencv-python (cv2)")
    print("  - pytesseract (+ Tesseract OCR installed)")
    print("  - pandas")
    print("  - openpyxl")
    print("\nInstall with: pip install pillow numpy opencv-python pytesseract pandas openpyxl")
    print("\nNext steps:")
    print("  1. Install dependencies")
    print("  2. Manually calibrate axes for one session (provide pixel-to-value mappings)")
    print("  3. Run extraction")

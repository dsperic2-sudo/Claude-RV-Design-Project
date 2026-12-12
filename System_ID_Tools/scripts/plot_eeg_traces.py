#!/usr/bin/env python3
"""
Plot EEG traces from Excel file using the actual band colors.
"""

import sys
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).parent.parent))
from locked_colors import LOCKED_COLORS

# Read Excel file
xlsx_path = Path(__file__).parent.parent.parent / 'data' / 'SystemID_Signals_2026-07-30.xlsx'
wb = load_workbook(xlsx_path)

def plot_session(session_num):
    """Plot one session's EEG traces."""
    sheet_name = f'Session {session_num}'

    if sheet_name not in wb.sheetnames:
        print(f"ERROR: Sheet '{sheet_name}' not found")
        return

    ws = wb[sheet_name]

    # Read data from Excel
    t_data = []
    delta_data = []
    theta_data = []
    alpha_data = []
    beta_data = []
    gamma_data = []

    for row in range(2, ws.max_row + 1):
        t = ws.cell(row, 1).value
        delta = ws.cell(row, 2).value
        theta = ws.cell(row, 3).value
        alpha = ws.cell(row, 4).value
        beta = ws.cell(row, 5).value
        gamma = ws.cell(row, 6).value

        # Skip if any value is None/NaN
        if t is None or delta is None or theta is None or alpha is None or beta is None or gamma is None:
            continue

        t_data.append(t)
        delta_data.append(delta)
        theta_data.append(theta)
        alpha_data.append(alpha)
        beta_data.append(beta)
        gamma_data.append(gamma)

    if not t_data:
        print(f"ERROR: No data found in sheet '{sheet_name}'")
        return

    t_data = np.array(t_data)
    delta_data = np.array(delta_data)
    theta_data = np.array(theta_data)
    alpha_data = np.array(alpha_data)
    beta_data = np.array(beta_data)
    gamma_data = np.array(gamma_data)

    # Convert RGB colors to normalized (0-1) for matplotlib
    def rgb_to_normalized(rgb):
        return tuple(c / 255.0 for c in rgb)

    colors = {
        'delta': rgb_to_normalized(LOCKED_COLORS['delta']),
        'theta': rgb_to_normalized(LOCKED_COLORS['theta']),
        'alpha': rgb_to_normalized(LOCKED_COLORS['alpha']),
        'beta': rgb_to_normalized(LOCKED_COLORS['beta']),
        'gamma': rgb_to_normalized(LOCKED_COLORS['gamma']),
    }

    # Create figure
    fig, ax = plt.subplots(figsize=(14, 8))

    # Plot each band with its color
    ax.plot(t_data, gamma_data, color=colors['gamma'], linewidth=2, label='Gamma', alpha=0.9)
    ax.plot(t_data, beta_data, color=colors['beta'], linewidth=2, label='Beta', alpha=0.9)
    ax.plot(t_data, alpha_data, color=colors['alpha'], linewidth=2, label='Alpha', alpha=0.9)
    ax.plot(t_data, theta_data, color=colors['theta'], linewidth=2, label='Theta', alpha=0.9)
    ax.plot(t_data, delta_data, color=colors['delta'], linewidth=2, label='Delta', alpha=0.9)

    # Add vertical line at 60s (calibration/steady-state boundary)
    ax.axvline(x=60, color='gray', linestyle='--', linewidth=1, alpha=0.5, label='Calibration → Steady-state (60s)')

    # Labels and title
    ax.set_xlabel('Time (seconds)', fontsize=12, fontweight='bold')
    ax.set_ylabel('Power (dB)', fontsize=12, fontweight='bold')
    ax.set_title(f'Session 47 (Badge 90%): EEG Spectral Bands', fontsize=14, fontweight='bold')
    ax.grid(True, alpha=0.3)
    ax.legend(loc='upper right', fontsize=11)

    # Set x-axis limits
    ax.set_xlim(t_data.min(), t_data.max())

    # Save figure
    output_path = Path(__file__).parent.parent.parent / 'data' / f'Session_{session_num}_EEG_Plot.png'
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    print(f"Saved: {output_path}")

    # Also display
    plt.tight_layout()
    plt.show()

    # Print data summary
    print(f"\n{'='*60}")
    print(f"Session {session_num} EEG Data Summary")
    print(f"{'='*60}")
    print(f"Time range: {t_data.min():.1f}s to {t_data.max():.1f}s")
    print(f"\nBand power ranges (full session):")
    for band, data in [('Gamma', gamma_data), ('Beta', beta_data), ('Alpha', alpha_data),
                       ('Theta', theta_data), ('Delta', delta_data)]:
        rgb = LOCKED_COLORS[band.lower()]
        print(f"  {band:6s}: RGB{rgb} = {data.min():7.2f} to {data.max():7.2f} dB (mean={data.mean():7.2f})")

    # Calibration vs steady-state
    cal_mask = t_data < 60
    ss_mask = t_data >= 60

    print(f"\nCalibration Phase (0-60s):")
    for band, data in [('Gamma', gamma_data), ('Beta', beta_data), ('Alpha', alpha_data),
                       ('Theta', theta_data), ('Delta', delta_data)]:
        cal_data = data[cal_mask]
        if len(cal_data) > 0:
            print(f"  {band:6s}: {cal_data.min():7.2f} to {cal_data.max():7.2f} dB (mean={cal_data.mean():7.2f})")

    print(f"\nSteady-State Phase (60-150s):")
    for band, data in [('Gamma', gamma_data), ('Beta', beta_data), ('Alpha', alpha_data),
                       ('Theta', theta_data), ('Delta', delta_data)]:
        ss_data = data[ss_mask]
        if len(ss_data) > 0:
            print(f"  {band:6s}: {ss_data.min():7.2f} to {ss_data.max():7.2f} dB (mean={ss_data.mean():7.2f})")

if __name__ == '__main__':
    print("="*60)
    print("EEG TRACE PLOTTING FROM EXCEL FILE")
    print("="*60)
    print()

    plot_session(47)

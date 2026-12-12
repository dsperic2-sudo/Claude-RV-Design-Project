#!/usr/bin/env python3
"""Read and plot from the original 2026-07-28 Excel file (second chat)."""

from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt

# Original file from second chat
xlsx_path = Path(__file__).parent.parent.parent / 'SystemID_Signals_2026-07-28.xlsx'

# List available sheets
xls = pd.ExcelFile(xlsx_path)
print("Available sheets in original Excel file:")
print(xls.sheet_names)
print()

# Plot a session - use 41_97 as requested
available_sheets = [s for s in xls.sheet_names if s != 'README']
sheet_to_plot = '41_97'  # User requested this one
if sheet_to_plot in xls.sheet_names:
    pass  # Use the requested sheet
else:
    sheet_to_plot = available_sheets[0] if available_sheets else None

if sheet_to_plot:
    print(f"Plotting: {sheet_to_plot}")

    df = pd.read_excel(xlsx_path, sheet_name=sheet_to_plot)

    t = df['t_s'].values
    delta = df['delta_dB'].values
    theta = df['theta_dB'].values
    alpha = df['alpha_dB'].values
    beta = df['beta_dB'].values
    badge = df['badge_pct'].iloc[0]

    fig, ax = plt.subplots(figsize=(14, 8), facecolor='#2b2845')
    ax.set_facecolor('#2b2845')

    colors = {
        'delta': (0, 220/255, 1.0),
        'theta': (0, 200/255, 1.0),
        'alpha': (0, 100/255, 1.0),
        'beta': (180/255, 0, 180/255),
    }

    ax.plot(t, beta, color=colors['beta'], linewidth=2.5, label='Beta', alpha=0.9)
    ax.plot(t, alpha, color=colors['alpha'], linewidth=2.5, label='Alpha', alpha=0.9)
    ax.plot(t, theta, color=colors['theta'], linewidth=2.5, label='Theta', alpha=0.9)
    ax.plot(t, delta, color=colors['delta'], linewidth=2.5, label='Delta', alpha=0.9)

    ax.set_xlabel('Time (s)', fontsize=12, color='white')
    ax.set_ylabel('Power (dB)', fontsize=12, color='white')
    ax.set_title(f'{sheet_to_plot} (from 2026-07-28 file) - Badge: {badge}%', fontsize=14, color='white', fontweight='bold')

    ax.grid(True, alpha=0.3, color='white', linestyle='-', linewidth=0.5)
    ax.set_axisbelow(True)

    ax.tick_params(colors='white', labelsize=11)
    ax.spines['bottom'].set_color('white')
    ax.spines['left'].set_color('white')
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)

    ax.legend(loc='upper left', fontsize=11, facecolor='#2b2845', edgecolor='white', labelcolor='white')

    plt.tight_layout()
    output_file = Path(__file__).parent.parent / 'data' / f'{sheet_to_plot.replace(" ", "_")}_from_2026-07-28.png'
    plt.savefig(output_file, dpi=100, facecolor='#2b2845')
    print(f"\nPlot saved: {output_file}")
else:
    print("No session sheets found in Excel file")

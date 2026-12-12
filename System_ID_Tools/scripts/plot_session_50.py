#!/usr/bin/env python3
"""
Plot Session 50 specifically and compare to original EEG images.
"""

import sys
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# Read the Excel file
xlsx_path = Path(__file__).parent.parent.parent / 'data' / 'SystemID_Signals_Manually_Extracted_2026-07-30.xlsx'

# Read Session 50 data
df = pd.read_excel(xlsx_path, sheet_name='Session 50')

# Extract columns
t = df['t_s'].values
delta = df['delta_dB'].values
theta = df['theta_dB'].values
alpha = df['alpha_dB'].values
beta = df['beta_dB'].values
gamma = df['gamma_dB'].values
badge = df['badge_pct'].iloc[0]

# Create figure matching EEG app styling
fig, ax = plt.subplots(figsize=(14, 8), facecolor='#2b2845')
ax.set_facecolor('#2b2845')

# Define colors to match EEG app
colors = {
    'delta': (0, 220/255, 1.0),      # Bright cyan
    'theta': (0, 200/255, 1.0),      # Cyan
    'alpha': (0, 100/255, 1.0),      # Blue
    'beta': (180/255, 0, 180/255),   # Purple/magenta
    'gamma': (195/255, 190/255, 205/255),  # Light purple
}

# Plot each band
ax.plot(t, gamma, color=colors['gamma'], linewidth=2, label='Gamma', alpha=0.9)
ax.plot(t, beta, color=colors['beta'], linewidth=2, label='Beta', alpha=0.9)
ax.plot(t, alpha, color=colors['alpha'], linewidth=2, label='Alpha', alpha=0.9)
ax.plot(t, theta, color=colors['theta'], linewidth=2, label='Theta', alpha=0.9)
ax.plot(t, delta, color=colors['delta'], linewidth=2, label='Delta', alpha=0.9)

# Formatting
ax.set_xlabel('Time (s)', fontsize=12, color='white')
ax.set_ylabel('Power (dB)', fontsize=12, color='white')
ax.set_title(f'Session 50 (Badge: {badge}%)', fontsize=14, color='white', fontweight='bold')

# Grid
ax.grid(True, alpha=0.3, color='white', linestyle='-', linewidth=0.5)
ax.set_axisbelow(True)

# Styling
ax.tick_params(colors='white', labelsize=11)
ax.spines['bottom'].set_color('white')
ax.spines['left'].set_color('white')
ax.spines['top'].set_visible(False)
ax.spines['right'].set_visible(False)

# Legend
ax.legend(loc='upper left', fontsize=11, facecolor='#2b2845', edgecolor='white', labelcolor='white')

plt.tight_layout()
output_file = Path(__file__).parent.parent.parent / 'data' / f'sanity_check_50.png'
plt.savefig(output_file, dpi=100, facecolor='#2b2845')
print(f"Session 50 plot saved to: {output_file}")
print(f"\nSession 50 data summary:")
print(f"  Time range: {t.min():.1f}–{t.max():.1f}s")
print(f"  Delta (dB): {np.nanmin(delta):.2f} to {np.nanmax(delta):.2f}")
print(f"  Theta (dB): {np.nanmin(theta):.2f} to {np.nanmax(theta):.2f}")
print(f"  Alpha (dB): {np.nanmin(alpha):.2f} to {np.nanmax(alpha):.2f}")
print(f"  Beta (dB): {np.nanmin(beta):.2f} to {np.nanmax(beta):.2f}")
print(f"  Gamma (dB): {np.nanmin(gamma):.2f} to {np.nanmax(gamma):.2f}")

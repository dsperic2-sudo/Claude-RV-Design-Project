#!/usr/bin/env python3
"""Plot Session 44 from the ORIGINAL coarse-granularity Excel file."""

from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# Original coarse-granularity file
xlsx_path = Path(__file__).parent.parent / 'data' / 'SystemID_Signals_Manually_Extracted_2026-07-30.xlsx'
df = pd.read_excel(xlsx_path, sheet_name='Session 44')

t = df['t_s'].values
delta = df['delta_dB'].values
theta = df['theta_dB'].values
alpha = df['alpha_dB'].values
beta = df['beta_dB'].values
gamma = df['gamma_dB'].values
badge = df['badge_pct'].iloc[0]

fig, ax = plt.subplots(figsize=(14, 8), facecolor='#2b2845')
ax.set_facecolor('#2b2845')

colors = {
    'delta': (0, 220/255, 1.0),
    'theta': (0, 200/255, 1.0),
    'alpha': (0, 100/255, 1.0),
    'beta': (180/255, 0, 180/255),
    'gamma': (195/255, 190/255, 205/255),
}

ax.plot(t, gamma, color=colors['gamma'], linewidth=2.5, label='Gamma', alpha=0.9)
ax.plot(t, beta, color=colors['beta'], linewidth=2.5, label='Beta', alpha=0.9)
ax.plot(t, alpha, color=colors['alpha'], linewidth=2.5, label='Alpha', alpha=0.9)
ax.plot(t, theta, color=colors['theta'], linewidth=2.5, label='Theta', alpha=0.9)
ax.plot(t, delta, color=colors['delta'], linewidth=2.5, label='Delta', alpha=0.9)

ax.set_xlabel('Time (s)', fontsize=12, color='white')
ax.set_ylabel('Power (dB)', fontsize=12, color='white')
ax.set_title(f'Session 44 - ORIGINAL COARSE (14-15 anchor points) - Badge: {badge}%', fontsize=14, color='white', fontweight='bold')

ax.grid(True, alpha=0.3, color='white', linestyle='-', linewidth=0.5)
ax.set_axisbelow(True)

ax.tick_params(colors='white', labelsize=11)
ax.spines['bottom'].set_color('white')
ax.spines['left'].set_color('white')
ax.spines['top'].set_visible(False)
ax.spines['right'].set_visible(False)

ax.legend(loc='upper left', fontsize=11, facecolor='#2b2845', edgecolor='white', labelcolor='white')

plt.tight_layout()
output_file = Path(__file__).parent.parent / 'data' / f'session_44_original_coarse.png'
plt.savefig(output_file, dpi=100, facecolor='#2b2845')
print(f"Original coarse-granularity plot saved: {output_file}")
print(f"\nSession 44 - ORIGINAL (from first Excel file)")
print(f"  14 anchor points per band")
print(f"  Heavily smoothed/low-pass filtered")
print(f"  Missing all transient structure visible in EEG1/EEG2")

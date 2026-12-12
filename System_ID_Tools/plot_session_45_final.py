#!/usr/bin/env python3
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

# Load pixel-based color-tracked extraction (actual curve pixels, not manual reading)
data_path = "C:/Users/PC/eric/IH-SYNC/Claude_RV+Design_Project/System_ID_Tools/data/session_45_pixel_extracted_10hz.json"
with open(data_path) as f:
    data = json.load(f)

fig, ax = plt.subplots(figsize=(16, 9), facecolor='#2b2845')
ax.set_facecolor('#2b2845')

colors = {
    'delta': (46/255, 181/255, 169/255),   # measured legend color: teal/green
    'theta': (72/255, 206/255, 250/255),   # measured legend color: sky blue
    'alpha': (69/255, 131/255, 224/255),   # measured legend color: medium blue
    'beta':  (156/255, 108/255, 248/255),  # measured legend color: purple
}

# Create time array: 0 to 180 seconds at 10 Hz (1801 samples)
sampling_rate = 10  # Hz
duration = 180  # seconds
num_samples = int(duration * sampling_rate) + 1
times_seconds = np.linspace(0, duration, num_samples)

# Plot all bands
for band in ['beta', 'alpha', 'theta', 'delta']:
    values = []
    for t_sec in times_seconds:
        key = str(t_sec)
        if key in data[band]:
            values.append(data[band][key])
        else:
            values.append(np.nan)
    ax.plot(times_seconds, values, color=colors[band], linewidth=1.5,
            label=band.capitalize(), alpha=0.95)

from matplotlib.ticker import FuncFormatter

def seconds_to_mmss(seconds, pos):
    """Convert seconds to MM:SS format"""
    minutes = int(seconds // 60)
    secs = int(seconds % 60)
    return f'{minutes}:{secs:02d}'

ax.xaxis.set_major_formatter(FuncFormatter(seconds_to_mmss))

ax.set_xlabel('Time (MM:SS)', fontsize=14, color='white', fontweight='bold')
ax.set_ylabel('Power (dB)', fontsize=14, color='white', fontweight='bold')
ax.set_title('SESSION 45 - RIGOROUS A/D CONVERTER SAMPLING\n1-Second Anchor Points Interpolated to 10 Hz (0.1s intervals)',
             fontsize=15, color='#ffcc00', fontweight='bold', pad=20)

ax.grid(True, alpha=0.4, color='white', linestyle='-', linewidth=0.7)
ax.set_axisbelow(True)

ax.tick_params(colors='white', labelsize=12)
ax.spines['bottom'].set_color('white')
ax.spines['left'].set_color('white')
ax.spines['top'].set_visible(False)
ax.spines['right'].set_visible(False)

# Mark calibration, transition, and steady-state regions
ax.axvspan(0, 30, alpha=0.1, color='yellow', label='Calibration (0-30s)')
ax.axvspan(30, 60, alpha=0.1, color='green', label='Transition (30-60s)')
ax.axvspan(60, 120, alpha=0.08, color='cyan', label='Steady-state EEG1 (60-120s)')
ax.axvspan(120, 180, alpha=0.08, color='magenta', label='Steady-state EEG2 (120-180s)')

# Mark seam
ax.axvline(x=120, color='red', linestyle='--', linewidth=2.5, alpha=0.7, label='Seam at 2:00 (120s)')

ax.legend(loc='upper left', fontsize=11, facecolor='#2b2845', edgecolor='white',
          labelcolor='white', ncol=2, framealpha=0.9)

ax.set_xlim(0, 180)
ax.set_ylim(-1, 20)

plt.tight_layout()
plt.savefig('session_45_adc_final_curve.png', dpi=120, facecolor='#2b2845')
print("Saved: session_45_adc_final_curve.png")
plt.show()

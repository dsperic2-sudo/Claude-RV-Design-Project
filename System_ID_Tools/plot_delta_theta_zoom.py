#!/usr/bin/env python3
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

data_path = "C:/Users/PC/eric/IH-SYNC/Claude_RV+Design_Project/System_ID_Tools/data/session_45_pixel_extracted_0p5s.json"
with open(data_path) as f:
    data = json.load(f)

fig, ax = plt.subplots(figsize=(16, 8), facecolor='#2b2845')
ax.set_facecolor('#2b2845')

colors = {
    'delta': (46/255, 181/255, 169/255),
    'theta': (72/255, 206/255, 250/255),
}

for band in ['delta', 'theta']:
    times = sorted(float(t) for t in data[band].keys())
    values = [data[band][str(t)] for t in times]
    times = [t for t in times if t <= 60]
    values = values[:len(times)]
    ax.plot(times, values, color=colors[band], linewidth=2, marker='o', markersize=3, label=band.capitalize())

def mmss(x, pos):
    m = int(x // 60)
    s = int(x % 60)
    return f'{m}:{s:02d}'
ax.xaxis.set_major_formatter(FuncFormatter(mmss))
ax.set_xlim(0, 60)
ax.set_xlabel('Time (MM:SS)', color='white', fontsize=12, fontweight='bold')
ax.set_ylabel('Power (dB)', color='white', fontsize=12, fontweight='bold')
ax.set_title('ZOOM: Delta vs Theta, 0:00-1:00 (checking for identity confusion near 0:35)',
             color='#ffcc00', fontsize=14, fontweight='bold')
ax.grid(True, alpha=0.3, color='white')
ax.tick_params(colors='white')
ax.legend(facecolor='#2b2845', labelcolor='white', fontsize=12)
ax.axvline(x=35, color='red', linestyle='--', alpha=0.5)

plt.tight_layout()
plt.savefig('C:/Users/PC/eric/IH-SYNC/Claude_RV+Design_Project/System_ID_Tools/delta_theta_zoom.png', dpi=120, facecolor='#2b2845')
print("Saved")

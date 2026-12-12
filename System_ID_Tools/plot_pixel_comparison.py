#!/usr/bin/env python3
import json
import cv2
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

data_path = "C:/Users/PC/eric/IH-SYNC/Claude_RV+Design_Project/System_ID_Tools/data/session_45_pixel_extracted_10hz.json"
with open(data_path) as f:
    data = json.load(f)

eeg1 = cv2.cvtColor(cv2.imread("C:/Users/PC/eric/IH-SYNC/Claude_RV+Design_Project/EEG_Trace_Database/45_97_EEG1.jpg"), cv2.COLOR_BGR2RGB)
eeg2 = cv2.cvtColor(cv2.imread("C:/Users/PC/eric/IH-SYNC/Claude_RV+Design_Project/EEG_Trace_Database/45_97_EEG2.jpg"), cv2.COLOR_BGR2RGB)

fig = plt.figure(figsize=(18, 16), facecolor='#2b2845')

ax1 = plt.subplot(3, 1, 1)
ax1.imshow(eeg1)
ax1.set_title('SOURCE: 45_97_EEG1.jpg (0:00 - 2:14)', color='white', fontsize=14, fontweight='bold')
ax1.axis('off')

ax2 = plt.subplot(3, 1, 2)
ax2.imshow(eeg2)
ax2.set_title('SOURCE: 45_97_EEG2.jpg (0:46 - 3:00)', color='white', fontsize=14, fontweight='bold')
ax2.axis('off')

ax3 = plt.subplot(3, 1, 3)
ax3.set_facecolor('#2b2845')
colors = {
    'delta': (46/255, 181/255, 169/255),
    'theta': (72/255, 206/255, 250/255),
    'alpha': (69/255, 131/255, 224/255),
    'beta':  (156/255, 108/255, 248/255),
}
for band in ['beta', 'alpha', 'theta', 'delta']:
    times = sorted([float(t) for t in data[band].keys()])
    values = [data[band][str(t)] for t in times]
    ax3.plot(times, values, color=colors[band], linewidth=1.5, label=band.capitalize())

def mmss(x, pos):
    m = int(x // 60)
    s = int(x % 60)
    return f'{m}:{s:02d}'
ax3.xaxis.set_major_formatter(FuncFormatter(mmss))
ax3.set_xlim(0, 180)
ax3.set_ylim(-1, 20)
ax3.set_xlabel('Time (MM:SS)', color='white', fontsize=12, fontweight='bold')
ax3.set_ylabel('Power (dB)', color='white', fontsize=12, fontweight='bold')
ax3.set_title('PIXEL COLOR-TRACKED EXTRACTION (merged EEG1+EEG2, 0.5s samples)', color='#ffcc00', fontsize=14, fontweight='bold')
ax3.grid(True, alpha=0.3, color='white')
ax3.tick_params(colors='white')
ax3.legend(facecolor='#2b2845', labelcolor='white', loc='upper left')
ax3.axvline(x=120, color='red', linestyle='--', alpha=0.5)

plt.tight_layout()
plt.savefig('C:/Users/PC/eric/IH-SYNC/Claude_RV+Design_Project/System_ID_Tools/session_45_pixel_comparison.png', dpi=110, facecolor='#2b2845')
print("Saved comparison")

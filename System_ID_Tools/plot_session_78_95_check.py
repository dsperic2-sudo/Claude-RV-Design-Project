#!/usr/bin/env python3
"""QA comparison plot for session 78_95 (EEG1-only, no EEG2)."""
import json
import cv2
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

with open('data/session_78_95_pixel_extracted_0p5s.json') as f:
    bands = json.load(f)
with open('data/session_78_95_calm_relative_0p5s.json') as f:
    calm = json.load(f)

eeg_img = cv2.cvtColor(cv2.imread('../EEG_Trace_Database/SysID_DataSet/78_95_EEG1.jpg'), cv2.COLOR_BGR2RGB)
calm_img = cv2.cvtColor(cv2.imread('../EEG_Trace_Database/SysID_DataSet/78_95.jpg'), cv2.COLOR_BGR2RGB)

fig = plt.figure(figsize=(16, 18), facecolor='#2b2845')

ax1 = plt.subplot(3, 2, 1)
ax1.imshow(eeg_img)
ax1.set_title('SOURCE: 78_95_EEG1.jpg', color='white', fontsize=12, fontweight='bold')
ax1.axis('off')

ax2 = plt.subplot(3, 2, 2)
ax2.set_facecolor('#2b2845')
colors = {'delta': (46/255,181/255,169/255), 'theta': (72/255,206/255,250/255),
          'alpha': (69/255,131/255,224/255), 'beta': (156/255,108/255,248/255)}
for band in ['beta', 'alpha', 'theta', 'delta']:
    times = sorted(float(t) for t in bands[band].keys())
    values = [bands[band][str(t) if str(t) in bands[band] else str(round(t,1))] for t in times]
    ax2.plot(times, values, color=colors[band], label=band, linewidth=1.2)
ax2.set_title('EXTRACTED bands', color='white', fontsize=12, fontweight='bold')
ax2.legend(facecolor='#2b2845', labelcolor='white')
ax2.tick_params(colors='white')
ax2.set_xlim(0, 250)

ax3 = plt.subplot(3, 2, 3)
ax3.imshow(calm_img)
ax3.set_title('SOURCE: 78_95.jpg', color='white', fontsize=12, fontweight='bold')
ax3.axis('off')

ax4 = plt.subplot(3, 2, 4)
ax4.set_facecolor('#2b2845')
times = sorted(float(t) for t in calm.keys())
values = [calm[str(t) if str(t) in calm else str(round(t,1))] for t in times]
ax4.plot(times, values, color='white', linewidth=1.5)
ax4.axhline(0, color='gray', linestyle=':', linewidth=0.8)
ax4.set_title('EXTRACTED calm_relative', color='white', fontsize=12, fontweight='bold')
ax4.tick_params(colors='white')
ax4.set_xlim(0, 300)

ax5 = plt.subplot(3, 1, 3)
ax5.set_facecolor('#2b2845')
for band in ['beta', 'alpha', 'theta', 'delta']:
    times = sorted(float(t) for t in bands[band].keys())
    values = [bands[band][str(t)] for t in times]
    ax5.plot(times, values, color=colors[band], label=band, linewidth=1.0, alpha=0.8)
ax5b = ax5.twinx()
times_c = sorted(float(t) for t in calm.keys())
values_c = [calm[str(t)] for t in times_c]
ax5b.plot(times_c, values_c, color='white', linewidth=1.8, label='calm_relative')
ax5b.tick_params(colors='white')
ax5.set_title('Full-session overlay: bands (left axis) vs calm_relative (right axis, inverted)', color='white', fontsize=12, fontweight='bold')
ax5.legend(loc='upper left', facecolor='#2b2845', labelcolor='white')
ax5b.legend(loc='upper right', facecolor='#2b2845', labelcolor='white')
ax5.tick_params(colors='white')
ax5.set_xlim(0, 300)

plt.tight_layout()
plt.savefig('session_78_95_check.png', dpi=130, facecolor='#2b2845')
print('saved session_78_95_check.png')

#!/usr/bin/env python3
"""QA comparison plot for session 83_96 (EEG2-only, individual band screenshots)."""
import json
import cv2
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

with open('data/session_83_96_pixel_extracted_0p5s.json') as f:
    bands = json.load(f)
with open('data/session_83_96_calm_relative_0p5s.json') as f:
    calm = json.load(f)

colors = {'delta': (46/255,181/255,169/255), 'theta': (72/255,206/255,250/255),
          'alpha': (69/255,131/255,224/255), 'beta': (156/255,108/255,248/255)}

fig = plt.figure(figsize=(20, 22), facecolor='#2b2845')

for i, name in enumerate(['delta', 'theta', 'alpha', 'beta']):
    ax_img = plt.subplot(6, 2, 2*i+1)
    img = cv2.cvtColor(cv2.imread(f'../EEG_Trace_Database/SysID_DataSet/83_96_EEG2{name}.jpg'), cv2.COLOR_BGR2RGB)
    ax_img.imshow(img)
    ax_img.set_title(f'SOURCE: 83_96_EEG2{name}.jpg', color='white', fontsize=11, fontweight='bold')
    ax_img.axis('off')

    ax_plot = plt.subplot(6, 2, 2*i+2)
    ax_plot.set_facecolor('#2b2845')
    times = sorted(float(t) for t in bands[name].keys())
    values = [bands[name][str(t)] for t in times]
    ax_plot.plot(times, values, color=colors[name], linewidth=1.0)
    ax_plot.set_title(f'EXTRACTED {name}', color='white', fontsize=11, fontweight='bold')
    ax_plot.tick_params(colors='white')
    ax_plot.set_xlim(0, 909)

ax5 = plt.subplot(6, 2, 9)
img = cv2.cvtColor(cv2.imread('../EEG_Trace_Database/SysID_DataSet/83_96.jpg'), cv2.COLOR_BGR2RGB)
ax5.imshow(img)
ax5.set_title('SOURCE: 83_96.jpg (calm trace)', color='white', fontsize=11, fontweight='bold')
ax5.axis('off')

ax6 = plt.subplot(6, 2, 10)
ax6.set_facecolor('#2b2845')
times_c = sorted(float(t) for t in calm.keys())
values_c = [calm[str(t)] for t in times_c]
ax6.plot(times_c, values_c, color='white', linewidth=1.3)
ax6.axhline(0, color='gray', linestyle=':', linewidth=0.8)
ax6.set_title('EXTRACTED calm_relative', color='white', fontsize=11, fontweight='bold')
ax6.tick_params(colors='white')
ax6.set_xlim(0, 909)

ax7 = plt.subplot(6, 1, 6)
ax7.set_facecolor('#2b2845')
for name in ['beta', 'alpha', 'theta', 'delta']:
    times = sorted(float(t) for t in bands[name].keys())
    values = [bands[name][str(t)] for t in times]
    ax7.plot(times, values, color=colors[name], label=name, linewidth=0.9, alpha=0.85)
ax7b = ax7.twinx()
ax7b.plot(times_c, values_c, color='white', linewidth=1.6, label='calm_relative')
ax7b.tick_params(colors='white')
ax7.set_title('Full-session overlay: bands (left axis) vs calm_relative (right axis, NOT inverted)',
              color='white', fontsize=12, fontweight='bold')
ax7.legend(loc='upper left', facecolor='#2b2845', labelcolor='white')
ax7b.legend(loc='upper right', facecolor='#2b2845', labelcolor='white')
ax7.tick_params(colors='white')
ax7.set_xlim(0, 909)

plt.tight_layout()
plt.savefig('session_83_96_check.png', dpi=110, facecolor='#2b2845')
print('saved session_83_96_check.png')

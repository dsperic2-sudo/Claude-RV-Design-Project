#!/usr/bin/env python3
"""QA comparison plot for session 65_100 (EEG1-only, calm reused from calm-only tier)."""
import json
import cv2
import openpyxl
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

with open('data/session_65_100_pixel_extracted_0p5s.json') as f:
    bands = json.load(f)

wb = openpyxl.load_workbook('output/SystemID_Signals_PixelExtracted_2026-08-12.xlsx', read_only=True)
ws = wb['65_100']
rows = list(ws.iter_rows(values_only=True))
header = rows[0]
idx = {h: i for i, h in enumerate(header)}
calm_t, calm_v = [], []
for r in rows[1:]:
    if r[idx['calm_relative']] is not None:
        calm_t.append(r[idx['t_s']])
        calm_v.append(r[idx['calm_relative']])

colors = {'delta': (46/255,181/255,169/255), 'theta': (72/255,206/255,250/255),
          'alpha': (69/255,131/255,224/255), 'beta': (156/255,108/255,248/255)}

fig = plt.figure(figsize=(18, 14), facecolor='#2b2845')

ax1 = plt.subplot(3, 1, 1)
img = cv2.cvtColor(cv2.imread('../EEG_Trace_Database/SysID_DataSet/65_100_EEG1.jpg'), cv2.COLOR_BGR2RGB)
ax1.imshow(img)
ax1.set_title('SOURCE: 65_100_EEG1.jpg', color='white', fontsize=13, fontweight='bold')
ax1.axis('off')

ax2 = plt.subplot(3, 1, 2)
ax2.set_facecolor('#2b2845')
for band in ['beta', 'alpha', 'theta', 'delta']:
    times = sorted(float(t) for t in bands[band].keys())
    values = [bands[band][str(t)] for t in times]
    ax2.plot(times, values, color=colors[band], label=band, linewidth=1.0)
ax2.set_title('EXTRACTED bands', color='white', fontsize=13, fontweight='bold')
ax2.legend(facecolor='#2b2845', labelcolor='white')
ax2.tick_params(colors='white')
ax2.set_xlim(0, 600)

ax3 = plt.subplot(3, 1, 3)
ax3.set_facecolor('#2b2845')
for band in ['beta', 'alpha', 'theta', 'delta']:
    times = sorted(float(t) for t in bands[band].keys())
    values = [bands[band][str(t)] for t in times]
    ax3.plot(times, values, color=colors[band], label=band, linewidth=0.9, alpha=0.85)
ax3b = ax3.twinx()
ax3b.plot(calm_t, calm_v, color='white', linewidth=1.6, label='calm_relative (reused from calm-only tier)')
ax3b.tick_params(colors='white')
ax3.set_title('Full-session overlay: bands (left axis) vs calm_relative (right axis, NOT inverted)',
              color='white', fontsize=12, fontweight='bold')
ax3.legend(loc='upper left', facecolor='#2b2845', labelcolor='white')
ax3b.legend(loc='upper right', facecolor='#2b2845', labelcolor='white')
ax3.tick_params(colors='white')
ax3.set_xlim(0, 600)

plt.tight_layout()
plt.savefig('session_65_100_check.png', dpi=120, facecolor='#2b2845')
print('saved session_65_100_check.png')

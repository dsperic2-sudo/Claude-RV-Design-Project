import sys
sys.path.insert(0, '.')
import numpy as np
import pandas as pd
from PIL import Image
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from pixel_color_tracker import calibrate_image

EEG1 = '../EEG_Trace_Database/52_69_EEG1.jpg'
calib1 = calibrate_image(EEG1, [0, 30, 60, 90, 120], db_scale_top=18, db_scale_bottom=1, include_gamma=True)

df = pd.read_csv('data/session_52_69_full_table_0p5s.csv')

proposed = {
    1.0: 5.41, 1.5: 6.67, 2.0: 6.73, 2.5: 7.46,
    3.0: 8.08, 3.5: 8.84,
    5.5: 10.31, 6.0: 10.60, 6.5: 10.80, 7.0: 11.01, 7.5: 11.26, 8.0: 11.51,
}

img = np.array(Image.open(EEG1))
x0, x1 = calib1['plot_x_range']
y0, y1 = calib1['plot_y_range']
t_from_x = calib1['t_from_x']
db_from_y = calib1['db_from_y']
crop = img[y0:y1, x0:x1]
extent = [t_from_x(x0), t_from_x(x1), db_from_y(y1), db_from_y(y0)]

fig, ax = plt.subplots(figsize=(16, 9), facecolor='#1a1730')
ax.imshow(crop, extent=extent, aspect='auto')

sub = df[['t_s', 'alpha_dB']].dropna()
sub = sub[(sub.t_s >= 0) & (sub.t_s <= 9)]
ax.plot(sub.t_s, sub.alpha_dB, 'o--', color='red', linewidth=1.0, markersize=3, alpha=0.9, label='alpha (current CSV)')

ts = sorted(proposed.keys())
vs = [proposed[t] for t in ts]
ax.plot(ts, vs, 'o-', color='yellow', linewidth=1.8, markersize=5, alpha=0.95, label='alpha (proposed fix)')

ax.set_xlim(0, 9)
ax.set_ylim(2, 15)
ax.set_title('52_69 alpha: current CSV (red) vs proposed fix (yellow)', color='white')
ax.legend(loc='upper left', facecolor='#1a1730', labelcolor='white')
ax.tick_params(colors='white')
ax.grid(True, alpha=0.2)
plt.tight_layout()
plt.savefig('52_69_alpha_verify.png', dpi=110, facecolor='#1a1730')
print('saved 52_69_alpha_verify.png')

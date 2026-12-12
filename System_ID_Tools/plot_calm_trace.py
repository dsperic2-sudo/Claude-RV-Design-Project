#!/usr/bin/env python3
"""
Trace plotter: general-purpose comparison plot for a single-curve chart
(e.g. the "Mind"/calm-score trace) -- shows the source screenshot alongside
the pixel-extracted trace for visual validation, same pattern used for the
4-band Brainwave Powerbands charts.
"""
import json
import sys
import cv2
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter


def plot_trace_comparison(image_path, data_path, out_path, title, t_range=(0, 180)):
    with open(data_path) as f:
        data = json.load(f)

    img = cv2.cvtColor(cv2.imread(image_path), cv2.COLOR_BGR2RGB)

    fig = plt.figure(figsize=(14, 12), facecolor='#2b2845')

    ax1 = plt.subplot(2, 1, 1)
    ax1.imshow(img)
    ax1.set_title(f'SOURCE: {image_path.split("/")[-1]}', color='white', fontsize=14, fontweight='bold')
    ax1.axis('off')

    ax2 = plt.subplot(2, 1, 2)
    ax2.set_facecolor('#2b2845')
    times = sorted(float(t) for t in data.keys())
    values = [data[str(t)] for t in times]
    ax2.plot(times, values, color='white', linewidth=1.5)

    def mmss(x, pos):
        m = int(x // 60)
        s = int(x % 60)
        return f'{m}:{s:02d}'
    ax2.xaxis.set_major_formatter(FuncFormatter(mmss))
    ax2.set_xlim(*t_range)
    ax2.set_xlabel('Time (MM:SS)', color='white', fontsize=12, fontweight='bold')
    ax2.set_ylabel('calm_relative (-2..+2 scale)', color='white', fontsize=12, fontweight='bold')
    ax2.set_title(title, color='#ffcc00', fontsize=14, fontweight='bold')
    ax2.grid(True, alpha=0.3, color='white')
    ax2.tick_params(colors='white')
    ax2.axhline(y=0, color='#8a7fd6', linestyle='-', linewidth=1.2, alpha=0.8, label='0 = Neutral/Calm boundary')
    ax2.axhline(y=1, color='#c9c2ea', linestyle='--', linewidth=1.0, alpha=0.7, label='+1 = Active/Neutral boundary')
    ax2.axhspan(-2, 0, color='#4a3f8a', alpha=0.08)
    ax2.axhspan(0, 1, color='#8a7fd6', alpha=0.06)
    ax2.axhspan(1, 2, color='#c9c2ea', alpha=0.06)
    ax2.set_ylim(-2, 2)
    ax2.legend(facecolor='#2b2845', labelcolor='white', loc='upper right', fontsize=9)

    plt.tight_layout()
    plt.savefig(out_path, dpi=110, facecolor='#2b2845')
    print(f"Saved: {out_path}")


if __name__ == "__main__":
    plot_trace_comparison(
        image_path="C:/Users/PC/eric/IH-SYNC/Claude_RV+Design_Project/EEG_Trace_Database/45_97.jpg",
        data_path="C:/Users/PC/eric/IH-SYNC/Claude_RV+Design_Project/System_ID_Tools/data/session_45_calm_relative_0p5s.json",
        out_path="C:/Users/PC/eric/IH-SYNC/Claude_RV+Design_Project/System_ID_Tools/session_45_calm_trace_comparison.png",
        title="PIXEL-EXTRACTED CALM_RELATIVE TRACE -- Session 45 (-2..+2 scale, calibrated from Active/Neutral/Calm zone bar)",
    )

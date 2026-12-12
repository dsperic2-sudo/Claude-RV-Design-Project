#!/usr/bin/env python3
"""Reusable EEG comparison plotter for the SysID_DataSet batch."""
import json
import cv2
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter


def plot_eeg_comparison(eeg_early_path, eeg_late_path, data_path, out_path, session_id):
    with open(data_path) as f:
        data = json.load(f)

    eeg_early = cv2.cvtColor(cv2.imread(eeg_early_path), cv2.COLOR_BGR2RGB)
    eeg_late = cv2.cvtColor(cv2.imread(eeg_late_path), cv2.COLOR_BGR2RGB)

    fig = plt.figure(figsize=(18, 16), facecolor='#2b2845')

    ax1 = plt.subplot(3, 1, 1)
    ax1.imshow(eeg_early)
    ax1.set_title(f'SOURCE (early window): {eeg_early_path.split("/")[-1]}', color='white', fontsize=14, fontweight='bold')
    ax1.axis('off')

    ax2 = plt.subplot(3, 1, 2)
    ax2.imshow(eeg_late)
    ax2.set_title(f'SOURCE (late window): {eeg_late_path.split("/")[-1]}', color='white', fontsize=14, fontweight='bold')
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
    ax3.set_xlabel('Time (MM:SS)', color='white', fontsize=12, fontweight='bold')
    ax3.set_ylabel('Power (dB)', color='white', fontsize=12, fontweight='bold')
    ax3.set_title(f'PIXEL COLOR-TRACKED EXTRACTION (session {session_id}, merged, 0.5s samples)', color='#ffcc00', fontsize=14, fontweight='bold')
    ax3.grid(True, alpha=0.3, color='white')
    ax3.tick_params(colors='white')
    ax3.legend(facecolor='#2b2845', labelcolor='white', loc='upper left')

    plt.tight_layout()
    plt.savefig(out_path, dpi=110, facecolor='#2b2845')
    print(f"Saved: {out_path}")


if __name__ == "__main__":
    DB_DIR = "C:/Users/PC/eric/IH-SYNC/Claude_RV+Design_Project/EEG_Trace_Database/SysID_DataSet"
    plot_eeg_comparison(
        eeg_early_path=f"{DB_DIR}/34_100_EEG_2.jpg",
        eeg_late_path=f"{DB_DIR}/34_100_EEG1.jpg",
        data_path="C:/Users/PC/eric/IH-SYNC/Claude_RV+Design_Project/System_ID_Tools/data/session_34_100_pixel_extracted_10hz.json",
        out_path="C:/Users/PC/eric/IH-SYNC/Claude_RV+Design_Project/System_ID_Tools/session_34_100_pixel_comparison.png",
        session_id="34_100",
    )

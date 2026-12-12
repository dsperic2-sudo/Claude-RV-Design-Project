#!/usr/bin/env python3
from pixel_extract_pipeline import run_extraction

DB_DIR = "C:/Users/PC/eric/IH-SYNC/Claude_RV+Design_Project/EEG_Trace_Database/SysID_DataSet"

run_extraction(
    eeg1_path=f"{DB_DIR}/34_100_EEG_2.jpg",   # early window: 0:00-2:00
    eeg2_path=f"{DB_DIR}/34_100_EEG1.jpg",    # late window: 1:00-3:00
    eeg1_ticks=[0, 30, 60, 90, 120],
    eeg2_ticks=[60, 90, 120, 150, 180],
    db_scale_top=23,
    db_scale_bottom=1,
    samples_out_path="C:/Users/PC/eric/IH-SYNC/Claude_RV+Design_Project/System_ID_Tools/data/session_34_100_pixel_extracted_0p5s.json",
    tenhz_out_path="C:/Users/PC/eric/IH-SYNC/Claude_RV+Design_Project/System_ID_Tools/data/session_34_100_pixel_extracted_10hz.json",
)

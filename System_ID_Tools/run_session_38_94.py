#!/usr/bin/env python3
from pixel_extract_pipeline import run_extraction

DB_DIR = "C:/Users/PC/eric/IH-SYNC/Claude_RV+Design_Project/EEG_Trace_Database/SysID_DataSet"

run_extraction(
    eeg1_path=f"{DB_DIR}/38_94_EEG1.jpg",
    eeg2_path=f"{DB_DIR}/38_94_EEG2.jpg",
    eeg1_ticks=[0, 30, 60, 90, 120],
    eeg2_ticks=[60, 90, 120, 150, 180],
    db_scale_top=21,
    db_scale_bottom=-2,
    samples_out_path="C:/Users/PC/eric/IH-SYNC/Claude_RV+Design_Project/System_ID_Tools/data/session_38_94_pixel_extracted_0p5s.json",
    tenhz_out_path="C:/Users/PC/eric/IH-SYNC/Claude_RV+Design_Project/System_ID_Tools/data/session_38_94_pixel_extracted_10hz.json",
)

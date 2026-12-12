"""
Session metadata registry (legacy format from first chat).

Maps session IDs to trace and EEG file paths, badges, and notes.
Kept for reference; new pipeline uses inline dicts in build_full_signal_file.py.
"""

SESSIONS = [
    dict(sid="S01_Fig26",      trace="Fig26.png", eeg=["Fig27.png"], badge=100, note="Mar02 7min (first upload)"),
    dict(sid="S02_Fig28",      trace="Fig28.png", eeg=["Fig29.png"], badge=99,  note="Mar01-ish 7min"),
    dict(sid="S03_44_std",     trace="44.jpg", eeg=["44_EEG.jpg"], badge=44, note="Jul26 11:29am (standalone)"),
    dict(sid="S04_Hockey",     trace="1_Hockey.jpg", eeg=["2_Hockey_EEG.jpg"], badge=100, note="Jul06"),
    dict(sid="S05_Ignition",   trace="3_Ignitition.jpg", eeg=["4_Ignition_EEG.jpg"], badge=94, note="Jun30"),
    dict(sid="S06_Dolphin",    trace="5_Dolphin__2_.jpg", eeg=["6_Dolphin_EEG.jpg"], badge=97, note="Jul04"),
    dict(sid="S07_62",         trace="7_62.jpg", eeg=["8_62_EEG.jpg"], badge=62, note="Jul25"),
    dict(sid="S08_100b",       trace="9_100.jpg", eeg=["10_100_EEG.jpg"], badge=100, note="Jul25"),
    dict(sid="S09_90a",        trace="11_90.jpg", eeg=["12_90_EEG.jpg"], badge=90, note="Jul25 12:39pm"),
    dict(sid="S10_97a",        trace="13_97.jpg", eeg=["14_97_EEG.jpg"], badge=97, note="Jul25 1:17pm"),
    dict(sid="S11_94a",        trace="15_94.jpg", eeg=["16_94_EEG.jpg"], badge=94, note="Jul25 1:26pm"),
    dict(sid="S12_44dup",      trace="17_44.jpg", eeg=["18_44_EEG.jpg"], badge=44, note="Jul26 11:29am DUPLICATE of S03"),
    dict(sid="S13_81",         trace="19_81.jpg", eeg=["20_81_EEG.jpg"], badge=81, note="Jul26 11:39am"),
    dict(sid="S14_97b",        trace="21_97.jpg", eeg=["22_97_EEG.jpg"], badge=97, note="Jul26 11:47am"),
    dict(sid="S15_85a",        trace="23_85.jpg", eeg=["24_85_EEG.jpg","24_85_EEG_2.jpg"], badge=85, note="Jul26 12:01pm"),
    dict(sid="S16_85b",        trace="25_85.jpg", eeg=["26_85_EEG.jpg"], badge=85, note="Jul26 12:10pm"),
    dict(sid="S17_97c",        trace="27_97.jpg", eeg=["28_97_EEG.jpg","28_97_EEG_2.jpg"], badge=97, note="Jul26 5:19pm"),
    dict(sid="S18_97d",        trace="29_97.jpg", eeg=["30_97_EEG.jpg"], badge=97, note="Jul26 5:28pm"),
    dict(sid="S19_94b",        trace="31_94.jpg", eeg=["32_94_EEG.jpg"], badge=94, note="Jul26 5:36pm"),
    dict(sid="S20_100c",       trace="33_100.jpg", eeg=["34_100_EEG.jpg","34_100_EEG_2.jpg"], badge=100, note="Jul27 10:18am ANOMALY SESSION"),
    dict(sid="S21_79a",        trace="35_79.jpg", eeg=["36_79_EEG.jpg"], badge=79, note="Jul27 10:31am"),
    dict(sid="S22_Mar2_98",    trace="1_Mar2_98_7min.jpg", eeg=["2_Mar2_98_7min_EEG.jpg"], badge=98, note="Mar02 7min"),
    dict(sid="S23_Mar1_95",    trace="58_Mar1_95_7min.jpg", eeg=["59_Mar1_95_7min_EEG.jpg"], badge=95, note="Mar01 7min"),
    dict(sid="S24_45",         trace="45.jpg", eeg=[], badge=45, note="Dec01-2025 5min, NO EEG"),
    dict(sid="S25_50",         trace="50.jpg", eeg=[], badge=50, note="Nov26-2025 5min, NO EEG"),
    dict(sid="S26_58",         trace="58_2.jpg", eeg=[], badge=58, note="Nov29-2025 5min, NO EEG"),
    dict(sid="S27_94_15min",   trace="94_15min_Ignition_Trace.jpg", eeg=["94_15min_IgnitSpectral.jpg"], badge=94, note="May29 15min"),
    dict(sid="S28_Dec16_93",   trace="1_Dec16_93_4min_green.jpg", eeg=["2_Dec16_93_4min_Green_EEG.jpg"], badge=93, note="Dec16-2025 4min"),
    dict(sid="S29_Dec17_100",  trace="3_Dec17_100_4min_green_trace.jpg", eeg=["4_Dec17_100_4min_Green_EEG.jpg"], badge=100, note="Dec17-2025 4min"),
    dict(sid="S30_Dec18_97",   trace="5_Dec18_97_4min.jpg", eeg=["6_Dec18_97_4min_EEG.jpg"], badge=97, note="Dec18-2025 4min"),
    dict(sid="S31_Jan5_93",    trace=None, eeg=["8_Jan5_93_4min_EEG.jpg"], badge=93, note="Jan05 4min, EEG ONLY no trace"),
    dict(sid="S32_Jan6_94",    trace="9_Jan6_94_4min.jpg", eeg=["10_Jan6_94_4min.jpg"], badge=94, note="Jan06 4min (EEG file lacks _EEG suffix, confirmed via OCR)"),
    dict(sid="S33_Jan8_95",    trace="11_Jan8_95_4min.jpg", eeg=["12_Jan8_95_4min_EEG.jpg"], badge=95, note="Jan08 4min"),
    dict(sid="S34_Jan12_90",   trace="14_Jan12_90_5min.jpg", eeg=["15_Jan12_94_4min_EEG.jpg"], badge=90, note="Jan12 5min"),
    dict(sid="S35_Jan14_92",   trace="16_Jan14_92_5min.jpg", eeg=["17_Jan14_92_5min_EEG.jpg"], badge=92, note="Jan14 5min"),
    dict(sid="S36_Jan25_98",   trace="18_Jan25_98_5min.jpg", eeg=["19_Jan25_98_5min_EEG.jpg"], badge=98, note="Jan25 5min"),
    dict(sid="S37_Jan29_98",   trace="20_Jan29_98_5min.jpg", eeg=["21_Jan29_98_5min_EEG.jpg"], badge=98, note="Jan29 5min"),
    dict(sid="S38_Feb11_90",   trace="22_Feb11_90_5min.jpg", eeg=["23_Feb11_90_5min_EEG.jpg"], badge=90, note="Feb11 5min (midday)"),
    dict(sid="S39_Feb11_79",   trace="24_Feb11_79_5min.jpg", eeg=["25_Feb11_79_5min_EEG.jpg"], badge=79, note="Feb11 5min (evening)"),
]

if __name__ == "__main__":
    print(len(SESSIONS), "sessions in manifest")

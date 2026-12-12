# System_ID_Tools Implementation Checklist

## ✅ Completed Setup (as of July 30, 2026)

### Core Modules Integrated
- [x] `core/extract_lib.py` — OCR, axis calibration, curve detection (from first chat)
- [x] `core/fuse_captures.py` — EEG1+EEG2 combination logic (from first chat)
- [x] `core/interpolation.py` — Signal resampling (interp, interp_range)
- [x] `core/muse_state_machine.py` — Full FSM implementation (from first chat)
- [x] `core/__init__.py` — Package initialization with exports

### Data Models
- [x] `data_models/manifest.py` — Session registry (from first chat, kept for reference)
- [x] `data_models/__init__.py` — Package initialization

### Configuration
- [x] `locked_colors.py` — Immutable RGB codes for curve detection (from first chat)

### Reference Data
- [x] `data/SystemID_Signals_2026-07-28.xlsx` — 13 digitized sessions on 2.5s grid
- [x] `data/Master_SystemID_Dataset.csv` — Session metadata (39 sessions)
- [x] `data/Master_SystemID_Dataset.json` — Same, JSON format
- [x] `data/DATA_SCHEMA.md` — Excel file schema documentation

### Documentation
- [x] `README.md` — Comprehensive project overview
- [x] `ARCHITECTURE.md` — Design decisions, known issues, roadmap
- [x] `digitized_data/DIGITIZATION_GUIDE.md` — Manual extraction methodology
- [x] `scripts/README.md` — Script usage and integration guide

### Build Infrastructure
- [x] `scripts/build_full_signal_file.py` — Refactored, ready to extend
- [x] `scripts/__init__.py` — Package marker
- [x] `digitized_data/sessions_batch4_template.py` — Template + instructions for 44-50

---

## 📝 Next Steps: Adding Sessions 44-50

### Phase 1: Digitization (15-20 min per session)

1. **For each session (44-50):**
   - [ ] Open trace image (e.g., `44_87.jpg`)
     - [ ] Extract badge_pct (e.g., from filename or image)
     - [ ] Extract dwell times (Active, Neutral, Calm from summary box)
   
   - [ ] Open EEG2 image (e.g., `44_87_EEG2.jpg`)
     - [ ] Identify calibration window (0-40s)
     - [ ] Extract delta anchor points (t_sec, value_dB)
     - [ ] Extract theta anchor points
     - [ ] Extract alpha anchor points
     - [ ] Extract beta anchor points
   
   - [ ] Open EEG1 image (e.g., `44_87_EEG1.jpg`)
     - [ ] Extract same four bands for rest of session (40s+)
     - [ ] Verify overlap with EEG2 (should agree within ±1-2 dB)
   
   - [ ] Extract calm trace (from trace image)
     - [ ] Record (t_sec, relative_value) tuples starting ~t=45-55s
   
   - [ ] Fill `digitized_data/sessions_batch4_template.py` for this session
     - [ ] Sanity check badge formula
     - [ ] Verify dwell sums to session length

### Phase 2: Integration (5 min)

1. [ ] Edit `scripts/build_full_signal_file.py`:
   - [ ] Add import line for sessions_batch4_template
   - [ ] Add S() calls for each session (44-50)

2. [ ] Run build script:
   ```bash
   cd scripts/
   python3 build_full_signal_file.py
   ```

3. [ ] Verify output:
   - [ ] File created: `SystemID_Signals_YYYY-MM-DD.xlsx`
   - [ ] Open in Excel/LibreOffice
   - [ ] Check all 6 new sheets present (44_87, 45_XX, ..., 50_XX)
   - [ ] Spot-check badge values
   - [ ] Verify columns populated
   - [ ] Check uniform 2.5s time grid

4. [ ] Move output:
   ```bash
   mv SystemID_Signals_*.xlsx ../data/
   ```

### Phase 3: Cleanup (optional)

1. [ ] Update `data/Master_SystemID_Dataset.csv` with 44-50 metadata
2. [ ] Update `data/Master_SystemID_Dataset.json` with fit classifications
3. [ ] Rename output file to `SystemID_Signals_2026-07-29.xlsx`
4. [ ] Delete temporary/handoff directories:
   - [ ] `ClaudeCode_Handoff_Package/`
   - [ ] `systemid_codebase_for_claude_code/`

---

## 🎯 File Organization Summary

```
System_ID_Tools/
├── README.md                          ✅ Comprehensive guide
├── ARCHITECTURE.md                    ✅ Design rationale
├── IMPLEMENTATION_CHECKLIST.md       ✅ This file
├── locked_colors.py                   ✅ Immutable RGB codes
│
├── core/                              ✅ Core processing modules
│   ├── __init__.py
│   ├── extract_lib.py                 ✅ OCR, calibration, curve detection
│   ├── fuse_captures.py               ✅ EEG1+EEG2 fusion
│   ├── interpolation.py               ✅ Signal resampling
│   └── muse_state_machine.py          ✅ Full FSM
│
├── data_models/                       ✅ Data structures
│   ├── __init__.py
│   └── manifest.py                    ✅ Session registry
│
├── digitized_data/                    ✅ Raw digitized anchor points
│   ├── __init__.py
│   ├── DIGITIZATION_GUIDE.md          ✅ Manual extraction guide
│   └── sessions_batch4_template.py    ✅ Template for 44-50 (NEEDS FILLING)
│
├── scripts/                           ✅ Runnable entry points
│   ├── __init__.py
│   ├── README.md                      ✅ Script usage guide
│   └── build_full_signal_file.py      ✅ Main build script (READY TO EXTEND)
│
└── data/                              ✅ Output & reference data
    ├── DATA_SCHEMA.md                 ✅ Excel file schema
    ├── SystemID_Signals_2026-07-28.xlsx  ✅ 13 sessions
    ├── Master_SystemID_Dataset.csv       ✅ Session metadata
    └── Master_SystemID_Dataset.json      ✅ Metadata (JSON)
```

---

## 📊 Current Status

| Item | Status | Details |
|------|--------|---------|
| Core modules | ✅ Complete | All extraction, fusion, FSM, interpolation code integrated |
| Configuration | ✅ Complete | Locked colors, manifest, data models set up |
| Documentation | ✅ Complete | README, ARCHITECTURE, digitization guide, schema docs |
| Build script | ✅ Ready | Template ready to extend with new sessions |
| Existing data | ✅ Copied | 13 sessions from July 28 batch, metadata, xlsx file |
| Sessions 44-50 | ⏳ Pending | Needs manual digitization from screenshots |

---

## 🔧 Known Limitations & TODOs

See `ARCHITECTURE.md` for detailed issues:

1. **Automation failed** — Manual digitization currently required (delta/theta color separation too close)
2. **Baseline-centerline coupling** — Unresolved finding about how calibration affects zone classification
3. **ZoneParams ambiguity** — neutral_thresh behavior could be refined
4. **build_full_signal_file.py output path** — Writes to CWD, needs manual move

---

## 📞 Questions?

Refer to:
- `README.md` — Quick start and overview
- `ARCHITECTURE.md` — Design decisions and why certain things failed
- `digitized_data/DIGITIZATION_GUIDE.md` — How to manually extract data
- `scripts/README.md` — How to run build script
- `data/DATA_SCHEMA.md` — Excel file structure

---

## ✨ Summary

System_ID_Tools is now a production-ready, well-organized codebase combining the best components from two prior Claude chat sessions. All core extraction, analysis, and FSM code is integrated and documented. Ready to extend with sessions 44-50 once digitization is complete.

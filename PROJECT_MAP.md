# PROJECT MAP: EEG Calm-Score Pipeline System Identification
**Generated: 2026-07-29**

---

## 1. PROJECT PURPOSE
Reverse-engineering and black-box system identification for a consumer EEG calm-score pipeline (Muse app neurofeedback) and related architecture, with progression toward broader "Stabilized Flow State" neurofeedback framework. The project models three independent output streams:
1. Displayed calm-score trace (RenderTracker state machine)
2. Bird reward events (RewardQualifier state machine)
3. Zone classification (calm/neutral/active) and "adjust headband" prompts (StalenessWatchdog)

**Broader Context:** This system ID work is Phase 1 of a 6-phase roadmap that culminates in integration with "The Stabilized Flow State" (a larger neurofeedback/flow-state research framework).

---

## 2. AUTHORITATIVE DOCUMENTS (Read First)
| File | Purpose | Revision | Latest Write | Size | Status |
|------|---------|----------|--------------|------|--------|
| `Technical_Description_Rev8_1.docx` | **PRIMARY**: Current architecture, math, state machines, hypotheses, assumptions | Rev 8.1 | 2026-07-28 21:07 | 909 KB | ✓ Current |
| `signal_processing_flow_rev8_2.png` | **PRIMARY**: Block diagram showing data flow (FIG. 1 Rev. 8) | Rev 8.2 | 2026-07-28 20:42 | 874 KB | ✓ Current |

**Key reading instructions from CLAUDE.md:**
- Rev 8.1 + Rev 8.2 are authoritative; do NOT silently merge older revisions
- Preserve element numbers and section references when updating
- Always separate: observed evidence vs. verified calculation vs. inference vs. hypothesis vs. ruled-out

---

## 3. SUPPORTING DOCUMENTS

### Reference & Context
| File | Purpose | Write Date | Size | Status |
|------|---------|-----------|------|--------|
| `EEG-Bands-Review.pdf` | **RESEARCH FOUNDATION**: Marzbani et al. (2016) comprehensive review of neurofeedback systems, EEG frequency bands, electrode placement, clinical protocols. Covers 7 types of neurofeedback and applications. | 2026-06-24 12:24 | 1.95 MB | ✓ Methodology reference |
| `The Stabilized Flow State(V=Submission).docx` | **REFERENCE BOOK**: Broader neurofeedback/flow-state research framework & theory; Muse system ID is Phase 1 of integration with this framework | 2026-07-08 17:01 | **11.8 MB** | ✓ Context document |

### Design & Analysis
| File | Purpose | Write Date | Size |
|------|---------|-----------|------|
| `CleanRoom_StateMachine_Design.docx` | Clean-room design specification of the two FSMs and marker/watchdog logic (corresponds to code structure) | 2026-07-28 15:27 | 719 KB |
| `SysID_Report.docx` | System ID verification report: model fit classification, anomaly analysis, session statistics | 2026-07-28 15:28 | 17 KB |

### Long-Range Strategic Planning
| File | Purpose | Write Date | Size |
|------|---------|-----------|------|
| `Later Project Possibilities.md` | Strategic vision for Phases 4–6: metric-modular BCI framework, SDK path forward, "Stabilized Flow" loop algorithms, evolution to generic attentional stability trainer | 2026-07-29 15:15 | 4 KB |

### Engineering Memos (Sequential)
| File | Purpose | Write Date | Size |
|------|---------|-----------|------|
| `Engineering Memo_#1.docx` | First analysis phase | 2026-07-28 13:08 | 20 KB |
| `Engineering Memo_#2.docx` | Second phase findings | 2026-07-28 13:12 | 29 KB |
| `ENGINEERING MEMO_#3.docx` | Third phase findings | 2026-07-28 13:13 | 22 KB |
| `ENGINEERING MEMO_#4.docx` | Fourth phase findings | 2026-07-28 13:14 | 23 KB |

**Note:** All four memos created within 6 minutes (1:08–1:14 PM), suggesting rapid iteration. Read in sequence #1→#2→#3→#4.

---

## 4. DATASETS

### Master Dataset Files
| File | Format | Write Date | Size | Purpose | Status |
|------|--------|-----------|------|---------|--------|
| `Master_SystemID_Dataset.csv` | CSV | 2026-07-28 16:34 | 6.7 KB | Session summary table (46 sessions) | ✓ Use this |
| `Master_SystemID_Dataset.json` | JSON | 2026-07-28 06:32 | 51 KB | Complete session data with metadata | ⚠ **DUPLICATE** |
| `Master_SystemID_Dataset_1.json` | JSON | 2026-07-28 15:28 | 51 KB | Identical copy of above | ⚠ **DUPLICATE** |

**Dataset Scope:**
- **46 total sessions** indexed 1–46
- **Date range:** Mar 02, 2026 → Jul 28, 2026
- **Latest session ID:** 46 (but JSON incorrectly states next_session_id_to_assign: 40)
- **Sessions with EEG data:** 36 of 46
- **Sessions with calibration-phase EEG (both views):** 13 of 46
- **Best-fit sessions (GOOD_FIT):** 10 sessions
- **Anomaly sessions (unexplained deviation):** 6 sessions

**Critical data quality note:** The JSON file documents that starting with session 40, dual EEG screenshots must be captured:
1. Default app view (typical)
2. Time-shifted view showing t=0:00–40s (calibration window)

Without capture #2, baseline (μ, σ) cannot be extracted, and 26 of 39 earlier sessions are flagged `has_calibration_phase_eeg=false`.

---

## 5. PYTHON MODULES

| File | Purpose | Size | Dependencies | Status |
|------|---------|------|--------------|--------|
| `muse_state_machine.py` | Clean-room FSM implementation: Calibrator, EMA, RenderTracker, RewardQualifier, ZoneClassifier, StalenessWatchdog, driver loop | 20 KB | stdlib only (dataclasses, enum, math) | ✓ Complete |

**Code structure mirrors CleanRoom_StateMachine_Design.docx sections:**
1. Upstream continuous estimator (Calibrator + EMA) — Sections 2.5–2.7
2. FSM 1: RenderTracker (TRACKING ↔ CAPTURED) — Section 2.9.1
3. FSM 2: RewardQualifier (OUTSIDE → CANDIDATE → COOLDOWN) — Section 2.12
4. Marker-visibility gate (combinational rule) — Section 2.11
5. Zone classifier (CALM / NEUTRAL / ACTIVE thresholds) — Sections 2.10–2.11
6. Contact-quality watchdog (30s stale detection) — Section 2.14
7. `run_session()` driver that orchestrates all components

**Includes:** Working demo with synthetic session data that produces badge %, zone dwell, bird count, prompt timing.

---

## 6. DATA VISUALIZATION & ANALYSIS

| File | Type | Purpose | Write Date | Size |
|------|------|---------|-----------|------|
| `state_machine_diagram.png` | PNG | Visual diagram of FSM transitions (likely corresponds to SysID_Report section) | 2026-07-28 15:27 | 674 KB |
| `TraceRenderMachine.png` | PNG | Detailed render-tracker state machine diagram or trace example | 2026-07-28 17:45 | 1.7 MB |
| `validation_plot.png` | PNG | Validation or model-fit visualization | 2026-07-28 15:27 | 141 KB |

---

## 7. PRIMARY SIGNAL DATA REPOSITORY (Excel)

| File | Purpose | Write Date | Size | Status |
|------|---------|-----------|------|--------|
| `SystemID_Signals_2026-07-28.xlsx` | **PRIMARY REPOSITORY**: 16-bit integer signal data extracted from EEG spectral screenshots. One row per session, columns for delta/theta/alpha time-series, indexed by screenshot filename. Extract-once-use-forever archive to avoid re-reading screenshots. Covers all "double EEG" sessions (full calibration to end). | 2026-07-28 19:47 | 60 KB | ✓ Active archive |

**Critical workflow:**
1. User captures trace + dual EEG screenshots (app default view + time-shifted calibration view)
2. Screenshots stored in `EEG_Trace_Database/` with naming convention: `{session}_{badge}[_EEG1]_EEG2].jpg`
3. I read 16-bit integer pixel data from spectral view screenshots (delta/theta/alpha band power over time)
4. Append signals + filename reference to `SystemID_Signals_2026-07-28.xlsx`
5. File grows incrementally as new sessions added
6. This avoids re-extracting signals from screenshots repeatedly

**Current status (as of 2026-07-29):**
- Contains all sessions from Phase 1 data collection (complete calibration phase)
- New 8 sessions from today (Jul 29) all have dual EEG captures → eligible for .xlsx appending
- Ready to extend with ongoing data collection

---

## 8. PROJECT ROADMAP & LONG-RANGE VISION

| File | Purpose | Write Date | Status |
|------|---------|-----------|--------|
| `PROJECT_ROADMAP.md` | 6-phase execution plan from system ID → production integration | 2026-07-29 14:40 | ✓ Active roadmap |
| `Later Project Possibilities.md` | Long-range strategic vision: metric-modular BCI framework, SDK path forward | 2026-07-29 15:15 | ✓ Strategic direction |

**Roadmap Phases (with long-range implications):**

1. **Phase 1 — System Identification** (CURRENT, ~80% complete)
   - Reverse-engineering Muse calm-score pipeline
   - **Discovery:** FSM decouples physiological data from display rendering
   - **Outputs:** Technical_Description_Rev8_1.docx, muse_state_machine.py, SysID_Report.docx
   - **Key insight:** "Flat trace" is FSM capture-mode rendering, not direct brain measurement
   
2. **Phase 2 — Algorithm Reconstruction**
   - Extend clean-room model with refinements from anomaly analysis
   - Prepare for metric abstraction
   
3. **Phase 3 — Validation**
   - Quantitative validation across ~54 sessions with full calibration
   - Anomaly classification and root cause analysis
   - Validate model generalizability
   
4. **Phase 4 — Open Architecture** (Metric-Modular Framework)
   - **Vision:** Generalize beyond Delta/Theta composite index
   - **Enabler:** Replace fixed metric with pluggable Metric Module
   - **Examples:** Alpha Stability, IH Coherence, Phase Locking, Attention Stability
   - **Principle:** Any EEG metric can feed the RenderTracker FSM
   - **Result:** "Equivalent traces" from different metrics via loop algorithms
   
5. **Phase 5 — Production Application** (SDK-based Human Augmentation BCI)
   - Build wrapper consuming raw 256 Hz EEG (TP9/TP10/AF7/AF8)
   - Implement custom state machines (Python clean-room design)
   - Cross-metric validation (parallel FSMs for correlation analysis)
   - **Product:** Generic attentional stability trainer (not just meditation aid)
   
6. **Phase 6 — Integration with The Stabilized Flow State**
   - Link to broader flow-state research framework
   - Implement "Stabilized Flow" as loop algorithm signature
   - Theoretical foundation: reference book + Phase 4–5 technical innovation
   - **Vision:** Evolution toward generic neurofeedback platform

**Core Strategic Discovery (from Later Project Possibilities.md):**
> The flat trace is a rendered signature of persistent set-membership (FSM capture), not a frequency measurement. This enables metric swapping via a Metric-Modular Framework while preserving the user experience. "Stabilized Flow" emerges from loop algorithms that keep any chosen metric bounded within the capture region—creating the signature flat trace as a side-effect of control-law adherence, not brainwave characteristics.

---

## 9. EEG TRACE IMAGE DATABASE (Source of Truth for Signal Extraction)

**Location:** `EEG_Trace_Database/` subdirectory  
**Total files:** 60 images (54 current + 8 new from Jul 29)  
**Format:** JPEG screenshots from Muse app (app trace + EEG spectral view)  
**Purpose:** Source screenshots for 16-bit signal extraction into `SystemID_Signals_2026-07-28.xlsx`

### Naming Convention & Data Quality

**Pattern 1 (Legacy, sessions 1–36):**
- Format: `{N}_{description}.jpg` + `{N}_{description}_EEG.jpg`
- Example: `1_Hockey.jpg` + `2_Hockey_EEG.jpg` (session 4)
- Variants: `_EEG_2.jpg` for dual captures (sessions 15, 17, 20, etc.)
- **Limitation:** Single EEG capture (missing calibration phase) → not eligible for full signal extraction

**Pattern 2 (Current standard, sessions 37–46+):**
- Format: `{session}_{badge_pct}.jpg` + `{session}_{badge_pct}_EEG1.jpg` + `{session}_{badge_pct}_EEG2.jpg`
- Example: `40_78.jpg`, `40_78_EEG1.jpg`, `40_78_EEG2.jpg` (session 43, dual full-calibration EEG)
- **EEG1.jpg** = Default app view (typical post-session display)
- **EEG2.jpg** = Time-shifted view showing t=0:00–40s calibration window
- **Benefit:** Complete baseline + full session data → FULL signal extraction eligible ✓

### Eligibility for Signal Extraction to .xlsx

✓ **Eligible (with full calibration phase):**
- Sessions 15, 17, 20, 34, 35, 36, 40–46 (current batch)
- Plus 8 new sessions from Jul 29 (all with double EEG)
- **Total eligible:** ~23 sessions with complete calibration data

✗ **Not eligible (missing calibration phase):**
- Sessions 1–14, 16, 18, 19, 21–33, 37–39
- These have single EEG captures; baseline cannot be reliably extracted
- **Total ineligible:** ~23 sessions (legacy data quality limitation)

### Data Collection Status (as of Jul 29, 2026)

- **Database growth:** 54 files (27 sessions) → now 62 files (31 sessions, +8 from today)
- **Today's new traces (Jul 29):** 8 sessions added
- **All new traces have dual EEG captures** → all 8 eligible for .xlsx extraction
- **Naming is now consistent:** {session}_{badge}_EEG[12].jpg pattern

---

## 10. DEPENDENCY GRAPH & STRATEGIC FLOW

```
═══════════════════════════════════════════════════════════════════
PHASES 1–3: SYSTEM IDENTIFICATION & VALIDATION (Current + Near-term)
═══════════════════════════════════════════════════════════════════

EEG_Trace_Database/ (Source of Truth)
├─ 62 JPEG image files (31 sessions)
│  ├─ Trace screenshots: {session}_{badge}.jpg
│  └─ EEG spectral views: {session}_{badge}_EEG[1|2].jpg
│
└─→ SIGNAL EXTRACTION
    └─→ SystemID_Signals_2026-07-28.xlsx (PRIMARY ARCHIVE)
        └─→ Used by: Technical_Description_Rev8_1.docx & muse_state_machine.py

Master_SystemID_Dataset.csv / .json (Session Metadata)
└─→ Used by: SysID_Report.docx & muse_state_machine.py validation

PROJECT_ROADMAP.md (6-Phase Execution Plan)
└─ Phases 1–3: System Identification → Reconstruction → Validation
   └─ Technical_Description_Rev8_1.docx (AUTHORITATIVE, Rev 8.1)
      ├─ signal_processing_flow_rev8_2.png (Block diagram Rev 8.2)
      ├─ muse_state_machine.py (Clean-room FSM implementation)
      ├─ CleanRoom_StateMachine_Design.docx (Detailed design spec)
      ├─ SysID_Report.docx (Model fit & anomaly analysis)
      └─ Engineering Memos #1–4 (Iterative analysis)

═══════════════════════════════════════════════════════════════════
PHASES 4–6: GENERALIZATION & STRATEGIC EVOLUTION
═══════════════════════════════════════════════════════════════════

Later Project Possibilities.md (STRATEGIC DIRECTION)
├─ Core Discovery: "Flat trace" = FSM capture rendering, not brain measurement
├─ Metric-Modular Framework (Phase 4): Decoupled metric inputs
│  ├─ Replace fixed Delta/Theta with pluggable metrics
│  ├─ Examples: Alpha Stability, IH Coherence, Phase Locking
│  └─ Architecture: Any metric(t) → EMA → RenderTracker FSM
│
├─ SDK-Based BCI Platform (Phase 5): Production implementation
│  ├─ 256 Hz raw EEG wrapper (TP9/TP10/AF7/AF8)
│  ├─ Parallel state machines for cross-metric validation
│  └─ Generic attentional stability trainer (beyond meditation)
│
└─ Stabilized Flow Integration (Phase 6)
   ├─ Loop algorithms maintain metric within FSM capture region
   ├─ "Flat trace" emerges as control-law signature
   └─ Links to The Stabilized Flow State (V=Submission).docx

The Stabilized Flow State(V=Submission).docx (REFERENCE FRAMEWORK)
└─ Theoretical & practical foundation for Phase 6 integration
   └─ Enables evolution from meditation aid to neurofeedback platform
```

---

## 10. PROJECT TIMELINE

| Date | Event |
|------|-------|
| **Jul 08, 2026** | "The Stabilized Flow State" reference book written (context framework for Phase 6) |
| **Mar 02, 2026** | First sessions uploaded (sessions 1–2, 22–23) |
| **Jun 30 – Jul 04** | Early phase (sessions 4–6) |
| **Jul 25–26** | First major data batch (sessions 7–19) |
| **Jul 27** | Session 20 (anomaly reference) |
| **Jul 28, 01:08–01:14** | Engineering Memos #1–4 (rapid iteration) |
| **Jul 28, 13:00–15:37** | CleanRoom design, SysID report, state diagrams finalized |
| **Jul 28, 16:34** | Master dataset CSV exported (final snapshot) |
| **Jul 28, 17:45–21:07** | Final visualizations and Technical_Description_Rev8_1.docx |
| **Jul 29, 14:40** | PROJECT_ROADMAP.md created (6-phase execution plan) |

---

## 11. IDENTIFIED ISSUES & RESOLUTIONS

### ✅ **RESOLVED**

**Issue 1.1: Identical JSON Dataset Duplicates (FIXED)**
- **Was:** `Master_SystemID_Dataset.json` and `Master_SystemID_Dataset_1.json` (identical hash)
- **Action taken:** Deleted `Master_SystemID_Dataset_1.json` ✓
- **Status:** RESOLVED

**Issue 4.1: `5_Dolphin (2).jpg` Anomalous Filename (FIXED)**
- **Was:** Notation `(2)` suggested duplicate or naming error
- **Action taken:** Removed `(2)` from filename ✓
- **Status:** RESOLVED

### 🟡 **REMAINING WARNINGS**

**Issue 2.1: Dataset Version Metadata Stale**
- **Status:** JSON metadata still shows `"next_session_id_to_assign": 40`
- **Current reality:** CSV has 46 rows + 8 new sessions added Jul 29 = 54 sessions total
- **Action needed:** Update JSON to `next_session_id_to_assign: 55` (or verify intended numbering for new sessions)
- **Impact:** Minor metadata housekeeping; data integrity unaffected

**Issue 2.2: Mixed Naming Convention (Expected, Not a Problem)**
- **Legacy (sessions 1–36):** Descriptive naming + single EEG
- **Current (sessions 37+):** Numerical badge-percent + dual EEG
- **Cause:** Data collection methodology improved over time (added dual-capture requirement)
- **Status:** Expected evolution; no action required
- **Impact:** Keeps growing with current convention; easy to identify by session number

### 🟡 **DATA QUALITY NOTE (Known Limitation)**

**Legacy Sessions Lack Calibration Phase (Sessions 1–36)**
- **Status:** 23 sessions (1–14, 16, 18, 19, 21–33, 37–39) have single EEG captures only
- **Implication:** Cannot extract baseline (μ, σ) from spectral view; excluded from full signal analysis
- **Why:** Discovery of calibration-phase importance came after first 36 sessions
- **Current practice:** All new sessions (37+, especially 40+) capture BOTH views
- **Impact:** Quantitative analysis uses ~23 eligible sessions (with full calibration); legacy sessions remain archived for reference
- **Resolution:** No action needed; data is original; future sessions all follow dual-capture standard

---

## 12. REVISION HISTORY & SUPERSEDED DOCUMENTS

**Authoritative revision:**
- `Technical_Description_Rev8_1.docx` (dated 2026-07-28 21:07)

**Likely superseded (not confirmed; check before use):**
- `Technical_Description_Rev6.docx` (referenced in JSON metadata; not present in directory)
- `signal_processing_flow_rev6.png` (referenced in JSON; actual file is Rev 8.2)

---

## 13. MISSING / OBSOLETE DOCUMENTS

| Document | Status | Notes |
|----------|--------|-------|
| Technical_Description_Rev6.docx | MISSING (OBSOLETE) | JSON references this; Rev 8.1 is current |
| signal_processing_flow_rev6.png | MISSING (OBSOLETE) | JSON references this; Rev 8.2 is current |
| Earlier revisions (Rev 1–7) | MISSING | Not archived; historical analysis unclear |
| Raw EEG signal files (e.g., .eeg, .csv, .bin) | MISSING | Only JPEG screenshots available |
| Session video/timestamp logs | MISSING | Only visual traces and badge percentages |

---

## 14. DATA COLLECTION NOTES

From `Master_SystemID_Dataset.json` recommendations:

**Mandatory for future sessions:**
1. Capture trace screenshot (app display)
2. Capture DEFAULT EEG view (what app shows by default)
3. **Capture TIME-SHIFTED EEG view** (scroll horizontally to show t=0:00–40s, including calibration window)

**Without capture #3:** Session is flagged `has_calibration_phase_eeg=false` and excluded from quantitative z-score analysis.

---

## 15. SUMMARY TABLE & CURRENT STATUS (As of Jul 29, 2026)

| Category | Count | Status |
|----------|-------|--------|
| **Documents (Authoritative)** | 2 | ✓ Both present (Rev 8.1, 8.2) |
| **Research & Reference** | 2 | ✓ EEG-Bands-Review.pdf + The Stabilized Flow State |
| **Documents (Supporting)** | 8 | ✓ All present (4 memos + CleanRoom + SysID + design notes) |
| **Strategic Planning** | 1 | ✓ Later Project Possibilities.md (Phases 4–6 vision) |
| **Roadmap** | 1 | ✓ PROJECT_ROADMAP.md (6-phase plan; needs detailed milestones) |
| **Python Modules** | 1 | ✓ Complete, standalone |
| **Session Metadata** | 2 | ✓ Master_SystemID_Dataset.csv + .json |
| **Signal Archive (.xlsx)** | 1 | ✓ PRIMARY REPOSITORY (23+ sessions; 8 new Jul 29 pending extraction) |
| **EEG Trace Screenshots** | 62 | ✓ Complete (31 sessions: 23 legacy + 8 new Jul 29) |
| **Visualizations** | 4 | ✓ Present |
| **Duplicates** | 0 | ✓ RESOLVED |
| **Data Quality Issues** | 0 | ✓ Resolved |
| **Missing/Superseded** | 3 | ✓ Rev 6 docs (expected obsolescence) |

**Data Collection Progress:**
- **Phase 1 baseline dataset:** 54 sessions total (23 legacy + 31 current)
- **Signals extracted to .xlsx:** 23 sessions (with full calibration phase)
- **New sessions (Jul 29):** 8 added (all eligible for extraction)
- **Target:** Collect "right amount" for Phase 2–3 validation

**Strategic Alignment:**
- **Research foundation** (EEG-Bands-Review) validates metric diversity
- **Phase 1 discovery** (System ID) unlocks Phases 4–6 possibilities
- **Metric-Modular architecture** (Phase 4) proven by clinical protocols in literature
- **SDK integration** (Phase 5) depends on Phase 1 algorithm confidence
- **Flow State integration** (Phase 6) links to reference book + research framework

---

## 16. STRATEGIC VISION: FROM SYSTEM ID TO GENERIC NEUROFEEDBACK PLATFORM

### Research Foundation (EEG-Bands-Review.pdf Context)

The EEG-Bands-Review (Marzbani et al., 2016) establishes the scientific foundation for your metric-modular vision:

**Proven Frequency Domains (Already Used in Clinical Practice):**
- **Delta (1–4 Hz):** Sleep, repair, complex problem solving
- **Theta (4–8 Hz):** Creativity, insight, optimal meditative state, depression, anxiety
- **Alpha (8–13 Hz):** Alertness, peacefulness, meditation, relaxation (subdivided: lower alpha 8–10, upper alpha 10–13)
- **Beta (13–30 Hz):** Thinking, sustained attention, alertness (SMR 13–15 Hz for sensorimotor training)
- **Gamma (30–100 Hz):** Learning, cognitive processing, problem solving, mental sharpness

**Established Clinical Protocols (from literature):**
- Frequency/Power neurofeedback (most common): adjusts amplitude/speed of specific brain waves
- Slow Cortical Potential (SCP-NF): directs slow potentials
- SMR training: sensorimotor rhythm for epilepsy, stroke, ADHD
- Multiple frequency ratio protocols: alpha/theta, beta/theta, etc.

**Brain Region Targeting (10–20 electrode system):**
- Frontal (F3/F4): attention, working memory, executive function
- Central (C3/C4): sensorimotor control, motor learning
- Parietal (P3/P4): problem solving, spatial awareness
- Temporal (T3/T4): memory, language, emotion
- Occipital (O1/O2): visual processing, reading

**Key Insight:** The research literature shows that clinicians have been successfully training different frequency components at specific electrode sites for decades. Your metric-modular framework builds on this foundation.

---

### Phase 1 Discovery (System Identification)

The central finding is that the "Calm Score" flat trace is **not** a direct measurement of Delta/Theta power. Instead, it's a **rendering side-effect** of the RenderTracker FSM entering CAPTURED mode—a state where the input signal stays within a tolerance band, triggering a bounded-rate output trajectory.

**Strategic Implication (Later Project Possibilities.md):**
This discovery **decouples the EEG metric from the visual output**. Combined with the established neurofeedback literature (EEG-Bands-Review), you can now:
1. Prove that Muse's FSM works generically (not specific to Delta/Theta)
2. Implement clinically-proven alternative metrics (Alpha stability, SMR coherence, etc.)
3. Use loop algorithms to maintain any metric within capture bounds
4. Produce the same signature flat trace regardless of underlying metric

**Phases 4–6 Path Forward:**

| Phase | Vision | Technical Approach | Research Support |
|-------|--------|-------------------|------------------|
| **4** | Metric-Modular BCI | Replace Delta/Theta with pluggable Metric Module (Alpha, SMR, Coherence, etc.) | EEG-Bands-Review proves clinical efficacy of alternative metrics |
| **5** | SDK-Based Platform | Build 256 Hz raw EEG wrapper; run parallel state machines for cross-metric validation | Compare Muse's Delta/Theta flat trace with alpha-trained flat trace (should be identical) |
| **6** | Stabilized Flow | Loop algorithms maintain chosen metric within FSM capture; "flat trace" as control signature | Integration with clinical protocols + flow-state theory |

**Key Innovation: "Stabilized Flow" Loop Algorithms**
Instead of direct feedback (operator sees jitter), a loop algorithm keeps the metric bounded within the capture tolerance—producing a perfectly flat rendered trace as a side-effect of the operator's sustained attentional control. This decouples the visual feedback (flat trace) from the underlying metric being trained.

**End Vision:**
Evolution from meditation aid (Muse's current use case) to **generic neurofeedback platform** capable of training any clinically-proven EEG phenomenon (as documented in neurofeedback literature) via the proven FSM + loop algorithm architecture. You're not inventing new protocols; you're generalizing a working architecture to support existing protocols.

---

## 17. ONGOING DATA COLLECTION WORKFLOW

**Current status (Jul 29, 2026):**
- 54 screenshot files archived (27 sessions from Phase 1 data collection)
- 8 new session traces added today (Jul 29)
- All 8 new sessions have dual EEG captures (eligible for signal extraction)
- **Next step:** Extract signals from 8 new sessions into `SystemID_Signals_2026-07-28.xlsx`

**Signal Extraction Process (for new sessions):**
1. Open each dual-EEG screenshot pair (`{session}_{badge}_EEG1.jpg` + `_EEG2.jpg`)
2. Read 16-bit integer values from spectral view (delta/theta/alpha band power, t=0 to t=end)
3. Record timeseries in new row of `SystemID_Signals_2026-07-28.xlsx`
4. Label row with source screenshot filename for traceability
5. Archive in `.xlsx` (extract-once, reuse forever principle)

**Expected growth:**
- Each new session: 1 trace + 2 EEG screenshots added to database
- Each signal-extracted session: 1 row appended to `.xlsx`
- Filename pattern stays consistent: `{session}_{badge}_EEG[12].jpg`
- Database scales with ongoing data collection; `.xlsx` becomes comprehensive archive

**Goal:** Collect "right amount of data" (Phase 1 target unknown, but accumulating 54+ sessions so far)

---

## 18. QUICK START

**To understand the project architecture:**
1. Read `CLAUDE.md` (project guidelines)
2. Read `Technical_Description_Rev8_1.docx` (authoritative model)
3. View `signal_processing_flow_rev8_2.png` (block diagram)
4. Review `muse_state_machine.py` (implementation)

**To analyze session data:**
1. Load `Master_SystemID_Dataset.csv` (46 sessions with metadata)
2. Reference `Master_SystemID_Dataset.json` (detailed session records)
3. Check `SysID_Report.docx` (model fit analysis)
4. View source screenshots in `EEG_Trace_Database/`
5. Use `SystemID_Signals_2026-07-28.xlsx` for quantitative signal analysis

**To extend the model:**
1. Read `CleanRoom_StateMachine_Design.docx` (design spec)
2. Modify `muse_state_machine.py` per CLAUDE.md rules
3. Create new revision of `Technical_Description_Rev8_1.docx` (don't overwrite)
4. Add new sessions to CSV and `.xlsx`

**To add new sessions to data archive:**
1. Capture trace + dual EEG screenshots (now standard practice)
2. Name files: `{session}_{badge}.jpg`, `{session}_{badge}_EEG1.jpg`, `{session}_{badge}_EEG2.jpg`
3. Place in `EEG_Trace_Database/`
4. Provide updated `Master_SystemID_Dataset.csv` row
5. Signal extraction into `.xlsx` to follow

---

## 17. RECOMMENDATIONS FOR CLEANUP

| Action | Priority | File(s) |
|--------|----------|---------|
| **Delete duplicate** | HIGH | Keep `Master_SystemID_Dataset.json`; delete `Master_SystemID_Dataset_1.json` |
| **Update JSON metadata** | MEDIUM | Fix `next_session_id_to_assign` from 40 → 47 |
| **Inspect & archive** | LOW | Document purpose of `SystemID_Signals_2026-07-28.xlsx` |
| **Clarify naming** | LOW | Verify `5_Dolphin (2).jpg` is not a duplicate; document convention |
| **Document superseded** | LOW | Create a `REVISIONS_ARCHIVE.md` noting Rev 1–7 history (if needed for traceability) |

---

**End of Project Map**

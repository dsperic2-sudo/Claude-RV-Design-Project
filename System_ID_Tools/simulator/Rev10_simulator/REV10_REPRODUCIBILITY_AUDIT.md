# Revision 10 Reproducibility Audit

Date: 2026-08-04

## 1. Why `82_93` was excluded from the final 22-session corpus

`82_93` has complete band values over the **available workbook interval** (`t = 0.5–180.0 s`) and both source EEG images are named in the sheet. It is therefore suitable for calibration and early/post-calibration tracking analysis.

It is not a complete full-session input/output record. The source session duration is documented as approximately **218 s**, while the workbook ends at **180 s**. The sheet reports **177 scored dwell seconds**, but its Calm trace is available only from `46.0–180.0 s` (269 half-second samples). Thus a substantial final scored interval is absent from the synchronized trace. Later Rev. 9 audit notes explicitly recommend excluding it from full-session badge/model fitting and retaining it for calibration/early-tracking analysis.

Therefore the final primary corpus was:

- original 25 full-EEG sessions,
- minus the three predeclared abort/poor-handoff sessions `42_32`, `48_50`, `52_69`,
- yielding 22 complete primary-regime sessions.

`82_93` was not a fourth abort-class session. It was excluded for incomplete full-session temporal coverage.

## 2. Revision 9 baseline discrepancy: `0.032` versus `0.069`

The correct same-interval Revision 9 mean correlation for the frozen 22-session corpus is approximately **0.032289**.

Evidence:

- `REV10_DUAL_OBJECTIVE_LOSO_METRICS.csv`: mean `rev9_corr = 0.0322893492`.
- `REV10_1_LOSO_metrics(1).csv`, restricted to the same 22 non-abort sessions: mean `rev9_pearson = 0.0322893492`.

The `0.069134` value in `REV10_FINAL_INTEGRATED_REPORT.md` came from an alignment bug in `muse_state_machine_REV10_final_integrated.py`. That script loads `REV10_1_LOSO_predictions(1).csv` and uses `numpy.interp` onto a broader timestamp interval. `numpy.interp` clamps times outside the source prediction range to the first/last prediction. For example, session `37_90` has old Rev. 9 predictions beginning at `59.5 s`, but the final script evaluates from `46.5 s`; it fills `46.5–59.0 s` with the first prediction value. This changes that session's correlation from `-0.319` to `+0.369` and raises the 22-session mean from about `0.032` to `0.069`.

This is not a different Rev. 9 formula. It is a timestamp-domain/extrapolation bug in the final comparison script. The final Rev. 10 metrics themselves are not shown by this audit to be wrong; the affected comparison is the imported Revision 9 baseline.

## 3. Top-level driver script

The actual file referenced as `run_rev10_event_objective.py` is **not present** in the recovered directory. `muse_state_machine_REV10_final_integrated.py` reads and executes the prefix of that missing file, so the recovered final script is not independently runnable as-is.

Available orchestration-related files include:

- `muse_state_machine_REV10_final_integrated.py`
- `muse_state_machine_REV10_dual_objective.py`
- `muse_state_machine_REV10_switching_sandbox.py`
- `muse_state_machine_REV10.py`
- `muse_state_machine_REV10_1_hybrid(1).py`
- all final predictions, metrics, configuration comparisons, and reports.

The missing driver is a genuine reproducibility gap. It should not be represented as exported or recovered.

## 4. Source data provenance

The Revision 10 work used:

`SystemID_Signals_PixelExtracted_2026-08-03.xlsx`

The two recovered copies are byte-identical:

- `SystemID_Signals_PixelExtracted_2026-08-03.xlsx`
- `SystemID_Signals_PixelExtracted_2026-08-03(1).xlsx`

SHA-256 for both:

`a2d41af1c46af8d6c05f5599cbdceb733ea20fe3a6a17afcc2110dc1c55aed50`

No separate parallel digitized EEG/Calm workbook was found. The switching-sandbox CSV/XLSX files were derived from this same workbook; trace-only long sessions were used only for renderer morphology where synchronized EEG was unavailable.

## 5. `REV10_1_LOSO_predictions(1).csv`

The file exists and is included in the handoff bundle.

It contains predictions for the original 25 full-EEG sessions and columns:

- `calm_real`
- `rev9_pred`
- `strict_eeg_only_pred`
- `state_initialized_dynamics_pred`
- `hybrid_pred`

The accompanying report describes the Revision 9 comparator as a **fresh Rev. 9 baseline reconstruction** using robust calibration, `delta_z + theta_z`, EMA, capture/tracking rendering, and a training-fold-only output mapping into `calm_relative` units. It was not simply a raw unwrapped call to `muse_state_machine_REV9.py`, although it was based on that architecture.

SHA-256:

`7ff79039a6941a00ecdb5d935539cf3de5ed059173f94436d3331f9a952a1584`

## 6. Interrupted download

No `.crdownload` file is present in the recovered working directory. There is no evidence identifying what `Unconfirmed 473102.crdownload` contained, and it cannot be recovered from the available files.

## Recommended corrections before final documentation

1. Report the same-interval Revision 9 baseline correlation as approximately **0.032**, not `0.069`.
2. Describe `82_93` as an incomplete-duration external/early-tracking session, not an abort-class session.
3. Preserve the final 22-session corpus definition unless the missing final portion of `82_93` is digitized and synchronized.
4. Reconstruct and independently rerun a self-contained top-level driver before claiming fully reproducible final metrics.

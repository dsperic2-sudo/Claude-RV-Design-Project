# Revision 10 Dual-Objective Event-Aware Model

## Objective

This remains **Revision 10** work.

The purpose of this iteration was to train and evaluate the model against two objectives:

1. numerical prediction of the displayed Calm coordinate;
2. faithful reproduction of captured horizontal intervals and their release/recapture transitions.

The primary operating-regime corpus remained frozen at 22 sessions. The calibration-failure/abort class remained separate:

`42_32, 48_50, 52_69`

## Frozen event definition

A captured interval was extracted from both the observed trace and each predicted trace using the same deterministic rules:

- centered local window: **5.0 s**
- maximum local range: **0.030 Calm units**
- maximum absolute local slope: **0.006 Calm units/s**
- gaps up to **1.0 s** filled
- minimum captured duration: **5.0 s**
- release/recapture matching tolerance: **±3.0 s**

These rules were frozen before the final nested comparison.

## Dual objective

The inner model-selection score assigned:

- **55%** to coordinate fidelity:
  - 70% normalized RMSE
  - 30% correlation loss
- **45%** to explicit state/event fidelity:
  - 40% captured-state IoU loss
  - 20% captured-state F1 loss
  - 20% release-event F1 loss
  - 20% recapture-event F1 loss

The final comparison used strict nested validation: each outer held-out session was excluded from model fitting and from the inner selection of the event-state parameters.

## Architecture

The event-aware model has two coordinated heads:

```text
EEG and state history
    ├── continuous coordinate/dynamics head
    └── capture/release hazard head
             ↓
       explicit MOVE/HOLD state
             ↓
       bounded rendered Calm trace
```

The coordinate head retains the learned Revision 10 latent dynamics. Separate regularized classifiers estimate:

- probability of capture while moving;
- probability of release while captured.

Dwell requirements and minimum-state durations supply hysteresis. While captured, the output is held or allowed only a small bounded correction.

## Primary results

### Coordinate and trace-shape metrics

| Model | RMSE | MAE | Mean correlation |
|---|---:|---:|---:|
| Revision 9 | 0.2545 | 0.2134 | 0.032 |
| Current Revision 10 latent dynamics | 0.2304 | 0.1920 | 0.423 |
| **Dual-objective Revision 10** | **0.2252** | **0.1872** | **0.425** |

Relative to the current Revision 10 model:

- RMSE: **2.2% lower**
- MAE: **2.5% lower**
- correlation: **+0.002**, effectively preserved
- output compound loss: **3.2% lower**

The pointwise gains over the immediately preceding Revision 10 model are modest and not statistically decisive:

- RMSE Wilcoxon: **p = 0.515**
- MAE Wilcoxon: **p = 0.485**
- correlation Wilcoxon: **p = 0.397**

### Captured horizontal-trace fidelity

| Metric | Current Revision 10 | Dual-objective Revision 10 | Change |
|---|---:|---:|---:|
| Output plateau IoU | 0.317 | 0.357 | **+12.6%** |
| Output plateau F1 | 0.401 | 0.437 | **+8.8%** |
| Hold drift | 0.00194 | 0.00160 | **17.6% lower** |
| RMSE during observed holds | 0.2155 | 0.1963 | **8.9% lower** |

The plateau-output improvements are encouraging but do not reach conventional paired significance against the immediately preceding Revision 10 model:

- plateau IoU Wilcoxon: **p = 0.190**
- plateau F1 Wilcoxon: **p = 0.219**

### Explicit internal HOLD/MOVE-state identification

| Metric | Current Revision 10 | Dual-objective Revision 10 | Change |
|---|---:|---:|---:|
| Internal state IoU | 0.220 | **0.483** | **+120.0%** |
| Internal state F1 | 0.285 | **0.553** | **+94.4%** |
| State precision | — | 0.607 | — |
| State recall | — | 0.755 | — |

These are the clearest gains in the experiment:

- internal state IoU Wilcoxon: **p = 0.0050**
- internal state F1 Wilcoxon: **p = 0.0050**

The event-aware objective therefore materially improved identification of whether the renderer should be in HOLD or MOVE, even though pointwise coordinate error changed only modestly.

## Release and recapture

### Release

Current Revision 10:

- micro F1: **0.033**
- TP/FP/FN: **1/40/18**

Dual-objective Revision 10:

- micro F1: **0.265**
- TP/FP/FN: **9/40/10**

Release F1 increased by approximately **7.9×**. The model detected more genuine releases, but still generated many false releases.

### Recapture

Current Revision 10:

- micro F1: **0.118**
- TP/FP/FN: **3/25/20**

Dual-objective Revision 10:

- micro F1: **0.103**
- TP/FP/FN: **4/51/19**

Recapture did **not** improve. Its micro F1 decreased by approximately **12.8%**, primarily because false recaptures increased. This remains the principal event-level weakness.

## Comparison with Revision 9

Relative to Revision 9, the strict nested dual-objective model achieved:

- **11.5% lower RMSE**
- **12.3% lower MAE**
- correlation increased from **0.032 to 0.425**
- **44.0% higher plateau IoU**
- **32.8% higher plateau F1**
- **10.6% lower error during observed holds**

The RMSE, correlation, and plateau-IoU improvements over Revision 9 were significant under the paired tests.

## Most defensible conclusion

The dual objective was worthwhile, but not because it produced a dramatic new reduction in pointwise RMSE.

Its strongest contribution is structural:

> Revision 10 can now identify the renderer's internal HOLD/MOVE state much more accurately while preserving—and slightly improving—the continuous Calm-trace fit.

This supports retaining two separate outputs in Revision 10:

1. a continuous predicted Calm coordinate;
2. an explicit captured/tracking state with release and recapture hazards.

The current evidence does **not** support claiming that release and recapture are solved. Release improved substantially but remains over-sensitive. Recapture remains poor and should be the next event-specific target.

## Recommended next Rev. 10 step

Do not add a larger generic feature set. Focus narrowly on recapture qualification:

- require agreement between low release hazard, low local predicted movement, and sustained acquisition evidence;
- penalize false recaptures more strongly than late recaptures;
- consider a separate `RELEASING` state between HOLD and MOVE;
- train capture onset and recapture after release as different events rather than one shared capture classifier.

That is the most plausible next improvement from the current results.

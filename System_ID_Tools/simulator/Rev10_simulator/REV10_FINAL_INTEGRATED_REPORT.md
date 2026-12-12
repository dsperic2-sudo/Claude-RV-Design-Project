# Revision 10 Final Integrated State-Machine Run

## Purpose

This run integrates the independently estimated switching-sandbox state-machine priors into the Revision 10 state-initialized EEG dynamics model.

The comparison uses the same 22-session primary operating regime and leave-one-session-out fitting. The switching parameters were constrained around the separate switching-corpus findings rather than allowed to drift freely.

## Integrated architecture

```text
EEG multiscale features
        ↓
continuous delta predictor
        ↓
MOVE → ACQUIRING → HOLD → RELEASING → MOVE
        ↓
rendered Calm prediction
```

The selected configuration was also the direct morphology-prior configuration:

- capture probability threshold: **0.50**
- release probability threshold: **0.45**
- acquisition dwell: **3.0 s**
- release dwell: **0.5 s**
- minimum HOLD duration: **3.0 s**
- minimum MOVE duration: **1.0 s**
- movement gain while acquiring: **0.35**
- movement gain while captured: **0.00**
- per-step movement clip: **0.04 Calm units**
- integrated FSM blend: **0.75**

Five compact configurations centered on the independently estimated switching priors were compared. The direct morphology-prior configuration produced the lowest out-of-fold compound loss. This compact comparison is exploratory rather than a fully nested hyperparameter search.

## Final held-out results

| Model | RMSE | MAE | Correlation | Plateau IoU | Plateau F1 |
|---|---:|---:|---:|---:|---:|
| Revision 9 | 0.2574 | 0.2149 | 0.069 | 0.246 | 0.327 |
| Revision 10 latent dynamics | 0.2304 | 0.1920 | 0.423 | 0.317 | 0.401 |
| Earlier dual-head comparator | 0.2330 | 0.1934 | 0.408 | 0.276 | 0.361 |
| **Final integrated Revision 10** | **0.2219** | **0.1832** | **0.423** | **0.351** | **0.427** |

## Improvement over Revision 10 latent dynamics

- RMSE: **3.7% lower**
- MAE: **4.6% lower**
- correlation: **essentially unchanged** (0.423 → 0.423)
- plateau IoU: **10.7% higher**
- plateau F1: **6.6% higher**
- unwanted movement during observed HOLD: **31.1% lower**
- RMSE during observed HOLD: **9.0% lower**
- compound loss: **3.4% lower**

The paired improvements over the immediately preceding latent model did not reach conventional significance at 22 sessions. The strongest practical improvement was better horizontal-trace behavior, not higher correlation.

## Improvement over the earlier dual-head comparator

- RMSE: **4.7% lower**
- MAE: **5.3% lower**
- correlation: **+0.015**
- plateau IoU: **27.0% higher**
- plateau F1: **18.5% higher**
- RMSE during HOLD: **10.5% lower**

## Improvement over Revision 9

- RMSE: **13.8% lower**
- MAE: **14.8% lower**
- correlation: **0.069 → 0.423**
- plateau IoU: **42.6% higher**
- plateau F1: **30.7% higher**

## Transition-event limitation

The final integrated model improved plateau geometry and HOLD stability, but it did not solve transition-event identification:

| Event metric | Rev. 10 latent | Earlier dual head | Final integrated |
|---|---:|---:|---:|
| Release micro F1 | 0.070 | 0.127 | 0.065 |
| Recapture micro F1 | 0.137 | 0.208 | 0.154 |

The integrated FSM holds the trace more correctly, but the available four-band EEG still does not predict individual release events reliably. The observable renderer parameters are better identified than the upstream EEG transition trigger.

## Final interpretation

The switching-sandbox upgrade did **not** materially raise mean correlation beyond the previous best Revision 10 result. Correlation remained near **0.423**.

It did improve the model in the dimensions the switching analysis was expected to affect:

- lower overall RMSE and MAE;
- better plateau overlap;
- flatter HOLD intervals;
- lower error while captured;
- a more defensible explicit four-state renderer.

The best defensible Revision 10 conclusion is therefore:

> The final integrated state machine improves coordinate accuracy and captured-state fidelity while preserving the approximately 0.42 held-out trace correlation. The remaining limitation is not primarily the renderer hysteresis; it is incomplete observability of the EEG-derived release and recapture trigger and the unresolved initial absolute coordinate.

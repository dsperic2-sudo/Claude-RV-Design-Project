# CLAUDE.md

## Project

This directory contains a reverse-engineering and system-identification project
for a consumer EEG calm-score pipeline and related neurofeedback architecture.

## Authoritative documents

- Technical_Description_Rev8_1.docx is the current technical architecture.
- FIG. 1 Rev. 8 is the current signal-processing block diagram.
- Later revision numbers supersede earlier versions unless explicitly noted.
- Do not silently merge older conclusions into newer revisions.

## Working method

This is a black-box system-identification project.

Always separate:

- Observed evidence
- Verified calculation
- Engineering inference
- Live hypothesis
- Ruled-out hypothesis

Never present an inferred internal implementation as confirmed source code behavior.

## Current architecture

The present working model includes:

- raw multichannel EEG acquisition;
- preprocessing and artifact/contact-quality gating;
- spectral decomposition and per-band power extraction;
- session-specific baseline calibration;
- composite index generation;
- EMA smoothing;
- a three-mode ACQUIRE / CAPTURE / RELEASE tracking state machine;
- separate zone classification;
- a separate temporal reward-qualification state machine;
- independent visual-marker and live-audio paths.

Read the current technical description before proposing architectural changes.

## Revision discipline

- Preserve element numbers and terminology.
- Preserve section and figure references.
- When changing the architecture, create a new revision rather than overwriting
  the historical record.
- State exactly what evidence motivated each revision.
- Mark uncertain connectors or mechanisms as hypotheses.
- Do not convert hypotheses into facts merely because they are plausible.

## Data discipline

- Do not alter original screenshots, session records, source tables, or raw data.
- Write derived results to a new output folder.
- Record scripts, formulas, assumptions, and input filenames used for every result.
- Prefer reproducible calculations over visual estimates.
- Never fabricate missing values.

## Coding rules

- System identification before optimization.
- Separate data ingestion, DSP, state-machine logic, validation, and visualization.
- Prefer transparent code over clever code.
- Explain every mathematical transformation.
- Add tests before changing formulas or thresholds.
- Never overwrite source files without explicit permission.

## Domain distinctions

The software capture region and the hypothesized biological attentional attractor
are related but are not the same object.

A flat displayed trace is direct evidence about the software tracking state and
only indirect evidence about underlying attentional dynamics.

## User interaction

Before making a large change:

1. inspect the relevant files;
2. summarize the present architecture;
3. identify assumptions and uncertainties;
4. propose a plan;
5. wait for approval before editing.
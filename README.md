# Claude-RV-Design-Project

## Overview

This project is a reverse-engineering and system-identification effort focused on understanding a consumer EEG calm-score pipeline and its associated neurofeedback architecture. Through careful black-box analysis, we're documenting the signal processing, state machine logic, and behavioral dynamics of the system.

## Key Features

- **EEG Signal Analysis**: Multi-channel EEG acquisition, preprocessing, and artifact detection
- **Spectral Decomposition**: Band-wise power extraction across delta, theta, alpha, beta, and gamma frequencies
- **State Tracking**: Three-mode state machine (ACQUIRE/CAPTURE/RELEASE) for real-time session monitoring
- **Baseline Calibration**: Session-specific calibration with composite index generation
- **Visual & Audio Integration**: Independent marker-based and live-audio feedback paths

## Project Structure

- **CLAUDE.md** - Project guidelines, working methods, and coding standards
- **Technical documentation** - Architecture descriptions, signal-processing block diagrams, and design memos
- **Data & Analysis** - EEG traces, extracted signals, and QC verification outputs

## Working Principles

This project follows strict data discipline:
- Separate observed evidence from inference and hypothesis
- Preserve historical revisions rather than overwriting them
- Document all assumptions, scripts, and calculation methods
- Never fabricate or alter source data
- Always verify results with visual inspection and reproducible calculations

## Getting Started

1. Review `CLAUDE.md` for project conventions and guidelines
2. Check the technical documentation for the current architecture
3. See the data discipline section for guidance on working with EEG traces

For more details on the system architecture, refer to the latest Technical Description document.

"""
Core extraction and processing modules for Muse EEG signal analysis.
"""

from .extract_lib import (
    load, ocr_text, ocr_tokens, parse_number, parse_time_label,
    find_horizontal_gridlines, find_xtick_clusters, extract_curve,
    calibrate_y_axis, calibrate_x_axis, find_chart_bounds,
    analyze_eeg_image, analyze_trace_image
)

from .fuse_captures import fuse_band_curve, FusedCurve, FusionResult

from .interpolation import interp, interp_range

from .muse_state_machine import (
    Calibrator, EMA, RenderTracker, RewardQualifier,
    ZoneParams, classify_zone, run_session
)

__all__ = [
    'load', 'ocr_text', 'ocr_tokens', 'parse_number', 'parse_time_label',
    'find_horizontal_gridlines', 'find_xtick_clusters', 'extract_curve',
    'calibrate_y_axis', 'calibrate_x_axis', 'find_chart_bounds',
    'analyze_eeg_image', 'analyze_trace_image',
    'fuse_band_curve', 'FusedCurve', 'FusionResult',
    'interp', 'interp_range',
    'Calibrator', 'EMA', 'RenderTracker', 'RewardQualifier',
    'ZoneParams', 'ZoneClassifier', 'run_session',
]

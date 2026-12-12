# LOCKED COLOR CODES for Muse EEG Spectral Diagrams
# Extracted from dominant colors found in session 54 EEG2 image
# Validated against user-provided color samples (1_gamma.png through 5_theta.png)
# These colors are used for ALL curve extraction across sessions 44-55
# Updated 2026-07-30: Final calibration for stable, consistent extraction

LOCKED_COLORS = {
    'delta': (59, 202, 246),     # Bright cyan (high green, highest in original scale)
    'theta': (85, 155, 155),     # Desaturated cyan (lower power than delta)
    'alpha': (94, 124, 184),     # Blue (mid-range power)
    'beta': (110, 80, 170),      # Purple (bright, near top)
    'gamma': (195, 190, 205),    # Light purple/gray (faint curve, near top)
}

# Color tolerance for matching (pixels within this distance in RGB space)
# High tolerance needed to account for anti-aliasing and rendering variations
COLOR_TOLERANCE = 120

# Band configuration
BANDS = ['delta', 'theta', 'alpha', 'beta', 'gamma']

# Expected vertical ordering (by power level, top to bottom on screen):
# Highest:  beta, gamma (nearly identical dB level)
# Middle:   alpha
# Lowest:   delta, theta (theta typically lower variance than delta)

# Note: Empirical color values derived from detailed sampling of EEG images.
# User-provided visual color samples (1_gamma.png-5_theta.png) confirm the
# relative brightness ordering, though actual rendered colors differ due to
# anti-aliasing and sub-pixel rendering in the Muse app.

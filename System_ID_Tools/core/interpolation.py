"""
Interpolation functions for resampling sparse signal anchor points onto uniform grids.

TWO FUNCTIONS (NOT INTERCHANGEABLE):
  - interp(points, dt, t_end): Assumes series starts at t=0. Use for delta, theta, alpha, beta.
  - interp_range(points, dt, t_start, t_end): Respects series' actual time range. Use for calm.
"""

import numpy as np


def interp(points, dt, t_end):
    """
    Linear interpolation assuming series starts at t=0.

    Args:
        points: List of (t_seconds, value) tuples
        dt: Sampling interval (seconds)
        t_end: End time for grid

    Returns:
        List of (t, v) tuples on uniform grid [0, dt, 2*dt, ..., t_end]

    WARNING: If 'points' doesn't start at t=0, will extrapolate backward
    and produce nonsense values before the first real anchor point.
    Use interp_range() instead for such cases.
    """
    if not points:
        return []

    t_grid = np.arange(0, t_end + dt, dt)

    t_vals = np.array([p[0] for p in points])
    vals = np.array([p[1] for p in points])

    interp_vals = np.interp(t_grid, t_vals, vals)

    return list(zip(t_grid, interp_vals))


def interp_range(points, dt, t_start=None, t_end=None):
    """
    Linear interpolation respecting series' actual time range.

    Args:
        points: List of (t_seconds, value) tuples
        dt: Sampling interval (seconds)
        t_start: Start time for grid (default: first point's time)
        t_end: End time for grid (default: last point's time)

    Returns:
        List of (t, v) tuples on uniform grid

    This version is safe for any series, including those that start
    late (e.g., calm trace typically starts t=45-55s, not t=0).
    """
    if not points:
        return []

    ts = [p[0] for p in points]
    vs = [p[1] for p in points]

    if t_start is None:
        t_start = ts[0]
    if t_end is None:
        t_end = ts[-1]

    out = []
    t = t_start
    i = 0

    while t <= t_end:
        # Find the interval containing t
        while i < len(ts) - 2 and ts[i + 1] < t:
            i += 1

        # Linear interpolation between ts[i] and ts[i+1]
        t0, t1 = ts[i], ts[i + 1]
        v0, v1 = vs[i], vs[i + 1]

        if t1 == t0:
            frac = 0
        else:
            frac = (t - t0) / (t1 - t0)

        v = v0 + frac * (v1 - v0)
        out.append((t, v))

        t += dt

    return out

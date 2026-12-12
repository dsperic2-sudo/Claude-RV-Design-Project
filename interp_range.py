def interp_range(points, dt, t_start=None, t_end=None):
    ts = [p[0] for p in points]
    vs = [p[1] for p in points]
    if t_start is None: t_start = ts[0]
    if t_end is None: t_end = ts[-1]
    out = []
    t = t_start
    i = 0
    while t <= t_end:
        while i < len(ts)-2 and ts[i+1] < t:
            i += 1
        t0,t1 = ts[i], ts[i+1]
        v0,v1 = vs[i], vs[i+1]
        frac = 0 if t1==t0 else (t-t0)/(t1-t0)
        v = v0 + frac*(v1-v0)
        out.append((t,v))
        t += dt
    return out

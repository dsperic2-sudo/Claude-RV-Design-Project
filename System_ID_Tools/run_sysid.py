import sys
sys.path.insert(0, '.')
from muse_state_machine import (Calibrator, EMA, RenderTracker, RenderTrackerParams,
                                 RewardQualifier, RewardParams, run_session, SessionSample,
                                 composite_index, robust_z)

def interp(points, dt=5.0, t_end=None):
    ts = [p[0] for p in points]
    vs = [p[1] for p in points]
    if t_end is None:
        t_end = ts[-1]
    out = []
    t = 0.0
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

def build_samples(delta_pts, theta_pts, alpha_const, dt=5.0, t_end=None):
    d = interp(delta_pts, dt, t_end)
    th = interp(theta_pts, dt, t_end)
    samples = []
    for (t,dv),(_,tv) in zip(d, th):
        samples.append(SessionSample(t=t, delta=dv, theta=tv, alpha=alpha_const))
    return samples

sessions = {}

sessions[37] = dict(
    delta=[(0,2),(10,9),(20,15),(30,19),(35,18),(40,17),(45,8),(50,7),(55,4),(60,4),
           (70,9),(80,6),(90,5),(100,5),(110,6),(120,6),(130,7),(140,8),(150,7),
           (155,13),(160,10),(165,4),(170,3)],
    theta=[(0,1),(10,8),(20,13),(30,18),(35,17.5),(40,15),(45,5),(50,4),(55,3),(60,3),
           (70,6),(80,3),(90,3),(100,3),(110,4),(120,4),(130,5),(140,6),(150,6),
           (155,10),(160,8),(165,3),(170,2)],
    badge=90,
)

sessions[41] = dict(
    delta=[(0,13),(10,8),(20,2),(25,-2),(30,0),(35,5),(40,10),(45,12),(50,13),(55,12),
           (60,9),(65,6),(70,4),(80,3),(90,3),(100,3),(110,7),(120,4),(130,3),(140,3),
           (150,3),(160,3),(170,3)],
    theta=[(0,11),(10,7),(20,1),(25,-2),(30,-1),(35,4),(40,9),(45,11),(50,10),(55,9),
           (60,7),(65,5),(70,3),(80,2),(90,2),(100,2),(110,6),(120,3),(130,2),(140,2),
           (150,2),(160,2),(170,2)],
    badge=97,
)

sessions[42] = dict(
    delta=[(0,18),(10,9),(15,4),(20,10),(25,9),(30,7),(35,5),(40,9),(45,2),(50,0),
           (60,-1),(70,0),(80,1),(90,2),(100,2),(110,3),(120,5),(130,3),(140,2),
           (150,3),(160,9),(165,7),(170,3)],
    theta=[(0,17),(10,8),(15,3),(20,9),(25,8),(30,6),(35,4),(40,8),(45,1),(50,-1),
           (60,-1),(70,0),(80,1),(90,1),(100,2),(110,2),(120,4),(130,2),(140,1),
           (150,2),(160,7),(165,6),(170,3)],
    badge=32,
)

for sid, d in sessions.items():
    samples = build_samples(d['delta'], d['theta'], alpha_const=10.0, dt=5.0)
    ticks = run_session(samples, dt=5.0)
    print(f"=== session {sid} (badge {d['badge']}%) ===")
    print("t | y(t) | tracked_level | mode | zone")
    for tk in ticks:
        print(f"{tk.t:6.1f} | {tk.y:6.2f} | {tk.tracked_level:6.2f} | {tk.render_mode.name:9s} | {tk.zone.name}")
    print()

sessions[38] = dict(
    delta=[(0,3),(12,16),(20,10),(28,-2),(35,2),(40,7),(50,6),(60,2),(70,3),(80,11),(90,4),
           (100,3),(105,13),(110,11),(120,2),(130,3),(140,11),(150,16),(155,10),(160,2),
           (165,2),(170,7),(175,2),(180,2)],
    theta=[(0,2),(12,14),(20,9),(28,-2),(35,2),(40,6),(50,5),(60,2),(70,3),(80,9),(90,3),
           (100,2),(105,11),(110,9),(120,2),(130,2),(140,9),(150,13),(155,9),(160,2),
           (165,2),(170,6),(175,2),(180,2)],
    badge=94,
)
sessions[39] = dict(
    delta=[(0,2),(12,15),(20,11),(28,12),(35,5),(45,-1),(50,0),(60,1),(70,2),(80,7),(90,2),
           (100,-1),(110,1),(120,2),(130,2),(140,2),(150,2),(160,2),(165,7),(170,3),(175,2),(180,2)],
    theta=[(0,1),(12,11),(20,8),(28,9),(35,3),(45,-1),(50,-1),(60,0),(70,1),(80,5),(90,1),
           (100,-1),(110,0),(120,1),(130,1),(140,1),(150,1),(160,1),(165,5),(170,2),(175,1),(180,1)],
    badge=87,
)
sessions[40] = dict(
    delta=[(0,10),(10,2),(20,8),(30,2),(40,3),(50,2),(60,3),(65,2),(75,7),(85,1),(95,2),
           (105,1),(110,2),(120,-1),(125,1),(135,2)],
    theta=[(0,8),(10,2),(20,7),(30,1),(40,2),(50,1),(60,2),(65,1),(75,5),(85,0),(95,1),
           (105,0),(110,1),(120,-1),(125,0),(135,1)],
    badge=78,
)
sessions[43] = dict(
    delta=[(0,3),(10,10),(20,8),(30,15),(35,18),(40,15),(45,5),(50,2),(55,1),(60,4),(70,2),
           (80,2),(90,3),(95,2),(100,1),(110,3),(120,5),(125,8),(130,5),(135,2),(140,1),
           (150,2),(160,8),(165,6),(170,2)],
    theta=[(0,2),(10,8),(20,6),(30,12),(35,15),(40,10),(45,2),(50,1),(55,1),(60,3),(70,1),
           (80,1),(90,2),(95,1),(100,1),(110,2),(120,3),(125,6),(130,3),(135,1),(140,1),
           (150,1),(160,6),(165,4),(170,1)],
    badge=59,
)

import json
results = {}
for sid in [38,39,40,43]:
    d = sessions[sid]
    samples = build_samples(d['delta'], d['theta'], alpha_const=10.0, dt=5.0)
    calib = Calibrator(fixed_duration_s=40.0, dt=5.0)
    i = 0
    for s in samples:
        if calib.baseline.locked:
            break
        calib.update(s.delta, s.theta, s.alpha)
        i += 1
    post = samples[i:]
    ticks = run_session(samples, dt=5.0)
    es = [composite_index(s.delta, s.theta, calib.baseline) for s in post]
    peak_idx = max(range(len(es)), key=lambda k: abs(es[k]))
    calm_ticks = sum(1 for t in ticks if t.zone.name=='CALM')
    print(f"=== session {sid} badge={d['badge']} ===")
    print("baseline delta_med",round(calib.baseline.delta_median,2),"mad",round(calib.baseline.delta_mad,2),
          "theta_med",round(calib.baseline.theta_median,2),"mad",round(calib.baseline.theta_mad,2))
    print("max|e|", round(es[peak_idx],2), "predicted CALM ticks", calm_ticks, "/", len(ticks))
    print("tracked_level sequence:", [round(t.tracked_level,2) for t in ticks])
    print()

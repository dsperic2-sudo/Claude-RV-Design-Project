"""
session_loader.py -- shared xlsx session loader for the Rev 9 simulation
scripts (run_simulation.py, fit_params.py, check_rev9_state_machine.py).

Forward-fills small gaps in delta/theta/alpha/beta (the input bands) so
run_session() never sees a None. Does NOT fill calm_relative -- its gaps are
a real, documented ground-truth limitation (front-sliver coverage, see the
xlsx README sheet), not something to paper over.
"""
from dataclasses import dataclass
from typing import List, Optional
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import muse_state_machine_REV9 as msm


@dataclass
class LoadedSession:
    sid: str
    samples: List[msm.SessionSample]
    calm_real: List[Optional[float]]
    t: List[float]
    badge_real: int


def _ffill(data, idx, col):
    vals = [r[idx[col]] for r in data]
    last = None
    out = []
    for v in vals:
        if v is None:
            out.append(last)
        else:
            out.append(v)
            last = v
    for i in range(len(out) - 1, -1, -1):
        if out[i] is None:
            out[i] = out[i + 1] if i + 1 < len(out) else 0.0
    return out


def load_session(ws, sid: str) -> LoadedSession:
    rows = list(ws.iter_rows(values_only=True))
    header = rows[0]
    idx = {h: i for i, h in enumerate(header)}
    data = rows[1:]

    t = [r[idx["t_s"]] for r in data]
    delta = _ffill(data, idx, "delta_dB")
    theta = _ffill(data, idx, "theta_dB")
    alpha = _ffill(data, idx, "alpha_dB")
    beta = _ffill(data, idx, "beta_dB")
    calm_real = [r[idx["calm_relative"]] for r in data]
    badge_real = data[0][idx["badge_pct"]]

    samples = [msm.SessionSample(t=t[i], delta=delta[i], theta=theta[i],
                                  alpha=alpha[i], beta=beta[i]) for i in range(len(data))]
    return LoadedSession(sid=sid, samples=samples, calm_real=calm_real, t=t, badge_real=badge_real)


def load_sessions(xlsx_path, session_ids) -> dict:
    import openpyxl
    wb = openpyxl.load_workbook(xlsx_path, read_only=True)
    return {sid: load_session(wb[sid], sid) for sid in session_ids}

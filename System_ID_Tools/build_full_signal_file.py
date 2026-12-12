import sys
sys.path.insert(0,'.')
from run_sysid import interp
from interp_range import interp_range
from sessions_batch3 import (s23_delta, s23_theta, s23_badge, s23_dwell, s23_calm, s23_files,
                              s27_delta, s27_theta, s27_badge, s27_dwell, s27_calm, s27_files,
                              s33_delta, s33_theta, s33_badge, s33_dwell, s33_calm, s33_files)
from beta_data import (beta_37, beta_38, beta_39, beta_40, beta_41, beta_42, beta_46,
                        beta_23, beta_27, beta_33, beta_17, beta_dolphin, beta_s15)
from new_sessions import dolphin_delta, dolphin_theta, dolphin_badge, dolphin_calm, dolphin_files
from new_sessions import s15_delta, s15_theta, s15_badge, s15_calm, s15_files
import pandas as pd

SESSIONS = {}
def S(sid, files, badge, delta, theta, alpha, beta, calm, has_calib, dwell=None):
    SESSIONS[sid] = dict(files=files, badge=badge, delta=delta, theta=theta, alpha=alpha,
                          beta=beta, calm=calm, has_calib=has_calib, dwell=dwell)

# --- 7 calibration sessions from Jul 28 batch (already had alpha) ---
S("37_90", dict(trace="37_90.jpg", eeg1="37_90_EEG1.jpg", eeg2="37_90_EEG2.jpg"), 90,
  delta=[(0,2),(10,9),(20,15),(30,19),(35,18),(40,17),(45,8),(50,7),(55,4),(60,4),(70,9),(80,6),(90,5),(100,5),(110,6),(120,6),(130,7),(140,8),(150,7),(155,13),(160,10),(165,4),(170,3)],
  theta=[(0,1),(10,8),(20,13),(30,18),(35,17.5),(40,15),(45,5),(50,4),(55,3),(60,3),(70,6),(80,3),(90,3),(100,3),(110,4),(120,4),(130,5),(140,6),(150,6),(155,10),(160,8),(165,3),(170,2)],
  alpha=[(0,1),(5,6),(10,10),(15,13),(20,15),(25,14),(30,14),(35,14),(40,13),(45,10),(50,8),(55,8),(60,8),(70,8),(80,8),(90,9),(100,9),(110,8),(120,8),(130,8),(140,8),(150,9),(160,10),(170,9)],
  beta=beta_37,
  calm=[(50,0.3),(55,-0.5),(60,-1.2),(65,-1.7),(70,-1.9),(75,-2.0),(80,-1.9),(90,-2.0),(100,-2.0),(110,-2.0),(120,-1.9),(130,-2.0),(140,-1.9),(150,-1.9),(155,-1.7),(170,-2.0)],
  has_calib=True)

S("38_94", dict(trace="38_94.jpg", eeg1="38_94_EEG1.jpg", eeg2="38_94_EEG2.jpg"), 94,
  delta=[(0,3),(12,16),(20,10),(28,-2),(35,2),(40,7),(50,6),(60,2),(70,3),(80,11),(90,4),(100,3),(105,13),(110,11),(120,2),(130,3),(140,11),(150,16),(155,10),(160,2),(165,2),(170,7),(175,2),(180,2)],
  theta=[(0,2),(12,14),(20,9),(28,-2),(35,2),(40,6),(50,5),(60,2),(70,3),(80,9),(90,3),(100,2),(105,11),(110,9),(120,2),(130,2),(140,9),(150,13),(155,9),(160,2),(165,2),(170,6),(175,2),(180,2)],
  alpha=[(0,1),(5,5),(10,9),(15,11),(20,10),(25,9),(28,9),(35,10),(40,9),(45,9),(50,8),(60,9),(70,8),(80,9),(90,9),(100,8),(110,9),(120,9),(130,9),(140,9),(150,9),(160,9),(170,9),(180,8)],
  beta=beta_38,
  calm=[(50,-1.0),(60,-1.8),(80,-2.0),(100,-1.0),(110,-1.8),(120,-2.0),(140,-1.9),(160,-2.0),(180,-2.0)],
  has_calib=True)

S("39_87", dict(trace="39_87.jpg", eeg1="39_87_EEG1.jpg", eeg2="39_87_EEG2.jpg"), 87,
  delta=[(0,2),(12,15),(20,11),(28,12),(35,5),(45,-1),(50,0),(60,1),(70,2),(80,7),(90,2),(100,-1),(110,1),(120,2),(130,2),(140,2),(150,2),(160,2),(165,7),(170,3),(175,2),(180,2)],
  theta=[(0,1),(12,11),(20,8),(28,9),(35,3),(45,-1),(50,-1),(60,0),(70,1),(80,5),(90,1),(100,-1),(110,0),(120,1),(130,1),(140,1),(150,1),(160,1),(165,5),(170,2),(175,1),(180,1)],
  alpha=[(0,1),(5,5),(10,9),(15,10),(20,9),(25,9),(28,9),(35,8),(40,8),(45,8),(50,8),(60,8),(70,8),(80,8),(90,8),(100,8),(110,8),(120,8),(130,8),(140,8),(150,8),(160,9),(170,8),(180,8)],
  beta=beta_39,
  calm=[(50,-0.5),(60,-1.5),(70,-1.8),(80,-2.0),(90,-1.8),(100,-1.0),(110,-1.8),(120,-2.0),(130,-1.9),(140,-2.0),(150,-1.8),(160,-1.0),(170,-1.8),(180,-2.0)],
  has_calib=True)

S("40_78", dict(trace="40_78.jpg", eeg1="40_78_EEG1.jpg", eeg2="40_78_EEG2.jpg"), 78,
  delta=[(0,10),(10,2),(20,8),(30,2),(40,3),(50,2),(60,3),(65,2),(75,7),(85,1),(95,2),(105,1),(110,2),(120,-1),(125,1),(135,2)],
  theta=[(0,8),(10,2),(20,7),(30,1),(40,2),(50,1),(60,2),(65,1),(75,5),(85,0),(95,1),(105,0),(110,1),(120,-1),(125,0),(135,1)],
  alpha=[(0,6),(10,4),(20,5),(30,3),(40,4),(50,3),(60,4),(65,3),(75,5),(85,2),(95,3),(105,2),(110,3),(120,1),(125,2),(135,3)],
  beta=beta_40,
  calm=[(45,-0.3),(55,-1.0),(65,-1.5),(75,-1.0),(85,-0.5),(95,-1.5),(105,-2.0),(115,-1.8),(125,-1.2),(135,-1.5)],
  has_calib=True)

S("41_97", dict(trace="41_97.jpg", eeg1="41_97_EEG1.jpg", eeg2="41_97_EEG2.jpg"), 97,
  delta=[(0,13),(10,8),(20,2),(25,-2),(30,0),(35,5),(40,10),(45,12),(50,13),(55,12),(60,9),(65,6),(70,4),(80,3),(90,3),(100,3),(110,7),(120,4),(130,3),(140,3),(150,3),(160,3),(170,3)],
  theta=[(0,11),(10,7),(20,1),(25,-2),(30,-1),(35,4),(40,9),(45,11),(50,10),(55,9),(60,7),(65,5),(70,3),(80,2),(90,2),(100,2),(110,6),(120,3),(130,2),(140,2),(150,2),(160,2),(170,2)],
  alpha=[(0,7),(5,6),(10,6),(15,5),(20,5),(25,5),(30,6),(35,7),(40,8),(45,9),(50,9),(55,8),(60,8),(70,7),(80,7),(90,7),(100,7),(110,8),(120,7),(130,7),(140,7),(150,8),(160,9),(170,8)],
  beta=beta_41,
  calm=[(45,0.5),(50,1.0),(55,0.8),(60,0.0),(65,-1.0),(70,-1.6),(80,-2.0),(100,-2.0),(120,-2.0),(140,-2.0),(160,-2.0),(170,-2.0)],
  has_calib=True)

S("42_32", dict(trace="42_32.jpg", eeg1="42_32_EEG1.jpg", eeg2="42_32_EEG2.jpg"), 32,
  delta=[(0,18),(10,9),(15,4),(20,10),(25,9),(30,7),(35,5),(40,9),(45,2),(50,0),(60,-1),(70,0),(80,1),(90,2),(100,2),(110,3),(120,5),(130,3),(140,2),(150,3),(160,9),(165,7),(170,3)],
  theta=[(0,17),(10,8),(15,3),(20,9),(25,8),(30,6),(35,4),(40,8),(45,1),(50,-1),(60,-1),(70,0),(80,1),(90,1),(100,2),(110,2),(120,4),(130,2),(140,1),(150,2),(160,7),(165,6),(170,3)],
  alpha=[(0,13),(5,11),(10,9),(15,9),(20,9),(25,9),(30,8),(35,8),(40,8),(45,8),(50,8),(60,8),(70,8),(80,8),(90,8),(100,8),(110,8),(120,8),(130,8),(140,9),(150,8),(160,9),(170,8)],
  beta=beta_42,
  calm=[(45,0.5),(55,0.4),(65,0.3),(75,0.2),(85,0.3),(95,0.1),(105,0.0),(115,-0.3),(125,-0.5),(135,-0.5),(145,-1.0),(155,-1.5),(165,-1.8)],
  has_calib=True)

S("43_59", dict(trace="43_59.jpg", eeg1="43_59_EEG1.jpg", eeg2="43_59_EEG2.jpg"), 59,
  delta=[(0,3),(5,10),(10,14),(15,17),(18,14),(20,8),(25,10),(28,9),(30,13),(33,17),(35,18.5),(38,17),(40,14),(45,5),(50,2),(55,1),(60,4),(65,5),(70,2),(75,2),(80,2),(85,2),(90,2),(95,2),(100,1),(105,2),(110,3),(115,5),(120,8),(125,9),(130,7),(135,5),(140,2),(145,2),(150,2),(155,5),(160,8),(165,8),(170,8)],
  theta=[(0,2),(5,9),(10,13),(15,14.5),(18,11),(20,8),(25,9),(28,8.5),(30,11),(33,14),(35,15),(38,13),(40,9),(45,2),(50,1),(55,1),(60,2),(65,3),(70,1),(75,1),(80,1),(85,2),(90,2),(95,2),(100,1),(105,1),(110,2),(115,3),(120,5),(125,6),(130,4),(135,3),(140,1),(145,1),(150,2),(155,4),(160,5),(165,5),(170,5)],
  alpha=[(0,11),(5,9),(10,8),(15,9),(20,12),(25,10),(28,8),(35,8),(40,8),(45,8),(50,8),(60,8),(70,8),(80,8),(90,8),(100,8),(110,8),(120,8),(130,9),(140,8),(150,8),(160,9),(170,8)],
  beta=beta_46,
  calm=[(45,0.0),(50,0.8),(55,0.5),(60,0.0),(65,-0.5),(70,0.0),(75,-0.3),(80,0.3),(85,-0.2),(90,0.5),(95,0.0),(100,-0.5),(105,0.0),(110,0.3),(115,-0.3),(120,0.5),(125,0.8),(130,0.3),(135,-0.3),(140,-0.5),(145,-0.8),(150,-0.5),(155,-1.0),(160,-1.5),(165,-1.0),(170,-0.8)],
  has_calib=True)

# --- 3 new calibration sessions ---
S("23_85", s23_files, s23_badge, delta=s23_delta, theta=s23_theta,
  alpha=[(0,7),(15,5),(30,7),(35,9),(45,11),(55,6),(70,8),(80,9),(90,13),(95,11),(100,8),(110,9),(120,9),(140,9),(160,10)],
  beta=beta_23, calm=s23_calm, has_calib=True, dwell=s23_dwell)

S("27_97", s27_files, s27_badge, delta=s27_delta, theta=s27_theta,
  alpha=[(0,7),(15,6),(30,9),(45,9),(60,8),(75,9),(90,10),(100,9),(110,10),(120,9),(135,9),(150,9)],
  beta=beta_27, calm=s27_calm, has_calib=True, dwell=s27_dwell)

S("33_100", s33_files, s33_badge, delta=s33_delta, theta=s33_theta,
  alpha=[(0,9),(15,10),(30,9),(45,8),(60,11),(75,10),(85,11),(95,10),(110,9),(125,11),(140,9),(145,10)],
  beta=beta_33, calm=s33_calm, has_calib=True, dwell=s33_dwell)

# --- 3 no-calibration sessions ---
S("17_44", dict(trace="17_44.jpg", eeg="18_44_EEG.jpg"), 44,
  delta=[(50,8),(60,4),(70,2),(75,13),(80,8),(85,3),(90,4),(95,3),(100,4),(105,3),(110,2),(115,0.5),(120,2),(125,5),(130,7),(135,9),(140,8),(145,6),(150,3),(155,1),(160,0.5),(165,2),(170,4),(175,5)],
  theta=[(50,5),(60,3),(70,2),(75,8),(80,6),(85,3),(90,4),(95,3),(100,3),(105,2),(110,2),(115,2),(120,3),(125,4),(130,5),(135,5.5),(140,5.5),(145,4),(150,2),(155,1),(160,2),(165,3),(170,4),(175,5)],
  alpha=[(50,9),(70,8),(90,8),(110,8),(130,8),(150,8),(170,8)],
  beta=beta_17,
  calm=[(50,0.3),(60,0.3),(70,0.3),(80,0.3),(90,0.3),(100,0.3),(110,0.2),(115,0.0),(120,-1.0),(125,-1.8),(130,-2.0),(140,-2.0),(150,-2.0),(160,-2.0),(170,-2.0),(175,-1.5),(180,-1.3)],
  has_calib=False)

S("5_Dolphin", dolphin_files, dolphin_badge, delta=dolphin_delta, theta=dolphin_theta,
  alpha=[(55,8),(70,8),(90,8),(110,8),(130,8),(150,8),(170,8)],
  beta=beta_dolphin, calm=dolphin_calm, has_calib=False)

S("15_94", s15_files, s15_badge, delta=s15_delta, theta=s15_theta,
  alpha=[(55,8),(70,8),(90,8),(110,8),(130,8),(150,8),(170,8)],
  beta=beta_s15, calm=s15_calm, has_calib=False)

dt = 2.5
with pd.ExcelWriter('SystemID_Signals_2026-07-28_v2.xlsx', engine='openpyxl') as writer:
    readme_rows = [
        ["Dataset", "SystemID_Signals_2026-07-28_v2"],
        ["Purpose", "Fine-grain input/output signal data for system identification: delta(t), theta(t), alpha(t), beta(t) as inputs, calm(t) as output, for all 13 sessions collected so far."],
        ["Method", "Visual digitization from Muse app screenshots, gridline-anchored. delta/theta/alpha re-verified directly from source images; beta added this pass using the same method."],
        ["gamma", "Still NOT included -- confirmed not material to this analysis and not separately digitized (rides close to beta per user note)."],
        ["has_calibration_phase", "TRUE for the 10 sessions with a genuine t=0 calibration-window capture; FALSE for 17_44, 5_Dolphin, and 15_94, whose screenshots only cover the post-calibration portion."],
        ["calm_relative", "Digitized from the white 'Mind' trace line. ARBITRARY relative units: approx -2=deep Calm, 0=Neutral centerline (validated as the true Calm/Neutral boundary), +2=high Active. Sign convention: negative=calm."],
        ["badge_pct", "The app's reported Calm badge percentage; formula floor(100*calm_s/(active_s+neutral_s+calm_s)) has been validated exactly against every session's dwell breakdown so far (13/13)."],
        ["dwell_active_s / dwell_neutral_s / dwell_calm_s", "Reported dwell-time breakdown from the trace screenshot, where available."],
        ["Key finding (2026-07-28)", "Testing e(t)=delta_z+theta_z-beta_z (beta with NEGATIVE weight) against the 10 calibration sessions reduced total badge-prediction SSE from 12331 to 7756 (~37%), mainly by correcting previously under-predicted sessions (33_100, 23_85, 41, 38). Likely reflects beta acting as a time-in-session/settling proxy rather than a true independent input -- flagged as correlational, not yet mechanistic."],
        ["Caveat", "Careful manual/visual digitization, not automated pixel extraction. Absolute dB values are approximate (~1dB); relative shape and timing are the more reliable signal."],
        ["Sessions", ", ".join(SESSIONS.keys())],
    ]
    pd.DataFrame(readme_rows, columns=["Field","Value"]).to_excel(writer, sheet_name="README", index=False)

    for sid, d in SESSIONS.items():
        t_end = d['delta'][-1][0]
        t0 = d['delta'][0][0]
        d_series = [(t,v) for t,v in interp(d['delta'], dt, t_end) if t>=t0]
        t_series = [(t,v) for t,v in interp(d['theta'], dt, t_end) if t>=t0]
        a_series = [(t,v) for t,v in interp(d['alpha'], dt, d['alpha'][-1][0]) if t>=d['alpha'][0][0]]
        b_series = [(t,v) for t,v in interp(d['beta'], dt, d['beta'][-1][0]) if t>=d['beta'][0][0]]

        df_eeg = pd.DataFrame({"t_s":[t for t,_ in d_series],
                                "delta_dB":[round(v,2) for _,v in d_series],
                                "theta_dB":[round(v,2) for _,v in t_series]})
        df_alpha = pd.DataFrame({"t_s":[t for t,_ in a_series], "alpha_dB":[round(v,2) for _,v in a_series]})
        df_beta = pd.DataFrame({"t_s":[t for t,_ in b_series], "beta_dB":[round(v,2) for _,v in b_series]})
        df = pd.merge(df_eeg, df_alpha, on="t_s", how="outer")
        df = pd.merge(df, df_beta, on="t_s", how="outer")

        calm_pts = d['calm']
        calm_interp = interp_range(calm_pts, dt, calm_pts[0][0], calm_pts[-1][0])
        df_calm = pd.DataFrame({"t_s":[t for t,_ in calm_interp], "calm_relative":[round(v,3) for _,v in calm_interp]})
        df = pd.merge(df, df_calm, on="t_s", how="outer").sort_values("t_s").reset_index(drop=True)

        df.insert(0, "legacy_sid", sid)
        for k,v in d['files'].items():
            df.insert(1, f"source_{k}", v)
        df["badge_pct"] = d['badge']
        df["has_calibration_phase"] = d['has_calib']
        if d['dwell']:
            df["dwell_active_s"] = d['dwell']['active']
            df["dwell_neutral_s"] = d['dwell']['neutral']
            df["dwell_calm_s"] = d['dwell']['calm']

        sheet = sid[:31]
        df.to_excel(writer, sheet_name=sheet, index=False)

print("wrote SystemID_Signals_2026-07-28_v2.xlsx with", len(SESSIONS), "sessions")

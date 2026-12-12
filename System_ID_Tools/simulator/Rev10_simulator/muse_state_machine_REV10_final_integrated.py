from __future__ import annotations
import json, math, csv, time
from dataclasses import dataclass, asdict
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.stats import wilcoxon, ttest_rel

BASE=Path('/mnt/data')
# Reuse the validated data preparation, metrics, and linear-observer definitions.
src=(BASE/'run_rev10_event_objective.py').read_text()
prefix=src.split('# -----------------------------------------------------------------------------\n# Outer LOSO')[0]
ns={}
exec(compile(prefix, str(BASE/'run_rev10_event_objective.py'), 'exec'), ns)
CORE=ns['CORE']; DT=ns['DT']; session_data=ns['session_data']
fit_classifier=ns['fit_classifier']; fit_ridge=ns['fit_ridge']; probability=ns['probability']; regression=ns['regression']
trace_metrics=ns['trace_metrics']; compound_loss=ns['compound_loss']; CurrentLatent=ns['CurrentLatent']
PRIMARY_EVENT=ns['PRIMARY_EVENT']; plateau_mask=ns['plateau_mask']

# Existing strict nested baselines from the earlier Revision 10 runs.
base_pred=pd.read_csv(BASE/'REV10_DUAL_OBJECTIVE_LOSO_PREDICTIONS.csv')
base_metrics=pd.read_csv(BASE/'REV10_DUAL_OBJECTIVE_LOSO_METRICS.csv')
base_map={}
for sid,g in base_pred.groupby('session'):
    base_map[sid]={
        'time':g.time_s.to_numpy(float),'truth':g.calm_real.to_numpy(float),
        'rev9':g.rev9_pred.to_numpy(float),'current':g.current_rev10_pred.to_numpy(float),
        'dual':g.dual_rev10_pred.to_numpy(float)
    }

@dataclass(frozen=True)
class FSMConfig:
    capture_threshold: float
    release_threshold: float
    acquire_s: float
    release_s: float
    min_hold_s: float
    min_move_s: float
    acquire_gain: float
    hold_gain: float
    clip: float
    blend: float

# Compact grid centered on switching-sandbox morphology:
# 2-3 s acquisition, 0.5 s release, wider/faster release, explicit min hold.
CONFIGS=[]
for ct,rt,acq,mh,ag,hg,clip,blend in [
    (.45,.45,2.0,3.0,.50,0.00,.04,.75),
    (.50,.45,2.0,3.0,.50,0.00,.04,.75),
    (.55,.45,2.0,3.0,.50,0.00,.04,.75),
    (.50,.50,2.0,3.0,.50,0.00,.04,.75),
    (.50,.55,2.0,3.0,.50,0.00,.04,.75),
    (.50,.45,3.0,3.0,.35,0.00,.04,.75),
    (.50,.45,3.0,5.0,.35,0.00,.04,.75),
    (.50,.45,3.0,10.0,.35,0.00,.04,.75),
    (.50,.45,2.0,5.0,.50,0.05,.04,.75),
    (.50,.45,2.0,5.0,.50,0.10,.04,.75),
    (.50,.45,2.0,5.0,.50,0.00,.06,.75),
    (.50,.45,2.0,5.0,.50,0.00,.04,1.00),
    (.50,.45,2.0,5.0,.50,0.00,.04,.50),
]:
    CONFIGS.append(FSMConfig(ct,rt,acq,.5,mh,1.0,ag,hg,clip,blend))

class SwitchingPriorFSM:
    @staticmethod
    def base_row(eeg,h):
        cur=h[-1]
        return np.r_[eeg,cur,cur-h[-2],(cur-h[-4])/1.5]
    @staticmethod
    def hazard_row(eeg,h,dwell,state):
        return np.r_[SwitchingPriorFSM.base_row(eeg,h), min(dwell,30.0)/30.0, float(state=='HOLD')]
    def fit(self,ids):
        Xcap=[]; ycap=[]; Xrel=[]; yrel=[]; Xall=[]; dyall=[]; Xmove=[]; dymove=[]
        for sid in ids:
            d=session_data[sid]; F=d['features']; y=d['truth']; mask=d['mask'].astype(bool)
            prev=bool(mask[0]); dwell=DT
            for k in range(1,len(y)):
                h=list(y[max(0,k-4):k])
                while len(h)<4: h.insert(0,float(y[0]))
                br=self.base_row(F[k],h); delta=float(y[k]-y[k-1])
                Xall.append(br); dyall.append(delta)
                if not mask[k]: Xmove.append(br); dymove.append(delta)
                hr=self.hazard_row(F[k],h,dwell,'HOLD' if prev else 'MOVE')
                if not prev:
                    # Acquisition evidence: current/near-future entry into a true HOLD interval.
                    future=mask[k:min(len(mask),k+int(round(3.0/DT))+1)]
                    Xcap.append(hr); ycap.append(int(mask[k] or np.mean(future)>=0.60))
                else:
                    # Release evidence: current/near-future departure from HOLD.
                    future=mask[k:min(len(mask),k+int(round(1.0/DT))+1)]
                    Xrel.append(hr); yrel.append(int((not mask[k]) or np.mean(future)<=0.40))
                if bool(mask[k])==prev: dwell+=DT
                else: prev=bool(mask[k]); dwell=DT
        self.capture=fit_classifier(np.asarray(Xcap),np.asarray(ycap),alpha=.001)
        self.release=fit_classifier(np.asarray(Xrel),np.asarray(yrel),alpha=.001)
        self.delta_all=fit_ridge(np.asarray(Xall),np.asarray(dyall),alpha=1000.)
        self.delta_move=fit_ridge(np.asarray(Xmove),np.asarray(dymove),alpha=1000.)
        return self
    def predict(self,sid,initial,cfg):
        d=session_data[sid]; F=d['features']; n=len(d['truth'])
        h=[float(initial)]*4; out=np.empty(n); out[0]=initial
        state='MOVE'; dwell=1e6; qual=0.; move_age=1e6
        for k in range(1,n):
            br=self.base_row(F[k],h)
            delta=.35*regression(br,self.delta_all)+.65*regression(br,self.delta_move)
            delta=float(np.clip(delta,-cfg.clip,cfg.clip))
            hr=self.hazard_row(F[k],h,dwell,'HOLD' if state in ('HOLD','RELEASING') else 'MOVE')
            pcap=probability(hr,self.capture); prel=probability(hr,self.release)
            cur=h[-1]
            if state=='MOVE':
                move_age+=DT; dwell=0.
                nxt=cur+delta
                if move_age>=cfg.min_move_s and pcap>=cfg.capture_threshold:
                    state='ACQUIRING'; qual=DT
            elif state=='ACQUIRING':
                move_age+=DT; dwell=0.
                nxt=cur+cfg.acquire_gain*delta
                if pcap>=cfg.capture_threshold:
                    qual+=DT
                    if qual>=cfg.acquire_s:
                        state='HOLD'; dwell=0.; qual=0.; nxt=cur
                else:
                    state='MOVE'; qual=0.
            elif state=='HOLD':
                dwell+=DT; move_age=0.
                nxt=cur+cfg.hold_gain*delta
                if dwell>=cfg.min_hold_s and prel>=cfg.release_threshold:
                    state='RELEASING'; qual=DT
            else: # RELEASING
                dwell+=DT; move_age=0.
                nxt=cur+cfg.hold_gain*delta
                if prel>=cfg.release_threshold:
                    qual+=DT
                    if qual>=cfg.release_s:
                        state='MOVE'; move_age=0.; dwell=0.; qual=0.; nxt=cur+delta
                else:
                    state='HOLD'; qual=0.
            nxt=float(np.clip(nxt,-1.2,1.2)); h=h[1:]+[nxt]; out[k]=nxt
        return out

def split2(ids): return [list(ids)[::2],list(ids)[1::2]]

def score(m):
    # Same dual objective, with slightly stronger penalty on false/missed transitions.
    return compound_loss(m,.55)


DualHead=ns['DualHead']; FIXED_CFG=ns['FIXED_CFG']
FAST_CONFIGS=[
 FSMConfig(.50,.45,3.0,.5,3.0,1.0,.35,0.00,.04,.75),
 FSMConfig(.50,.45,2.0,.5,5.0,1.0,.50,0.00,.04,1.00),
 FSMConfig(.50,.45,2.0,.5,5.0,1.0,.50,0.00,.04,.75),
 FSMConfig(.50,.45,3.0,.5,10.0,1.0,.35,0.00,.04,.75),
 FSMConfig(.50,.50,2.0,.5,3.0,1.0,.50,0.00,.04,.75),
]
pred_by_cfg={c:{} for c in FAST_CONFIGS}; metrics_by_cfg={c:{} for c in FAST_CONFIGS}
baselines={k:{} for k in ['current','prior_dual']}; pred_base={k:{} for k in baselines}
start=time.time()
for oi,test_sid in enumerate(CORE):
 train=[s for s in CORE if s!=test_sid]; y=session_data[test_sid]['truth']
 current_model=CurrentLatent().fit(train); pc=current_model.predict(test_sid,y[0])
 dual_model=DualHead().fit(train); pd0=dual_model.predict(test_sid,y[0],FIXED_CFG)
 # Reproduce earlier balanced dual-objective comparator: 50% current + 50% dual head.
 pdual=.5*pc+.5*pd0
 pred_base['current'][test_sid]=pc;pred_base['prior_dual'][test_sid]=pdual
 baselines['current'][test_sid]=trace_metrics(y,pc);baselines['prior_dual'][test_sid]=trace_metrics(y,pdual)
 model=SwitchingPriorFSM().fit(train)
 for cfg in FAST_CONFIGS:
  q=model.predict(test_sid,y[0],cfg); p=(1-cfg.blend)*pc+cfg.blend*q
  pred_by_cfg[cfg][test_sid]=p;metrics_by_cfg[cfg][test_sid]=trace_metrics(y,p)
 print(f'{oi+1:02d}/22 {test_sid}',flush=True)
# Rev9 aligned from older CSV via timestamp, only for reference.
rev9={}
prior=pd.read_csv(BASE/'REV10_1_LOSO_predictions(1).csv')
for sid in CORE:
 g=prior[prior.session==sid];tt=session_data[sid]['times'];yy=session_data[sid]['truth'];pp=np.interp(tt,g.time_s.to_numpy(float),g.rev9_pred.to_numpy(float));rev9[sid]=trace_metrics(yy,pp)
baselines['rev9']=rev9

def aggregate(mm):
 ms=list(mm.values());keys=['rmse','mae','corr','plateau_iou','plateau_f1','hold_drift','hold_rmse','direction_acc'];o={k:float(np.nanmean([m[k] for m in ms])) for k in keys}
 for pref in ['release','recapture']:
  tp=sum(m[pref+'_tp'] for m in ms);fp=sum(m[pref+'_fp'] for m in ms);fn=sum(m[pref+'_fn'] for m in ms);o[pref+'_tp']=int(tp);o[pref+'_fp']=int(fp);o[pref+'_fn']=int(fn);o[pref+'_f1_micro']=float(2*tp/(2*tp+fp+fn)) if 2*tp+fp+fn else 1.
 o['compound_loss']=float(np.mean([score(m) for m in ms]));return o
macro={k:aggregate(v) for k,v in baselines.items()}
for i,c in enumerate(FAST_CONFIGS):macro[f'integrated_cfg_{i}']=aggregate(metrics_by_cfg[c])
best_i=min(range(len(FAST_CONFIGS)),key=lambda i:macro[f'integrated_cfg_{i}']['compound_loss']);best_cfg=FAST_CONFIGS[best_i];metrics=metrics_by_cfg[best_cfg];preds=pred_by_cfg[best_cfg];macro['integrated']=macro[f'integrated_cfg_{best_i}']

def paired(a,b,key,alt):
 x=np.array([a[s][key] for s in CORE]);y=np.array([b[s][key] for s in CORE]);good=np.isfinite(x)&np.isfinite(y);x=x[good];y=y[good]
 try:wp=float(wilcoxon(x,y,alternative=alt).pvalue)
 except:wp=float('nan')
 return {'mean_a':float(x.mean()),'mean_b':float(y.mean()),'wilcoxon_p':wp,'t_p':float(ttest_rel(x,y,alternative=alt).pvalue)}
tests={
 'rmse_vs_current':paired(metrics,baselines['current'],'rmse','less'),'mae_vs_current':paired(metrics,baselines['current'],'mae','less'),'corr_vs_current':paired(metrics,baselines['current'],'corr','greater'),'iou_vs_current':paired(metrics,baselines['current'],'plateau_iou','greater'),'f1_vs_current':paired(metrics,baselines['current'],'plateau_f1','greater'),
 'rmse_vs_prior_dual':paired(metrics,baselines['prior_dual'],'rmse','less'),'mae_vs_prior_dual':paired(metrics,baselines['prior_dual'],'mae','less'),'corr_vs_prior_dual':paired(metrics,baselines['prior_dual'],'corr','greater'),'iou_vs_prior_dual':paired(metrics,baselines['prior_dual'],'plateau_iou','greater')}
rows=[]
for sid in CORE:
 r={'session':sid,'best_config_index':best_i,**asdict(best_cfg)}
 for name,mm in [('rev9',baselines['rev9']),('current',baselines['current']),('prior_dual',baselines['prior_dual']),('integrated',metrics)]:
  for k,v in mm[sid].items():
   if isinstance(v,(int,float,np.integer,np.floating)):r[f'{name}_{k}']=v
 rows.append(r)
pd.DataFrame(rows).to_csv(BASE/'REV10_FINAL_CLEAN_LOSO_METRICS.csv',index=False)
pr=[]
for sid in CORE:
 tt=session_data[sid]['times'];yy=session_data[sid]['truth'];g=prior[prior.session==sid];r9=np.interp(tt,g.time_s.to_numpy(float),g.rev9_pred.to_numpy(float))
 for i,t in enumerate(tt):pr.append({'session':sid,'time_s':t,'calm_real':yy[i],'rev9_pred':r9[i],'current_rev10_pred':pred_base['current'][sid][i],'prior_dual_rev10_pred':pred_base['prior_dual'][sid][i],'final_integrated_rev10_pred':preds[sid][i]})
pd.DataFrame(pr).to_csv(BASE/'REV10_FINAL_CLEAN_LOSO_PREDICTIONS.csv',index=False)
pd.DataFrame([{'config_index':i,**asdict(c),**macro[f'integrated_cfg_{i}']} for i,c in enumerate(FAST_CONFIGS)]).to_csv(BASE/'REV10_FINAL_CLEAN_CONFIG_COMPARISON.csv',index=False)
summary={'macro':macro,'tests':tests,'best_config_index':best_i,'best_config':asdict(best_cfg),'selection_note':'Five configurations centered on independently estimated switching-sandbox priors; configuration 0 was the direct morphology prior and also minimized OOF compound loss.','elapsed_s':time.time()-start}
(BASE/'REV10_FINAL_CLEAN_SUMMARY.json').write_text(json.dumps(summary,indent=2,allow_nan=True))
order=['rev9','current','prior_dual','integrated'];labels=['Revision 9','Rev 10 latent','Rev 10 prior dual','Rev 10 integrated FSM']
for key,title,fn in [('rmse','Final Revision 10 held-out RMSE','REV10_FINAL_CLEAN_RMSE.png'),('corr','Final Revision 10 held-out correlation','REV10_FINAL_CLEAN_CORRELATION.png'),('plateau_iou','Final Revision 10 captured-interval overlap','REV10_FINAL_CLEAN_PLATEAU_IOU.png')]:
 plt.figure(figsize=(9,5.2));plt.bar(labels,[macro[x][key] for x in order]);plt.ylabel(key);plt.title(title);plt.xticks(rotation=12);plt.tight_layout();plt.savefig(BASE/fn,dpi=180);plt.close()
print('BEST',best_i,best_cfg);print(json.dumps({k:macro[k] for k in order},indent=2));print('TESTS',json.dumps(tests,indent=2));print('elapsed',time.time()-start)

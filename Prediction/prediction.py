"""Reconstructed internal validation from an authorized KNHANES context file.
No participant-level predictions, covariates, or identifiers are exported.
See README.md for method and execution details.
"""
import argparse, os, platform
from pathlib import Path
for var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[var] = "1"
import numpy as np
import pandas as pd
from scipy.special import expit, logit
from scipy.optimize import brentq, root
import scipy, sklearn, xgboost
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.preprocessing import OneHotEncoder
from sklearn.metrics import average_precision_score, roc_auc_score, brier_score_loss
from xgboost import XGBClassifier

SEED = 20261023
DRAWS = 1000
INPUTS = dict(baseline=[], sitting_only=["sedentary_hours"],
              activity_only=["active"], both=["sedentary_hours","active"])
CATEGORICAL = ["sex","income_4cat","education_4cat","year"]
METRICS = ["AUROC", "AP", "Brier", "Calibration_in_large", "Calibration_slope"]
ALGORITHMS = ("XGB", "Logistic")

def fit_models(a):
    y = a.high_stress.to_numpy(int)
    w = a.wt_pool_6yr.to_numpy(float)
    clusters = a.psu.to_numpy()
    split = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
    oof = {(alg, key): np.full(len(y), np.nan) for alg in ALGORITHMS for key in INPUTS}
    visits = np.zeros(len(y),int)
    folds = []
    for fold, (tr, te) in enumerate(split.split(a, y, groups=clusters),1):
        visits[te] += 1
        overlap = set(clusters[tr]) & set(clusters[te])
        assert not overlap
        folds.append([len(a),fold,len(tr),len(te),len(np.unique(clusters[te])),
                      len(overlap),int(y[te].sum())])
        c = a[CATEGORICAL].to_numpy()
        enc = OneHotEncoder(handle_unknown="ignore", sparse_output=False).fit(c[tr])
        full = enc.transform(c)
        # Remove the first level per categorical variable for logistic identifiability.
        first = np.cumsum([0]+[len(k) for k in enc.categories_[:-1]])
        reference = np.delete(full,first,axis=1)
        sw = w[tr]/w[tr].mean()
        for key, predictors in INPUTS.items():
            x = a[["age"]+predictors].to_numpy(float)
            xb = np.column_stack((x,full))
            model = XGBClassifier(objective="binary:logistic", n_estimators=200,
                                  max_depth=2, learning_rate=.03, min_child_weight=10,
                                  reg_lambda=5, tree_method="hist", random_state=SEED,
                                  n_jobs=1, device="cpu")
            model.fit(xb[tr], y[tr], sample_weight=sw)
            oof["XGB",key][te] = model.predict_proba(xb[te])[:,1]
            # Center continuous predictors in training data, with an unpenalized intercept.
            xl = np.column_stack((x-x[tr].mean(0),reference))
            lm = LogisticRegression(penalty=None, fit_intercept=True, solver="newton-cholesky",
                                    tol=1e-10, max_iter=100)
            lm.fit(xl[tr], y[tr], sample_weight=sw)
            assert lm.n_iter_[0] < 100
            oof["Logistic",key][te] = lm.predict_proba(xl[te])[:,1]
    assert np.all(visits==1)
    assert all(((v>0)&(v<1)).all() for v in oof.values())
    return pd.DataFrame(folds,columns=["n","fold","n_train","n_validation","n_validation_psu",
                                        "psu_overlap","events_validation"]), oof

def rank_metrics(y,p,w):
    return np.array([roc_auc_score(y,p,sample_weight=w),
                     average_precision_score(y,p,sample_weight=w),
                     brier_score_loss(y,p,sample_weight=w)])

def bootstrap_weights(a):
    # Sample m_h PSUs with replacement within each represented stratum of the
    # validation sample. Each PSU's multiplicity applies to all its participants.
    pairs = a[["kstrata","psu"]].drop_duplicates().sort_values(["kstrata","psu"])
    assert pairs.psu.is_unique
    psu_index = pd.Index(pairs.psu).get_indexer(a.psu)
    assert (psu_index>=0).all()
    rng = np.random.default_rng(SEED)
    counts = np.empty((DRAWS,len(pairs)),np.int16)
    j=0
    sizes = pairs.groupby("kstrata",sort=True).size().to_numpy()
    for m in sizes:
        counts[:,j:j+m] = rng.multinomial(int(m),np.repeat(1/m,m),size=DRAWS)
        j+=m
    assert j==len(pairs) and (counts.sum(1)==j).all()
    print("N, PSU, strata, singleton strata:",len(a),j,len(sizes),int((sizes==1).sum()),flush=True)
    return counts, psu_index

def weighted_metrics(y,p,w):
    # w rows contain a block of bootstrap replicate weights for the same predictions.
    # Collapse ties before accumulating weighted ROC trapezoids and AP step increments.
    order = np.argsort(-p,kind="stable")
    starts = np.r_[0,1+np.flatnonzero(np.diff(p[order]))]
    events = np.add.reduceat((w*y)[:,order],starts,axis=1)
    non = np.add.reduceat((w*(1-y))[:,order],starts,axis=1)
    tp = np.cumsum(events,axis=1)
    fp = np.cumsum(non,axis=1)
    auc = np.sum((tp-.5*events)*non,axis=1)/(tp[:,-1]*fp[:,-1])
    precision = np.divide(tp,tp+fp,out=np.zeros_like(tp),where=(tp+fp)>0)
    ap = (precision*events).sum(1)/tp[:,-1]
    brier = (w@((y-p)**2))/w.sum(1)
    # Weighted logistic intercept with logit(p) as fixed offset.
    z = logit(p)
    inter = np.zeros((w.shape[0],1))
    for i in range(30):
        q = expit(z+inter)
        step = (w*(y-q)).sum(1)/(w*q*(1-q)).sum(1)
        inter[:,0] += step
        if np.max(abs(step)) < 1e-10: break
    else: raise RuntimeError("calibration-in-the-large failed")
    # Weighted logistic regression on logit(p), freely estimated intercept and slope.
    b0,b1 = inter.copy(),np.ones_like(inter)
    for i in range(30):
        q = expit(b0+b1*z)
        r = w*(y-q)
        s = w*q*(1-q)
        s00,s01,s11 = s.sum(1), s@z, s@(z*z)
        det = s00*s11-s01*s01
        d0,d1 = r.sum(1),r@z
        updates = np.column_stack(((s11*d0-s01*d1)/det,(s00*d1-s01*d0)/det))
        b0[:,0] += updates[:,0]
        b1[:,0] += updates[:,1]
        if np.max(abs(updates)) < 1e-10: break
    else: raise RuntimeError("calibration slope failed")
    return np.column_stack((auc,ap,brier,inter,b1))

def check_metrics(y,p,w,values):
    # Independent scikit-learn scores and SciPy equation solvers.
    np.testing.assert_allclose(values[:3],rank_metrics(y,p,w),atol=1e-11,rtol=0)
    z = logit(p)
    alpha = brentq(lambda a: w@(y-expit(z+a)),-30,30)
    X = np.column_stack([np.ones(len(y)),z])
    fit = root(lambda b: X.T@(w*(y-expit(X@b))), [0.,1.])
    assert fit.success
    np.testing.assert_allclose(values[3:], [alpha,fit.x[1]], atol=1e-8, rtol=0)

def score(a,oof):
    y = a.high_stress.to_numpy(int)
    wt = a.wt_pool_6yr.to_numpy(float)
    counts,index = bootstrap_weights(a)
    rows = {}
    for key,p in oof.items():
        obs = weighted_metrics(y,p,wt[None,:])
        check_metrics(y,p,wt,obs[0])
        boot = []
        for i in range(0,DRAWS,40):
            w = wt*counts[i:i+40,index]
            m = weighted_metrics(y,p,w)
            if i==0:
                check_metrics(y,p,w[0],m[0])
            boot.append(m)
        rows[key] = np.vstack([obs,*boot])
        assert rows[key].shape == (1+DRAWS,len(METRICS)) and np.isfinite(rows[key]).all()
    return rows

def summarize(n,rows):
    result = []
    def add(k,ref=None):
        v = rows[k] if ref is None else (rows[k]-rows[ref])[:,:3]
        for j in range(v.shape[1]):
            low,high = np.quantile(v[1:,j],[.025,.975],method="linear")
            r = ref or ("","")
            result.append([n,*k,*r,METRICS[j],v[0,j],low,high])
    for k in rows:
        add(k)
        if k[1]!="baseline": add(k,(k[0],"baseline"))
        if k[1]=="both":
            add(k,(k[0],"sitting_only"))
            add(k,(k[0],"activity_only"))
        if k[0]=="XGB": add(k,("Logistic",k[1]))
    return pd.DataFrame(result,columns=["n","algorithm","inputs","reference_algorithm",
                           "reference_inputs","metric","estimate","lower_95","upper_95"])

def export_figures(folder):
    # Same column names and row order as the original figure inputs.
    scores = pd.read_csv(folder/"performance_8041.csv",float_precision="round_trip")
    perf = scores.query("algorithm == 'XGB'").pivot(index="inputs",columns="metric",values="estimate")
    perf = perf.loc[list(INPUTS),["AUROC","AP","Brier"]]
    perf.index.name="model"
    perf.columns = ["AUROC","average_precision","Brier"]
    perf.to_csv(folder/"XGB_Weighted_Performance.csv")
    dif = pd.read_csv(folder/"paired_differences_8041.csv",float_precision="round_trip")
    ci = dif.query("algorithm == 'XGB' and reference_algorithm == 'XGB'").copy()
    ci["metric"] = ci["metric"].replace({"AP":"average_precision"})
    ci = ci[["inputs","reference_inputs","metric","estimate","lower_95","upper_95"]]
    ci.columns = ["model","reference","metric","delta","CI_low","CI_high"]
    assert len(ci)==15
    ci.to_csv(folder/"XGB_Fixed_OOF_Intervals.csv",index=False)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("context",type=Path)
    p.add_argument("--out",type=Path,default=Path(__file__).resolve().parent/"results")
    args=p.parse_args()
    args.out.mkdir(exist_ok=True,parents=True)
    print("Python",platform.python_version(),"numpy",np.__version__,"pandas",pd.__version__,
          "scipy",scipy.__version__,"scikit-learn",sklearn.__version__,"XGBoost",xgboost.__version__)
    fields = ["analysis_included","keep","high_stress","sedentary_hours","active","age",
              "wt_pool_6yr","kstrata","psu"]+CATEGORICAL
    raw=pd.read_csv(args.context,usecols=fields,dtype={"psu":str})
    for name,n in [("keep",7981),("analysis_included",8041)]:
        a=raw[raw[name].astype(str).str.lower().isin(["true","t","1"])].reset_index(drop=True)
        assert len(a)==n and a.notna().all().all()
        assert a.wt_pool_6yr.gt(0).all() and a.high_stress.isin([0,1]).all()
        if n==7981: assert a.high_stress.sum()==2807
        folds,oof=fit_models(a)
        folds.to_csv(args.out/f"folds_{n}.csv",index=False)
        print(folds.to_string(index=False))
        print("AUROC, AP, Brier",n)
        for key,pred in oof.items():
            print(*key,rank_metrics(a.high_stress.to_numpy(),pred,a.wt_pool_6yr.to_numpy()),flush=True)
        table=summarize(n,score(a,oof))
        table[table.reference_algorithm.eq("")].drop(columns=["reference_algorithm","reference_inputs"]).to_csv(
            args.out/f"performance_{n}.csv",index=False)
        table[table.reference_algorithm.ne("")].to_csv(args.out/f"paired_differences_{n}.csv",index=False)
        print("Wrote results for",n,flush=True)
    export_figures(args.out)
if __name__=="__main__":
    main()

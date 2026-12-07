"""
Early-onset cancer trends, step 2: age-period-cohort (APC) models.

Follows the approach of Downham et al., JNCI 2026 (doi:10.1093/jnci/djaf238):
ages 20-74 in 5-year groups, 5-year periods (ending in 2017), Poisson models
of the case counts with log person-years as offset, compared by deviance
(Clayton & Schifflers, Stat Med 1987;6:469-481).

Models: A (age), AD (age + linear drift), AP (age + period), AC (age +
cohort), APC. In the APC model the linear trend is attributed to cohort:
age and cohort enter as factors and period only as curvature (period
dummies projected orthogonally to a constant and a linear trend). Cohort
effects are returned as incidence rate ratios relative to the 1960 birth
cohort (geometric mean of the 1957.5 and 1962.5 cohorts, because cohort
mid-points fall on half years), with 95% Wald intervals.

Input   data/processed/eo_counts.csv          (from prepare_early_onset.py)
Outputs data/processed/eo_apc_fits.csv         deviances and likelihood-ratio tests
        data/processed/eo_cohort_irr.csv       cohort IRR (95% CI)

Usage
    python src/apc_early_onset.py
"""

from __future__ import annotations

import pathlib
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats

ROOT = pathlib.Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
MODELS = ["A", "AD", "AP", "AC", "APC"]
TESTS = [("A", "AD", "drift"), ("AD", "AP", "period_vs_drift"), ("AD", "AC", "cohort_vs_drift"),
         ("AC", "APC", "period_curv_given_cohort"), ("AP", "APC", "cohort_curv_given_period")]
RUNS = [("Colorectum", [(1, "men"), (2, "women")], None),
        ("Colon", [(1, "men"), (2, "women")], None),
        ("Rectum", [(1, "men"), (2, "women")], None),
        ("Kidney", [(1, "men"), (2, "women")], "no_catalonia"),
        ("Corpus uteri", [(2, "women")], "no_catalonia")]


def apc_data(counts: pd.DataFrame, pop: str, site: str, sex: int) -> pd.DataFrame:
    t = counts[(counts.population == pop) & (counts.site == site) & counts.age.between(5, 15) & (counts.sex == sex)]
    yrs = sorted(t.year.unique()); last = yrs[-1]
    p0 = last - 5 * ((last - yrs[0] + 1) // 5) + 1
    t = t[t.year >= p0].copy()
    t["period"] = p0 + 5 * ((t.year - p0) // 5) + 2
    t["agemid"] = 5 * (t.age - 1) + 2.5
    g = t.groupby(["agemid", "period"], as_index=False)[["cases", "py"]].sum()
    g["cohort"] = g.period - g.agemid
    return g


def design(g: pd.DataFrame, kind: str, ref_cohort: float = 1960) -> pd.DataFrame:
    X = pd.get_dummies(g.agemid.astype(int).astype(str), prefix="a", dtype=float)
    if kind == "AD":
        X["drift"] = (g.period - g.period.mean()) / 5.0
    elif kind == "AP":
        X = X.join(pd.get_dummies(g.period.astype(int).astype(str), prefix="p", dtype=float).iloc[:, 1:])
    elif kind in ("AC", "APC"):
        C = pd.get_dummies(g.cohort.round(1).astype(str), prefix="c", dtype=float)
        ref = min(C.columns, key=lambda c: abs(float(c[2:]) - ref_cohort))   # 1957.5
        X = X.join(C.drop(columns=ref))
        if kind == "APC":
            P = pd.get_dummies(g.period.astype(int).astype(str), dtype=float).values
            pl = np.sort(g.period.unique())
            B = np.column_stack([np.ones(len(pl)), pl - pl.mean()])
            Q = np.linalg.svd(np.eye(len(pl)) - B @ np.linalg.pinv(B))[0][:, :len(pl) - 2]
            X = X.join(pd.DataFrame(P @ Q, columns=[f"pcurv{i}" for i in range(Q.shape[1])], index=g.index))
    return X


def fit(g: pd.DataFrame, kind: str):
    X = design(g, kind)
    return sm.GLM(g.cases, X, family=sm.families.Poisson(), offset=np.log(g.py)).fit(), X


def cohort_irr(r, X) -> pd.DataFrame:
    cols = [c for c in X.columns if c.startswith("c_")]
    allc = np.r_[[float(c[2:]) for c in cols], 1957.5]
    b = np.r_[r.params[cols].values, 0.0]
    V = np.zeros((len(allc),) * 2); V[:-1, :-1] = r.cov_params().loc[cols, cols].values
    i62 = int(np.where(np.isclose(allc, 1962.5))[0][0])
    out = []
    for j, c in enumerate(allc):
        L = np.zeros(len(allc)); L[j] += 1; L[-1] -= 0.5; L[i62] -= 0.5
        est, se = L @ b, np.sqrt(L @ V @ L)
        out.append((c, np.exp(est), np.exp(est - 1.96 * se), np.exp(est + 1.96 * se)))
    return pd.DataFrame(out, columns=["cohort", "irr", "lo95", "hi95"])


def main() -> None:
    warnings.filterwarnings("ignore", category=RuntimeWarning)   # sparse edge cohorts give huge SEs
    counts = pd.read_csv(PROC / "eo_counts.csv")
    pops = list(dict.fromkeys(counts.population))
    fits, irrs = [], []
    for site, sexes, opt in RUNS:
        for pop in pops:
            if opt == "no_catalonia" and pop.startswith("Catalonia"):
                continue
            for sx, sn in sexes:
                g = apc_data(counts, pop, site, sx)
                R = {k: fit(g, k) for k in MODELS}
                dev = {k: (R[k][0].deviance, R[k][0].df_resid) for k in MODELS}
                row = dict(site=site, population=pop, sex=sn, n_cases=int(g.cases.sum()),
                           periods=f"{int(g.period.min() - 2)}-{int(g.period.max() + 2)}")
                for k in MODELS:
                    row[f"dev_{k}"] = round(dev[k][0], 1); row[f"df_{k}"] = int(dev[k][1])
                for a, b, nm in TESTS:
                    d, df = dev[a][0] - dev[b][0], dev[a][1] - dev[b][1]
                    row[f"chi2_{nm}"] = round(d, 1); row[f"p_{nm}"] = stats.chi2.sf(d, df)
                row["AC_better_than_AP"] = dev["AC"][0] < dev["AP"][0]
                fits.append(row)
                ci = cohort_irr(*R["APC"]); ci.insert(0, "sex", sn); ci.insert(0, "population", pop); ci.insert(0, "site", site)
                irrs.append(ci)
    pd.DataFrame(fits).to_csv(PROC / "eo_apc_fits.csv", index=False)
    irr = pd.concat(irrs, ignore_index=True)
    irr.to_csv(PROC / "eo_cohort_irr.csv", index=False)
    print(irr[(irr.site == "Colorectum") & (irr.cohort == 1992.5)].round(2).to_string(index=False))


if __name__ == "__main__":
    main()

"""
Figures 6 and 7: early-onset colorectal cancer (Catalan labels).

    figures/figure6_crc_change_by_age.png    change in incidence since 1990-94, by age group
    figures/figure7_crc_birth_cohort.png     risk by year of birth, relative to people born in 1960

Data
----
data/processed/eo_counts.csv, written by src/prepare_early_onset.py from the
CI5plus detailed data (IARC, version 2024 1.1). Populations: Australia (five
states with constant coverage since 1983), Canada (excluding Quebec, Nova
Scotia and the territories), England and the USA (SEER 9 registries).
Colorectum = ICD-10 C18-C20.

Figure 6
--------
The four populations pooled, men and women together, 1983-2017. For each year
and age group (20-29, 30-39, 40-49, 50-59, 60-74) an age-standardised rate
(Segi world standard population) is computed, smoothed with a three-year
centred moving average and divided by the group's mean rate in 1990-1994.
The series stops in 2016, the last year with a full three-year window.

Figure 7
--------
For each country, a Poisson age-period-cohort model (src/apc_early_onset.py):
ages 20-74 in 5-year groups, 5-year periods ending in 2017, men and women in
one model with sex as an extra factor. Age and cohort enter as factors and
period only as curvature, so the linear trend is attributed to birth cohort,
as in Downham et al., J Natl Cancer Inst 2026;118(4):751-756
(doi:10.1093/jnci/djaf238). Cohort effects are rate ratios relative to the
1960 cohort. Confidence intervals are written to the CSV but not drawn.

Outputs (tables)
    data/processed/crc_index_by_age_group.csv
    data/processed/crc_cohort_irr_both_sexes.csv

Usage
    python src/fig6_7_early_onset_crc.py
"""

from __future__ import annotations

import pathlib
import sys
import warnings

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.api as sm

from apc_early_onset import apc_data, cohort_irr, design
from style import apply_style

ROOT = pathlib.Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
FIG = ROOT / "figures"

P4 = ["Australia", "Canada", "England", "USA (SEER 9)"]
CA = {"Australia": "Austràlia", "Canada": "Canadà", "England": "Anglaterra", "USA (SEER 9)": "Estats Units"}
CCOL = {"Australia": "#0072B2", "Canada": "#D55E00", "England": "#009E73", "USA (SEER 9)": "#CC79A7"}
BANDS = {"20-29": [5, 6], "30-39": [7, 8], "40-49": [9, 10], "50-59": [11, 12], "60-74": [13, 14, 15]}
AGC = {"20-29": "#C0392B", "30-39": "#E67E22", "40-49": "#F0B27A", "50-59": "#9a9a9a", "60-74": "#5f5f5f"}
LABC = {"20-29": "#C0392B", "30-39": "#D4701A", "40-49": "#C27C3A", "50-59": "#8a8a8a", "60-74": "#5f5f5f"}
SEGI = np.array([12000, 10000, 9000, 9000, 8000, 8000, 6000, 6000, 6000,
                 6000, 5000, 4000, 4000, 3000, 2000, 1000, 500, 500], float)


def fmt(v: float) -> str:
    """One decimal with a Catalan decimal comma."""
    return f"{v:.1f}".replace(".", ",")


def index_by_age(counts: pd.DataFrame) -> pd.DataFrame:
    """Yearly ASR per age group, four populations pooled, relative to 1990-1994."""
    c = counts[(counts.site == "Colorectum") & counts.population.isin(P4) & (counts.year >= 1983)]
    yrs = sorted(set.intersection(*[set(c[c.population == p].year) for p in P4]))
    c = c[c.year.isin(yrs)]
    rows = []
    for b, ages in BANDS.items():
        t = c[c.age.isin(ages)].groupby(["year", "age"])[["cases", "py"]].sum().reset_index()
        w = SEGI[np.array(ages) - 1]; w = w / w.sum()
        for y, g in t.groupby("year"):
            g = g.set_index("age").loc[ages]
            rows.append((b, y, 1e5 * (w * g.cases / g.py).sum(), g.cases.sum()))
    idx = pd.DataFrame(rows, columns=["age_group", "year", "asr", "cases"])
    idx["asr_3y"] = idx.groupby("age_group").asr.transform(lambda s: s.rolling(3, center=True, min_periods=2).mean())
    base = idx[idx.year.between(1990, 1994)].groupby("age_group").asr.mean()
    idx["index_vs_1990_94"] = idx.asr_3y / idx.age_group.map(base)
    return idx


def irr_both_sexes(counts: pd.DataFrame) -> pd.DataFrame:
    """APC model per country, men and women together; cohort rate ratios vs 1960."""
    out = []
    for p in P4:
        gs = []
        for sx in (1, 2):
            g = apc_data(counts, p, "Colorectum", sx); g["sex"] = sx; gs.append(g)
        g = pd.concat(gs, ignore_index=True)
        X = design(g, "APC"); X["women"] = (g.sex == 2).astype(float)
        r = sm.GLM(g.cases, X, family=sm.families.Poisson(), offset=np.log(g.py)).fit()
        ci = cohort_irr(r, X); ci.insert(0, "population", p); out.append(ci)
    return pd.concat(out).sort_values(["population", "cohort"]).reset_index(drop=True)


def figure6(idx: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(6.0, 3.8))
    ax.hlines(1, 1983, 2016.3, color="#8c8c8c", lw=0.8, ls=(0, (3, 3)), zorder=0)
    for b in ["60-74", "50-59", "40-49", "30-39", "20-29"]:
        t = idx[(idx.age_group == b) & (idx.year <= 2016)].sort_values("year")
        young = b in ("20-29", "30-39")
        ax.plot(t.year, t.index_vs_1990_94, color=AGC[b], lw=2.4 if young else 1.8)
        v = t.index_vs_1990_94.iloc[-1]
        dy = {"40-49": 0.05, "50-59": 0.02, "60-74": -0.14}.get(b, 0)
        ax.text(2016.8, v + dy, f"{b.replace('-', '–')} anys  ×{fmt(v)}", color=LABC[b], fontsize=9,
                va="center", fontweight="bold" if young else "normal")
    ax.set_xlim(1983, 2030); ax.set_xticks([1985, 1990, 1995, 2000, 2005, 2010, 2015])
    ax.set_ylim(0.5, 4.2); ax.set_yticks([1, 2, 3, 4]); ax.set_yticklabels(["1", "×2", "×3", "×4"])
    ax.set_xlabel("Any del diagnòstic")
    ax.set_ylabel("Canvi en la incidència de càncer colorectal\n(1990–1994 = 1)")
    fig.tight_layout()
    fig.savefig(FIG / "figure6_crc_change_by_age.png"); fig.savefig(FIG / "figure6_crc_change_by_age.pdf")
    plt.close(fig)


def figure7(irr: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(6.0, 3.8))
    ax.hlines(1, 1930, 1993, color="#8c8c8c", lw=0.8, ls=(0, (3, 3)), zorder=0)
    ends = []
    for p in P4:
        t = irr[(irr.population == p) & irr.cohort.between(1930, 1993)]
        ax.plot(t.cohort, t.irr, color=CCOL[p], lw=2.0)
        ends.append([t.irr.iloc[-1], p])
    ends.sort(); ys = [e[0] for e in ends]
    for i in range(1, len(ys)):                      # keep end labels apart
        if ys[i] - ys[i - 1] < 0.36:
            ys[i] = ys[i - 1] + 0.36
    for (_, p), y in zip(ends, ys):
        ax.text(1994.5, y, CA[p], color=CCOL[p], fontsize=9, va="center")
    ax.set_xlim(1930, 2006); ax.set_xticks([1930, 1940, 1950, 1960, 1970, 1980, 1990])
    ax.set_ylim(0, 7); ax.set_yticks(range(0, 8))
    ax.set_yticklabels(["0", "1"] + [f"×{k}" for k in range(2, 8)])
    ax.set_xlabel("Any de naixement")
    ax.set_ylabel("Risc de càncer colorectal\n(nascuts el 1960 = 1)")
    fig.tight_layout()
    fig.savefig(FIG / "figure7_crc_birth_cohort.png"); fig.savefig(FIG / "figure7_crc_birth_cohort.pdf")
    plt.close(fig)


def main() -> None:
    warnings.filterwarnings("ignore", category=RuntimeWarning)   # sparse edge cohorts give huge SEs
    apply_style()
    plt.rcParams.update({"font.size": 10, "axes.labelsize": 10, "axes.titlesize": 10,
                         "xtick.labelsize": 8, "ytick.labelsize": 8})
    FIG.mkdir(parents=True, exist_ok=True)
    counts = pd.read_csv(PROC / "eo_counts.csv")
    idx = index_by_age(counts); idx.to_csv(PROC / "crc_index_by_age_group.csv", index=False)
    irr = irr_both_sexes(counts); irr.to_csv(PROC / "crc_cohort_irr_both_sexes.csv", index=False)
    figure6(idx); figure7(irr)
    print("Figures 6 and 7 written to", FIG)


if __name__ == "__main__":
    main()

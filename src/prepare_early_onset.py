"""
Early-onset cancer trends, step 1: counts, age-standardised rates and recent
trends (EAPC) from CI5plus.

Replicates the descriptive part of Downham et al., "Increase of early-onset
colorectal cancer: a cohort effect", JNCI 2026;118(4):751-756
(doi:10.1093/jnci/djaf238), and extends it to more cancer sites and
populations.

Source
------
CI5plus detailed data, IARC, version 2024 1.1
https://gco.iarc.who.int/media/ci5/data/ci5plus/CI5plus_Detailed.zip
(landing page https://ci5.iarc.who.int/ci5plus/download/). Cases and
person-years by registry, sex, cancer site, 5-year age group, year.

Choices
-------
* Australia = sum of the five state registries covering 1983-2017
  (NSW + ACT, Victoria, Western Australia, South Australia, Tasmania), so the
  area is constant over time. Queensland and Northern Territory start in 1993.
* Catalonia = Girona + Tarragona registries pooled over their common years
  (1993-2017).
* Pooled populations use only the years every member registry reports.
* Cases of unknown age (age group 19) are excluded.
* ASR: direct method, Segi-Doll world standard, weights renormalised within
  each age band (20-49, 20-39, 50+, and single 5-year groups 20-24 ... 70-74).
  95% CI = ASR +/- 1.96 SE (Poisson variance).
* EAPC 2008-2017: 100 * (exp(b) - 1), b = slope of ln(ASR) on calendar year
  (ordinary least squares), 95% CI from the t distribution. As in the paper.

Outputs
    data/processed/eo_counts.csv        cases, person-years by population, site, sex, year, age
    data/processed/eo_asr_by_year.csv   yearly ASR (95% CI) by band, sex ('both','men','women')
    data/processed/eo_eapc.csv          EAPC 2008-2017 (95% CI) per population, site, sex, band
    data/raw/ci5plus/CI5plus_Detailed.meta.json   provenance

Usage
    python src/prepare_early_onset.py
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import zipfile
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import requests
from scipy import stats

ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "ci5plus"
PROC = ROOT / "data" / "processed"
URL = "https://gco.iarc.who.int/media/ci5/data/ci5plus/CI5plus_Detailed.zip"
ZIP = RAW / "CI5plus_Detailed.zip"

POPS = {
    "Australia": [3600299, 3600699, 3600799, 3600499, 3600599],
    "Canada": [12400099],            # excl. Nova Scotia, NWT, Nunavut, Quebec, Yukon
    "England": [82600199],
    "USA (SEER 9)": [84002099],
    "Denmark": [20800099],
    "Norway": [57800099],
    "Netherlands": [52800099],
    "Korea": [41000099],
    "Catalonia (Girona+Tarragona)": [72401099, 72400199],
}
SITES = {  # CI5plus cancer codes
    "Colorectum": [21, 22], "Colon": [21], "Rectum": [22], "Breast": [67],
    "Corpus uteri": [78], "Kidney": [109], "Pancreas": [42], "Stomach": [19],
    "Oesophagus": [11], "Thyroid": [142], "Testis": [102], "Multiple myeloma": [163],
    "All cancers excl. NMSC": [1],
}
SEGI = np.array([12000, 10000, 9000, 9000, 8000, 8000, 6000, 6000, 6000,
                 6000, 5000, 4000, 4000, 3000, 2000, 1000, 500, 500], float)
BANDS = {"20-49": list(range(5, 11)), "20-39": list(range(5, 9)), "50+": list(range(11, 19))}
BANDS.update({f"{5 * (a - 1)}-{5 * a - 1}": [a] for a in range(5, 16)})


def download() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    if not ZIP.exists():
        r = requests.get(URL, timeout=600)
        r.raise_for_status()
        ZIP.write_bytes(r.content)
    meta = {"source_name": "CI5plus detailed data (IARC), version 2024 1.1",
            "source_page": "https://ci5.iarc.who.int/ci5plus/download/", "url": URL,
            "sha256": hashlib.sha256(ZIP.read_bytes()).hexdigest(),
            "accessed_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "citation": "Ferlay J, Colombet M, Bray F. Cancer Incidence in Five Continents, "
                        "CI5plus: IARC CancerBase No. 9. Lyon: IARC. https://ci5.iarc.who.int"}
    (RAW / "CI5plus_Detailed.meta.json").write_text(json.dumps(meta, indent=1))


def build_counts() -> pd.DataFrame:
    z = zipfile.ZipFile(ZIP)
    dat = pd.read_csv(z.open("data.csv"))
    d = dat[dat.id_code.isin(sum(POPS.values(), []))]
    out = []
    for pname, codes in POPS.items():
        common = sorted(set.intersection(*[set(d[d.id_code == c].year.unique()) for c in codes]))
        sub = d[d.id_code.isin(codes) & d.year.isin(common)]
        P = sub[sub.cancer_code == 1].groupby(["sex", "year", "age"]).py.sum()
        for site, cc in SITES.items():
            C = sub[sub.cancer_code.isin(cc)].groupby(["sex", "year", "age"]).cases.sum().reindex(P.index, fill_value=0)
            t = pd.DataFrame({"cases": C, "py": P}).reset_index()
            t.insert(0, "site", site); t.insert(0, "population", pname)
            out.append(t)
    counts = pd.concat(out, ignore_index=True)
    return counts[counts.age <= 18]


def yearly_asr(counts: pd.DataFrame) -> pd.DataFrame:
    both = counts.groupby(["population", "site", "year", "age"], as_index=False)[["cases", "py"]].sum()
    both["sex"] = 0
    cc = pd.concat([counts, both], ignore_index=True)
    cc["sex"] = cc.sex.map({0: "both", 1: "men", 2: "women"})
    wide_c = cc.pivot_table(index=["population", "site", "sex", "year"], columns="age", values="cases", fill_value=0)
    wide_p = cc.pivot_table(index=["population", "site", "sex", "year"], columns="age", values="py")
    rows = []
    for band, ages in BANDS.items():
        w = SEGI[np.array(ages) - 1]; w = w / w.sum()
        c, p = wide_c[ages].values, wide_p[ages].values
        a = 1e5 * (w * c / p).sum(axis=1)
        se = 1e5 * np.sqrt((w ** 2 * c / p ** 2).sum(axis=1))
        t = wide_c.index.to_frame(index=False)
        t["age_band"] = band; t["asr"] = a
        t["lo95"] = np.maximum(a - 1.96 * se, 0); t["hi95"] = a + 1.96 * se; t["cases"] = c.sum(axis=1)
        rows.append(t)
    asr = pd.concat(rows, ignore_index=True)
    drop = ((asr.site == "Corpus uteri") & (asr.sex != "women")) | ((asr.site == "Testis") & (asr.sex != "men"))
    return asr[~drop]


def eapc(t: pd.DataFrame, y0: int = 2008, y1: int = 2017):
    t = t[(t.year >= y0) & (t.year <= y1)]
    if len(t) < y1 - y0 + 1 or (t.asr <= 0).any():
        return np.nan, np.nan, np.nan, int(t.cases.sum())
    r = stats.linregress(t.year, np.log(t.asr))
    tc = stats.t.ppf(.975, len(t) - 2)
    f = lambda b: 100 * (np.exp(b) - 1)
    return f(r.slope), f(r.slope - tc * r.stderr), f(r.slope + tc * r.stderr), int(t.cases.sum())


def main() -> None:
    download()
    PROC.mkdir(parents=True, exist_ok=True)
    counts = build_counts(); counts.to_csv(PROC / "eo_counts.csv", index=False)
    asr = yearly_asr(counts); asr.to_csv(PROC / "eo_asr_by_year.csv", index=False)
    E = [(p, s, sx, b, *eapc(t)) for (p, s, sx, b), t in asr.groupby(["population", "site", "sex", "age_band"])]
    ea = pd.DataFrame(E, columns=["population", "site", "sex", "age_band", "eapc_2008_2017", "lo95", "hi95", "cases_2008_2017"])
    ea.to_csv(PROC / "eo_eapc.csv", index=False)
    q = ea[(ea.site == "Colorectum") & (ea.sex == "both") & ea.age_band.isin(["20-49", "20-39", "50+"])]
    print(q.pivot_table(index="population", columns="age_band", values="eapc_2008_2017").round(1))


if __name__ == "__main__":
    main()

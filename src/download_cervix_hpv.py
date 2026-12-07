"""
Download the two series behind the cervical cancer / HPV vaccination figure.

Sources
-------
1. Cervical cancer incidence by age and year
   IARC Global Cancer Observatory, "Cancer Over Time"
   https://gco.iarc.who.int/overtime   (API: canapi.iarc.who.int/api/overtime)
   Cancer code 16 = Cervix uteri, sex 2 = women. The API returns registered
   cases and person-years for each 5-year age band and each calendar year, so
   age-band rates are computed here rather than taken on trust. All five
   countries used have national registries with 100 % coverage:
     Denmark 1943-2024, Finland 1953-2024, Norway 1953-2024,
     Sweden 1960-2024, Australia 1993-2017.

2. HPV vaccination coverage
   WHO Global Health Observatory, indicator SDGHPVRECEIVED,
   "HPV immunization coverage estimates among primary target cohort
   (9-14 years old girls) (%)" - the WHO/UNICEF national estimates (WUENIC).
   The series starts in 2010, which is when WHO began publishing HPV
   estimates; it is therefore a record of coverage, not of the year each
   programme was introduced, and the figure does not claim otherwise.

Age bands used
    young   bands 5-6    = ages 20-29, the band now made up of cohorts old
                           enough to have been offered the vaccine as girls
    older   bands 10-12  = ages 45-59, cohorts too old for any programme

Outputs
    data/raw/overtime_cervix_incidence.json     raw API payloads
    data/raw/who_hpv_coverage.json              raw API payload
    data/raw/cervix_hpv.meta.json               provenance record
    data/processed/cervix_incidence_by_age.csv  tidy, rates per age band and year
    data/processed/hpv_coverage.csv             tidy, coverage per country and year

Usage
    python src/download_cervix_hpv.py
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import time
from datetime import datetime, timezone

import pandas as pd
import requests

OT_ROOT = "https://canapi.iarc.who.int/api/overtime/v2/22"
GHO_URL = "https://ghoapi.azureedge.net/api/SDGHPVRECEIVED"
CANCER_CERVIX = 16
TYPE_INCIDENCE = 0
SEX_FEMALE = 2

COUNTRIES = {208: ("Denmark", "DNK"), 752: ("Sweden", "SWE"), 578: ("Norway", "NOR"),
             246: ("Finland", "FIN"), 36: ("Australia", "AUS")}
AGE_BANDS = {"20-29": [5, 6], "45-59": [10, 11, 12]}

ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    PROC.mkdir(parents=True, exist_ok=True)
    session = requests.Session()

    # --- 1. incidence ------------------------------------------------------
    payloads, rows = {}, []
    for code, (country, iso3) in COUNTRIES.items():
        url = f"{OT_ROOT}/data/rate/{TYPE_INCIDENCE}/{SEX_FEMALE}/{code}/{CANCER_CERVIX}/"
        resp = session.get(url, timeout=180)
        resp.raise_for_status()
        payload = resp.json()
        payloads[country] = {"url": resp.url, "payload": payload}
        for rec in payload["dataset"]:
            for label, bands in AGE_BANDS.items():
                cases = sum(float(rec["ages"].get(str(b), 0) or 0) for b in bands)
                py = sum(float(rec["populations"].get(str(b), 0) or 0) for b in bands)
                if py <= 0:
                    continue
                rows.append({"country": country, "iso3": iso3, "country_code": code,
                             "year": rec["year"], "age_group": label,
                             "cases": int(cases), "person_years": int(py),
                             "rate_per_100k": round(cases / py * 1e5, 3)})
        time.sleep(2.0)
    (RAW / "overtime_cervix_incidence.json").write_text(json.dumps(payloads))
    inc = pd.DataFrame(rows).sort_values(["country", "age_group", "year"])
    inc.to_csv(PROC / "cervix_incidence_by_age.csv", index=False)

    # --- 2. HPV coverage ---------------------------------------------------
    resp = session.get(GHO_URL, timeout=180)
    resp.raise_for_status()
    gho = resp.json()
    (RAW / "who_hpv_coverage.json").write_text(json.dumps(gho))
    iso_to_name = {iso3: name for name, iso3 in COUNTRIES.values()}
    cov = pd.DataFrame([{"country": iso_to_name[x["SpatialDim"]], "iso3": x["SpatialDim"],
                         "year": x["TimeDim"], "coverage_percent": x["NumericValue"]}
                        for x in gho["value"] if x["SpatialDim"] in iso_to_name])
    cov = cov.dropna(subset=["coverage_percent"]).sort_values(["country", "year"])
    cov.to_csv(PROC / "hpv_coverage.csv", index=False)

    meta = {
        "incidence": {
            "source_name": "IARC Global Cancer Observatory, Cancer Over Time",
            "source_page": "https://gco.iarc.who.int/overtime",
            "api_root": OT_ROOT,
            "cancer_code": CANCER_CERVIX, "cancer_label": "Cervix uteri",
            "sex": "women",
            "age_bands": AGE_BANDS,
            "countries": {c: n for c, (n, _) in COUNTRIES.items()},
            "note": "rates computed here from the cases and person-years returned by the API",
            "citation": ("Ferlay J, Ervik M, Lam F, et al. Global Cancer Observatory: "
                         "Cancer Over Time. Lyon, France: International Agency for Research "
                         "on Cancer. https://gco.iarc.who.int/overtime "
                         f"(accessed {datetime.now(timezone.utc).date()})."),
        },
        "vaccination": {
            "source_name": "WHO Global Health Observatory, SDGHPVRECEIVED",
            "indicator_label": ("HPV immunization coverage estimates among primary target "
                                "cohort (9-14 years old girls) (%)"),
            "url": GHO_URL,
            "series_starts": int(cov.year.min()),
            "note": ("WHO/UNICEF national estimates; the series begins in 2010 and does not "
                     "record the year each national programme was introduced"),
        },
        "downloaded_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "processed_sha256": {
            "cervix_incidence_by_age.csv": hashlib.sha256(
                (PROC / "cervix_incidence_by_age.csv").read_bytes()).hexdigest(),
            "hpv_coverage.csv": hashlib.sha256(
                (PROC / "hpv_coverage.csv").read_bytes()).hexdigest(),
        },
    }
    (RAW / "cervix_hpv.meta.json").write_text(json.dumps(meta, indent=1))

    y = inc[inc.age_group == "20-29"]
    for country, g in y.groupby("country"):
        g = g.sort_values("year")
        print(f"{country:10s} 20-29: {int(g.year.min())}-{int(g.year.max())} | "
              f"last {g.rate_per_100k.iloc[-1]:.2f} per 100 000 ({int(g.cases.iloc[-1])} cases) | "
              f"coverage latest {cov[cov.country == country].coverage_percent.iloc[-1]:.0f} %")


if __name__ == "__main__":
    main()

"""
Download GLOBOCAN 2024 age-standardised incidence rates for every country and
every cancer type, plus the metadata needed to use them honestly.

Source
------
IARC Global Cancer Observatory, Cancer Today (https://gco.iarc.who.int/today).

    {API_ROOT}/{y}/data/rate/{types}/{sexes}/all/all/?group_CRC=1&include_nmsc=1&include_nmsc_other=0
    {API_ROOT}/{y}/meta/populations/all/   country list, continent grouping,
                                           HDI, income group and, crucially,
                                           `method_incidence`
    {API_ROOT}/{y}/meta/cancers/all/       cancer code -> label, ICD-10, and the
                                           sex the site applies to (`gender`)
    {API_ROOT}/{y}/meta/method/all/        method code -> what it means

`method_incidence` records how a country's incidence was estimated:

    1   trends in national rates projected to 2024
    2a  national rates applied to the 2024 population
    2b  subnational (registry) rates applied to the 2024 population
    3a-3c  national mortality estimates converted with model-based M:I ratios
    4   national or subnational rates scaled to regional all-cancer rates
    5   rates taken from incidence estimates or registries of neighbouring countries

Only methods 1, 2a and 2b rest on observed incidence data for that country;
methods 3-5 are modelled, and method 5 in effect copies a neighbour. Any figure
comparing countries should say which methods it keeps - see
src/fig1_country_differences.py.

Outputs
    data/raw/globocan_2024_all_countries.json       raw API payloads
    data/raw/globocan_2024_all_countries.meta.json  provenance record
    data/processed/globocan_asr_by_country.csv      tidy table

Usage
    python src/download_globocan_countries.py
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import time
from datetime import datetime, timezone

import pandas as pd
import requests

API_ROOT = "https://canapi.iarc.who.int/api/globocan/v3"
DB_YEAR = 2024
FLAGS = {"group_CRC": 1, "include_nmsc": 1, "include_nmsc_other": 0}
SEXES = {0: "both", 1: "male", 2: "female"}
TYPE_INCIDENCE = 0

ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"
RAW_FILE = RAW / f"globocan_{DB_YEAR}_all_countries.json"
META_FILE = RAW / f"globocan_{DB_YEAR}_all_countries.meta.json"
CSV_FILE = PROC / "globocan_asr_by_country.csv"


def get(session: requests.Session, url: str, params: dict | None = None,
        max_tries: int = 12):
    """GET with the API's rate limit (429 + Retry-After) and transient errors handled."""
    for _ in range(max_tries):
        try:
            r = session.get(url, params=params, timeout=180)
        except requests.exceptions.RequestException as exc:
            print(f"  network error ({exc.__class__.__name__}); retrying in 20s", flush=True)
            time.sleep(20)
            continue
        if r.status_code == 429:
            wait = int(r.headers.get("retry-after", 60)) + 2
            print(f"  rate-limited; sleeping {wait}s", flush=True)
            time.sleep(wait)
            continue
        break
    r.raise_for_status()
    return {"url": r.url, "payload": r.json()}


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    PROC.mkdir(parents=True, exist_ok=True)
    session = requests.Session()

    base = f"{API_ROOT}/{DB_YEAR}"
    populations = get(session, f"{base}/meta/populations/all/")
    time.sleep(2)
    cancers = get(session, f"{base}/meta/cancers/all/")
    time.sleep(2)
    methods = get(session, f"{base}/meta/method/all/")
    time.sleep(2)
    rates = get(session, f"{base}/data/rate/{TYPE_INCIDENCE}/0_1_2/all/all/", FLAGS)

    records = {"populations": populations, "cancers": cancers,
               "methods": methods, "rates": rates}
    RAW_FILE.write_text(json.dumps(records))

    pops = {p["country_code"]: p for p in populations["payload"]}
    canc = {c["cancer"]: c for c in cancers["payload"]}

    rows = []
    for d in rates["payload"]["dataset"]:
        p = pops.get(d["country_code"])
        c = canc.get(d["cancer_code"])
        if p is None or c is None:
            continue
        rows.append({
            "country": p["label"],
            "country_code": d["country_code"],
            "iso3": p.get("country_iso3"),
            "region": p.get("grouping"),            # continent grouping used by GCO
            "area": p.get("area_label"),            # UN sub-region
            "is_aggregate": d["country_code"] >= 900,
            "method_incidence": p.get("method_incidence"),
            "hdi_label": p.get("hdi_label"),
            "income_label": p.get("income_label"),
            "cancer_code": d["cancer_code"],
            "cancer": c["label"],
            "icd10": c.get("ICD", ""),
            "cancer_sex": c.get("gender"),          # 0 both, 1 male only, 2 female only
            "sex": SEXES[d["sex"]],
            "cases": d["total"],
            "population": d["total_pop"],
            "asr_world_per_100k": d["asr"],
            "crude_rate_per_100k": d.get("crude_rate"),
        })
    df = pd.DataFrame(rows)
    df.to_csv(CSV_FILE, index=False)

    meta = {
        "source_name": "IARC Global Cancer Observatory, Cancer Today (GLOBOCAN)",
        "source_page": "https://gco.iarc.who.int/today",
        "api_root": API_ROOT,
        "database_year": DB_YEAR,
        "flags": FLAGS,
        "measure": "incidence; ASR standardised to the World standard population",
        "requests": [populations["url"], cancers["url"], methods["url"], rates["url"]],
        "n_populations": int((~df.is_aggregate).groupby(df.country_code).first().sum()),
        "n_cancer_codes": int(df.cancer_code.nunique()),
        "method_incidence_note": (
            "Methods 1, 2a and 2b rest on observed incidence data for the country; "
            "3a-3c convert mortality estimates, 4 rescales, and 5 borrows rates from "
            "neighbouring countries."
        ),
        "downloaded_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "raw_file": RAW_FILE.name,
        "raw_sha256": hashlib.sha256(RAW_FILE.read_bytes()).hexdigest(),
        "processed_file": str(CSV_FILE.relative_to(ROOT)),
        "processed_sha256": hashlib.sha256(CSV_FILE.read_bytes()).hexdigest(),
        "citation": (
            "Ferlay J, Ervik M, Lam F, et al. Global Cancer Observatory: Cancer Today. "
            "Lyon, France: International Agency for Research on Cancer. "
            "https://gco.iarc.who.int/today "
            f"(accessed {datetime.now(timezone.utc).date()})."
        ),
    }
    META_FILE.write_text(json.dumps(meta, indent=1))
    print(f"{len(df):,} rows; {df.country_code.nunique()} populations; "
          f"{df.cancer_code.nunique()} cancer codes")
    print(df[(df.country == 'Spain') & (df.sex == 'both') & (df.cancer_code == 41)]
          [['country', 'cancer', 'cases', 'asr_world_per_100k', 'method_incidence']].to_string(index=False))


if __name__ == "__main__":
    main()

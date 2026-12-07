"""
Download lung cancer incidence AND mortality trends for every population in
IARC's "Cancer Over Time", by sex and calendar year.

Both measures matter for reading a long trend: incidence is sensitive to how
hard a health system looks for cancer, mortality is not, while mortality is
sensitive to how well it treats it. A rise and fall that appears in both is
unlikely to be an artefact of either.

Source
------
IARC Global Cancer Observatory, Cancer Over Time (https://gco.iarc.who.int/overtime)
API: one bulk request returns every population, both sexes and all years for a
cancer site:

    {OT_ROOT}/data/rate/{type}/{sexes}/all/{cancer}/     cancer 11 = Lung

Each record carries the age-standardised rate (World standard) for that
population-sex-year, the case count and the person-years. Registry coverage
differs enormously between populations - 100 % for the Nordic national
registries, 0.6 % for the Chinese registries in the database - so the metadata
endpoint is saved alongside and the coverage column travels with the data.

Outputs
    data/raw/overtime_lung_trends.json          raw API payloads
    data/raw/overtime_lung_trends.meta.json     provenance record
    data/processed/lung_asr_by_country_year.csv tidy table, with coverage

Usage
    python src/download_lung_trends.py
"""

from __future__ import annotations

import hashlib
import json
import pathlib
from datetime import datetime, timezone

import pandas as pd
import requests

OT_ROOT = "https://canapi.iarc.who.int/api/overtime/v2/22"
CANCER_LUNG = 11
TYPES = {0: "incidence", 1: "mortality"}   # the API serves both on the same path
SEXES = {1: "male", 2: "female"}

ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    PROC.mkdir(parents=True, exist_ok=True)
    session = requests.Session()

    pops_resp = session.get(f"{OT_ROOT}/meta/populations/all/", timeout=180)
    pops_resp.raise_for_status()
    pops = pops_resp.json()
    pops = pops["dataset"] if isinstance(pops, dict) else pops
    meta_by_code = {p["country"]: p for p in pops}

    payloads, rows = {}, []
    for type_code, measure in TYPES.items():
        url = f"{OT_ROOT}/data/rate/{type_code}/1_2/all/{CANCER_LUNG}/"
        resp = session.get(url, timeout=300)
        resp.raise_for_status()
        payload = resp.json()
        payloads[measure] = {"url": resp.url, "payload": payload}
        for r in payload["dataset"]:
            p = meta_by_code.get(r["country"], {})
            rows.append({
                "country": r["label"],
                "country_code": r["country"],
                "iso3": p.get("country_iso3"),
                "measure": measure,
                "sex": SEXES[r["sex"]],
                "year": r["year"],
                "cases_or_deaths": r["total"],
                "person_years": r["total_pop"],
                "asr_world_per_100k": round(r["asr"], 3),
                "coverage_percent": p.get("inc_cov") if measure == "incidence" else p.get("mort_cov"),
                "period": p.get("inc_period") if measure == "incidence" else p.get("mort_period"),
                "source": p.get("inc_source") if measure == "incidence" else p.get("mort_source"),
            })

    (RAW / "overtime_lung_trends.json").write_text(
        json.dumps({"populations": pops, "rates": payloads}))
    df = pd.DataFrame(rows).sort_values(["country", "measure", "sex", "year"])
    out = PROC / "lung_asr_by_country_year.csv"
    df.to_csv(out, index=False)

    meta = {
        "source_name": "IARC Global Cancer Observatory, Cancer Over Time",
        "source_page": "https://gco.iarc.who.int/overtime",
        "api_root": OT_ROOT,
        "requests": {m: v["url"] for m, v in payloads.items()},
        "cancer_code": CANCER_LUNG,
        "cancer_label": "Lung",
        "rate": "ASR, World standard population, as returned by the API",
        "measures": list(TYPES.values()),
        "n_populations": int(df.country.nunique()),
        "year_range": [int(df.year.min()), int(df.year.max())],
        "coverage_note": ("coverage_percent is the share of the national "
                          "population covered by the contributing registries; it ranges "
                          "from 0.6 % to 100 % and must be quoted whenever a national "
                          "trend is read off this table"),
        "downloaded_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "processed_sha256": hashlib.sha256(out.read_bytes()).hexdigest(),
        "citation": ("Ferlay J, Ervik M, Lam F, et al. Global Cancer Observatory: "
                     "Cancer Over Time. Lyon, France: International Agency for Research on "
                     "Cancer. https://gco.iarc.who.int/overtime "
                     f"(accessed {datetime.now(timezone.utc).date()})."),
    }
    (RAW / "overtime_lung_trends.meta.json").write_text(json.dumps(meta, indent=1))
    print(f"{len(df):,} rows, {meta['n_populations']} populations, "
          f"{meta['year_range'][0]}-{meta['year_range'][1]}")


if __name__ == "__main__":
    main()

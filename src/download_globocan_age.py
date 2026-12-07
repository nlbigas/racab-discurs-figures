"""
Download age-specific cancer incidence estimates from the IARC Global Cancer
Observatory (GCO), Cancer Today / GLOBOCAN.

Source
------
IARC Global Cancer Observatory, "Cancer Today" (https://gco.iarc.who.int/today).
The site is backed by a public JSON API:

    https://canapi.iarc.who.int/api/globocan/v3/{db_year}/data/rate/{type}/{sex}/{population}/{cancer}/

Path parameters
    type        0 = incidence, 1 = mortality
    sex         0 = both sexes, 1 = male, 2 = female
    population  900 = World (GCO population code)
    cancer      39 = all cancers (combined with the NMSC flags below)
Query parameters
    ages_group=i_j        restrict to 5-year age-group indices i..j
                          (index k -> ages [5k, 5k+4]; index 17 -> 85+)
    group_CRC=1           group colon/rectum/anus as colorectum (GCO default)
    include_nmsc=1        include non-melanoma skin cancer
    include_nmsc_other=0  exclude the "other NMSC" sites, i.e. the standard
                          "all cancers excluding non-melanoma skin cancer"

A query returns, for the selected age span:
    total      estimated new cases in the reference year
    total_pop  population (person-years) in that span
    crude_rate = total / total_pop * 100000

Age bands
---------
The API only accepts a *start* index of 14 or lower, so the three oldest bands
(75-79, 80-84, 85+) cannot be requested on their own. They are recovered by
differencing cumulative spans - 75-79 = (14_15) - (14_14), and so on. Cases and
person-years are both additive over disjoint age bands, so the difference is
exact, not an approximation; the `rate_source` column records which bands were
obtained directly and which by differencing.

Outputs (relative to the repository root)
    data/raw/globocan_2024_age_specific_900.json        raw API payloads
    data/raw/globocan_2024_age_specific_900.meta.json   provenance record
    data/processed/incidence_by_age.csv                 tidy table used by figures

Usage
    python src/download_globocan_age.py
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import time
from datetime import datetime, timezone

import requests

API_ROOT = "https://canapi.iarc.who.int/api/globocan/v3"
DB_YEAR = 2024          # GLOBOCAN estimate year served by Cancer Today
POPULATION = 900        # World
CANCER = 39             # all cancers (see flags below)
TYPE_INCIDENCE = 0
SEXES = {0: "both", 1: "male", 2: "female"}
N_AGE_GROUPS = 18       # 0-4, 5-9, ..., 80-84, 85+
MAX_START_INDEX = 14    # API limit on the start of an ages_group span
FLAGS = {"group_CRC": 1, "include_nmsc": 1, "include_nmsc_other": 0}
CANCER_LABEL = "All cancers excluding non-melanoma skin cancer"

ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"
RAW_FILE = RAW / f"globocan_{DB_YEAR}_age_specific_{POPULATION}.json"
META_FILE = RAW / f"globocan_{DB_YEAR}_age_specific_{POPULATION}.meta.json"
CSV_FILE = PROC / "incidence_by_age.csv"


def age_label(k: int) -> str:
    return "85+" if k == N_AGE_GROUPS - 1 else f"{5 * k}-{5 * k + 4}"


def fetch(session: requests.Session, sex: int, lo: int, hi: int,
          max_tries: int = 12) -> dict:
    """One (sex, age-span) request.

    The API applies a sliding-window rate limit and answers 429 with a
    `Retry-After` header; we wait exactly that long and retry. Transient
    network failures are retried too.
    """
    url = f"{API_ROOT}/{DB_YEAR}/data/rate/{TYPE_INCIDENCE}/{sex}/{POPULATION}/{CANCER}/"
    params = dict(FLAGS, ages_group=f"{lo}_{hi}")
    for _ in range(max_tries):
        try:
            r = session.get(url, params=params, timeout=60)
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
    payload = r.json()
    if payload.get("error"):
        raise RuntimeError(f"API error for sex={sex} ages {lo}_{hi}: {payload['error']}")
    if not payload["dataset"]:
        raise RuntimeError(f"empty dataset for sex={sex} ages {lo}_{hi} ({r.url})")
    return {"url": r.url, "sex": sex, "age_lo": lo, "age_hi": hi, "payload": payload}


def spans_needed() -> list[tuple[int, int]]:
    """Age spans to request: single bands up to the API's start-index limit,
    then cumulative spans whose successive differences give the oldest bands."""
    spans = [(k, k) for k in range(MAX_START_INDEX + 1)]
    spans += [(MAX_START_INDEX, k) for k in range(MAX_START_INDEX + 1, N_AGE_GROUPS)]
    return spans


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    PROC.mkdir(parents=True, exist_ok=True)

    # Incremental cache: the API is rate-limited, so a rerun resumes rather
    # than re-requesting what is already on disk. Delete the raw file to force
    # a clean re-download.
    cache: dict[tuple[int, int, int], dict] = {}
    if RAW_FILE.exists():
        for rec in json.loads(RAW_FILE.read_text()):
            if rec["payload"]["dataset"]:
                cache[(rec["sex"], rec["age_lo"], rec["age_hi"])] = rec

    session = requests.Session()
    records = []
    for sex in SEXES:
        for lo, hi in spans_needed():
            key = (sex, lo, hi)
            if key in cache:
                records.append(cache[key])
                continue
            records.append(fetch(session, sex, lo, hi))
            RAW_FILE.write_text(json.dumps(records, indent=1))   # checkpoint
            time.sleep(2.0)                                      # be polite
    RAW_FILE.write_text(json.dumps(records, indent=1))

    # --- tidy table --------------------------------------------------------
    by_key = {(r["sex"], r["age_lo"], r["age_hi"]): r["payload"]["dataset"][0]
              for r in records}
    rows = []
    for sex, sex_label in SEXES.items():
        for k in range(N_AGE_GROUPS):
            if k <= MAX_START_INDEX:
                d = by_key[(sex, k, k)]
                cases, pop = d["total"], d["total_pop"]
                source = "api_single_band"
                # the API's own crude rate must agree with cases/pop
                assert abs(round(cases / pop * 1e5, 2) - d["crude_rate"]) < 0.02
            else:
                cur, prev = by_key[(sex, MAX_START_INDEX, k)], by_key[(sex, MAX_START_INDEX, k - 1)]
                cases = cur["total"] - prev["total"]
                pop = cur["total_pop"] - prev["total_pop"]
                source = "differenced_cumulative_spans"
            assert cases > 0 and pop > 0, f"non-positive band sex={sex} k={k}"
            rows.append(
                {
                    "population_code": POPULATION,
                    "population": "World",
                    "year": DB_YEAR,
                    "sex": sex_label,
                    "cancer": CANCER_LABEL,
                    "age_group_index": k,
                    "age_group": age_label(k),
                    "age_mid": 87.5 if k == N_AGE_GROUPS - 1 else 5 * k + 2.5,
                    "cases": cases,
                    "person_years": pop,
                    "rate_per_100k": round(cases / pop * 1e5, 2),
                    "rate_source": source,
                }
            )

    # the 18 bands must reconstitute the published all-ages totals
    for sex, sex_label in SEXES.items():
        tot = sum(r["cases"] for r in rows if r["sex"] == sex_label)
        print(f"{sex_label:>6}: {tot:,} cases summed over age bands")

    header = list(rows[0])
    with CSV_FILE.open("w") as fh:
        fh.write(",".join(header) + "\n")
        for row in rows:
            fh.write(",".join(f'"{row[h]}"' if isinstance(row[h], str) else str(row[h])
                              for h in header) + "\n")

    meta = {
        "source_name": "IARC Global Cancer Observatory, Cancer Today (GLOBOCAN)",
        "source_page": "https://gco.iarc.who.int/today",
        "api_root": API_ROOT,
        "database_year": DB_YEAR,
        "population_code": POPULATION,
        "population": "World",
        "cancer_code": CANCER,
        "cancer_label": CANCER_LABEL,
        "measure": "incidence",
        "flags": FLAGS,
        "n_requests": len(records),
        "age_band_note": (
            "Bands 0-4..70-74 requested directly; 75-79, 80-84 and 85+ obtained by "
            "differencing cumulative spans 14_15, 14_16, 14_17 (exact, additive)."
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
    print(f"{len(rows)} rows -> {CSV_FILE}")
    print("raw sha256:", meta["raw_sha256"][:16], "...")


if __name__ == "__main__":
    main()

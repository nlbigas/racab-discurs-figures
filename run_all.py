"""
Rebuild every figure of the discourse from the original public sources.

    python run_all.py              # download (if missing), process and draw everything
    python run_all.py --figures    # only redraw from data/processed (no download)

Each step is an ordinary script in src/ and can also be run on its own.
"""

from __future__ import annotations

import argparse
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent
SRC = ROOT / "src"

DOWNLOAD = [
    "download_globocan_countries.py",   # Figures 1 and 3  (GLOBOCAN 2024, all countries)
    "download_globocan_age.py",         # Figure 2         (GLOBOCAN 2024, world, by age)
    "download_lung_trends.py",          # Figure 4         (IARC Cancer Over Time, lung)
    "download_cervix_hpv.py",           # Figure 5         (Cancer Over Time + WHO HPV coverage)
    "prepare_early_onset.py",           # Figures 6 and 7  (CI5plus detailed data)
]
FIGURES = [
    "fig1_country_differences.py",
    "fig2_incidence_by_age.py",
    "fig3_sex_differences.py",
    "fig4_lung_denmark.py",
    "fig5_cervix_hpv_denmark.py",
    "fig6_7_early_onset_crc.py",
]


def run(script: str) -> None:
    print(f"\n=== {script}", flush=True)
    subprocess.run([sys.executable, str(SRC / script)], cwd=ROOT, check=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--figures", action="store_true", help="skip downloads; redraw from data/processed")
    args = ap.parse_args()
    for s in ([] if args.figures else DOWNLOAD) + FIGURES:
        run(s)
    print("\nDone. Figures are in", ROOT / "figures")


if __name__ == "__main__":
    main()

"""
Figure: cancer incidence rises steeply with age (single both-sexes curve).

All text drawn on the figure is in Catalan; it is collected in LABELS below so
the figure can be re-rendered in another language by editing one dictionary.

Input   data/processed/incidence_by_age.csv   (written by src/download_globocan_age.py)
Output  figures/figure2_incidence_by_age.png / .pdf

Age-specific incidence rate = new cases in the age band / population of that
band x 100 000 per year, all cancers excluding non-melanoma skin cancer, World,
both sexes, GLOBOCAN 2024 estimates (IARC Global Cancer Observatory, Cancer Today).

Usage
    python src/fig2_incidence_by_age.py
"""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # for `style`

import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import pandas as pd

from style import COLORS, apply_style, save_figure, add_note

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed" / "incidence_by_age.csv"
OUT = ROOT / "figures" / "figure2_incidence_by_age"

# --- figure text (Catalan) -------------------------------------------------
LABELS = {
    "xlabel": "Edat (anys)",
    "ylabel": "Casos nous de càncer per cada 100.000 persones i any",
    "share": "El {share:.0f} % dels casos nous\nes diagnostiquen a partir dels 50 anys",
    "caption": (
        "Tots els càncers excepte el de pell no melanoma, món, ambdós sexes, estimacions del 2024. "
        "Les taxes són\ntaxes brutes dins de cada grup quinquennal; el darrer punt és el grup obert de 85 anys o més, "
        "situat als 87,5 anys.\nFont: IARC Global Cancer Observatory, Cancer Today (GLOBOCAN 2024)."
    ),
}


def ca_thousands(x: float, _pos: int) -> str:
    """Catalan number format: point as thousands separator (1.500)."""
    return f"{int(x):,}".replace(",", ".")


def main() -> None:
    df = pd.read_csv(DATA)
    both = df[df.sex == "both"].sort_values("age_group_index")
    apply_style()

    fig, ax = plt.subplots(figsize=(5.4, 3.6))
    ax.plot(both.age_mid, both.rate_per_100k, color=COLORS["ink"], lw=2.0,
            marker="o", markersize=3.4, markeredgecolor="none", zorder=3)

    share50 = both.loc[both.age_group_index >= 10, "cases"].sum() / both.cases.sum()

    ax.annotate(
        LABELS["share"].format(share=share50 * 100),
        xy=(1, 1880), color=COLORS["grey"], fontsize=8, va="top", ha="left",
    )

    ax.set_xlabel(LABELS["xlabel"])
    ax.set_ylabel(LABELS["ylabel"])
    ax.set_xticks([0, 20, 40, 60, 80])
    ax.set_xlim(-2, 90)
    ax.set_ylim(0, None)
    ax.margins(y=0.06)
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(ca_thousands))

    add_note(fig, 0.02, -0.02, LABELS["caption"],
             fontsize=7, color=COLORS["grey"], ha="left", va="top")

    paths = save_figure(fig, OUT)
    print(f"share of cases at 50+: {share50:.3f}")
    print("wrote:", *[str(p) for p in paths])


if __name__ == "__main__":
    main()

"""
Figure: eighty years of lung cancer incidence in Denmark, men and women.

Denmark has the longest series in IARC's Cancer Over Time with full national
coverage - its cancer registry has recorded every case since 1943 - which makes
it the one country where the whole arc of the tobacco epidemic can be drawn
from observed data rather than reconstructed.

The male curve rises for four decades, peaks in 1984 and falls by almost half.
The female curve repeats the shape a generation later, peaking in 2011; since
2019 it has been the higher of the two, the first such crossover in the series.

Only incidence is drawn. Nothing is annotated inside the axes beyond the two
peak years, so the figure can carry its own caption in the book.

Input   data/processed/lung_asr_by_country_year.csv  (src/download_lung_trends.py)
Output  figures/figure4_lung_denmark.png / .pdf

Usage
    python src/fig4_lung_denmark.py
"""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import matplotlib.pyplot as plt
import pandas as pd

from style import COLORS, apply_style, save_figure, add_note

ROOT = pathlib.Path(__file__).resolve().parents[1]
INC = ROOT / "data" / "processed" / "lung_asr_by_country_year.csv"
OUT = ROOT / "figures" / "figure4_lung_denmark"

COUNTRY = "Denmark"
SMOOTH = 3
XLIM = (1940, 2036)
MEN, WOMEN = "#0072B2", "#D55E00"

LABELS = {
    "y": "Casos de càncer de pulmó per 100.000 persones i any",
    "x": "Any",
    "men": "homes",
    "women": "dones",
    "caption": (
        "Dinamarca té la sèrie nacional més llarga de la base de l'IARC: el registre de càncer hi recull tots els casos "
        "del país des\ndel 1943 —82 anys amb cobertura del 100 %—, i per això és on es pot dibuixar l'arc sencer de "
        "l'epidèmia amb dades\nobservades. Taxes estandarditzades per edat (població mundial estàndard), suavitzades amb "
        "mitjanes mòbils de {smooth} anys. Els punts\nmarquen l'any de màxima incidència de cada sexe. "
        "Font: IARC Cancer Over Time."
    ),
}


def smooth(s: pd.Series) -> pd.Series:
    return s.rolling(SMOOTH, center=True, min_periods=1).mean()


def main() -> None:
    inc = pd.read_csv(INC)
    inc = inc[inc.country == COUNTRY]
    apply_style()

    fig, ax = plt.subplots(figsize=(6.4, 4.0))

    peaks, curves = {}, {}
    # (dx, dy, ha, va) for the peak label: the women's peak sits under the
    # falling male curve, so its label goes below-left instead of above.
    place = {"male": (0, 9, "center", "bottom"),
             "female": (0, -52, "center", "top")}
    for sex, colour, label in (("male", MEN, LABELS["men"]),
                               ("female", WOMEN, LABELS["women"])):
        g = inc[(inc.sex == sex) & (inc.measure == "incidence")].sort_values("year").reset_index(drop=True)
        sm = smooth(g.asr_world_per_100k)
        curves[sex] = (g.year.values, sm.values)
        ax.plot(g.year, g.asr_world_per_100k, color=colour, lw=0.8, alpha=0.3, zorder=1)
        ax.plot(g.year, sm, color=colour, lw=2.0, zorder=3)
        i = int(sm.idxmax())
        peaks[sex] = (int(g.loc[i, "year"]), float(sm.max()))
        ax.plot(*peaks[sex], "o", color=colour, markersize=5,
                markeredgecolor="white", markeredgewidth=0.7, zorder=4)
        dx, dy, ha, va = place[sex]
        ax.annotate(f"{label} · {peaks[sex][0]}", xy=peaks[sex], xytext=(dx, dy),
                    textcoords="offset points", ha=ha, va=va,
                    fontsize=8.5, color=colour)

    ax.set_ylabel(LABELS["y"], fontsize=8.5)
    ax.set_xlabel(LABELS["x"], fontsize=8.5)
    ax.set_xlim(*XLIM)
    ax.set_xticks([1950, 1970, 1990, 2010, 2030])
    ax.set_ylim(0, 66)

    add_note(fig, 0.0, -0.16, LABELS["caption"].format(smooth=SMOOTH), fontsize=7,
             color=COLORS["grey"], ha="left", va="top", transform=ax.transAxes)

    paths = save_figure(fig, OUT)
    for sex in ("male", "female"):
        print(f"{sex:7s} incidence peak {peaks[sex][0]} ({peaks[sex][1]:.1f}) -> "
              f"{curves[sex][1][-1]:.1f} in {int(curves[sex][0][-1])}")
    print(f"gap between incidence peaks: "
          f"{peaks['female'][0] - peaks['male'][0]} years")
    print("wrote:", *[str(p) for p in paths])


if __name__ == "__main__":
    main()

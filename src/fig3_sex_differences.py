"""
Figure: cancer incidence differs between men and women even in organs both
sexes share - and the size of the gap depends on where you live.

Panel a: world age-standardised rate in men and in women, for the most common
         cancer sites that are not sex-specific, ordered by the men:women ratio.
Panel b: the same ratio computed country by country, so the reader sees that
         the gap is not a fixed biological constant. Lung is the anchor the
         text uses (smoking histories differ between sexes and between
         countries); thyroid is the counter-example, below 1 everywhere.

All text drawn on the figure is in Catalan (LABELS / CANCER_CA below).

Input   data/processed/globocan_asr_by_country.csv
        (written by src/download_globocan_countries.py)
Output  figures/figure3_sex_differences.png / .pdf
        data/processed/globocan_sex_ratio.csv

Inclusion rules
---------------
* Sites that are not sex-specific (GLOBOCAN `gender` flag 0), excluding
  non-melanoma skin cancer and the "other"/"unspecified"/aggregate codes.
* Panel a ranks them by world men:women ratio and keeps the N_SHOW most common
  by total new cases, so the figure is about cancers a reader has heard of.
* Panel b keeps countries whose incidence is estimated from their own data
  (method 1, 2a, 2b, 3a) with at least MIN_CASES cases in each sex, the same
  rule as src/fig1_country_differences.py.

Usage
    python src/fig3_sex_differences.py
"""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import pandas as pd

from labels_ca import CANCER_CA as CANCER_CA_BASE, ca_num
from style import COLORS, apply_style, save_figure, add_note

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed" / "globocan_asr_by_country.csv"
RATIO_OUT = ROOT / "data" / "processed" / "globocan_sex_ratio.csv"
OUT = ROOT / "figures" / "figure3_sex_differences"

N_SHOW = 14
WORLD_CODE = 900
OK_METHODS = {"1", "2a", "2b", "3a"}
MIN_CASES = 100
DROP_CODES = [17, 37, 38, 39, 40]
# Sites dropped from panel a to keep the figure light: their men:women ratio is
# close to 1, so they add rows without adding to the argument.
DROP_SITES = ["Non-Hodgkin lymphoma", "Leukaemia", "Pancreas",
              "Melanoma of skin", "Brain, central nervous system"]

MEN, WOMEN = "#0072B2", "#D55E00"        # same colours as figure 1
ANCHOR = "Trachea, bronchus and lung"    # the row whose extremes get labelled

CANCER_CA = {**CANCER_CA_BASE,
             "Kaposi sarcoma": "Sarcoma de Kaposi",
             "Oropharynx": "Orofaringe",
             "Hypopharynx": "Hipofaringe",
             "Mesothelioma": "Mesotelioma",
             "Salivary glands": "Glàndules salivals",
             "Hodgkin lymphoma": "Limfoma de Hodgkin",
             "Multiple myeloma": "Mieloma múltiple",
             "Brain, central nervous system": "Cervell i sistema nerviós"}
COUNTRY_CA = {"Sweden": "Suècia", "Tunisia": "Tunísia", "Denmark": "Dinamarca",
              "Costa Rica": "Costa Rica", "Ukraine": "Ucraïna", "Angola": "Angola"}

LABELS = {
    "panel_a": "Taxa al món, en homes i en dones",
    "panel_b": "Quocient entre homes i dones, país per país",
    "xlab_a": "Casos per 100.000 persones i any\n(escala logarítmica)",
    "xlab_b": "Quocient homes / dones\n(escala logarítmica)",
    "men": "homes",
    "women": "dones",
    "more_women": "← més en dones",
    "more_men": "més en homes →",
    "key_b": "cada punt és un país;  | = mediana",
    "caption": (
        "Càncers que no són propis d'un sexe, ordenats per la diferència entre homes i dones al món; s'hi mostren "
        "{n} dels\nmés freqüents. Taxes estandarditzades per edat (població mundial), estimacions del 2024. A la dreta, "
        "cada punt és un\npaís: només els {ncountries} països on GLOBOCAN estima la incidència amb dades pròpies i amb un "
        "mínim de {mincases} casos en\ncada sexe; la marca vertical és la mediana. El pulmó és l'exemple del text: el "
        "quocient va de {lo} a {hi}, un recorregut que\nla biologia no explica. Font: GLOBOCAN 2024, Global Cancer "
        "Observatory (IARC)."
    ),
}


def main() -> None:
    g = pd.read_csv(DATA)
    neutral = g[(g.cancer_sex == 0) & (~g.cancer_code.isin(DROP_CODES))]

    # --- panel a: world rates by sex -------------------------------------
    world = (neutral[neutral.country_code == WORLD_CODE]
             .pivot_table(index="cancer", columns="sex",
                          values=["asr_world_per_100k", "cases"]))
    world.columns = [f"{a}|{b}" for a, b in world.columns]
    world = world.assign(ratio=lambda t: t["asr_world_per_100k|male"] / t["asr_world_per_100k|female"],
                         total=lambda t: t["cases|male"] + t["cases|female"])
    shown = world.nlargest(N_SHOW, "total").sort_values("ratio", ascending=False)
    missing = [s for s in DROP_SITES if s not in shown.index]
    assert not missing, f"sites to drop not among the {N_SHOW} shown: {missing}"
    shown = shown.drop(index=DROP_SITES)

    # --- panel b: country-level ratios ------------------------------------
    c = neutral[(~neutral.is_aggregate) & (neutral.method_incidence.isin(OK_METHODS))]
    pc = c.pivot_table(index=["country", "cancer"], columns="sex",
                       values=["asr_world_per_100k", "cases"])
    pc.columns = [f"{a}|{b}" for a, b in pc.columns]
    pc = pc[(pc["cases|male"] >= MIN_CASES) & (pc["cases|female"] >= MIN_CASES)
            & (pc["asr_world_per_100k|female"] > 0)]
    pc = pc.assign(ratio=lambda t: t["asr_world_per_100k|male"] / t["asr_world_per_100k|female"]).reset_index()
    pc[["country", "cancer", "asr_world_per_100k|male", "asr_world_per_100k|female", "ratio"]].to_csv(
        RATIO_OUT, index=False)

    apply_style()
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(7.6, 4.5), sharey=True,
                                 gridspec_kw={"width_ratios": [1.25, 1], "wspace": 0.06})

    for y, (cancer, row) in enumerate(shown.iterrows()):
        m, f = row["asr_world_per_100k|male"], row["asr_world_per_100k|female"]
        ax.plot([m, f], [y, y], color=COLORS["light"], lw=1.6, zorder=1,
                solid_capstyle="round")
        ax.plot(m, y, "o", color=MEN, markersize=5.5, markeredgecolor="white",
                markeredgewidth=0.6, zorder=3)
        ax.plot(f, y, "o", color=WOMEN, markersize=5.5, markeredgecolor="white",
                markeredgewidth=0.6, zorder=3)

        sub = pc[pc.cancer == cancer]
        if len(sub):
            bx.plot([sub.ratio.min(), sub.ratio.max()], [y, y], color=COLORS["light"],
                    lw=1.2, zorder=1, solid_capstyle="round")
            bx.plot(sub.ratio, [y] * len(sub), "o", color=COLORS["grey"], markersize=3.4,
                    markeredgecolor="white", markeredgewidth=0.3, alpha=0.75,
                    linestyle="none", zorder=2)
            bx.plot(sub.ratio.median(), y, "|", color=COLORS["ink"], markersize=9,
                    markeredgewidth=1.4, zorder=4)

    # name the two sexes once, on the top row
    top = shown.iloc[0]
    ax.annotate(LABELS["men"], xy=(top["asr_world_per_100k|male"], 0), xytext=(0, 9),
                textcoords="offset points", ha="center", va="bottom",
                fontsize=8, color=MEN)
    ax.annotate(LABELS["women"], xy=(top["asr_world_per_100k|female"], 0), xytext=(0, 9),
                textcoords="offset points", ha="center", va="bottom",
                fontsize=8, color=WOMEN)

    # anchor row: label the two extreme countries
    anchor_y = list(shown.index).index(ANCHOR)
    a_sub = pc[pc.cancer == ANCHOR]
    lo_row, hi_row = a_sub.loc[a_sub.ratio.idxmin()], a_sub.loc[a_sub.ratio.idxmax()]
    for r, ha, dx in ((lo_row, "right", -6), (hi_row, "left", 6)):
        bx.annotate(COUNTRY_CA.get(r.country, r.country), xy=(r.ratio, anchor_y),
                    xytext=(dx, 0), textcoords="offset points", ha=ha, va="center",
                    fontsize=7, color=COLORS["grey"])

    # ratio = 1: same rate in both sexes; say which side means what
    bx.axvline(1, color=COLORS["ink"], lw=0.7, ls=(0, (4, 3)), zorder=0)
    bx.annotate(LABELS["more_women"], xy=(1, -0.55), xytext=(-4, 0),
                textcoords="offset points", ha="right", va="center", fontsize=7.5, color=WOMEN)
    bx.annotate(LABELS["more_men"], xy=(1, -0.55), xytext=(4, 0),
                textcoords="offset points", ha="left", va="center", fontsize=7.5, color=MEN)
    # key for panel b, in the empty space right of the last row (thyroid sits left of 1)
    bx.text(1.3, len(shown) - 1, LABELS["key_b"], ha="left", va="center",
            fontsize=7, color=COLORS["grey"])

    ax.set_yticks(range(len(shown)))
    ax.set_yticklabels([CANCER_CA.get(c, c) for c in shown.index], fontsize=8)
    ax.set_ylim(-0.7, len(shown) - 0.4)
    ax.invert_yaxis()
    ax.tick_params(axis="y", length=0)

    for a, xmin, xmax, ticks, title, xlab in (
            (ax, 1, 50, [1, 2, 5, 10, 20, 50], LABELS["panel_a"], LABELS["xlab_a"]),
            (bx, 0.1, 30, [0.2, 0.5, 1, 2, 5, 10, 20], LABELS["panel_b"], LABELS["xlab_b"])):
        a.set_xscale("log")
        a.set_xlim(xmin, xmax)
        a.set_xticks(ticks)
        a.xaxis.set_major_formatter(mticker.FuncFormatter(ca_num))
        a.xaxis.set_minor_formatter(mticker.NullFormatter())
        a.set_title(title, fontsize=8, loc="left", pad=16)
        a.set_xlabel(xlab, fontsize=8)

    for a, letter in ((ax, "a"), (bx, "b")):
        a.text(0.0, 1.10, letter, transform=a.transAxes, fontsize=10,
               fontweight="bold", va="bottom", ha="left")

    add_note(fig, 0.0, -0.11,
             LABELS["caption"].format(n=len(shown), ncountries=pc.country.nunique(),
                                      mincases=MIN_CASES,
                                      lo=f"{a_sub.ratio.min():.1f}".replace(".", ","),
                                      hi=f"{a_sub.ratio.max():.1f}".replace(".", ",")),
             fontsize=7, color=COLORS["grey"], ha="left", va="top", transform=ax.transAxes)

    paths = save_figure(fig, OUT)
    print(shown[["asr_world_per_100k|male", "asr_world_per_100k|female", "ratio"]].round(2).to_string())
    print("wrote:", *[str(p) for p in paths])


if __name__ == "__main__":
    main()

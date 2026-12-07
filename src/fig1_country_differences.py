"""
Figure: the cancer types whose incidence differs most between countries,
built entirely from GLOBOCAN 2024 (one source for the whole discourse).

One row per cancer type, one dot per country, coloured by continent, the two
extremes labelled, and the highest/lowest ratio in a column on the right.

Input   data/processed/globocan_asr_by_country.csv
        (written by src/download_globocan_countries.py)
Output  figures/figure1_country_differences.png / .pdf
        data/processed/globocan_country_spread.csv

Who is included
---------------
GLOBOCAN estimates incidence for every country, but not every estimate rests on
data from that country. `method_incidence` records how it was produced; this
figure keeps methods 1, 2a, 2b and 3a - national trends, national or subnational
(registry) rates, and national mortality converted with country-specific M:I
ratios - and drops 3b, 3c, 4 and 5, where rates are modelled from neighbouring
countries or rescaled. A country also needs at least MIN_CASES estimated cases
of that cancer to appear. Sex-specific sites use the sex they apply to.

Usage
    python src/fig1_country_differences.py
"""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import pandas as pd

from labels_ca import CANCER_CA as CANCER_CA_BASE, COUNTRY_CA as COUNTRY_CA_BASE, ca_num
from style import COLORS, PALETTE, apply_style, save_figure, add_note

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed" / "globocan_asr_by_country.csv"
RANK_OUT = ROOT / "data" / "processed" / "globocan_country_spread.csv"
OUT = ROOT / "figures" / "figure1_country_differences"

N_SHOW = 8
ALWAYS_SHOW = ["Lip, oral cavity", "Breast", "Colorectum", "Liver and intrahepatic bile ducts"]
OK_METHODS = {"1", "2a", "2b", "3a"}
MIN_CASES = 100
DROP_CODES = [17, 37, 38, 39, 40]      # NMSC, other/unspecified sites, aggregates
SEX_OF_SITE = {0: "both", 1: "male", 2: "female"}

REGION_ORDER = ["Africa", "Latin America and the Caribbean", "Northern America",
                "Asia", "Europe", "Oceania"]
REGION_CA = {
    "Africa": "Àfrica",
    "Latin America and the Caribbean": "Amèrica Llatina i el Carib",
    "Northern America": "Amèrica del Nord",
    "Asia": "Àsia",
    "Europe": "Europa",
    "Oceania": "Oceania",
}
CANCER_CA = {**CANCER_CA_BASE,
             "Kaposi sarcoma": "Sarcoma de Kaposi",
             "Oropharynx": "Orofaringe",
             "Mesothelioma": "Mesotelioma",
             "Testis": "Testicle",
             "Hodgkin lymphoma": "Limfoma de Hodgkin",
             "Multiple myeloma": "Mieloma múltiple",
             "Brain, central nervous system": "Cervell i sistema nerviós"}
COUNTRY_CA = {**COUNTRY_CA_BASE,
              "Mozambique": "Moçambic", "Viet Nam": "Vietnam", "Myanmar": "Myanmar",
              "Malawi": "Malawi", "Saudi Arabia": "Aràbia Saudita",
              "Tanzania, United Republic of": "Tanzània", "Ethiopia": "Etiòpia",
              "Algeria": "Algèria", "Qatar": "Qatar", "Portugal": "Portugal",
              "Egypt": "Egipte", "Cyprus": "Xipre", "Belarus": "Bielorússia",
              "France, Martinique": "Martinica", "Mongolia": "Mongòlia",
              "Zimbabwe": "Zimbàbue", "Republic of Korea": "Corea del Sud"}

LABELS = {
    "xlabel": "Casos per 100.000 persones i any (taxa estandarditzada per edat, població mundial)",
    "ratio_header": "màx./mín.",
    "caption": (
        "Els {n} tipus de càncer amb més diferència entre països, més el fetge, la mama, el còlon i recte i el llavi i "
        "la cavitat oral,\ninclosos sempre com a referència. Cada punt és un país o territori (entre {kmin} i {kmax} segons el tipus): "
        "s'hi inclouen els\n{ncountries} països on GLOBOCAN estima la incidència a partir de dades del mateix país —registres "
        "o mortalitat nacional—,\ni se n'exclouen els països on les taxes es modelen a partir de les dels veïns. Cal un mínim "
        "de {mincases} casos estimats.\nLes taxes dels càncers propis d'un sexe es calculen només dins d'aquell sexe. "
        "Font: GLOBOCAN 2024, Global Cancer\nObservatory (IARC), estimacions per al 2024."
    ),
}


def ca_country(name: str) -> str:
    return COUNTRY_CA.get(name, name)


def main() -> None:
    g = pd.read_csv(DATA)
    d = g[(~g.is_aggregate) & (g.method_incidence.isin(OK_METHODS))
          & (g.cases >= MIN_CASES) & (~g.cancer_code.isin(DROP_CODES))]
    d = d[[s == SEX_OF_SITE[cs] for s, cs in zip(d.sex, d.cancer_sex)]]
    assert not d.empty

    apply_style()
    spread = (d.groupby("cancer")
                .agg(n_countries=("country", "nunique"),
                     min_asr=("asr_world_per_100k", "min"),
                     max_asr=("asr_world_per_100k", "max"))
                .assign(ratio=lambda t: t.max_asr / t.min_asr)
                .sort_values("ratio", ascending=False))
    spread.round(2).to_csv(RANK_OUT)
    extra = [c for c in ALWAYS_SHOW if c not in spread.head(N_SHOW).index]
    shown = pd.concat([spread.head(N_SHOW), spread.loc[extra]]).sort_values("ratio", ascending=False)

    colours = dict(zip(REGION_ORDER, PALETTE))
    fig, ax = plt.subplots(figsize=(6.6, 6.0))

    for y, (cancer, row) in enumerate(shown.iterrows()):
        sub = d[d.cancer == cancer].sort_values("asr_world_per_100k")
        ax.plot([row.min_asr, row.max_asr], [y, y], color=COLORS["light"],
                lw=1.2, zorder=1, solid_capstyle="round")
        for region in REGION_ORDER:
            s = sub[sub.region == region]
            ax.plot(s.asr_world_per_100k, [y] * len(s), "o", color=colours[region],
                    markersize=4.2, markeredgecolor="white", markeredgewidth=0.4,
                    alpha=0.9, linestyle="none", zorder=3,
                    label=REGION_CA[region] if y == 0 else None)
        for pos, ha in ((sub.iloc[0], "right"), (sub.iloc[-1], "left")):
            ax.annotate(ca_country(pos.country), xy=(pos.asr_world_per_100k, y),
                        xytext=(-6 if ha == "right" else 6, 0),
                        textcoords="offset points", ha=ha, va="center",
                        fontsize=7, color=COLORS["grey"])
        ax.text(1.02, y, f"{row.ratio:.0f}\u00d7", transform=ax.get_yaxis_transform(),
                va="center", ha="left", fontsize=8, color=COLORS["ink"])

    ax.text(1.02, -0.52, LABELS["ratio_header"], transform=ax.get_yaxis_transform(),
            va="center", ha="left", fontsize=7, color=COLORS["grey"])

    ax.set_yticks(range(len(shown)))
    ax.set_yticklabels([CANCER_CA.get(c, c) for c in shown.index], fontsize=8)
    ax.set_ylim(-0.6, len(shown) - 0.4)
    ax.invert_yaxis()
    ax.set_xscale("log")
    ax.set_xlim(0.005, 1500)
    ax.set_xticks([0.01, 0.1, 1, 10, 100])
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(ca_num))
    ax.xaxis.set_minor_formatter(mticker.NullFormatter())
    ax.set_xlabel(LABELS["xlabel"])
    ax.tick_params(axis="y", length=0)

    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.01), ncol=3, fontsize=8,
              handletextpad=0.3, columnspacing=1.4, borderaxespad=0, handlelength=0.8)

    add_note(fig, 0.0, -0.13,
             LABELS["caption"].format(n=N_SHOW, kmin=int(shown.n_countries.min()),
                                      kmax=int(shown.n_countries.max()),
                                      ncountries=d.country.nunique(),
                                      mincases=MIN_CASES),
             fontsize=7, color=COLORS["grey"], ha="left", va="top", transform=ax.transAxes)

    paths = save_figure(fig, OUT)
    print(shown.round(2).to_string())
    print("wrote:", *[str(p) for p in paths])


if __name__ == "__main__":
    main()

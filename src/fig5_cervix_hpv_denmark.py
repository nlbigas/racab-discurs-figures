"""
Figure: cervical cancer in one country, young women against older women.

Cervical cancer and HPV vaccination in one country (Denmark by default).
With one country the two age bands fit on the same pair of axes, so the
comparison that carries the argument - a steep fall in the ages offered the
vaccine, no such fall in the ages too old for it - is read directly.

  panel a  incidence in women 20-29 (vaccine-eligible cohorts) and 45-59
  panel b  HPV vaccination coverage in girls aged 9-14 (WHO/UNICEF)

The change quoted for each age band compares two multi-year periods
(REF_PERIOD against RECENT_PERIOD) rather than two single years: the yearly
counts in the 20-29 band are small, so a peak-to-last-year comparison would
exaggerate whatever noise sits at the ends.

All text drawn on the figure is in Catalan (LABELS below).

Input   data/processed/cervix_incidence_by_age.csv
        data/processed/hpv_coverage.csv   (src/download_cervix_hpv.py)
Output  figures/figure5_cervix_hpv_<country>.png / .pdf

Usage
    python src/fig5_cervix_hpv_denmark.py                  # Denmark (Figure 5)
    python src/fig5_cervix_hpv_denmark.py --country Sweden
"""

from __future__ import annotations

import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import matplotlib.pyplot as plt
import pandas as pd

from style import COLORS, apply_style, save_figure, add_note

ROOT = pathlib.Path(__file__).resolve().parents[1]
INC = ROOT / "data" / "processed" / "cervix_incidence_by_age.csv"
COV = ROOT / "data" / "processed" / "hpv_coverage.csv"

YEAR_FROM = 1990
XLIM = (1989, 2034)
SMOOTH = 3
REF_PERIOD = (2015, 2019)       # before the vaccinated cohorts fill the 20-29 band
RECENT_PERIOD = (2022, 2024)    # the most recent three years
FOCAL, CONTEXT = "#0072B2", COLORS["grey"]

COUNTRY_CA = {"Sweden": "Suècia", "Denmark": "Dinamarca", "Norway": "Noruega",
              "Finland": "Finlàndia", "Australia": "Austràlia"}

LABELS = {
    "a": "Càncer de coll uterí a {country}",
    "b": "Nenes de 9 a 14 anys vacunades contra el VPH",
    "y_inc": "Casos per 100.000 dones i any",
    "y_cov": "Cobertura (%)",
    "young": "20 a 29 anys",
    "older": "45 a 59 anys",
    "change": "{sign}{pct:.0f} %",
    "caption": (
        "Registre nacional de càncer de {country}, dones (IARC Cancer Over Time). Les línies gruixudes són mitjanes "
        "mòbils de {smooth} anys\ni les primes, els valors de cada any. El percentatge compara la taxa mitjana de "
        "{r0}–{r1} amb la de {c0}–{c1}: entre els 20 i\nels 29 anys els casos són pocs ({n_recent} en total els tres "
        "darrers anys), i comparar períodes en lloc d'anys solts evita\nconfondre el soroll amb un canvi. Les dones de "
        "20 a 29 anys d'avui pertanyen a les cohorts a qui es va oferir la vacuna;\nles de 45 a 59, no. En aquests "
        "mateixos anys també va canviar el cribratge, de manera que la caiguda és compatible\namb l'efecte de la vacuna "
        "però aquesta figura sola no el separa del cribratge. Fonts: IARC Cancer Over Time; OMS,\nGlobal Health "
        "Observatory (indicador SDGHPVRECEIVED)."
    ),
}


def smooth(s: pd.Series) -> pd.Series:
    return s.rolling(SMOOTH, center=True, min_periods=1).mean()


def period_mean(d: pd.DataFrame, period: tuple[int, int]) -> float:
    return d[d.year.between(*period)].rate_per_100k.mean()


def main(country: str) -> None:
    inc = pd.read_csv(INC)
    cov = pd.read_csv(COV)
    inc = inc[(inc.country == country) & (inc.year >= YEAR_FROM)]
    cov = cov[cov.country == country].sort_values("year")
    assert not inc.empty, f"no incidence rows for {country}"
    name = COUNTRY_CA.get(country, country)
    apply_style()

    fig, (ax, bx) = plt.subplots(2, 1, figsize=(6.0, 4.6), sharey=False, sharex=True,
                                 gridspec_kw={"height_ratios": [2.1, 1], "hspace": 0.26})

    # the y limit is needed before the labels: a series ending near zero would
    # otherwise push its second label under the axis
    y_top = inc.rate_per_100k.max() * 1.12
    ax.set_ylim(0, y_top)

    changes = {}
    for band, colour, lw, label in (("45-59", CONTEXT, 1.6, LABELS["older"]),
                                    ("20-29", FOCAL, 2.0, LABELS["young"])):
        d = inc[inc.age_group == band].sort_values("year")
        sm = smooth(d.rate_per_100k)
        ax.plot(d.year, d.rate_per_100k, color=colour, lw=0.9, alpha=0.45, zorder=1)
        ax.plot(d.year, sm, color=colour, lw=lw, zorder=3)
        ref, rec = period_mean(d, REF_PERIOD), period_mean(d, RECENT_PERIOD)
        pct = (rec / ref - 1) * 100
        changes[band] = (ref, rec, pct, int(d[d.year.between(*RECENT_PERIOD)].cases.sum()))
        y_label = max(sm.iloc[-1], 0.13 * y_top)
        ax.annotate(label, xy=(d.year.iloc[-1], y_label), xytext=(5, 9),
                    textcoords="offset points", ha="left", va="bottom",
                    fontsize=8, color=colour, annotation_clip=False)
        ax.annotate(LABELS["change"].format(sign="+" if pct > 0 else "\u2212", pct=abs(pct)),
                    xy=(d.year.iloc[-1], y_label), xytext=(5, -3),
                    textcoords="offset points", ha="left", va="top",
                    fontsize=8, color=colour, annotation_clip=False)

    # the two periods being compared, as light bands behind the lines
    for p in (REF_PERIOD, RECENT_PERIOD):
        ax.axvspan(p[0] - 0.5, p[1] + 0.5, color=COLORS["light"], alpha=0.45, zorder=0, lw=0)

    bx.plot(cov.year, cov.coverage_percent, color=FOCAL, lw=1.8, marker="o",
            markersize=3.2, markeredgecolor="white", markeredgewidth=0.5)
    bx.annotate(f"{cov.coverage_percent.iloc[-1]:.0f} %",
                xy=(cov.year.iloc[-1], cov.coverage_percent.iloc[-1]), xytext=(5, 0),
                textcoords="offset points", ha="left", va="center", fontsize=8,
                color=FOCAL, annotation_clip=False)
    # mark a collapse in coverage, if there is one
    lo = cov.loc[cov.coverage_percent.idxmin()]
    if lo.coverage_percent < 0.8 * cov.coverage_percent.max():
        bx.plot(lo.year, lo.coverage_percent, "o", color=FOCAL, markersize=5,
                markeredgecolor="white", markeredgewidth=0.6, zorder=4)
        bx.annotate(f"{lo.coverage_percent:.0f} % el {int(lo.year)}",
                    xy=(lo.year, lo.coverage_percent), xytext=(0, -8),
                    textcoords="offset points", ha="center", va="top",
                    fontsize=7.5, color=FOCAL)

    ax.set_title(LABELS["a"].format(country=name), fontsize=9, loc="left", pad=6)
    bx.set_title(LABELS["b"], fontsize=8.5, loc="left", pad=6)
    ax.set_ylabel(LABELS["y_inc"], fontsize=8)
    bx.set_ylabel(LABELS["y_cov"], fontsize=8)
    bx.set_ylim(0, 100)
    bx.set_yticks([0, 50, 100])
    for a in (ax, bx):
        a.set_xlim(*XLIM)
        a.set_xticks([1990, 2000, 2010, 2020])

    add_note(fig, 0.0, -0.26,
             LABELS["caption"].format(country=name, smooth=SMOOTH,
                                      r0=REF_PERIOD[0], r1=REF_PERIOD[1],
                                      c0=RECENT_PERIOD[0], c1=RECENT_PERIOD[1],
                                      n_recent=changes["20-29"][3]),
             fontsize=7, color=COLORS["grey"], ha="left", va="top", transform=bx.transAxes)

    out = ROOT / "figures" / f"figure5_cervix_hpv_{country.lower().replace(' ', '_')}"
    paths = save_figure(fig, out)
    for band, (ref, rec, pct, n) in changes.items():
        print(f"{country} {band}: {ref:.2f} ({REF_PERIOD[0]}-{REF_PERIOD[1]}) -> "
              f"{rec:.2f} ({RECENT_PERIOD[0]}-{RECENT_PERIOD[1]}) = {pct:+.0f} % ({n} cases)")
    print("wrote:", *[str(p) for p in paths])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--country", default="Denmark")
    main(ap.parse_args().country)

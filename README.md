# Podem evitar el càncer? — figures del discurs

Aquest repositori conté el codi que genera les figures de dades del discurs d'ingrés a la Reial Acadèmia de Ciències i Arts de Barcelona (RACAB) de Núria López-Bigas. Totes les figures es construeixen a partir de dades públiques de l'Agència Internacional de Recerca sobre el Càncer (IARC) i de l'Organització Mundial de la Salut. Qualsevol persona pot descarregar-les i tornar a fer cada figura amb una sola ordre. Les figures i les seves llegendes són en català, tal com apareixen al discurs. La resta del repositori (codi i documentació) és en anglès.

---

This repository rebuilds, from the original public sources, every data figure in the discourse *Podem evitar el càncer?* (Can we prevent cancer?). Núria López-Bigas wrote it for her admission to the Reial Acadèmia de Ciències i Arts de Barcelona (RACAB). The figures are labelled in Catalan because the discourse is in Catalan; code and documentation are in English.

Every number in a figure can be traced to an IARC or WHO dataset. Each download script saves the raw response, a provenance record (URL, access date, SHA-256 checksum, citation) and a tidy table. Each figure script reads only those tables.

## Quick start

```bash
git clone <this repository>
cd racab-discurs-figures
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python run_all.py
```

`run_all.py` downloads the data (about 100 MB), processes it and writes the figures to `figures/` as PNG (300 dpi) and PDF. A full run takes 5–10 minutes; the GLOBOCAN API sometimes asks clients to wait, and the script then pauses on its own. To redraw from data already downloaded, run `python run_all.py --figures`. Every step is a normal script in `src/` that can also be run on its own.

The figures carry no explanatory text inside them, because the discourse puts it in the caption. For a stand-alone version (for a slide, say) with a short grey note under Figures 1–5, run `RACAB_NOTES=1 python run_all.py --figures`.

The figures were designed with Helvetica; on systems without it, matplotlib falls back to Arial or DejaVu Sans, so letter shapes can differ slightly from the printed discourse.

Requires Python 3.10 or later and an internet connection for the first run.

## The figures

| Figure | What it shows | Data source | Scripts |
|---|---|---|---|
| 1 | Incidence of selected cancers, country by country, 2024 | GLOBOCAN 2024 (IARC Cancer Today) | `download_globocan_countries.py` → `fig1_country_differences.py` |
| 2 | Cancer incidence by age, world, 2024 | GLOBOCAN 2024 (IARC Cancer Today) | `download_globocan_age.py` → `fig2_incidence_by_age.py` |
| 3 | Incidence in men and women, and the male:female ratio by country | GLOBOCAN 2024 (IARC Cancer Today) | `download_globocan_countries.py` → `fig3_sex_differences.py` |
| 4 | Lung cancer incidence in Denmark, 1943–2024, men and women | IARC Cancer Over Time | `download_lung_trends.py` → `fig4_lung_denmark.py` |
| 5 | Cervical cancer in Danish women aged 20–29 and 45–59 (top), and HPV vaccination coverage (bottom) | Top: IARC Cancer Over Time (Danish national cancer registry). Bottom: WHO/UNICEF coverage estimates, WHO Global Health Observatory | `download_cervix_hpv.py` → `fig5_cervix_hpv_denmark.py` |
| 6 | Change in colorectal cancer incidence by age group since 1990–94 | IARC CI5plus (2024 v1.1) | `prepare_early_onset.py` → `fig6_7_early_onset_crc.py` |
| 7 | Colorectal cancer risk by year of birth (age-period-cohort model) | IARC CI5plus (2024 v1.1) | `prepare_early_onset.py` → `fig6_7_early_onset_crc.py` (uses `apc_early_onset.py`) |

The Catalan captions, exactly as printed in the discourse, are in [`captions/captions_ca.md`](captions/captions_ca.md).

Figures 8 and 9 of the discourse are not in this repository because they are illustrations, not data figures. Figure 8 shows example mutational signatures (SBS7, SBS4, SBS1) as catalogued by COSMIC. Figure 9 is a schematic adapted from Lopez-Bigas et al., *Nature* 2026.

## Methods in brief

**Figures 1 and 3 (GLOBOCAN 2024).** These use age-standardised incidence rates (world standard population) for every country, downloaded from the Cancer Today API. GLOBOCAN records how each country's incidence was estimated (`method_incidence`). Figures 1 and 3 keep only countries whose estimates rest on that country's own data: methods 1, 2a and 2b (national or registry incidence) and 3a (national mortality converted with country-specific ratios). Estimates modelled from neighbouring countries (3b, 3c, 4, 5) are dropped, because they would distort a comparison between countries. Figure 1 ranks cancers by the ratio of the highest to the lowest country rate. Figure 3 shows, for nine cancers that affect both sexes, the world rates in men and women (panel a) and the country-by-country male:female ratio (panel b). The exact inclusion rules are in the docstrings of each script.

**Figure 2 (GLOBOCAN 2024, world).** This shows crude incidence rates for each 5-year age group. The API does not return the three oldest age groups (75–79, 80–84, 85+) on their own. The script recovers them exactly by subtracting cumulative age spans, since cases and person-years add up across disjoint groups.

**Figure 4 (Cancer Over Time).** This shows age-standardised lung cancer incidence for Denmark, whose national registry covers 100% of the population since 1943, with three-year moving averages.

**Figure 5 (two independent sources).** The top panel comes from IARC Cancer Over Time: cervical cancer cases and person-years registered by the Danish national cancer registry (100% population coverage), from which the rates for ages 20–29 and 45–59 are computed. The bottom panel comes from the WHO Global Health Observatory, indicator `SDGHPVRECEIVED`: the WHO/UNICEF national estimates (WUENIC) of the share of girls aged 9–14 who received the HPV vaccine. That series is available from 2010, so it records coverage, not the start of the Danish programme (2009). Both series are downloaded by `src/download_cervix_hpv.py`, and their URLs and checksums are in `data/raw/cervix_hpv.meta.json`.

**Figures 6 and 7 (CI5plus).** These use colorectal cancer (ICD-10 C18–C20) cases and person-years by sex, 5-year age group and year from the CI5plus detailed dataset. The four populations are:
- Australia: five states with constant coverage since 1983.
- Canada: excluding Quebec, Nova Scotia and the territories.
- England.
- USA: SEER 9 registries.

Figure 6 pools the four populations and both sexes. Age-standardised rates (Segi world standard) for each age group are smoothed with a three-year moving average and divided by the 1990–1994 mean. Figure 7 fits a Poisson age-period-cohort model per country, with ages 20–74 and men and women together (sex as a factor). Following Downham et al., *J Natl Cancer Inst* 2026;118(4):751–756 ([doi:10.1093/jnci/djaf238](https://doi.org/10.1093/jnci/djaf238)), the linear trend is attributed to birth cohort, and the result is a rate ratio relative to people born in 1960.

The same pipeline reproduces that paper's early-onset colorectal results. For example, the annual change at ages 20–49 over 2008–2017 is 3.4% in the USA, 3.5% in Canada and 4.5% in England, identical to the published values.

## Repository layout

```
racab-discurs-figures/
├── README.md
├── run_all.py               rebuild everything
├── requirements.txt
├── captions/
│   └── captions_ca.md       Catalan captions as printed in the discourse
├── src/
│   ├── style.py             shared figure style (minimal, white background)
│   ├── labels_ca.py         Catalan names for countries and cancer types
│   ├── download_*.py        fetch data from IARC / WHO, write provenance records
│   ├── prepare_early_onset.py   CI5plus counts, rates and trends
│   ├── apc_early_onset.py       age-period-cohort models
│   └── fig*.py              one script per figure
├── data/
│   ├── raw/                 downloaded files (not committed) + *.meta.json provenance
│   └── processed/           tidy tables the figures read
└── figures/                 output, PNG (300 dpi) and PDF
```

## Figure style

All figures share `src/style.py`: white background, left and bottom axes only, a small palette that is safe for colour-blind readers (Okabe–Ito), direct labels in place of legends where possible, and a Catalan decimal comma.

## Data sources and citation

- **GLOBOCAN 2024.** Global Cancer Observatory: Cancer Today. Lyon, France: International Agency for Research on Cancer. https://gco.iarc.who.int/today
- **Cancer Over Time.** Global Cancer Observatory: Cancer Over Time. Lyon, France: International Agency for Research on Cancer. https://gco.iarc.who.int/overtime
- **CI5plus.** Cancer Incidence in Five Continents Time Trends (CI5plus), detailed data, version 2024 1.1. Lyon, France: International Agency for Research on Cancer. https://ci5.iarc.who.int/ci5plus
- **HPV vaccination coverage.** WHO/UNICEF estimates, WHO Global Health Observatory, indicator SDGHPVRECEIVED. https://www.who.int/data/gho

The data belong to IARC and WHO and are subject to their terms of use. This repository does not redistribute the raw files. It downloads them from the source and records exactly what was retrieved and when (`data/raw/*.meta.json`). Estimates can be revised when the sources publish new versions. If a figure changes after a fresh download, compare the checksums in the provenance records.

## License

Code: MIT (see `LICENSE`). Figures and captions: © Núria López-Bigas, reusable with attribution.

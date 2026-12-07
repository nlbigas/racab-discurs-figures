"""
Catalan labels shared by the figures (country and cancer names, number format).

The figures are drawn in Catalan because they illustrate a Catalan text; the
code, data and documentation are in English.
"""

from __future__ import annotations

COUNTRY_CA = {
    "Australia": "Austràlia", "China": "Xina", "India": "Índia",
    "Kenya": "Kenya", "Kuwait": "Kuwait", "Lithuania": "Lituània",
    "Morocco": "Marroc", "Norway": "Noruega",
    "Republic of Korea": "Corea del Sud", "Russian Federation": "Rússia",
    "Singapore": "Singapur", "Zimbabwe": "Zimbàbue",
    "Czech Republic": "Txèquia", "Italy": "Itàlia", "Spain": "Espanya",
    "Uganda": "Uganda", "Japan": "Japó", "Thailand": "Tailàndia",
    "The Netherlands": "Països Baixos", "Belgium": "Bèlgica",
    "France": "França", "Germany": "Alemanya", "United Kingdom": "Regne Unit",
    "Turkey": "Turquia", "Brazil": "Brasil", "Denmark": "Dinamarca",
    "Sweden": "Suècia", "Switzerland": "Suïssa", "Poland": "Polònia",
    "Ireland": "Irlanda", "Iceland": "Islàndia", "Estonia": "Estònia",
    "Latvia": "Letònia", "Slovakia": "Eslovàquia", "Slovenia": "Eslovènia",
    "Croatia": "Croàcia", "Cyprus": "Xipre", "Israel": "Israel",
    "New Zealand": "Nova Zelanda", "United States of America": "Estats Units",
    "Canada": "Canadà", "Colombia": "Colòmbia", "Argentina": "Argentina",
    "Philippines": "Filipines", "Viet Nam": "Vietnam", "Malaysia": "Malàisia",
}

# GLOBOCAN cancer names -> Catalan
CANCER_CA = {
    "Breast": "Mama",
    "Colorectum": "Còlon i recte",
    "Prostate": "Pròstata",
    "Trachea, bronchus and lung": "Pulmó",
    "Bladder": "Bufeta urinària",
    "Liver and intrahepatic bile ducts": "Fetge",
    "Non-Hodgkin lymphoma": "Limfoma no hodgkinià",
    "Lip, oral cavity": "Llavi i cavitat oral",
    "Cervix uteri": "Coll uterí",
    "Stomach": "Estómac",
    "Melanoma of skin": "Melanoma de pell",
    "Oesophagus": "Esòfag",
    "Leukaemia": "Leucèmia",
    "Thyroid": "Tiroide",
    "Pancreas": "Pàncrees",
    "Kidney": "Ronyó",
    "Corpus uteri": "Cos uterí",
    "Ovary": "Ovari",
    "Nasopharynx": "Nasofaringe",
}


def ca_num(x: float, _pos: int) -> str:
    """Tick formatter: Catalan decimal comma, no trailing zeros."""
    return f"{x:g}".replace(".", ",")

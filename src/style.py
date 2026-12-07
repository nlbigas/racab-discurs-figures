"""
House figure style for this project ("discurs").

One import, one call — every figure in `src/fig*.py` starts with:

    from style import apply_style, COLORS, save_figure
    apply_style()

Design brief: minimalistic, white background, no chart junk.
  * white figure and axes background, no grid by default
  * only left and bottom spines, ticks pointing outward
  * three font sizes mapped to role (title/axis = 9, annotation/legend = 8,
    tick labels = 7)
  * a small, colour-vision-deficiency-safe palette; grey for context marks
  * direct labelling preferred over legend boxes
  * figures saved at 300 dpi as PNG plus a vector PDF
"""

from __future__ import annotations

import os
import pathlib

import matplotlib as mpl
import matplotlib.pyplot as plt

# --- palette ---------------------------------------------------------------
# Okabe-Ito derived; deuteranopia-safe, muted enough for a white page.
COLORS = {
    "ink": "#1a1a1a",        # primary data / text
    "grey": "#8c8c8c",       # context marks, annotations
    "light": "#d9d9d9",      # fills, reference bands
    "blue": "#0072B2",
    "orange": "#D55E00",
    "teal": "#009E73",
    "purple": "#7A5195",
}

# Okabe-Ito categorical palette, for figures with several peer categories.
# Deuteranopia-safe and distinguishable in greyscale order.
PALETTE = [
    "#0072B2",   # blue
    "#D55E00",   # vermillion
    "#009E73",   # bluish green
    "#CC79A7",   # reddish purple
    "#E69F00",   # orange
    "#56B4E9",   # sky blue
]

BASE, SMALL, TINY = 9, 8, 7

# The printed discourse carries each figure's explanation in its caption
# (captions/captions_ca.md), so the long grey note under some figures is off by
# default. Set RACAB_NOTES=1 to draw it, e.g. for a stand-alone slide.
DRAW_NOTES = os.environ.get("RACAB_NOTES") == "1"


def add_note(fig, *args, **kwargs):
    """fig.text(...) for the explanatory note under a figure, drawn only if DRAW_NOTES."""
    if DRAW_NOTES:
        return fig.text(*args, **kwargs)
    return None


def apply_style() -> None:
    """Set the project-wide matplotlib defaults. Call before plotting."""
    mpl.rcParams.update(
        {
            # canvas
            "figure.facecolor": "white",
            "savefig.facecolor": "white",
            "axes.facecolor": "white",
            "savefig.dpi": 300,
            "figure.dpi": 150,
            "savefig.bbox": "tight",
            "savefig.pad_inches": 0.02,
            # frame
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.edgecolor": COLORS["ink"],
            "axes.linewidth": 0.8,
            "axes.grid": False,
            # ticks
            "xtick.direction": "out",
            "ytick.direction": "out",
            "xtick.major.width": 0.8,
            "ytick.major.width": 0.8,
            "xtick.major.size": 3.5,
            "ytick.major.size": 3.5,
            "xtick.color": COLORS["ink"],
            "ytick.color": COLORS["ink"],
            # type
            "font.family": "sans-serif",
            "font.sans-serif": ["Helvetica", "Arial", "DejaVu Sans"],
            "font.size": BASE,
            "axes.titlesize": BASE,
            "axes.labelsize": BASE,
            "axes.titleweight": "regular",
            "axes.titlelocation": "left",
            "axes.titlepad": 8,
            "axes.labelcolor": COLORS["ink"],
            "text.color": COLORS["ink"],
            "legend.fontsize": SMALL,
            "xtick.labelsize": TINY,
            "ytick.labelsize": TINY,
            # legend
            "legend.frameon": False,
            "legend.handlelength": 1.4,
            "legend.borderpad": 0.0,
            # lines
            "lines.linewidth": 1.6,
            "lines.markersize": 4,
            "lines.solid_capstyle": "round",
        }
    )


def save_figure(fig, path: str | pathlib.Path, pdf: bool = True) -> list[pathlib.Path]:
    """Save a figure as 300-dpi PNG (+ vector PDF) and return the paths written."""
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    out = [path.with_suffix(".png")]
    fig.savefig(out[0])
    if pdf:
        out.append(path.with_suffix(".pdf"))
        fig.savefig(out[1])
    return out

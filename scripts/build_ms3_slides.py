"""Build the Milestone 3 slide deck (pptx + pdf) from the numbers the MS3 notebook computes.

    uv run python scripts/ms3_slide_data.py                      # runs notebooks/ms3.ipynb, saves the numbers
    uv run --with python-pptx python scripts/build_ms3_slides.py # draws figures/slides/*.png, writes the deck

Writes `Milestone 3/SnowPredict_MS3.pptx` and, if LibreOffice (`soffice`) is installed, the PDF next to it.
Every number on a slide is read from data/processed/ms3_slide_data.pkl, so it traces to the notebook.
"""
from __future__ import annotations

import os
import pickle
import shutil
import subprocess
import tempfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402
from pptx import Presentation  # noqa: E402
from pptx.dml.color import RGBColor  # noqa: E402
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE  # noqa: E402
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN  # noqa: E402
from pptx.util import Inches, Pt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
# The pickle is written locally by scripts/ms3_slide_data.py from our own notebook; it is not external input.
D = pickle.loads((ROOT / "data/processed/ms3_slide_data.pkl").read_bytes())
FIG = ROOT / "figures/slides"
OUT = ROOT / "Milestone 3/SnowPredict_MS3.pptx"

# ---- palette and type ------------------------------------------------------------------------------------------
PAPER, INK, MUTED, FAINT, RULE = "#F6F4EF", "#1A1F26", "#5F6670", "#9AA0A8", "#D9D4CA"
MODEL = "#B42A45"                      # "our model" (ridge on error) everywhere in the deck
RESORT = {"Aspen": "#2964A0", "Brighton": "#B8671E", "Heavenly": "#118C72"}  # validated, see dataviz check
SERIF, SANS = "Georgia", "Helvetica Neue"
RESORTS = D["resorts"]
REF = D["reference_name"]
S = D["scores"]
MONTH_ORDER = [11, 12, 1, 2, 3, 4]
MONTH_NAME = D["months"]


def mae(resort, forecast):
    return S.loc[(resort, forecast), "MAE"]


plt.rcParams.update({
    "font.family": SANS, "font.size": 14, "text.color": INK,
    "figure.facecolor": PAPER, "axes.facecolor": PAPER, "savefig.facecolor": PAPER,
    "axes.edgecolor": RULE, "axes.labelcolor": MUTED, "axes.labelsize": 13,
    "axes.titlesize": 15, "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.titlepad": 10,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "axes.grid": True, "axes.grid.axis": "y", "grid.color": "#E6E1D7", "grid.linewidth": 1,
    "axes.axisbelow": True, "xtick.color": MUTED, "ytick.color": MUTED,
    "xtick.labelsize": 12.5, "ytick.labelsize": 12.5, "xtick.major.size": 0, "ytick.major.size": 0,
    "legend.frameon": False, "legend.fontsize": 13, "lines.solid_capstyle": "round",
})


def save(fig, name):
    FIG.mkdir(parents=True, exist_ok=True)
    path = FIG / f"{name}.png"
    fig.savefig(path, dpi=220)
    plt.close(fig)
    return path


# ---- figures ---------------------------------------------------------------------------------------------------
def fig_title_curves():
    """Average depth through the winter, training winters (the climatology the reference uses)."""
    fig, ax = plt.subplots(figsize=(6.2, 4.6), layout="constrained")
    for r in RESORTS:
        c = D["clim"][r]
        c = c.loc[30:242]                                   # Oct 31 .. May 31
        ax.plot(c.index, c.values, color=RESORT[r], lw=2.4)
    # Direct labels placed where the curves separate: Heavenly left of its peak, Brighton on its late melt.
    hv, br, asp = (D["clim"][r] for r in ("Heavenly", "Brighton", "Aspen"))
    ax.text(hv.loc[30:242].idxmax() - 6, hv.loc[30:242].max() + 2, "Heavenly", ha="right", fontsize=13)
    ax.text(214, br.loc[214] + 4, "Brighton", ha="left", fontsize=13)
    ax.text(asp.loc[30:242].idxmax(), asp.loc[30:242].max() + 6, "Aspen", ha="center", fontsize=13)
    ticks = {31: "Nov", 92: "Jan", 151: "Mar", 212: "May"}
    ax.set_xticks(list(ticks), list(ticks.values()))
    ax.set_xlim(25, 262)
    ax.set_ylim(0, None)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f} cm"))
    ax.grid(False)
    ax.spines["bottom"].set_color(RULE)
    ax.tick_params(axis="y", labelsize=11.5)
    return save(fig, "s01_climatology")


def fig_scatter():
    fig, axes = plt.subplots(1, 3, figsize=(11.8, 4.55), sharex=True, sharey=True, layout="constrained")
    lim = 100 * np.ceil(max(D["scatter"][r].max().max() for r in RESORTS) / 100)
    for ax, r in zip(axes, RESORTS):
        s = D["scatter"][r]
        ax.scatter(s.snwd_t, s.y, s=7, alpha=0.22, color=RESORT[r], linewidths=0, rasterized=True)
        ax.plot([0, lim], [0, lim], color=MUTED, lw=1.2, ls=(0, (4, 3)))
        ax.set(xlim=(-5, lim), ylim=(-5, lim), aspect="equal",
               xticks=np.arange(0, lim + 1, 100), yticks=np.arange(0, lim + 1, 100))
        ax.grid(axis="both")
        ax.set_title(f"{r}    r = {s.snwd_t.corr(s.y):.2f}")
    axes[0].text(lim * 0.62, lim * 0.5, "no change", color=MUTED, fontsize=12, rotation=45,
                 ha="center", va="center", rotation_mode="anchor")
    axes[0].set_ylabel("Depth 30 days later (cm)")
    axes[1].set_xlabel("Depth on the issue day (cm)")
    return save(fig, "s03_depth_now_vs_later")


def fig_change():
    fig, axes = plt.subplots(1, 3, figsize=(11.8, 4.3), sharey=True, layout="constrained")
    x = np.arange(len(MONTH_ORDER))
    for ax, r in zip(axes, RESORTS):
        q = D["change"][r].reindex(MONTH_ORDER)
        ax.vlines(x, q[0.25], q[0.75], color=RESORT[r], lw=11, alpha=0.30, capstyle="round")
        ax.scatter(x, q[0.5], color=RESORT[r], s=70, zorder=3, edgecolor=PAPER, linewidth=1.5)
        ax.axhline(0, color=MUTED, lw=1.1)
        ax.set_xticks(x, [MONTH_NAME[m] for m in MONTH_ORDER])
        ax.set_title(r)
    axes[0].set_ylabel("30-day change in depth (cm)")
    axes[1].set_xlabel("Target month")
    return save(fig, "s04_change_by_month")


def fig_baselines():
    fig, ax = plt.subplots(figsize=(11.8, 3.3), layout="constrained")
    marks = {"Climatology": dict(marker="s", facecolor="none", edgecolor=FAINT),
             "Persistence": dict(marker="^", facecolor="none", edgecolor=FAINT),
             REF: dict(marker="o", facecolor=INK, edgecolor=INK)}
    y = {r: i for i, r in enumerate(reversed(RESORTS))}
    for r in RESORTS:
        vals = [mae(r, f) for f in marks]
        ax.hlines(y[r], min(vals), max(vals), color=RULE, lw=2, zorder=1)
        for f, kw in marks.items():
            ax.scatter(mae(r, f), y[r], s=120, linewidth=2, zorder=3, **kw)
    low = RESORTS[-1]                                   # Heavenly: the three marks are far apart
    labels = {"Climatology": "climatology", "Persistence": "persistence", REF: "reference"}
    for f in marks:
        ax.annotate(labels[f], (mae(low, f), y[low]), xytext=(0, -24), textcoords="offset points",
                    ha="center", fontsize=12.5, color=INK if f == REF else MUTED)
    ax.set_yticks(list(y.values()), list(y.keys()), fontsize=14, color=INK)
    ax.set_ylim(-0.85, 2.5)
    ax.set_xlim(0, 60)
    ax.grid(axis="x")
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Validation MAE, 2017–2020 (cm)")
    return save(fig, "s05_baselines")


def fig_depth_vs_error():
    """Extra validation MAE when ridge is fit to depth instead of the reference's error."""
    fig, ax = plt.subplots(figsize=(6.4, 3.3), layout="constrained")
    y = {r: i for i, r in enumerate(reversed(RESORTS))}
    for r in RESORTS:
        extra = mae(r, "Ridge on depth") - mae(r, "Ridge on error")
        ax.barh(y[r], extra, height=0.5, color=RESORT[r])
        ax.text(extra + 0.06, y[r], f"+{extra:.1f} cm", va="center", fontsize=13.5, color=INK)
    ax.set_yticks(list(y.values()), list(y.keys()), fontsize=14, color=INK)
    ax.set_xlim(0, 3.5)
    ax.grid(axis="x")
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Extra validation MAE from fitting depth (cm)")
    return save(fig, "s09_depth_vs_error")


def fig_cv():
    fig, ax = plt.subplots(figsize=(8.2, 4.5), layout="constrained")
    ax.axhline(0, color=MUTED, lw=1.1)
    ax.text(0.11, 0.05, "same as the reference", color=MUTED, fontsize=12, va="bottom")
    for r in RESORTS:
        gain, _ = D["cv"][r]
        ax.semilogx(gain.index, gain.values, color=RESORT[r], lw=2.4)
        a, g = gain.idxmax(), gain.max()
        ax.scatter(a, g, color=RESORT[r], s=80, zorder=3, edgecolor=PAPER, linewidth=1.5)
        ax.annotate(r, (gain.index[0], gain.iloc[0]), xytext=(0, 7), textcoords="offset points",
                    ha="left", fontsize=12.5, color=INK)
    ax.set_xlabel("Ridge α (log scale)")
    ax.set_ylabel("Cross-validated gain over reference (cm)")
    ax.set_xlim(0.08, 1.4e5)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}" if v >= 1 else f"{v:g}"))
    return save(fig, "s10_ridge_cv")


def fig_monthly():
    fig, axes = plt.subplots(1, 3, figsize=(11.8, 4.2), sharey=True, layout="constrained")
    series = {"Climatology": dict(color=FAINT, ls=(0, (1, 2.2)), lw=2, marker="s", ms=5),
              "Persistence": dict(color=FAINT, ls=(0, (5, 3)), lw=2, marker="^", ms=6),
              REF: dict(color=INK, lw=2.4, marker="o", ms=6),
              "Ridge on error": dict(color=MODEL, lw=2.4, marker="D", ms=5.5)}
    x = np.arange(len(MONTH_ORDER))
    for ax, r in zip(axes, RESORTS):
        m = D["monthly_mae"][r].reindex(MONTH_ORDER)
        for name, kw in series.items():
            ax.plot(x, m[name], label=name, markeredgecolor=PAPER, markeredgewidth=0.8, **kw)
        ax.set_xticks(x, [MONTH_NAME[k] for k in MONTH_ORDER])
        ax.set_title(r)
    axes[0].set_ylim(0, 100)
    axes[0].set_ylabel("Validation MAE (cm)")
    labels = ["climatology", "persistence", "reference", "ridge on error"]
    handles = axes[0].get_lines()[:4]
    fig.legend(handles, labels, loc="outside upper right", ncols=4, fontsize=12.5, handlelength=2.6)
    return save(fig, "s12_mae_by_month")


def fig_winters():
    w = pd.DataFrame(D["winter_mae"])
    fig, ax = plt.subplots(figsize=(8.2, 4.4), layout="constrained")
    x = np.arange(len(w))
    width = 0.24
    for i, r in enumerate(RESORTS):
        ax.bar(x + (i - 1) * width, w[r], width=width * 0.86, color=RESORT[r], label=r)
    ax.axhline(0, color=INK, lw=1.1)
    ax.set_xticks(x, [f"{y - 1}–{str(y)[2:]}" for y in w.index])
    ax.set_ylabel("Ridge MAE − reference MAE (cm)")
    ax.set_ylim(-2, 2)
    ax.text(-0.45, 1.85, "ridge worse", color=MUTED, fontsize=12.5, va="top")
    ax.text(-0.45, -1.85, "ridge better", color=MUTED, fontsize=12.5, va="bottom")
    ax.legend(loc="upper right", ncols=3, fontsize=12.5, handlelength=1, handleheight=1)
    return save(fig, "s13_by_winter")


# ---- slide helpers ---------------------------------------------------------------------------------------------
def rgb(hex_):
    return RGBColor.from_string(hex_.lstrip("#"))


prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
L, W_CONTENT = 0.75, 11.83


def text(slide, x, y, w, h, paragraphs, size=16, color=INK, font=SANS, bold=False, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, spacing=1.12, space_after=0):
    """paragraphs: str, or list of str / list of (text, overrides) runs."""
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    if isinstance(paragraphs, str):
        paragraphs = [paragraphs]
    for i, para in enumerate(paragraphs):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = spacing
        p.space_after = Pt(space_after)
        runs = [(para, {})] if isinstance(para, str) else para
        for run_text, over in runs:
            run = p.add_run()
            run.text = run_text
            f = run.font
            f.name = over.get("font", font)
            f.size = Pt(over.get("size", size))
            f.bold = over.get("bold", bold)
            f.italic = over.get("italic", False)
            f.color.rgb = rgb(over.get("color", color))
    return box


def _plain(shape):
    """Drop the theme style reference so no renderer adds a shadow or effect."""
    style = shape._element.find("{http://schemas.openxmlformats.org/presentationml/2006/main}style")
    if style is not None:
        shape._element.remove(style)


def line(slide, x1, y1, x2, y2, color=RULE, width=1.0):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = rgb(color)
    c.line.width = Pt(width)
    _plain(c)
    return c


def rect(slide, x, y, w, h, fill=None, outline=None, width=1.0, shape=MSO_SHAPE.RECTANGLE):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill:
        s.fill.solid()
        s.fill.fore_color.rgb = rgb(fill)
    else:
        s.fill.background()
    if outline:
        s.line.color.rgb = rgb(outline)
        s.line.width = Pt(width)
    else:
        s.line.fill.background()
    _plain(s)
    return s


def image(slide, path, x, y, w):
    return slide.shapes.add_picture(str(path), Inches(x), Inches(y), width=Inches(w))


def new_slide(title, notes, tag=None, lede=None):
    slide = prs.slides.add_slide(BLANK)
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = rgb(PAPER)
    top = 0.55
    if tag:
        text(slide, L, 0.42, 6, 0.3, tag, size=12.5, color=MODEL, bold=True)
        top = 0.74
    if title:
        text(slide, L, top, W_CONTENT, 0.8, title, size=30, font=SERIF, spacing=1.0)
    if lede:
        text(slide, L, top + 0.72, W_CONTENT, 0.5, lede, size=16.5, color=MUTED)
    n = len(prs.slides)
    if n > 1:
        text(slide, L, 6.95, 6, 0.25, "SnowPredict  ·  Group 37  ·  Milestone 3", size=10.5, color=FAINT)
        text(slide, 13.333 - L - 1, 6.95, 1, 0.25, str(n), size=10.5, color=FAINT, align=PP_ALIGN.RIGHT)
    slide.notes_slide.notes_text_frame.text = " ".join(notes.split())   # one paragraph, no hard wraps
    return slide


def table(slide, x, y, col_w, rows, row_h=0.42, header_size=13, size=15.5, bold_rows=(), color_rows=None,
          first_col_align=PP_ALIGN.LEFT):
    """Rules-only table: header row, then data rows. color_rows maps row index -> text color."""
    color_rows = color_rows or {}
    total = sum(col_w)
    for i, row in enumerate(rows):
        cy = y + i * row_h
        cx = x
        for j, cell in enumerate(row):
            header = i == 0
            align = first_col_align if j == 0 else PP_ALIGN.RIGHT
            text(slide, cx + (0 if j == 0 else 0), cy, col_w[j] - (0.15 if j else 0), row_h, cell,
                 size=header_size if header else size, color=MUTED if header else color_rows.get(i, INK),
                 bold=(i in bold_rows), align=align, anchor=MSO_ANCHOR.MIDDLE)
            cx += col_w[j]
        if i == 0:
            line(slide, x, cy + row_h, x + total, cy + row_h, color=INK, width=0.9)
        elif i < len(rows) - 1:
            line(slide, x, cy + row_h, x + total, cy + row_h, color=RULE, width=0.6)


def minus(t):
    return t.replace("-", "−")


def signed(v):
    return "0.00" if abs(v) < 0.005 else minus(f"{v:+.2f}")


def cm(v, sign=False):
    return f"{v:+.2f}" if sign else f"{v:.1f}"


# ---- slides ----------------------------------------------------------------------------------------------------
def build():
    figs = {f.__name__: f() for f in [fig_title_curves, fig_scatter, fig_change, fig_baselines,
                                       fig_depth_vs_error, fig_cv, fig_monthly, fig_winters]}
    n_train = D["n_train"]
    n_val = D["n_val"]["Aspen"]
    ridge = {r: mae(r, "Ridge on error") for r in RESORTS}
    ref = {r: mae(r, REF) for r in RESORTS}

    # 1 title
    s = new_slide(None, f"""
Hi, we're group 37. Last time we turned the proposal into one question: can a model predict measured
snow depth 30 days ahead at three ski areas better than the seasonal average.
This milestone: what the cleaned data showed us, the baseline we built from it, and the plan for the final models.
The chart is the average snow depth through the winter at each site, from training winters only.
""")
    text(s, L, 2.0, 6, 1.0, "SnowPredict", size=54, font=SERIF)
    text(s, L, 3.1, 5.6, 1.0, "Predicting snow depth 30 days ahead at Aspen, Brighton and Heavenly",
         size=20, color=MUTED, spacing=1.15)
    text(s, L, 4.75, 5.6, 1.4, [
        [("Milestone 3", {"bold": True, "color": INK})],
        "Exploratory analysis, a baseline model, and the pipeline",
        "",
        "Group 37  ·  Nat Toms, Owen Cruz-Abrams, Martha le Huray",
        "TF: Yinpeng Cai  ·  December 2026",
    ], size=14, color=MUTED, spacing=1.2)
    image(s, figs["fig_title_curves"], 6.75, 1.5, 5.85)
    text(s, 7.2, 6.05, 5.6, 0.3, "Average snow depth, training winters", size=11.5, color=FAINT)

    # 2 recap
    s = new_slide("Where Milestone 2 left us", """
Quick recap. The target is the depth a SNOTEL station measures 30 days after the day we forecast from.
We only score real measurements, never gap-filled values.
Inputs are things we could know on that day: the calendar, station depth and snow-water equivalent, and
Open-Meteo reanalysis weather. Everything is split by whole winter: we train through 2016, validate on
2017 to 2020, and the 2021 to 2026 winters stay closed until the very last run.
To be upfront: early exploration did plot and score the simple baselines on those winters. The notebook says so
(D-039), and no model has been fit or scored on them.
""")
    text(s, L, 1.65, 5.3, 2.5,
         "Can we predict snow depth 30 days ahead more accurately than the seasonal average, "
         "or than today's depth?", size=24, font=SERIF, spacing=1.15)
    text(s, L, 3.75, 5.3, 0.9, "One model per site: Aspen (Kiln + Brumley average), Brighton, Heavenly.",
         size=15, color=MUTED)
    rows = [("Target", "Measured SNOTEL depth on day t + 30. Gap-filled values are never scored."),
            ("Inputs", f"{D['n_feats']} predictors known on day t: calendar, station depth and snow water, "
                       "Open-Meteo ERA5 weather."),
            ("Cleaning", "NRCS edits kept, impossible values and spikes removed, gaps of up to 3 days filled.")]
    for i, (k, v) in enumerate(rows):
        yy = 1.68 + i * 1.1
        text(s, 6.9, yy, 1.4, 0.4, k, size=15, bold=True)
        text(s, 8.3, yy, 4.25, 0.9, v, size=15, color=INK, spacing=1.12)
        if i < 2:
            line(s, 6.9, yy + 0.93, 12.58, yy + 0.93)
    # split timeline: winters 1998-2026 drawn to scale
    x0, x1, y0 = L, 12.58, 5.35
    per = (x1 - x0) / (2026 - 1998 + 1)
    for (a, b, fill, outline, label, sub) in [
        (1998, 2016, INK, None, "Train", "winters to 2016"),
        (2017, 2020, MUTED, None, "Validate", "2017–2020"),
        (2021, 2026, None, INK, "Test", "2021–2026, scored once")]:
        xa = x0 + (a - 1998) * per
        wb = (b - a + 1) * per - 0.06
        rect(s, xa, y0, wb, 0.42, fill=fill, outline=outline, width=1.2)
        text(s, xa + 0.14, y0, wb, 0.42, label, size=13.5, bold=True, color=INK if outline else PAPER,
             anchor=MSO_ANCHOR.MIDDLE)
        text(s, xa, y0 + 0.55, 4.2, 0.3, sub, size=12.5, color=MUTED)

    # 3 depth now vs later
    s = new_slide("Today's depth explains most of the depth a month later", f"""
First EDA finding. Each dot is one forecast date in the training winters: depth on the day we forecast
from on the x-axis, depth 30 days later on the y-axis. The correlation is about 0.8 at every site.
So "the snow you have now" is most of the answer. The misses aren't random: shallow snow tends to grow
(dots above the line) and deep spring snow tends to shrink. That points at the calendar.
""", lede="Training winters. Each dot is one forecast date; r is the correlation.")
    image(s, figs["fig_scatter"], L, 2.0, 11.8)

    # 4 change by month
    feb_mid = D["change"]["Heavenly"]
    s = new_slide("Snow piles up through March and melts in April", f"""
Here is the change over the next 30 days, grouped by the month we're predicting. Dots are medians,
bars are the middle half of years.
Through March the typical change is positive at all three sites; in April it turns negative.
Heavenly varies the most: in January the middle half runs from about {feb_mid.loc[1, 0.25]:+.0f} to
{feb_mid.loc[1, 0.75]:+.0f} cm. Because the typical change depends on the date, we add it to today's depth.
""", lede="30-day change in depth by target month, training winters. Dot: median. Bar: middle half of years.")
    image(s, figs["fig_change"], L, 2.05, 11.8)

    # 5 reference
    s = new_slide("So the bar is today's depth plus the usual change", f"""
Those two plots give us the reference forecast: today's depth plus how much the average winter
changes between today and the target date, floored at zero. The averages come from training winters only.
It's not a model; nothing is fit except the climatology. It beats both baselines the staff asked for, at all three
sites: {ref['Aspen']:.1f} cm MAE at Aspen against {mae('Aspen', 'Climatology'):.1f} for climatology, and at
Heavenly {ref['Heavenly']:.1f} against {mae('Heavenly', 'Persistence'):.1f} for persistence.
We keep reporting climatology and persistence, but this is the number a model has to beat.
""")
    text(s, L, 1.55, W_CONTENT, 0.6, [[
        ("reference", {"bold": True}), ("  =  depth today  +  ( average depth on day t + 30  −  average depth on day t )",
                                        {})]], size=21, font=SERIF)
    text(s, L, 2.17, W_CONTENT, 0.4, "Averages from training winters only, ±7 days around each date. Floored at 0 cm.",
         size=14.5, color=MUTED)
    image(s, figs["fig_baselines"], L, 2.9, 11.8)

    # 6 decision D-046
    cov = D["coverage"]
    before, after = cov.loc[("Aspen", "val"), "With gauges"], cov.loc[("Aspen", "val"), "Without gauges"]
    s = new_slide("We dropped two station rain-gauge features", f"""
A decision from the coverage check. Two predictors were 7- and 30-day precipitation totals from the
SNOTEL gauge. Aspen's gauge has missing days, and because we only use complete rows, those gaps
deleted {after - before} of Aspen's {after} validation dates.
We could keep them and lose the dates, fill the gaps, or drop them. Filling would be one more fitted step
we'd have to check for leakage, and Open-Meteo gives precipitation over the same windows with no gaps.
So we dropped them. We decided this on row counts, before scoring any model.
""", tag="Decision D-046")
    text(s, L, 2.05, 5.2, 1.3, [[(f"{before}", {"color": FAINT}), ("  →  ", {"color": FAINT, "font": "Arial"}),
                                 (f"{after}", {})]], size=64, font=SANS)
    text(s, L, 3.35, 5.0, 0.8, "Aspen validation dates. Training rows and the other two sites don't change.",
         size=15, color=MUTED)
    opts = [("Keep them", "lose 49 Aspen validation dates to gauge gaps"),
            ("Fill the gaps", "one more fitted step to check for leakage"),
            ("Drop them", "Open-Meteo precipitation covers the same 7- and 30-day windows")]
    for i, (k, v) in enumerate(opts):
        yy = 2.1 + i * 0.95
        chosen = i == 2
        text(s, 6.9, yy, 2.0, 0.4, k, size=15.5, bold=True, color=MODEL if chosen else INK)
        text(s, 8.9, yy, 3.7, 0.8, v, size=15, color=INK if chosen else MUTED)
        if i < 2:
            line(s, 6.9, yy + 0.78, 12.58, yy + 0.78)
    text(s, L, 4.15, 5.0, 0.5, "Decided on row counts, before any model was scored.", size=15, color=INK)

    # 7 features
    fc = pd.DataFrame(D["feature_checks"]).set_index("Resort")
    pairs = fc["Feature pairs with |r| > 0.95"]
    top_r = fc["Largest |r| with reference error"]
    skew = fc["Skew of reference error"]
    s = new_slide("The predictors overlap and barely track the reference's error", f"""
Two checks on the {D['n_feats']} predictors, training winters only.
First, they repeat each other: {pairs.min()} to {pairs.max()} pairs per site correlate above 0.95,
for example season snowfall and the season's peak depth. Plain least squares would be unstable, so we use ridge.
Second, no single predictor correlates with the reference's error by more than {top_r.max():.2f}. That set our
expectations: if there's a gain, it will be small.
Third, the error isn't badly skewed, so we model it in centimetres without a transform (D-048).
""")
    stats = [(f"{pairs.min()}–{pairs.max()}", "predictor pairs per site with |r| > 0.95",
              "Use ridge, which shrinks correlated coefficients together."),
             (f"≤ {top_r.max():.2f}", "largest |r| between any predictor and the reference's error",
              "Expect a small correction, not a big one."),
             (f"≤ {skew.abs().max():.2f}", "largest skew of the reference's error, any site",
              "Model it in cm, no transform (D-048).")]
    for i, (big, what, so) in enumerate(stats):
        xx = L + i * 4.0
        text(s, xx, 2.0, 3.6, 0.9, big, size=44, font=SANS)
        text(s, xx, 3.05, 3.5, 0.9, what, size=15, color=MUTED)
        line(s, xx, 4.15, xx + 3.5, 4.15)
        text(s, xx, 4.35, 3.5, 1.0, so, size=16)

    # 8 baseline model
    s = new_slide("Baseline: ridge learns what the reference gets wrong", f"""
The baseline is ridge regression, one per site. Its target is the measured depth minus the reference,
so it only has to learn the correction. The forecast is the reference plus that correction, floored at zero.
Training: {sum(n_train.values()):,} forecast dates from winters through 2016; validation: {n_val} dates per site
from 2017 to 2020. We drop dates without a measured target or with any missing predictor.
Predictors are standardised on training rows. The climatology is refit inside every fit, including
each CV fold, so a held-out winter never shapes its own reference. α is picked by 5-fold CV where each fold
is a whole winter, scored on MAE.
""")
    boxes = [("reference", "today's depth + usual change", INK, None),
             ("ridge correction", f"from {D['n_feats']} standardised predictors", MODEL, None),
             ("forecast", "floored at 0 cm", INK, None)]
    bx, bw, by, bh = L, 3.25, 1.75, 1.25
    for i, (head, sub, col, _) in enumerate(boxes):
        xx = bx + i * (bw + 1.04)
        rect(s, xx, by, bw, bh, outline=col, width=1.6)
        text(s, xx + 0.25, by + 0.2, bw - 0.4, 0.45, head, size=21, font=SERIF, color=col)
        text(s, xx + 0.25, by + 0.72, bw - 0.4, 0.45, sub, size=13.5, color=MUTED)
        if i < 2:
            text(s, xx + bw, by, 1.04, bh, "+" if i == 0 else "=", size=30, font=SERIF, color=MUTED,
                 align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    cols = [("Data", [f"Train: {sum(n_train.values()):,} dates, winters to 2016",
                      f"({n_train['Aspen']:,} Aspen · {n_train['Brighton']:,} Brighton · {n_train['Heavenly']:,} Heavenly)",
                      f"Validate: {n_val} dates per site, 2017–2020",
                      "Only dates with a measured target and every predictor"]),
            ("Fit", ["Predictors standardised on training rows",
                     "Climatology refit inside every fit and CV fold",
                     "α: 25 values, 0.1 to 100,000",
                     "5-fold CV, each fold a whole winter"]),
            ("Score", ["MAE in cm (main)", "RMSE, bias and R² alongside",
                       "MAE by month and by winter", "Every forecast scored on the same dates"])]
    for i, (head, items) in enumerate(cols):
        xx = L + i * 4.0
        text(s, xx, 3.55, 3.6, 0.35, head, size=15, bold=True)
        line(s, xx, 3.97, xx + 3.6, 3.97)
        text(s, xx, 4.12, 3.6, 2.2, items, size=14.5, color=INK, spacing=1.15, space_after=5)

    # 9 decision D-047
    gaps = {r: mae(r, "Ridge on depth") - ridge[r] for r in RESORTS}
    s = new_slide("Fitting the reference's error beats fitting depth", f"""
The decision behind the baseline. We tried ridge directly on depth, and ridge on the reference's error.
Fit on depth, ridge has to rebuild persistence and the seasonal cycle from the predictors on its own, and it does
worse: {gaps['Aspen']:.1f} cm worse at Aspen, {gaps['Brighton']:.1f} at Brighton, {gaps['Heavenly']:.1f} at Heavenly.
We skipped plain least squares because of the near-duplicate predictors. Lasso does about as well as ridge,
but its chosen predictors change from fold to fold, so it's harder to interpret. We keep it as a comparison.
""", tag="Decision D-047")
    image(s, figs["fig_depth_vs_error"], L, 1.75, 6.4)
    opts = [("OLS", "unstable with 24–27 near-duplicate pairs"),
            ("Ridge on depth", "has to relearn the season"),
            ("Lasso on error", "close on MAE; predictors change by fold"),
            ("Ridge on error", "chosen: only learns the correction")]
    for i, (k, v) in enumerate(opts):
        yy = 1.95 + i * 0.86
        chosen = i == 3
        text(s, 7.75, yy, 4.9, 0.35, k, size=15.5, bold=True, color=MODEL if chosen else INK)
        text(s, 7.75, yy + 0.36, 4.9, 0.4, v, size=14.5, color=INK if chosen else MUTED)
        if i < 3:
            line(s, 7.75, yy + 0.76, 12.58, yy + 0.76)
    text(s, L, 5.3, 6.3, 0.6, "Validation winters 2017–2020. Ridge on error: "
         + ", ".join(f"{mae(r, 'Ridge on error'):.1f}" for r in RESORTS) + " cm.", size=13, color=MUTED)

    # 10 cv
    best = {r: D["best"][r]["Ridge on error"] for r in RESORTS}
    s = new_slide("Cross-validation shrinks the correction almost to zero", f"""
This is the tuning curve. The y-axis is how much better ridge does than the reference on held-out training
winters. With little shrinkage it's worse than the reference at all three sites. The best α values are large:
about {best['Aspen']:,.0f}, {best['Brighton']:,.0f} and {best['Heavenly']:,.0f}. At those settings the gain is
{D['cv']['Aspen'][0].max():.2f}, {D['cv']['Brighton'][0].max():.2f} and {D['cv']['Heavenly'][0].max():.2f} cm.
CV is telling us the predictors carry very little signal beyond the reference at a 30-day horizon.
""")
    image(s, figs["fig_cv"], L, 1.55, 8.2)
    text(s, 9.35, 2.0, 3.25, 3.8, [
        "Light shrinkage overfits: worse than the reference at every site.",
        "",
        f"Best α: {best['Aspen']:,.0f} (Aspen), {best['Brighton']:,.0f} (Brighton), "
        f"{best['Heavenly']:,.0f} (Heavenly).",
        "",
        "Largest coefficient: about 1 cm per standard deviation."], size=15.5, spacing=1.15)

    # 11 results
    names = ["Climatology", "Persistence", REF, "Ridge on depth", "Ridge on error", "Lasso on error"]
    label = {REF: "Reference"}
    rows = [["MAE (cm), 2017–2020"] + RESORTS]
    rows += [[label.get(n, n)] + [cm(mae(r, n)) for r in RESORTS] for n in names]
    diff = max(abs(ridge[r] - ref[r]) for r in RESORTS)
    s = new_slide("On the validation winters, ridge ties the reference", f"""
Validation results, {n_val} dates per site. Both original baselines lose clearly.
Ridge on the error and the reference are within {diff:.2f} cm of each other everywhere: {ridge['Aspen']:.2f} vs
{ref['Aspen']:.2f} at Aspen, {ridge['Brighton']:.2f} vs {ref['Brighton']:.2f} at Brighton, {ridge['Heavenly']:.2f} vs
{ref['Heavenly']:.2f} at Heavenly. So the baseline does its job as a bar, but it doesn't beat the reference yet.
Every forecast at Heavenly is too shallow on average; the reference's bias there is
{S.loc[('Heavenly', REF), 'bias']:.1f} cm.
""")
    table(s, L, 1.7, [4.3, 2.1, 2.1, 2.1], rows, row_h=0.56, size=17, header_size=14,
          bold_rows=(3, 5), color_rows={3: INK, 5: MODEL, 1: MUTED, 2: MUTED, 4: MUTED, 6: MUTED})
    text(s, L, 5.75, 10.6, 0.6,
         f"{n_val} validation dates per site, same dates for every forecast. "
         f"Ridge and reference differ by at most {diff:.2f} cm.", size=14, color=MUTED)

    # 12 by month
    hv = D["monthly_mae"]["Heavenly"]
    s = new_slide("The biggest misses are Heavenly in midwinter", f"""
Same validation dates, split by the month we're predicting. November is easy everywhere: there's little snow.
Errors grow through midwinter, most at Heavenly. In February, Heavenly's MAE is {hv.loc[2, 'Ridge on error']:.0f} cm for
ridge, {hv.loc[2, REF]:.0f} for the reference and {hv.loc[2, 'Climatology']:.0f} for climatology.
Sierra storms are big and irregular, and a month ahead none of our inputs can see them coming.
""", lede="Validation MAE by target month, 2017–2020.")
    image(s, figs["fig_monthly"], L, 1.95, 11.8)

    # 13 by winter
    wm = pd.DataFrame(D["winter_mae"])
    s = new_slide("Ridge's small edge changes sign from winter to winter", f"""
The per-winter view. Bars above zero mean ridge was worse than the reference that winter.
In 2016–17 ridge was worse at all three sites; in 2019–20 it was better at all three. Heavenly's two worse winters,
2017 and 2019, were deep-snow years. Averaged over four winters these cancel out, which is why the overall
difference is near zero. For the final models we'll check whether any gain shows up winter after winter,
not only on the average.
""")
    image(s, figs["fig_winters"], L, 1.55, 8.2)
    text(s, 9.35, 2.0, 3.25, 3.9, [
        "2016–17: ridge worse at all three sites.",
        "",
        "2019–20: ridge better at all three.",
        "",
        "The four-winter average hides this, so final models must show gains that repeat across winters."],
        size=15.5, spacing=1.15)

    # 14 input checks
    ic = pd.DataFrame(D["input_checks"])
    ic["delta"] = ic["Check MAE (cm)"] - ic["Main-input MAE (cm)"]
    piv = ic.pivot(index="Check", columns="Resort", values="delta")
    order = [("Weather through t − 5", "Weather lagged 5 days", "reanalysis arrives about 5 days late"),
             ("Past-only snow gap fill", "Gap fill uses past only", "no peeking at whether a gap ends"),
             ("Original SNOTEL readings", "Pre-edit SNOTEL values", "matched dates; NRCS edits come later"),
             ("No reanalysis predictors", "No weather at all", "calendar and SNOTEL only")]
    rows = [["Change in ridge MAE (cm)", ""] + RESORTS]
    for key, name, why in order:
        rows.append([name, ""] + [signed(piv.loc[key, r]) for r in RESORTS])
    s = new_slide("Inputs we wouldn't have had in real time barely matter", f"""
In a real forecast some of our inputs wouldn't exist yet, so we reran ridge four ways.
Lagging every weather input by five days, the reanalysis delay, moves MAE by at most
{piv.loc['Weather through t − 5'].abs().max():.2f} cm. A gap fill that only looks backward gives identical scores.
Using SNOTEL values from before NRCS's later edits, on matched dates, moves MAE by at most
{piv.loc['Original SNOTEL readings'].abs().max():.2f} cm.
Removing the weather predictors entirely makes things worse, by {piv.loc['No reanalysis predictors', 'Aspen']:.2f} cm at
Aspen, so the weather is doing something; it just doesn't add much beyond the reference.
""", lede="Ridge retuned for each check, scored on the same dates as its main-input fit. Positive = worse.")
    table(s, L, 2.05, [4.2, 3.8, 1.3, 1.3, 1.3], rows, row_h=0.62, size=16.5, header_size=13.5)
    for i, (_, _, why) in enumerate(order):
        text(s, L + 4.2 - 1.2, 2.05 + (i + 1) * 0.62, 4.0, 0.62, why, size=13, color=MUTED,
             anchor=MSO_ANCHOR.MIDDLE)

    # 15 pipeline
    s = new_slide("Pipeline for the final models", """
The plan from here, left to right. Features are built from the cleaned daily records using only data
dated on or before the forecast day. Labels are measured depths 30 days later, November to April. The split is by winter.
For each site and each fit, climatology comes from that fit's training winters, then the reference, then a model of
the reference's error: ridge, lasso, and a random forest.
We tune on whole-winter folds and choose per site on validation MAE, after the input checks.
Last, we refit on all winters through 2020 and score 2021 to 2026 once.
Assumptions: station depth stands in for snow on the slopes, and winters are independent of each other even
though days within a winter aren't.
""")
    steps = [("1", "Features", f"{D['n_feats']} predictors, all dated on or before t"),
             ("2", "Labels", "Measured depth on t + 30, November to April"),
             ("3", "Split", "By winter: train to 2016, validate 2017–20"),
             ("4", "Reference", "Climatology from each fit's training winters"),
             ("5", "Models", "Ridge, lasso and random forest on its error"),
             ("6", "Choose", "Per site, by validation MAE"),
             ("7", "Test once", "Refit to 2020; score the test winters once")]
    sw, gap, sy = 1.53, 0.18, 2.0
    for i, (num, head, sub) in enumerate(steps):
        xx = L + i * (sw + gap)
        last = i == len(steps) - 1
        col = MODEL if i == 4 else INK
        text(s, xx, sy, sw, 0.4, num, size=24, font=SANS, color=FAINT if not last else INK)
        line(s, xx, sy + 0.62, xx + sw, sy + 0.62, color=col if i in (4, 6) else INK,
             width=2.4 if i in (4, 6) else 1.2)
        text(s, xx, sy + 0.78, sw, 0.4, head, size=15.5, bold=True, color=col)
        text(s, xx, sy + 1.2, sw - 0.05, 1.4, sub, size=13, color=MUTED, spacing=1.12)
    tune = [("Tune", "ridge, lasso: α  ·  random forest: max_depth, min_samples_leaf, max_features (500 trees)"),
            ("Folds", "5 whole training winters; climatology refit inside each fold"),
            ("Metric", "MAE (cm), also by month and by winter; RMSE, bias, R² alongside"),
            ("Assume", "station depth tracks snow on the slopes; days within a winter are dependent, so winters are the unit")]
    for i, (k, v) in enumerate(tune):
        yy = 4.7 + i * 0.52
        text(s, L, yy, 1.4, 0.4, k, size=14.5, bold=True)
        text(s, L + 1.4, yy, 10.4, 0.45, v, size=14.5, color=INK)
        if i < 3:
            line(s, L, yy + 0.44, 12.58, yy + 0.44)

    # 16 next steps + questions
    s = new_slide("Next steps and questions", """
Next steps. Who does what is on the left.
Our main question for you: at 30 days, ridge adds almost nothing over the reference. Should we also report
a shorter horizon, like 7 or 14 days, where the weather inputs might matter more?
Second, is it fine to present the reference as our main bar, while still reporting the two staff baselines?
Third, for the snow inputs in the final models: the data as NRCS publishes it now, or the original readings?
""")
    tasks = [("Random forest on the reference's error; tuning on whole-winter folds", "—"),
             ("Choose the snow-input policy (D-052); freeze the protocol", "—"),
             ("Check per-winter gains; lasso and ridge comparison", "—"),
             ("Final test run (2021–26); ski-condition index", "—")]
    text(s, L, 1.7, 6.2, 0.35, "Who does what", size=15, bold=True)
    line(s, L, 2.12, L + 6.2, 2.12, color=INK, width=0.9)
    for i, (t, who) in enumerate(tasks):
        yy = 2.27 + i * 0.78
        text(s, L, yy, 5.0, 0.7, t, size=15, spacing=1.1)
        text(s, L + 5.1, yy, 1.1, 0.4, who, size=15, color=MUTED, align=PP_ALIGN.RIGHT)
        if i < 3:
            line(s, L, yy + 0.66, L + 6.2, yy + 0.66)
    text(s, 7.6, 1.7, 5.0, 0.35, "Questions for our TF", size=15, bold=True)
    line(s, 7.6, 2.12, 12.58, 2.12, color=INK, width=0.9)
    qs = ["At 30 days ridge adds almost nothing. Should we also report a 7- or 14-day horizon?",
          "Can the reference be our main bar, with the staff baselines still reported?",
          "Final snow inputs: as NRCS publishes them now, or the original readings?"]
    for i, q in enumerate(qs):
        yy = 2.27 + i * 1.04
        text(s, 7.6, yy, 0.4, 0.4, str(i + 1), size=18, font=SANS, color=FAINT)
        text(s, 8.05, yy + 0.03, 4.55, 0.95, q, size=15.5, spacing=1.12)

    OUT.parent.mkdir(exist_ok=True)
    prs.save(OUT)
    print("wrote", OUT)
    soffice = shutil.which("soffice")
    if soffice:
        # Homebrew's LibreOffice finds fonts through fontconfig, which doesn't search the macOS font folders.
        # Without this it swaps Georgia and Helvetica Neue for Linux Libertine. The cache persists so only the
        # first build scans the font folders (a few minutes).
        with tempfile.TemporaryDirectory() as tmp:
            conf = Path(tmp) / "fonts.conf"
            dirs = ["/System/Library/Fonts", "/System/Library/Fonts/Supplemental", "/Library/Fonts",
                    str(Path.home() / "Library/Fonts")]
            conf.write_text('<?xml version="1.0"?><fontconfig>' + "".join(f"<dir>{d}</dir>" for d in dirs)
                            + f"<cachedir>{Path.home() / '.cache/snowpredict-fontconfig'}</cachedir></fontconfig>")
            subprocess.run([soffice, "--headless", "--convert-to", "pdf", "--outdir", str(OUT.parent), str(OUT)],
                           check=True, capture_output=True, env={**os.environ, "FONTCONFIG_FILE": str(conf)})
        print("wrote", OUT.with_suffix(".pdf"))


if __name__ == "__main__":
    build()

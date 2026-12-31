"""Every chart on the dashboard. Each function takes data and returns a figure.

Column names are arguments, so the same functions work with another dataset.
"""
import textwrap
from threading import Lock

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator

from filters import label

BLUE, ORANGE, TEAL = "#257de0", "#f47230", "#00b894"
PALETTE = [BLUE, ORANGE, TEAL]          # at most 3 groups are coloured at once
INK, MUTED, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
DIVERGING = LinearSegmentedColormap.from_list("d", ["#ec4647", "#efefef", BLUE])
OTHER = "Other"
_plot_lock = Lock()                     # pairplot uses shared matplotlib state

sns.set_theme(style="white", rc={
    "axes.edgecolor": AXIS, "axes.labelcolor": MUTED, "axes.titlecolor": INK,
    "xtick.color": MUTED, "ytick.color": MUTED, "text.color": INK,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.titlesize": 13, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.titlepad": 12, "axes.labelsize": 11, "xtick.labelsize": 10,
    "ytick.labelsize": 10, "legend.fontsize": 10, "legend.frameon": False,
    "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
})


# ---------------------------------------------------------------- helpers
def new_axes(title, x="", y="", grid="y", size=(6.6, 4.3)):
    fig = Figure(figsize=size, dpi=130, layout="constrained")
    ax = fig.subplots()
    ax.set_title(title)
    ax.set_xlabel(x)
    ax.set_ylabel(y)
    if grid:
        ax.grid(axis=grid)
    return fig, ax


def finish(ax, x=None, y=None):
    """Seaborn overwrites axis labels, so set them last."""
    if x is not None:
        ax.set_xlabel(x)
    if y is not None:
        ax.set_ylabel(y)


def empty(title, note="Not enough data for this chart. Try wider filters."):
    fig, ax = new_axes(title, grid=None)
    ax.axis("off")
    ax.text(0.5, 0.5, textwrap.fill(note, 34), ha="center", va="center",
            color=MUTED, fontsize=12, transform=ax.transAxes)
    return fig


def color_map(df, col):
    """Fix a colour to each group using the FULL data, so filters never repaint."""
    top = df[col].value_counts().index[:3 if df[col].nunique() <= 3 else 2]
    colors = dict(zip(top, PALETTE))
    if df[col].nunique() > 3:
        colors[OTHER] = TEAL
    return colors


def grouped(df, col, colors):
    """Fold small groups into 'Other' so at most three colours are needed."""
    return df[col].where(df[col].isin(list(colors)), OTHER)


def present(series, colors):
    return [g for g in colors if (series == g).any()]


def wrap(names, width=12):
    return [textwrap.fill(str(n), width) for n in names]


def top_values(df, col, n=8):
    return df[col].value_counts().index[:n]


# ---------------------------------------------------------------- 10 required charts
def pie_chart(df, col, colors):
    title = f"Share of records by {label(col).lower()}"
    if df.empty:
        return empty(title)
    groups = grouped(df, col, colors)
    counts = groups.value_counts().reindex(present(groups, colors))
    fig, ax = new_axes(title, grid=None)
    ax.pie(counts, colors=[colors[g] for g in counts.index], startangle=90,
           counterclock=False, wedgeprops={"edgecolor": "white", "linewidth": 2})
    share = counts / counts.sum()
    ax.legend([f"{g}: {n:,} ({s:.1%})" for g, n, s in zip(counts.index, counts, share)],
              loc="center left", bbox_to_anchor=(0.98, 0.5))
    ax.set_aspect("equal")
    return fig


def count_plot(df, col):
    title = f"Records by {label(col).lower()}"
    if df.empty:
        return empty(title)
    order = top_values(df, col)
    fig, ax = new_axes(title, grid="x")
    sns.countplot(data=df, y=col, order=order, color=BLUE, saturation=1, width=.68, ax=ax)
    ax.bar_label(ax.containers[0], fmt="{:,.0f}", padding=4, color=INK, fontsize=10)
    ax.set_yticks(range(len(order)), wrap(order, 18))
    ax.margins(x=0.12)
    ax.xaxis.set_major_locator(MaxNLocator(5, integer=True))
    finish(ax, "Number of records", label(col))
    return fig


def bar_chart(df, cat, num):
    title = f"Average {label(num).lower()} by {label(cat).lower()}"
    data = df[[cat, num]].dropna()
    if data.empty:
        return empty(title)
    data = data[data[cat].isin(top_values(data, cat))]
    order = data.groupby(cat)[num].mean().sort_values(ascending=False).index
    fig, ax = new_axes(title, grid="x")
    sns.barplot(data=data, y=cat, x=num, order=order, estimator="mean", errorbar=None,
                color=BLUE, saturation=1, width=.68, ax=ax)
    ax.bar_label(ax.containers[0], fmt="{:,.1f}", padding=4, color=INK, fontsize=10)
    ax.set_yticks(range(len(order)), wrap(order, 18))
    ax.margins(x=0.12)
    finish(ax, f"Average {label(num).lower()}", label(cat))
    return fig


def _per_period(df, date_col, group_col, colors):
    """Count rows per year (or per month when the data covers under 3 years)."""
    data = df.dropna(subset=[date_col])
    if data.empty:
        return None, None
    span = data[date_col].max() - data[date_col].min()
    freq, name = ("YS", "Year") if span.days > 3 * 365 else ("MS", "Month")
    groups = grouped(data, group_col, colors)
    table = (data.assign(_g=groups).groupby([pd.Grouper(key=date_col, freq=freq), "_g"])
             .size().unstack(fill_value=0).asfreq(freq, fill_value=0))
    return table[present(groups, colors)], name


def line_chart(df, date_col, group_col, colors):
    table, period = (None, "Year") if df.empty else _per_period(df, date_col, group_col, colors)
    title = f"Records per {period.lower() if period else 'year'} by {label(group_col).lower()}"
    if table is None or len(table) < 2:
        return empty(title, "A trend needs at least two time periods. Widen the date range.")
    fig, ax = new_axes(title, period, "Number of records")
    for group in table:
        ax.plot(table.index, table[group], color=colors[group], lw=2, label=group)
    ax.set_ylim(bottom=0)
    ax.yaxis.set_major_locator(MaxNLocator(6, integer=True))
    ax.legend(loc="upper left")
    return fig


def area_chart(df, date_col, group_col, colors):
    table, period = (None, "Year") if df.empty else _per_period(df, date_col, group_col, colors)
    title = f"Running total of records by {label(group_col).lower()}"
    if table is None or len(table) < 2:
        return empty(title, "A trend needs at least two time periods. Widen the date range.")
    total = table.cumsum()
    fig, ax = new_axes(title, period, "Cumulative records")
    ax.stackplot(total.index, total.T.values, labels=total.columns,
                 colors=[colors[g] for g in total], edgecolor="white", linewidth=1.2)
    ax.margins(x=0)
    ax.set_ylim(bottom=0)
    ax.yaxis.set_major_locator(MaxNLocator(6, integer=True))
    ax.legend(loc="upper left")
    return fig


def histogram(df, num):
    title = f"Distribution of {label(num).lower()}"
    data = df[num].dropna()
    if len(data) < 2 or data.nunique() < 2:
        return empty(title)
    fig, ax = new_axes(title)
    sns.histplot(x=data, bins=min(30, max(8, data.nunique())), color=BLUE, alpha=1,
                 edgecolor="white", ax=ax)
    median = data.median()
    ax.axvline(median, color=INK, lw=1.5, ls="--", label=f"Median: {median:,.1f}")
    ax.legend(loc="upper right")
    finish(ax, label(num), "Number of records")
    return fig


def _box_order(data, cat):
    order = list(top_values(data, cat, 7))
    return sorted(order) if all(str(o)[:4].isdigit() for o in order) else order


def box_plot(df, cat, num):
    title = f"{label(num)} by {label(cat).lower()}"
    data = df[[cat, num]].dropna()
    if len(data) < 2:
        return empty(title)
    order = _box_order(data, cat)
    fig, ax = new_axes(title)
    sns.boxplot(data=data, x=cat, y=num, order=order, color="#9dc8f7", width=.55,
                saturation=1, linecolor="#0f4a96", linewidth=1.3,
                flierprops={"marker": "o", "markersize": 3.5, "alpha": .45,
                            "markerfacecolor": "#0f4a96", "markeredgecolor": "none"}, ax=ax)
    ax.set_xticks(range(len(order)), wrap(order))
    finish(ax, label(cat), label(num))
    return fig


def violin_plot(df, cat, num):
    title = f"Shape of {label(num).lower()} by {label(cat).lower()}"
    data = df[[cat, num]].dropna()
    # A density curve needs a few different values in each group
    ok = data.groupby(cat)[num].agg(["size", "nunique"])
    data = data[data[cat].isin(ok.index[(ok["size"] >= 5) & (ok["nunique"] >= 3)])]
    if data.empty:
        return empty(title)
    order = _box_order(data, cat)
    fig, ax = new_axes(title)
    sns.violinplot(data=data, x=cat, y=num, order=order, color="#9dc8f7", saturation=1,
                   inner="quartile", linecolor="#0f4a96", linewidth=1.2, cut=0,
                   density_norm="width", ax=ax)
    ax.set_xticks(range(len(order)), wrap(order))
    finish(ax, label(cat), label(num))
    return fig


def scatter_plot(df, x, y, group_col, colors):
    title = f"{label(y)} against {label(x).lower()}"
    data = df[[x, y, group_col]] if x != y else df[[x, group_col]]
    data = data.dropna()
    if x == y or len(data) < 2:
        return empty(title, "Pick two different columns, or widen the filters.")
    data = data.assign(**{group_col: grouped(data, group_col, colors)})
    order = present(data[group_col], colors)
    fig, ax = new_axes(title, grid="both")
    sns.scatterplot(data=data, x=x, y=y, hue=group_col, hue_order=order, palette=colors,
                    s=34, alpha=.7, edgecolor="white", linewidth=.5, ax=ax)
    ax.legend(title=None, loc="upper left", bbox_to_anchor=(0, -0.16), ncols=3,
              columnspacing=1.2, handletextpad=.2)
    finish(ax, label(x), label(y))
    return fig


def heatmap(df, numbers):
    title = "Correlation between numerical columns"
    usable = [c for c in numbers if df[c].nunique() > 1][:9]
    if len(usable) < 2 or len(df) < 3:
        return empty(title)
    corr = df[usable].corr()
    names = [label(c) for c in usable]
    fig, ax = new_axes(title, grid=None, size=(9.5, 5.6))
    sns.heatmap(corr, annot=True, fmt=".2f", cmap=DIVERGING, vmin=-1, vmax=1,
                linewidths=2, linecolor="white", annot_kws={"size": 10},
                cbar_kws={"label": "Correlation (-1 to 1)"},
                xticklabels=wrap(names, 11), yticklabels=names, ax=ax)
    ax.tick_params(axis="x", rotation=0, labelsize=9)
    ax.tick_params(length=0)
    finish(ax, "Numerical column", "Numerical column")
    return fig


# ---------------------------------------------------------------- 3 bonus charts
def bubble_chart(df, cat, x, y):
    """One bubble per category: average x, average y, size = number of records."""
    title = f"Average {label(x).lower()} and {label(y).lower()} by {label(cat).lower()}"
    if x == y or df[[x, y]].dropna().empty:
        return empty(title, "Pick two different columns, or widen the filters.")
    data = (df.dropna(subset=[x, y]).groupby(cat)
            .agg(x=(x, "mean"), y=(y, "mean"), n=(x, "size")).nlargest(8, "n"))
    fig, ax = new_axes(title, f"Average {label(x).lower()}", f"Average {label(y).lower()}",
                       grid="both")
    sizes = 50 + 750 * data["n"] / data["n"].max()
    ax.scatter(data["x"], data["y"], s=sizes, color=BLUE, alpha=.6,
               edgecolor="white", linewidth=1.5)
    # Name goes above the bubble, or below it when another bubble sits close by
    x_span = max(data["x"].max() - data["x"].min(), 1e-9)
    y_span = max(data["y"].max() - data["y"].min(), 1e-9)
    placed = []
    for name in data.index:
        px, py = data.at[name, "x"] / x_span, data.at[name, "y"] / y_span
        near = [side for ox, oy, side in placed if abs(ox - px) < .32 and abs(oy - py) < .16]
        side = -1 if 1 in near else 1
        placed.append((px, py, side))
        ax.annotate(f"{name} ({data.at[name, 'n']:,})", (data.at[name, "x"], data.at[name, "y"]),
                    xytext=(0, side * (np.sqrt(sizes[name] / np.pi) + 3)),
                    textcoords="offset points", ha="center",
                    va="bottom" if side > 0 else "top", fontsize=9, color=INK)
    ax.margins(.22)
    return fig


def funnel_chart(df, person_col, count_col):
    """How many people reached 1, 2, 3 ... missions."""
    title = f"People who reached each {label(count_col).lower()}"
    if df.empty:
        return empty(title)
    best = df.groupby(person_col)[count_col].max()
    steps = range(1, int(best.max()) + 1)
    values = [int((best >= s).sum()) for s in steps]
    fig, ax = new_axes(title, "Number of people", label(count_col), grid=None)
    ax.barh(list(steps), values, left=[-v / 2 for v in values], color=BLUE, height=.8)
    for step, value in zip(steps, values):
        ax.text(max(values) * .54, step, f"{value:,} ({value / values[0]:.1%})",
                va="center", fontsize=10)
    ax.set_yticks(list(steps), [f"{s}+" for s in steps])
    ax.invert_yaxis()
    ax.set_xticks([])
    ax.set_xlim(-max(values) * .52, max(values) * .85)
    ax.spines[["left", "bottom"]].set_visible(False)
    return fig


def pair_plot(df, numbers, group_col, colors):
    cols = numbers[:4]
    data = df[cols + [group_col]].dropna()
    if len(data) < 5 or len(cols) < 2:
        return empty("Pair plot")
    data = data.assign(**{group_col: grouped(data, group_col, colors)})
    data = data.rename(columns={c: label(c) for c in cols})
    with _plot_lock:
        grid = sns.pairplot(data, hue=group_col, hue_order=present(data[group_col], colors),
                            palette=colors, corner=True, height=2, aspect=1.25,
                            diag_kind="hist", plot_kws={"s": 14, "alpha": .6, "linewidth": 0})
        grid.figure.suptitle("Pair plot of the main numerical columns",
                             x=.02, ha="left", weight="bold", size=13)
        if grid.legend is not None:
            grid.legend.set_title(None)
            sns.move_legend(grid, "upper right", bbox_to_anchor=(.85, .85), title=None)
        grid.figure.subplots_adjust(top=.93)
        plt.close(grid.figure)
    return grid.figure

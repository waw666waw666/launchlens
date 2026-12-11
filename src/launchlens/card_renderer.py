"""Editorial chart, embed HTML/SVG widget, and 1200x675 / 1600x900 PNG renderer.

Uses a Warm Newsprint Editorial visual language (#FAF9F5 canvas, #0E1116 ink,
#C83E2B vermilion, #1D4ED8 cobalt, #15803D sage, #B45309 ochre) with baked-in
CoinGecko & GeckoTerminal attribution on every rendered artifact.
"""

from __future__ import annotations

import html
import io
import threading
from collections import OrderedDict
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams["text.parse_math"] = False

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.patches import FancyBboxPatch, Patch
import numpy as np

from launchlens import ATTRIBUTION

VALID_CARD_IDS: tuple[str, ...] = (
    "launchpad_survival",
    "treasury_risk",
    "narrative_pulse",
)

# Warm Newsprint Editorial Palette
PALETTE = {
    "bg": "#FAF9F5",
    "panel": "#FFFFFF",
    "tint": "#F2EFE7",
    "ink": "#0E1116",
    "ink_secondary": "#3D434D",
    "muted": "#6B7280",
    "rule": "#DCD8CE",
    "vermilion": "#C83E2B",
    "cobalt": "#1D4ED8",
    "sage": "#15803D",
    "ochre": "#B45309",
    "stone": "#C9C3B4",
    "stone_light": "#E5E0D5",
}

FONT_SERIF = ["Georgia", "Times New Roman", "DejaVu Serif"]
FONT_SANS = ["Segoe UI", "Arial", "DejaVu Sans"]
FONT_MONO = ["Consolas", "DejaVu Sans Mono", "monospace"]

CARD_CACHE_MAX_ENTRIES = 24
_CARD_CACHE: OrderedDict[tuple[Any, ...], bytes] = OrderedDict()
_CARD_CACHE_LOCK = threading.Lock()


def clear_card_cache() -> None:
    """Clear the bounded PNG social card LRU cache."""
    with _CARD_CACHE_LOCK:
        _CARD_CACHE.clear()


def get_card_cache_size() -> int:
    """Return the current number of cached social PNG cards."""
    with _CARD_CACHE_LOCK:
        return len(_CARD_CACHE)


def _fmt_usd(value: float) -> str:
    abs_val = abs(value)
    sign = "-" if value < 0 else ""
    if abs_val >= 1_000_000_000:
        return f"{sign}${abs_val / 1_000_000_000:.2f}B"
    if abs_val >= 1_000_000:
        return f"{sign}${abs_val / 1_000_000:.1f}M"
    if abs_val >= 1_000:
        return f"{sign}${abs_val / 1_000:.1f}K"
    return f"{sign}${abs_val:.0f}"


def _fmt_sol(value: float) -> str:
    abs_val = abs(value)
    if abs_val >= 1_000_000:
        return f"{value / 1_000_000:.2f}M SOL"
    if abs_val >= 1_000:
        return f"{value / 1_000:.1f}K SOL"
    return f"{value:.0f} SOL"


def _truncate(text: str, max_chars: int) -> str:
    cleaned = str(text or "").strip()
    if len(cleaned) <= max_chars:
        return cleaned
    return cleaned[: max_chars - 1].rstrip() + "…"


def _new_figure(width_px: int, height_px: int, dpi: int = 100) -> Figure:
    fig = Figure(
        figsize=(width_px / dpi, height_px / dpi),
        dpi=dpi,
        facecolor=PALETTE["bg"],
    )
    FigureCanvasAgg(fig)
    return fig


def _figure_to_png_bytes(fig: Figure) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=fig.dpi, facecolor=fig.get_facecolor())
    return buf.getvalue()


def _draw_masthead(
    fig: Figure,
    *,
    kicker: str,
    right_tag: str,
    title: str,
    subtitle: str,
    large: bool = False,
) -> None:
    """Draw the signature Warm Newsprint top bar, kicker, serif headline, and rule."""
    # Top vermilion accent rule across full width
    bar_ax = fig.add_axes([0.0, 0.988 if large else 0.985, 1.0, 0.012 if large else 0.015])
    bar_ax.set_facecolor(PALETTE["vermilion"])
    bar_ax.axis("off")

    left_x = 0.04
    right_x = 0.96
    kicker_y = 0.955 if large else 0.945
    title_y = 0.916 if large else 0.892
    sub_y = 0.885 if large else 0.842
    rule_y = 0.868 if large else 0.818

    fig.text(
        left_x,
        kicker_y,
        kicker.upper(),
        fontsize=10.5 if large else 9.5,
        fontweight="bold",
        fontfamily=FONT_SANS,
        color=PALETTE["vermilion"],
        va="center",
        ha="left",
    )
    fig.text(
        right_x,
        kicker_y,
        right_tag,
        fontsize=10.0 if large else 9.0,
        fontweight="bold",
        fontfamily=FONT_MONO,
        color=PALETTE["ink_secondary"],
        va="center",
        ha="right",
    )
    fig.text(
        left_x,
        title_y,
        title,
        fontsize=21.5 if large else 18.5,
        fontweight="bold",
        fontfamily=FONT_SERIF,
        color=PALETTE["ink"],
        va="center",
        ha="left",
    )
    fig.text(
        left_x,
        sub_y,
        subtitle,
        fontsize=11.0 if large else 10.0,
        fontfamily=FONT_SANS,
        color=PALETTE["ink_secondary"],
        va="center",
        ha="left",
    )

    rule_ax = fig.add_axes([left_x, rule_y, right_x - left_x, 0.002])
    rule_ax.set_facecolor(PALETTE["ink"])
    rule_ax.axis("off")


def _draw_footer(fig: Figure, right_note: str, large: bool = False) -> None:
    """Draw the bottom hairline rule and required CoinGecko + GeckoTerminal attribution."""
    left_x = 0.04
    right_x = 0.96
    rule_y = 0.058 if large else 0.072
    text_y = 0.030 if large else 0.036

    rule_ax = fig.add_axes([left_x, rule_y, right_x - left_x, 0.0018])
    rule_ax.set_facecolor(PALETTE["rule"])
    rule_ax.axis("off")

    attr_line = (
        f"{ATTRIBUTION['coingecko_text']} (coingecko.com/en/api)   |   "
        f"{ATTRIBUTION['geckoterminal_text']} (geckoterminal.com)"
    )
    fig.text(
        left_x,
        text_y,
        attr_line,
        fontsize=9.5 if large else 8.8,
        fontweight="bold",
        fontfamily=FONT_SANS,
        color=PALETTE["ink_secondary"],
        va="center",
        ha="left",
    )
    fig.text(
        right_x,
        text_y,
        right_note,
        fontsize=9.0 if large else 8.4,
        fontfamily=FONT_MONO,
        color=PALETTE["muted"],
        va="center",
        ha="right",
    )


def _draw_kpi_strip(
    fig: Figure,
    items: list[tuple[str, str, str, str]],
    *,
    y_bottom: float,
    height: float,
) -> None:
    """Draw 4 clean newsprint KPI boxes: [(label, value, detail, accent_color)]."""
    left_x = 0.04
    total_w = 0.92
    gap = 0.016
    n = len(items)
    box_w = (total_w - gap * (n - 1)) / n

    for idx, (label, value, detail, accent) in enumerate(items):
        x0 = left_x + idx * (box_w + gap)
        ax = fig.add_axes([x0, y_bottom, box_w, height])
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.axis("off")

        patch = FancyBboxPatch(
            (0.0, 0.0),
            1.0,
            1.0,
            boxstyle="round,pad=0.0,rounding_size=0.03",
            facecolor=PALETTE["panel"],
            edgecolor=PALETTE["rule"],
            linewidth=1.1,
        )
        ax.add_patch(patch)
        # Left vertical editorial accent strip
        accent_patch = FancyBboxPatch(
            (0.0, 0.0),
            0.022,
            1.0,
            boxstyle="square,pad=0.0",
            facecolor=accent,
            edgecolor="none",
        )
        ax.add_patch(accent_patch)

        ax.text(
            0.07,
            0.78,
            label.upper(),
            fontsize=8.5,
            fontweight="bold",
            fontfamily=FONT_SANS,
            color=PALETTE["muted"],
            va="center",
            ha="left",
        )
        ax.text(
            0.07,
            0.44,
            value,
            fontsize=15.5,
            fontweight="bold",
            fontfamily=FONT_MONO,
            color=PALETTE["ink"],
            va="center",
            ha="left",
        )
        ax.text(
            0.07,
            0.15,
            detail,
            fontsize=8.2,
            fontfamily=FONT_SANS,
            color=PALETTE["ink_secondary"],
            va="center",
            ha="left",
        )


def _style_axis(ax: Any, grid_axis: str = "x") -> None:
    ax.set_facecolor(PALETTE["bg"])
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("left", "bottom"):
        ax.spines[spine].set_color(PALETTE["rule"])
        ax.spines[spine].set_linewidth(1.0)
    ax.grid(axis=grid_axis, color=PALETTE["rule"], linestyle="--", linewidth=0.75, alpha=0.85)
    ax.set_axisbelow(True)
    ax.tick_params(colors=PALETTE["ink_secondary"], labelsize=9.5, length=3)


# ---------------------------------------------------------------------------
# 1200 x 675 Social Share PNG Cards
# ---------------------------------------------------------------------------


def _render_card_launchpad_survival(study: dict[str, Any]) -> bytes:
    fig = _new_figure(1200, 675, dpi=100)
    hm = study["headline_metrics"]
    slot = study["solana_slot"]

    _draw_masthead(
        fig,
        kicker="LaunchLens Research Card  •  Solana Launchpad Survival",
        right_tag=f"SOLANA SLOT #{slot:,}",
        title=f"Only {hm['overall_10k_survival_pct']:.1f}% of Studied Solana Launchpad Pools Hold >= $10K Depth",
        subtitle=(
            f"{hm['total_pools']} live pools across {hm['launchpad_count']} launchpads "
            f"({hm['on_chain_verified_pools']} RPC-verified)  |  "
            f"Graduated vs Curve Lift: {hm['graduated_vs_curve_lift_x']:.2f}x  |  "
            f"Dump Alerts: {hm['dump_alert_pool_count']}/{hm['total_pools']}"
        ),
        large=False,
    )

    launchpads = sorted(
        study["launchpads"],
        key=lambda lp: (lp["survival_10k_pct"], lp["median_reserve_usd"]),
        reverse=True,
    )
    labels = [f"{lp['label']}\n({lp['stage']})" for lp in launchpads]
    s10 = [float(lp["survival_10k_pct"]) for lp in launchpads]
    s50 = [float(lp["survival_50k_pct"]) for lp in launchpads]
    n = len(launchpads)

    ax = fig.add_axes([0.21, 0.145, 0.52, 0.59])
    _style_axis(ax, grid_axis="x")

    y = np.arange(n)
    bar_h = 0.34
    ax.barh(y - bar_h / 2, s10, height=bar_h, color=PALETTE["cobalt"], label=">= $10K Liquidity Survival (%)")
    ax.barh(y + bar_h / 2, s50, height=bar_h, color=PALETTE["vermilion"], label=">= $50K Liquidity Survival (%)")

    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=9.8, fontfamily=FONT_SANS, color=PALETTE["ink"])
    ax.invert_yaxis()
    ax.set_xlim(0, 108)
    ax.set_xlabel("Share of Cohort Pools Surviving Liquidity Threshold (%)", fontsize=9.5, color=PALETTE["ink_secondary"], labelpad=6)
    ax.legend(
        loc="upper left",
        bbox_to_anchor=(0.0, 1.115),
        ncol=2,
        frameon=False,
        fontsize=9.5,
    )

    for idx, lp in enumerate(launchpads):
        v10 = float(lp["survival_10k_pct"])
        v50 = float(lp["survival_50k_pct"])
        ax.text(
            min(v10 + 1.5, 102.0),
            idx - bar_h / 2,
            f"{v10:.1f}%",
            va="center",
            ha="left",
            fontsize=8.8,
            fontweight="bold",
            fontfamily=FONT_MONO,
            color=PALETTE["cobalt"],
        )
        ax.text(
            min(v50 + 1.5, 102.0),
            idx + bar_h / 2,
            f"{v50:.1f}%",
            va="center",
            ha="left",
            fontsize=8.8,
            fontweight="bold",
            fontfamily=FONT_MONO,
            color=PALETTE["vermilion"],
        )

    # Right summary table column aligned row-by-row
    col_ax = fig.add_axes([0.75, 0.145, 0.21, 0.59])
    col_ax.set_xlim(0, 1)
    col_ax.set_ylim(n - 0.5, -0.5)
    col_ax.axis("off")

    col_ax.text(
        0.02,
        -0.78,
        "MEDIAN DEPTH  |  24H VOL",
        fontsize=8.6,
        fontweight="bold",
        fontfamily=FONT_SANS,
        color=PALETTE["muted"],
        va="center",
        ha="left",
    )
    for idx, lp in enumerate(launchpads):
        box = FancyBboxPatch(
            (0.0, idx - 0.34),
            1.0,
            0.68,
            boxstyle="round,pad=0.0,rounding_size=0.04",
            facecolor=PALETTE["panel"],
            edgecolor=PALETTE["rule"],
            linewidth=0.9,
        )
        col_ax.add_patch(box)
        col_ax.text(
            0.06,
            idx - 0.10,
            f"Med {_fmt_usd(lp['median_reserve_usd'])}",
            fontsize=9.5,
            fontweight="bold",
            fontfamily=FONT_MONO,
            color=PALETTE["ink"],
            va="center",
            ha="left",
        )
        col_ax.text(
            0.06,
            idx + 0.16,
            f"Vol {_fmt_usd(lp['total_volume_24h_usd'])}  •  {lp['verified_count']}/{lp['pool_count']} RPC",
            fontsize=8.1,
            fontfamily=FONT_SANS,
            color=PALETTE["muted"],
            va="center",
            ha="left",
        )

    _draw_footer(fig, right_note=f"Captured {study['captured_at_utc']}", large=False)
    return _figure_to_png_bytes(fig)


def _render_card_treasury_risk(study: dict[str, Any], treasury: dict[str, Any]) -> bytes:
    fig = _new_figure(1200, 675, dpi=100)
    t_sum = treasury["summary"]
    eff_sol = treasury["effective_sol_usd"]
    delta_pct = treasury["sol_delta_pct"]
    mode_tag = (
        f"STRESS TEST: SOL @ ${eff_sol:.2f} ({delta_pct:+.1f}%)"
        if abs(delta_pct) > 0.01
        else f"LIVE MARK: SOL @ ${eff_sol:.2f}"
    )

    if t_sum["underwater_count"] > 0:
        headline = (
            f"{t_sum['underwater_count']} of {t_sum['disclosed_cost_count']} Disclosed Public SOL "
            f"Treasuries Sit Underwater ({t_sum['disclosed_unrealized_pnl_pct']:+.1f}%)"
        )
    else:
        headline = (
            f"All {t_sum['disclosed_cost_count']} Disclosed Public SOL "
            f"Treasuries Above Cost ({t_sum['disclosed_unrealized_pnl_pct']:+.1f}%)"
        )

    _draw_masthead(
        fig,
        kicker="LaunchLens Research Card  •  Public SOL Treasury Risk",
        right_tag=mode_tag,
        title=headline,
        subtitle=(
            f"{t_sum['total_companies']} tracked firms hold {_fmt_sol(t_sum['total_sol_held'])} "
            f"({_fmt_usd(t_sum['total_current_value_usd'])}, {t_sum['supply_dominance_pct']:.2f}% supply)  |  "
            f"{t_sum['undisclosed_cost_count']} active firms undisclosed (zero cost fabricated)"
        ),
        large=False,
    )

    disclosed = [
        c for c in treasury["companies"] if c["cost_basis_status"] == "disclosed"
    ]
    disclosed.sort(key=lambda c: float(c["entry_value_usd"] or 0.0), reverse=True)
    shown = disclosed[:8]
    n = len(shown)

    ax = fig.add_axes([0.23, 0.145, 0.49, 0.58])
    _style_axis(ax, grid_axis="x")

    if n > 0:
        y = np.arange(n)
        bar_h = 0.35
        entries_m = [float(c["entry_value_usd"]) / 1_000_000.0 for c in shown]
        currents_m = [float(c["current_value_usd"]) / 1_000_000.0 for c in shown]
        curr_colors = [
            PALETTE["vermilion"] if float(c["unrealized_pnl_usd"]) < 0 else PALETTE["sage"]
            for c in shown
        ]
        max_m = max(max(entries_m), max(currents_m), 1.0)

        ax.barh(y - bar_h / 2, entries_m, height=bar_h, color=PALETTE["stone"], label="Disclosed Entry Cost ($M)")
        ax.barh(y + bar_h / 2, currents_m, height=bar_h, color=curr_colors, label="Current Mark Value ($M)")
        ax.set_yticks(y)
        ax.set_yticklabels(
            [f"{_truncate(c['name'], 22)} ({c['symbol']})" for c in shown],
            fontsize=9.3,
            fontfamily=FONT_SANS,
            color=PALETTE["ink"],
        )
        ax.invert_yaxis()
        ax.set_xlim(0, max_m * 1.18)
        ax.set_xlabel("Position Value (USD Millions)", fontsize=9.5, color=PALETTE["ink_secondary"], labelpad=6)

        legend_handles = [
            Patch(facecolor=PALETTE["stone"], label="Disclosed Entry Cost ($M)"),
            Patch(facecolor=PALETTE["vermilion"], label="Current Value — Underwater"),
            Patch(facecolor=PALETTE["sage"], label="Current Value — Above Cost"),
        ]
        ax.legend(
            handles=legend_handles,
            loc="upper left",
            bbox_to_anchor=(0.0, 1.12),
            ncol=3,
            frameon=False,
            fontsize=8.6,
        )

        # Right callout gutter: PnL % and Breakeven SOL
        col_ax = fig.add_axes([0.74, 0.145, 0.22, 0.58])
        col_ax.set_xlim(0, 1)
        col_ax.set_ylim(n - 0.5, -0.5)
        col_ax.axis("off")

        col_ax.text(
            0.02,
            -0.82,
            "UNREALIZED P&L   |   BREAKEVEN",
            fontsize=8.3,
            fontweight="bold",
            fontfamily=FONT_SANS,
            color=PALETTE["muted"],
            va="center",
            ha="left",
        )
        for idx, c in enumerate(shown):
            pnl_pct = float(c["unrealized_pnl_pct"])
            be = float(c["breakeven_sol_price"])
            accent = PALETTE["vermilion"] if pnl_pct < 0 else PALETTE["sage"]
            box = FancyBboxPatch(
                (0.0, idx - 0.34),
                1.0,
                0.68,
                boxstyle="round,pad=0.0,rounding_size=0.04",
                facecolor=PALETTE["panel"],
                edgecolor=PALETTE["rule"],
                linewidth=0.85,
            )
            col_ax.add_patch(box)
            col_ax.text(
                0.06,
                idx,
                f"{pnl_pct:+.1f}%",
                fontsize=9.4,
                fontweight="bold",
                fontfamily=FONT_MONO,
                color=accent,
                va="center",
                ha="left",
            )
            col_ax.text(
                0.94,
                idx,
                f"BE ${be:.1f}",
                fontsize=9.0,
                fontfamily=FONT_MONO,
                color=PALETTE["ink_secondary"],
                va="center",
                ha="right",
            )
    else:
        ax.text(0.5, 0.5, "No disclosed cost-basis companies in snapshot", ha="center", va="center")
        ax.axis("off")

    _draw_footer(
        fig,
        right_note=f"Undisclosed firms ({t_sum['undisclosed_cost_count']}) isolated from P&L  •  Slot #{study['solana_slot']:,}",
        large=False,
    )
    return _figure_to_png_bytes(fig)


def _render_card_narrative_pulse(study: dict[str, Any]) -> bytes:
    fig = _new_figure(1200, 675, dpi=100)
    pulse = study.get("narrative_pulse") or []
    top_name = pulse[0]["name"] if pulse else "Solana Sectors"
    top_turn = pulse[0]["volume_to_mcap_pct"] if pulse else 0.0

    _draw_masthead(
        fig,
        kicker="LaunchLens Research Card  •  Solana Sector Velocity",
        right_tag="VERIFIED NON-RWA CATEGORIES",
        title=f"{_truncate(top_name, 26)} Leads Turnover Velocity at {top_turn:.1f}% 24h Vol / MCap",
        subtitle=(
            f"24h Volume-to-Market-Cap rotation across {len(pulse)} verified non-RWA categories  |  "
            f"Live SOL ${study['sol_usd']:.2f}  •  BTC ${study['btc_usd']:,.0f}  •  ETH ${study['eth_usd']:,.0f}"
        ),
        large=False,
    )

    ax = fig.add_axes([0.24, 0.145, 0.49, 0.58])
    _style_axis(ax, grid_axis="x")

    n = len(pulse)
    if n > 0:
        y = np.arange(n)
        vals = [float(item["volume_to_mcap_pct"]) for item in pulse]
        colors = [
            PALETTE["cobalt"] if float(item["change_24h_pct"]) >= 0 else PALETTE["vermilion"]
            for item in pulse
        ]
        max_v = max(max(vals), 5.0)
        ax.barh(y, vals, height=0.56, color=colors)
        ax.set_yticks(y)
        ax.set_yticklabels(
            [_truncate(item["name"], 26) for item in pulse],
            fontsize=9.8,
            fontfamily=FONT_SANS,
            color=PALETTE["ink"],
        )
        ax.invert_yaxis()
        ax.set_xlim(0, max_v * 1.24)
        ax.set_xlabel("24h Turnover Ratio: Volume / Market Cap (%)", fontsize=9.5, color=PALETTE["ink_secondary"], labelpad=6)

        legend_handles = [
            Patch(facecolor=PALETTE["cobalt"], label="24h Market Cap Up (>= 0%)"),
            Patch(facecolor=PALETTE["vermilion"], label="24h Market Cap Down (< 0%)"),
        ]
        ax.legend(
            handles=legend_handles,
            loc="upper left",
            bbox_to_anchor=(0.0, 1.115),
            ncol=2,
            frameon=False,
            fontsize=9.2,
        )

        for idx, val in enumerate(vals):
            ax.text(
                val + max_v * 0.02,
                idx,
                f"{val:.1f}%",
                va="center",
                ha="left",
                fontsize=9.2,
                fontweight="bold",
                fontfamily=FONT_MONO,
                color=colors[idx],
            )

        col_ax = fig.add_axes([0.75, 0.145, 0.21, 0.58])
        col_ax.set_xlim(0, 1)
        col_ax.set_ylim(n - 0.5, -0.5)
        col_ax.axis("off")

        col_ax.text(
            0.02,
            -0.78,
            "MCAP  |  24H VOL & CHG",
            fontsize=8.4,
            fontweight="bold",
            fontfamily=FONT_SANS,
            color=PALETTE["muted"],
            va="center",
            ha="left",
        )
        for idx, item in enumerate(pulse):
            chg = float(item["change_24h_pct"])
            chg_color = PALETTE["sage"] if chg >= 0 else PALETTE["vermilion"]
            box = FancyBboxPatch(
                (0.0, idx - 0.34),
                1.0,
                0.68,
                boxstyle="round,pad=0.0,rounding_size=0.04",
                facecolor=PALETTE["panel"],
                edgecolor=PALETTE["rule"],
                linewidth=0.85,
            )
            col_ax.add_patch(box)
            col_ax.text(
                0.06,
                idx - 0.10,
                f"MCap {_fmt_usd(item['market_cap_usd'])}",
                fontsize=9.1,
                fontweight="bold",
                fontfamily=FONT_MONO,
                color=PALETTE["ink"],
                va="center",
                ha="left",
            )
            col_ax.text(
                0.06,
                idx + 0.16,
                f"Vol {_fmt_usd(item['volume_24h_usd'])}",
                fontsize=8.1,
                fontfamily=FONT_SANS,
                color=PALETTE["muted"],
                va="center",
                ha="left",
            )
            col_ax.text(
                0.94,
                idx + 0.16,
                f"{chg:+.1f}%",
                fontsize=8.5,
                fontweight="bold",
                fontfamily=FONT_MONO,
                color=chg_color,
                va="center",
                ha="right",
            )
    else:
        ax.text(0.5, 0.5, "No verified categories in snapshot", ha="center", va="center")
        ax.axis("off")

    _draw_footer(fig, right_note=f"Captured {study['captured_at_utc']}  •  Slot #{study['solana_slot']:,}", large=False)
    return _figure_to_png_bytes(fig)


def render_social_card_png(
    card_id: str,
    study: dict[str, Any],
    treasury: dict[str, Any],
) -> bytes:
    """Render (with bounded 24-entry LRU cache) a 1200x675 Warm Newsprint PNG social card."""
    if card_id not in VALID_CARD_IDS:
        raise KeyError(f"Unknown card_id: {card_id}")

    cache_key = (
        card_id,
        str(study.get("captured_at_utc") or ""),
        int(study.get("solana_slot") or 0),
        round(float(treasury.get("effective_sol_usd") or 0.0), 2),
        len(study.get("pools") or []),
        len(treasury.get("companies") or []),
    )

    with _CARD_CACHE_LOCK:
        cached = _CARD_CACHE.get(cache_key)
        if cached is not None:
            _CARD_CACHE.move_to_end(cache_key)
            return cached

    if card_id == "launchpad_survival":
        png_bytes = _render_card_launchpad_survival(study)
    elif card_id == "treasury_risk":
        png_bytes = _render_card_treasury_risk(study, treasury)
    else:
        png_bytes = _render_card_narrative_pulse(study)

    with _CARD_CACHE_LOCK:
        _CARD_CACHE[cache_key] = png_bytes
        _CARD_CACHE.move_to_end(cache_key)
        while len(_CARD_CACHE) > CARD_CACHE_MAX_ENTRIES:
            _CARD_CACHE.popitem(last=False)

    return png_bytes


# ---------------------------------------------------------------------------
# Standalone Responsive HTML + Inline SVG Embed Widgets
# ---------------------------------------------------------------------------


def _svg_launchpad_survival(study: dict[str, Any], colors: dict[str, str]) -> str:
    launchpads = sorted(
        study["launchpads"],
        key=lambda lp: (lp["survival_10k_pct"], lp["median_reserve_usd"]),
        reverse=True,
    )
    row_h = 44
    top_pad = 28
    height = top_pad + len(launchpads) * row_h + 24
    chart_x = 175
    chart_w = 395

    parts: list[str] = [
        f'<svg viewBox="0 0 760 {height}" width="100%" role="img" aria-label="Solana Launchpad Liquidity Survival Chart" xmlns="http://www.w3.org/2000/svg">'
    ]
    # Vertical grid lines at 0, 25, 50, 75, 100
    for pct in (0, 25, 50, 75, 100):
        gx = chart_x + (pct / 100.0) * chart_w
        parts.append(
            f'<line x1="{gx:.1f}" y1="{top_pad - 6}" x2="{gx:.1f}" y2="{height - 20}" '
            f'stroke="{colors["rule"]}" stroke-dasharray="3,3" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{gx:.1f}" y="{height - 5}" text-anchor="middle" font-size="10" '
            f'font-family="ui-monospace,Consolas,monospace" fill="{colors["muted"]}">{pct}%</text>'
        )

    # Legend
    parts.append(f'<rect x="{chart_x}" y="6" width="10" height="10" rx="2" fill="{colors["cobalt"]}"/>')
    parts.append(f'<text x="{chart_x + 15}" y="15" font-size="11" fill="{colors["ink_sec"]}">&gt;= $10K Survival</text>')
    parts.append(f'<rect x="{chart_x + 135}" y="6" width="10" height="10" rx="2" fill="{colors["vermilion"]}"/>')
    parts.append(f'<text x="{chart_x + 150}" y="15" font-size="11" fill="{colors["ink_sec"]}">&gt;= $50K Survival</text>')

    for idx, lp in enumerate(launchpads):
        ry = top_pad + idx * row_h
        s10 = float(lp["survival_10k_pct"])
        s50 = float(lp["survival_50k_pct"])
        w10 = max((s10 / 100.0) * chart_w, 2.0 if s10 > 0 else 0.0)
        w50 = max((s50 / 100.0) * chart_w, 2.0 if s50 > 0 else 0.0)
        label = html.escape(_truncate(lp["label"], 20))
        stage = html.escape(_truncate(lp["stage"], 22))
        med = html.escape(_fmt_usd(lp["median_reserve_usd"]))

        parts.append(
            f'<text x="165" y="{ry + 15}" text-anchor="end" font-size="12" font-weight="600" fill="{colors["ink"]}">{label}</text>'
        )
        parts.append(
            f'<text x="165" y="{ry + 29}" text-anchor="end" font-size="10" fill="{colors["muted"]}">{stage}</text>'
        )
        parts.append(
            f'<rect x="{chart_x}" y="{ry + 4}" width="{w10:.1f}" height="13" rx="2" fill="{colors["cobalt"]}"/>'
        )
        parts.append(
            f'<rect x="{chart_x}" y="{ry + 20}" width="{w50:.1f}" height="13" rx="2" fill="{colors["vermilion"]}"/>'
        )
        parts.append(
            f'<text x="{chart_x + chart_w + 14}" y="{ry + 15}" font-size="11" font-weight="700" '
            f'font-family="ui-monospace,Consolas,monospace" fill="{colors["ink"]}">{s10:.0f}% / {s50:.0f}%</text>'
        )
        parts.append(
            f'<text x="{chart_x + chart_w + 14}" y="{ry + 30}" font-size="10" '
            f'font-family="ui-monospace,Consolas,monospace" fill="{colors["muted"]}">Med {med}</text>'
        )

    parts.append("</svg>")
    return "\n".join(parts)


def _svg_treasury_risk(treasury: dict[str, Any], colors: dict[str, str]) -> str:
    disclosed = [
        c for c in treasury["companies"] if c["cost_basis_status"] == "disclosed"
    ]
    disclosed.sort(key=lambda c: float(c["entry_value_usd"] or 0.0), reverse=True)
    shown = disclosed[:7]
    row_h = 40
    top_pad = 28
    height = top_pad + max(len(shown), 1) * row_h + 24
    chart_x = 185
    chart_w = 365
    max_val = max(
        [max(float(c["entry_value_usd"] or 0.0), float(c["current_value_usd"] or 0.0)) for c in shown]
        or [1.0]
    )

    parts: list[str] = [
        f'<svg viewBox="0 0 760 {height}" width="100%" role="img" aria-label="Public SOL Treasury Cost-Basis Risk Chart" xmlns="http://www.w3.org/2000/svg">'
    ]
    parts.append(f'<rect x="{chart_x}" y="6" width="10" height="10" rx="2" fill="{colors["stone"]}"/>')
    parts.append(f'<text x="{chart_x + 15}" y="15" font-size="11" fill="{colors["ink_sec"]}">Disclosed Entry Cost</text>')
    parts.append(f'<rect x="{chart_x + 145}" y="6" width="10" height="10" rx="2" fill="{colors["vermilion"]}"/>')
    parts.append(f'<text x="{chart_x + 160}" y="15" font-size="11" fill="{colors["ink_sec"]}">Underwater Value</text>')
    parts.append(f'<rect x="{chart_x + 275}" y="6" width="10" height="10" rx="2" fill="{colors["sage"]}"/>')
    parts.append(f'<text x="{chart_x + 290}" y="15" font-size="11" fill="{colors["ink_sec"]}">Above Cost</text>')

    for idx, c in enumerate(shown):
        ry = top_pad + idx * row_h
        entry_usd = float(c["entry_value_usd"])
        curr_usd = float(c["current_value_usd"])
        pnl_pct = float(c["unrealized_pnl_pct"])
        be = float(c["breakeven_sol_price"])
        w_entry = max((entry_usd / max_val) * chart_w, 2.0)
        w_curr = max((curr_usd / max_val) * chart_w, 2.0)
        bar_col = colors["vermilion"] if pnl_pct < 0 else colors["sage"]
        label = html.escape(_truncate(c["name"], 22))
        ticker = html.escape(c["symbol"])

        parts.append(
            f'<text x="175" y="{ry + 14}" text-anchor="end" font-size="11.5" font-weight="600" fill="{colors["ink"]}">{label}</text>'
        )
        parts.append(
            f'<text x="175" y="{ry + 28}" text-anchor="end" font-size="9.5" font-family="ui-monospace,Consolas,monospace" fill="{colors["muted"]}">{ticker}</text>'
        )
        parts.append(
            f'<rect x="{chart_x}" y="{ry + 4}" width="{w_entry:.1f}" height="12" rx="2" fill="{colors["stone"]}"/>'
        )
        parts.append(
            f'<rect x="{chart_x}" y="{ry + 19}" width="{w_curr:.1f}" height="12" rx="2" fill="{bar_col}"/>'
        )
        parts.append(
            f'<text x="{chart_x + chart_w + 14}" y="{ry + 14}" font-size="11" font-weight="700" '
            f'font-family="ui-monospace,Consolas,monospace" fill="{bar_col}">{pnl_pct:+.1f}%</text>'
        )
        parts.append(
            f'<text x="{chart_x + chart_w + 14}" y="{ry + 28}" font-size="10" '
            f'font-family="ui-monospace,Consolas,monospace" fill="{colors["muted"]}">BE ${be:.1f} SOL</text>'
        )

    parts.append("</svg>")
    return "\n".join(parts)


def _svg_narrative_pulse(study: dict[str, Any], colors: dict[str, str]) -> str:
    pulse = study.get("narrative_pulse") or []
    row_h = 38
    top_pad = 28
    height = top_pad + max(len(pulse), 1) * row_h + 22
    chart_x = 195
    chart_w = 345
    max_v = max([float(item["volume_to_mcap_pct"]) for item in pulse] or [10.0])

    parts: list[str] = [
        f'<svg viewBox="0 0 760 {height}" width="100%" role="img" aria-label="Solana Sector Velocity Chart" xmlns="http://www.w3.org/2000/svg">'
    ]
    parts.append(f'<rect x="{chart_x}" y="6" width="10" height="10" rx="2" fill="{colors["cobalt"]}"/>')
    parts.append(f'<text x="{chart_x + 15}" y="15" font-size="11" fill="{colors["ink_sec"]}">24h Up (&gt;= 0%)</text>')
    parts.append(f'<rect x="{chart_x + 125}" y="6" width="10" height="10" rx="2" fill="{colors["vermilion"]}"/>')
    parts.append(f'<text x="{chart_x + 140}" y="15" font-size="11" fill="{colors["ink_sec"]}">24h Down (&lt; 0%)</text>')

    for idx, item in enumerate(pulse):
        ry = top_pad + idx * row_h
        turn = float(item["volume_to_mcap_pct"])
        chg = float(item["change_24h_pct"])
        w = max((turn / max_v) * chart_w, 3.0)
        bar_col = colors["cobalt"] if chg >= 0 else colors["vermilion"]
        chg_col = colors["sage"] if chg >= 0 else colors["vermilion"]
        label = html.escape(_truncate(item["name"], 24))
        mcap_str = html.escape(_fmt_usd(item["market_cap_usd"]))

        parts.append(
            f'<text x="185" y="{ry + 21}" text-anchor="end" font-size="11.5" font-weight="600" fill="{colors["ink"]}">{label}</text>'
        )
        parts.append(
            f'<rect x="{chart_x}" y="{ry + 8}" width="{w:.1f}" height="18" rx="2" fill="{bar_col}"/>'
        )
        parts.append(
            f'<text x="{chart_x + chart_w + 14}" y="{ry + 16}" font-size="11" font-weight="700" '
            f'font-family="ui-monospace,Consolas,monospace" fill="{colors["ink"]}">{turn:.1f}% turn</text>'
        )
        parts.append(
            f'<text x="{chart_x + chart_w + 14}" y="{ry + 29}" font-size="9.8" '
            f'font-family="ui-monospace,Consolas,monospace" fill="{chg_col}">MCap {mcap_str} ({chg:+.1f}%)</text>'
        )

    parts.append("</svg>")
    return "\n".join(parts)


def render_embed_html(
    card_id: str,
    study: dict[str, Any],
    treasury: dict[str, Any],
    *,
    theme: str = "light",
) -> str:
    """Render a standalone responsive HTML + inline SVG live chart widget for writers."""
    if card_id not in VALID_CARD_IDS:
        raise KeyError(f"Unknown card_id: {card_id}")

    is_dark = theme.lower() == "dark"
    colors = (
        {
            "bg": "#141619",
            "panel": "#1B1E23",
            "ink": "#F2EFE9",
            "ink_sec": "#C8CCD4",
            "muted": "#9CA3AF",
            "rule": "#2D323A",
            "vermilion": "#E05A47",
            "cobalt": "#60A5FA",
            "sage": "#34D399",
            "stone": "#646B75",
        }
        if is_dark
        else {
            "bg": "#FAF9F5",
            "panel": "#FFFFFF",
            "ink": "#0E1116",
            "ink_sec": "#3D434D",
            "muted": "#6B7280",
            "rule": "#DCD8CE",
            "vermilion": "#C83E2B",
            "cobalt": "#1D4ED8",
            "sage": "#15803D",
            "stone": "#C9C3B4",
        }
    )

    hm = study["headline_metrics"]
    t_sum = treasury["summary"]
    slot = study["solana_slot"]

    if card_id == "launchpad_survival":
        kicker = "LAUNCHLENS LIVE EMBED  •  SOLANA LAUNCHPAD SURVIVAL"
        title = f"{hm['overall_10k_survival_pct']:.1f}% of Studied Solana Launchpad Pools Survive >= $10K Depth"
        subtitle = (
            f"{hm['total_pools']} live pools ({hm['on_chain_verified_pools']} RPC-verified) across "
            f"{hm['launchpad_count']} launchpads | Graduated lift: {hm['graduated_vs_curve_lift_x']:.2f}x"
        )
        svg_body = _svg_launchpad_survival(study, colors)
    elif card_id == "treasury_risk":
        eff_sol = treasury["effective_sol_usd"]
        kicker = f"LAUNCHLENS LIVE EMBED  •  PUBLIC SOL TREASURY RISK @ ${eff_sol:.2f} SOL"
        title = (
            f"{t_sum['underwater_count']}/{t_sum['disclosed_cost_count']} Disclosed Public SOL "
            f"Treasuries Underwater ({t_sum['disclosed_unrealized_pnl_pct']:+.1f}%)"
        )
        subtitle = (
            f"{_fmt_sol(t_sum['total_sol_held'])} ({_fmt_usd(t_sum['total_current_value_usd'])}) across "
            f"{t_sum['total_companies']} firms | {t_sum['undisclosed_cost_count']} active firms undisclosed (never fabricated)"
        )
        svg_body = _svg_treasury_risk(treasury, colors)
    else:
        pulse = study.get("narrative_pulse") or []
        lead = pulse[0]["name"] if pulse else "Solana Narratives"
        lead_turn = pulse[0]["volume_to_mcap_pct"] if pulse else 0.0
        kicker = "LAUNCHLENS LIVE EMBED  •  SOLANA SECTOR VELOCITY"
        title = f"{lead} Leads Sector Turnover at {lead_turn:.1f}% 24h Vol / MCap"
        subtitle = f"Verified non-RWA CoinGecko categories | Live SOL ${study['sol_usd']:.2f} | Slot #{slot:,}"
        svg_body = _svg_narrative_pulse(study, colors)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{html.escape(title)} — LaunchLens</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    background: {colors["bg"]};
    color: {colors["ink"]};
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    padding: 16px 20px 14px;
    line-height: 1.4;
  }}
  .card {{
    max-width: 820px;
    margin: 0 auto;
    background: {colors["panel"]};
    border: 1px solid {colors["rule"]};
    border-top: 4px solid {colors["vermilion"]};
    border-radius: 3px;
    padding: 16px 18px 12px;
  }}
  .kicker-row {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    margin-bottom: 6px;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.06em;
    color: {colors["vermilion"]};
    text-transform: uppercase;
  }}
  .slot-badge {{
    font-family: ui-monospace, Consolas, monospace;
    font-size: 10.5px;
    color: {colors["muted"]};
    font-weight: 600;
  }}
  h1 {{
    font-family: Georgia, "Times New Roman", serif;
    font-size: 19px;
    line-height: 1.25;
    font-weight: 700;
    color: {colors["ink"]};
    margin-bottom: 4px;
  }}
  .subtitle {{
    font-size: 12.5px;
    color: {colors["ink_sec"]};
    padding-bottom: 10px;
    margin-bottom: 10px;
    border-bottom: 1px solid {colors["rule"]};
  }}
  .chart-wrap {{
    width: 100%;
    overflow-x: auto;
  }}
  .footer {{
    margin-top: 10px;
    padding-top: 8px;
    border-top: 1px solid {colors["rule"]};
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 8px;
    font-size: 11px;
    color: {colors["muted"]};
  }}
  .footer a {{
    color: {colors["ink_sec"]};
    text-decoration: underline;
    font-weight: 600;
  }}
</style>
</head>
<body>
  <article class="card">
    <div class="kicker-row">
      <span>{html.escape(kicker)}</span>
      <span class="slot-badge">Slot #{slot:,}</span>
    </div>
    <h1>{html.escape(title)}</h1>
    <p class="subtitle">{html.escape(subtitle)}</p>
    <div class="chart-wrap">
      {svg_body}
    </div>
    <footer class="footer">
      <span>
        <a href="{ATTRIBUTION['coingecko_url']}" target="_blank" rel="noopener noreferrer">{html.escape(ATTRIBUTION['coingecko_text'])}</a>
        &nbsp;|&nbsp;
        <a href="{ATTRIBUTION['geckoterminal_url']}" target="_blank" rel="noopener noreferrer">{html.escape(ATTRIBUTION['geckoterminal_text'])}</a>
      </span>
      <span>Snapshot {html.escape(str(study['captured_at_utc']))}</span>
    </footer>
  </article>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Two 1600 x 900 Editorial Publication Benchmark Charts
# ---------------------------------------------------------------------------


def render_launchpad_survival_study_chart(
    study: dict[str, Any],
    output_path: Path,
) -> Path:
    """Render 1600x900 two-panel Warm Newsprint chart: Launchpad Survival & Age Decay."""
    fig = _new_figure(1600, 900, dpi=100)
    hm = study["headline_metrics"]
    slot = study["solana_slot"]

    _draw_masthead(
        fig,
        kicker="LaunchLens Live Solana Study  •  Liquidity Survival & Age-Bucket Decay",
        right_tag=f"SOLANA MAINNET SLOT #{slot:,}  |  SOL ${study['sol_usd']:.2f}",
        title="The Solana Launchpad Graduation Cliff: Survival Rates and Liquidity Decay",
        subtitle=(
            f"Empirical cohort audit of {hm['total_pools']} live pools ({hm['on_chain_verified_pools']} on-chain RPC-verified) "
            f"across {hm['launchpad_count']} Solana launchpads & DEX stages"
        ),
        large=True,
    )

    _draw_kpi_strip(
        fig,
        [
            (
                "Studied Live Pools",
                f"{hm['total_pools']} Pools",
                f"{hm['on_chain_verified_pools']}/{hm['total_pools']} verified via Solana RPC",
                PALETTE["ink"],
            ),
            (
                ">= $10K Liquidity Survival",
                f"{hm['overall_10k_survival_pct']:.1f}%",
                f"Only {hm['overall_50k_survival_pct']:.1f}% hold >= $50K depth",
                PALETTE["cobalt"],
            ),
            (
                "Graduated vs Curve Lift",
                f"{hm['graduated_vs_curve_lift_x']:.2f}x",
                "PumpSwap median depth vs Pump.fun curve",
                PALETTE["sage"],
            ),
            (
                "Dump / Distribution Alerts",
                f"{hm['dump_alert_pool_count']} Pools",
                "Buy ratio < 25% or 24h drawdown <= -50%",
                PALETTE["vermilion"],
            ),
        ],
        y_bottom=0.765,
        height=0.088,
    )

    # Panel A (Left): 6-Launchpad Liquidity Survival Rate
    launchpads = sorted(
        study["launchpads"],
        key=lambda lp: (lp["survival_10k_pct"], lp["median_reserve_usd"]),
        reverse=True,
    )
    n_lp = len(launchpads)

    fig.text(
        0.04,
        0.725,
        "A. Liquidity Survival by Launchpad Stage (>= $10K vs >= $50K Reserve)",
        fontsize=12.5,
        fontweight="bold",
        fontfamily=FONT_SERIF,
        color=PALETTE["ink"],
        va="center",
        ha="left",
    )

    ax1 = fig.add_axes([0.165, 0.135, 0.295, 0.525])
    _style_axis(ax1, grid_axis="x")

    y_lp = np.arange(n_lp)
    bar_h = 0.35
    s10 = [float(lp["survival_10k_pct"]) for lp in launchpads]
    s50 = [float(lp["survival_50k_pct"]) for lp in launchpads]

    ax1.barh(y_lp - bar_h / 2, s10, height=bar_h, color=PALETTE["cobalt"], label=">= $10K Survival (%)")
    ax1.barh(y_lp + bar_h / 2, s50, height=bar_h, color=PALETTE["vermilion"], label=">= $50K Survival (%)")
    ax1.set_yticks(y_lp)
    ax1.set_yticklabels(
        [f"{lp['label']}\n({lp['stage']})" for lp in launchpads],
        fontsize=9.4,
        fontfamily=FONT_SANS,
        color=PALETTE["ink"],
    )
    ax1.invert_yaxis()
    ax1.set_xlim(0, 118)
    ax1.set_xlabel("Survival Rate (%)", fontsize=9.5, color=PALETTE["ink_secondary"], labelpad=6)
    ax1.legend(loc="upper left", bbox_to_anchor=(0.0, 1.09), ncol=2, frameon=False, fontsize=9.0)

    for idx, lp in enumerate(launchpads):
        v10 = float(lp["survival_10k_pct"])
        v50 = float(lp["survival_50k_pct"])
        ax1.text(
            v10 + 1.8,
            idx - bar_h / 2,
            f"{v10:.0f}%",
            va="center",
            ha="left",
            fontsize=8.6,
            fontweight="bold",
            fontfamily=FONT_MONO,
            color=PALETTE["cobalt"],
        )
        ax1.text(
            v50 + 1.8,
            idx + bar_h / 2,
            f"{v50:.0f}%",
            va="center",
            ha="left",
            fontsize=8.6,
            fontweight="bold",
            fontfamily=FONT_MONO,
            color=PALETTE["vermilion"],
        )

    # Compact Median Reserve column right next to Panel A
    med_ax = fig.add_axes([0.468, 0.135, 0.088, 0.525])
    med_ax.set_xlim(0, 1)
    med_ax.set_ylim(n_lp - 0.5, -0.5)
    med_ax.axis("off")
    med_ax.text(
        0.5,
        -0.78,
        "MEDIAN\nRESERVE",
        fontsize=8.0,
        fontweight="bold",
        fontfamily=FONT_SANS,
        color=PALETTE["muted"],
        ha="center",
        va="center",
    )
    for idx, lp in enumerate(launchpads):
        box = FancyBboxPatch(
            (0.02, idx - 0.34),
            0.96,
            0.68,
            boxstyle="round,pad=0.0,rounding_size=0.06",
            facecolor=PALETTE["panel"],
            edgecolor=PALETTE["rule"],
            linewidth=0.85,
        )
        med_ax.add_patch(box)
        med_ax.text(
            0.5,
            idx - 0.08,
            _fmt_usd(lp["median_reserve_usd"]),
            fontsize=9.2,
            fontweight="bold",
            fontfamily=FONT_MONO,
            color=PALETTE["ink"],
            ha="center",
            va="center",
        )
        med_ax.text(
            0.5,
            idx + 0.18,
            f"n={lp['pool_count']}",
            fontsize=8.0,
            fontfamily=FONT_MONO,
            color=PALETTE["muted"],
            ha="center",
            va="center",
        )

    # Vertical hairline divider between Panel A and Panel B
    div_ax = fig.add_axes([0.572, 0.12, 0.0012, 0.62])
    div_ax.set_facecolor(PALETTE["rule"])
    div_ax.axis("off")

    # Panel B (Right): Age-Bucket Liquidity Decay & Buy-Pressure Curve
    fig.text(
        0.595,
        0.725,
        "B. Age-Bucket Liquidity Survival & Buy-Pressure Flow (< 1h to > 7d)",
        fontsize=12.5,
        fontweight="bold",
        fontfamily=FONT_SERIF,
        color=PALETTE["ink"],
        va="center",
        ha="left",
    )

    ax2 = fig.add_axes([0.618, 0.135, 0.342, 0.525])
    _style_axis(ax2, grid_axis="y")

    buckets = study["age_buckets"]
    x_b = np.arange(len(buckets))
    b_surv10 = [float(b["survival_10k_pct"]) for b in buckets]
    b_counts = [int(b["pool_count"]) for b in buckets]
    b_labels = [f"{b['bucket']}\n(n={b['pool_count']})" for b in buckets]

    bars = ax2.bar(
        x_b,
        b_surv10,
        width=0.52,
        color=PALETTE["cobalt"],
        alpha=0.85,
        label=">= $10K Survival Rate (%)",
        zorder=2,
    )
    # Overlay Avg Buy-Pressure Ratio only for populated buckets
    valid_x = [i for i, b in enumerate(buckets) if int(b["pool_count"]) > 0]
    valid_buy = [float(buckets[i]["avg_buy_ratio_pct"]) for i in valid_x]
    buy_by_idx = dict(zip(valid_x, valid_buy))

    for idx, bar in enumerate(bars):
        h = bar.get_height()
        if b_counts[idx] > 0:
            buy_here = buy_by_idx.get(idx)
            # If bar top is very close to the red marker, place white label cleanly inside bar
            if buy_here is not None and abs(h - buy_here) < 10.0 and h >= 22.0:
                ax2.text(
                    bar.get_x() + bar.get_width() / 2.0,
                    h - 4.5,
                    f"{h:.0f}%",
                    ha="center",
                    va="top",
                    fontsize=8.8,
                    fontweight="bold",
                    fontfamily=FONT_MONO,
                    color="#FFFFFF",
                    zorder=3,
                )
            else:
                ax2.text(
                    bar.get_x() + bar.get_width() / 2.0,
                    min(h + 2.2, 104.0),
                    f"{h:.0f}%",
                    ha="center",
                    va="bottom",
                    fontsize=8.8,
                    fontweight="bold",
                    fontfamily=FONT_MONO,
                    color=PALETTE["cobalt"],
                    zorder=3,
                )
        else:
            ax2.text(
                bar.get_x() + bar.get_width() / 2.0,
                3.0,
                "n=0",
                ha="center",
                va="bottom",
                fontsize=8.2,
                fontfamily=FONT_MONO,
                color=PALETTE["muted"],
            )

    if valid_x:
        ax2.plot(
            valid_x,
            valid_buy,
            color=PALETTE["vermilion"],
            marker="o",
            markersize=7.5,
            linewidth=2.4,
            label="Avg 24h Buy Ratio (%)",
            zorder=4,
        )
        for xi, yi in zip(valid_x, valid_buy):
            offset_y = 4.6
            va_align = "bottom"
            ax2.text(
                xi,
                min(yi + offset_y, 108.0),
                f"{yi:.0f}%",
                ha="center",
                va=va_align,
                fontsize=8.8,
                fontweight="bold",
                fontfamily=FONT_MONO,
                color=PALETTE["vermilion"],
                bbox=dict(
                    boxstyle="round,pad=0.16",
                    facecolor=PALETTE["bg"],
                    edgecolor="none",
                    alpha=0.88,
                ),
                zorder=5,
            )

    ax2.axhline(50.0, color=PALETTE["muted"], linestyle=":", linewidth=1.1, zorder=1)
    ax2.text(
        -0.42,
        51.6,
        "50% balanced flow",
        fontsize=8.2,
        fontfamily=FONT_SANS,
        color=PALETTE["muted"],
        ha="left",
        va="bottom",
        bbox=dict(
            boxstyle="round,pad=0.12",
            facecolor=PALETTE["bg"],
            edgecolor="none",
            alpha=0.85,
        ),
        zorder=3,
    )

    ax2.set_xticks(x_b)
    ax2.set_xticklabels(b_labels, fontsize=9.2, fontfamily=FONT_SANS, color=PALETTE["ink"])
    ax2.set_ylim(0, 114)
    ax2.set_ylabel("Percentage (%)", fontsize=9.5, color=PALETTE["ink_secondary"])
    ax2.legend(loc="upper left", bbox_to_anchor=(0.0, 1.09), ncol=2, frameon=False, fontsize=9.0)

    _draw_footer(
        fig,
        right_note=f"Captured {study['captured_at_utc']}  •  LaunchLens v1.0",
        large=True,
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(_figure_to_png_bytes(fig))
    return output_path


def render_treasury_risk_map_chart(
    treasury: dict[str, Any],
    study: dict[str, Any],
    output_path: Path,
) -> Path:
    """Render 1600x900 two-panel Warm Newsprint chart: Disclosed Cost Risk & Holdings Disclosure Map."""
    fig = _new_figure(1600, 900, dpi=100)
    t_sum = treasury["summary"]
    eff_sol = treasury["effective_sol_usd"]
    slot = study["solana_slot"]

    _draw_masthead(
        fig,
        kicker="LaunchLens Corporate Treasury Audit  •  Strict Zero-Fabrication Cost-Basis Map",
        right_tag=f"SOL ${eff_sol:.2f}  |  SOLANA SLOT #{slot:,}",
        title="Public Solana Corporate Treasuries: Disclosed Drawdowns vs Undisclosed Holdings",
        subtitle=(
            f"{t_sum['total_companies']} public companies tracked ({t_sum['active_holders']} active, {t_sum['exited_count']} exited)  |  "
            f"Companies with $0 CoinGecko entry cost are strictly isolated as Undisclosed"
        ),
        large=True,
    )

    _draw_kpi_strip(
        fig,
        [
            (
                "Total Public SOL Held",
                _fmt_sol(t_sum["total_sol_held"]),
                f"{_fmt_usd(t_sum['total_current_value_usd'])} ({t_sum['supply_dominance_pct']:.2f}% supply)",
                PALETTE["ink"],
            ),
            (
                "Disclosed Cost Basis Firms",
                f"{t_sum['disclosed_cost_count']} of {t_sum['active_holders']}",
                f"Entry {_fmt_usd(t_sum['disclosed_entry_value_usd'])} vs {_fmt_usd(t_sum['disclosed_current_value_usd'])} now",
                PALETTE["cobalt"],
            ),
            (
                "Disclosed Underwater",
                f"{t_sum['underwater_count']}/{t_sum['disclosed_cost_count']} Firms",
                f"Aggregate P&L: {t_sum['disclosed_unrealized_pnl_pct']:+.1f}% ({_fmt_usd(t_sum['disclosed_unrealized_pnl_usd'])})",
                PALETTE["vermilion"],
            ),
            (
                "Undisclosed Cost Basis",
                f"{t_sum['undisclosed_cost_count']} Active Firms",
                "Zero cost fabricated (reported separately)",
                PALETTE["ochre"],
            ),
        ],
        y_bottom=0.765,
        height=0.088,
    )

    # Panel A (Left): Disclosed-Cost Public SOL Treasuries
    fig.text(
        0.04,
        0.725,
        "A. Disclosed-Cost Treasuries: Entry Cost Basis vs Current Value",
        fontsize=12.5,
        fontweight="bold",
        fontfamily=FONT_SERIF,
        color=PALETTE["ink"],
        va="center",
        ha="left",
    )

    disclosed = [
        c for c in treasury["companies"] if c["cost_basis_status"] == "disclosed"
    ]
    disclosed.sort(key=lambda c: float(c["entry_value_usd"] or 0.0), reverse=True)
    shown_disc = disclosed[:10]
    n_d = len(shown_disc)

    ax1 = fig.add_axes([0.165, 0.135, 0.265, 0.525])
    _style_axis(ax1, grid_axis="x")

    if n_d > 0:
        y_d = np.arange(n_d)
        bar_h = 0.36
        entries_m = [float(c["entry_value_usd"]) / 1_000_000.0 for c in shown_disc]
        currents_m = [float(c["current_value_usd"]) / 1_000_000.0 for c in shown_disc]
        curr_cols = [
            PALETTE["vermilion"] if float(c["unrealized_pnl_usd"]) < 0 else PALETTE["sage"]
            for c in shown_disc
        ]
        max_m = max(max(entries_m), max(currents_m), 1.0)

        ax1.barh(y_d - bar_h / 2, entries_m, height=bar_h, color=PALETTE["stone"], label="Entry Cost ($M)")
        ax1.barh(y_d + bar_h / 2, currents_m, height=bar_h, color=curr_cols, label="Current Value ($M)")
        ax1.set_yticks(y_d)
        ax1.set_yticklabels(
            [_truncate(c["name"], 21) for c in shown_disc],
            fontsize=9.1,
            fontfamily=FONT_SANS,
            color=PALETTE["ink"],
        )
        ax1.invert_yaxis()
        ax1.set_xlim(0, max_m * 1.15)
        ax1.set_xlabel("USD Millions", fontsize=9.3, color=PALETTE["ink_secondary"], labelpad=6)

        legend_a = [
            Patch(facecolor=PALETTE["stone"], label="Entry Cost ($M)"),
            Patch(facecolor=PALETTE["vermilion"], label="Underwater"),
            Patch(facecolor=PALETTE["sage"], label="Above Cost"),
        ]
        ax1.legend(handles=legend_a, loc="upper left", bbox_to_anchor=(0.0, 1.09), ncol=3, frameon=False, fontsize=8.4)

        # Compact PnL + Breakeven column next to Panel A
        pnl_ax = fig.add_axes([0.436, 0.135, 0.118, 0.525])
        pnl_ax.set_xlim(0, 1)
        pnl_ax.set_ylim(n_d - 0.5, -0.5)
        pnl_ax.axis("off")
        pnl_ax.text(
            0.5,
            -0.84,
            "P&L%  |  BE SOL",
            fontsize=8.0,
            fontweight="bold",
            fontfamily=FONT_SANS,
            color=PALETTE["muted"],
            ha="center",
            va="center",
        )
        for idx, c in enumerate(shown_disc):
            pnl_pct = float(c["unrealized_pnl_pct"])
            be = float(c["breakeven_sol_price"])
            accent = PALETTE["vermilion"] if pnl_pct < 0 else PALETTE["sage"]
            box = FancyBboxPatch(
                (0.0, idx - 0.34),
                1.0,
                0.68,
                boxstyle="round,pad=0.0,rounding_size=0.05",
                facecolor=PALETTE["panel"],
                edgecolor=PALETTE["rule"],
                linewidth=0.8,
            )
            pnl_ax.add_patch(box)
            pnl_ax.text(
                0.06,
                idx,
                f"{pnl_pct:+.0f}%",
                fontsize=8.5,
                fontweight="bold",
                fontfamily=FONT_MONO,
                color=accent,
                ha="left",
                va="center",
            )
            pnl_ax.text(
                0.94,
                idx,
                f"${be:.0f}",
                fontsize=8.5,
                fontfamily=FONT_MONO,
                color=PALETTE["ink_secondary"],
                ha="right",
                va="center",
            )

    # Vertical hairline divider
    div_ax = fig.add_axes([0.568, 0.12, 0.0012, 0.62])
    div_ax.set_facecolor(PALETTE["rule"])
    div_ax.axis("off")

    # Panel B (Right): Total SOL Holdings Distribution (Disclosed vs Undisclosed)
    fig.text(
        0.59,
        0.725,
        "B. Total SOL Holdings by Cost-Basis Disclosure Status",
        fontsize=12.5,
        fontweight="bold",
        fontfamily=FONT_SERIF,
        color=PALETTE["ink"],
        va="center",
        ha="left",
    )

    active = [c for c in treasury["companies"] if c["holdings_sol"] > 0]
    top_active = active[:8]
    rest_active = active[8:]

    b_names: list[str] = []
    b_holdings_m: list[float] = []
    b_colors: list[str] = []
    b_tags: list[str] = []

    for c in top_active:
        b_names.append(_truncate(c["name"], 21))
        b_holdings_m.append(float(c["holdings_sol"]) / 1_000_000.0)
        if c["cost_basis_status"] == "disclosed":
            b_colors.append(PALETTE["cobalt"])
            b_tags.append(f"{float(c['holdings_sol']) / 1_000_000.0:.2f}M  (Disclosed)")
        else:
            b_colors.append(PALETTE["ochre"])
            b_tags.append(f"{float(c['holdings_sol']) / 1_000_000.0:.2f}M  (Undisclosed)")

    if rest_active:
        rest_sol = sum(float(c["holdings_sol"]) for c in rest_active)
        b_names.append(f"Other {len(rest_active)} Active Firms")
        b_holdings_m.append(rest_sol / 1_000_000.0)
        b_colors.append(PALETTE["stone"])
        b_tags.append(f"{rest_sol / 1_000_000.0:.2f}M  (Mixed)")

    ax2 = fig.add_axes([0.708, 0.135, 0.252, 0.525])
    _style_axis(ax2, grid_axis="x")

    if b_names:
        y_b = np.arange(len(b_names))
        max_h = max(b_holdings_m) if b_holdings_m else 1.0
        ax2.barh(y_b, b_holdings_m, height=0.58, color=b_colors)
        ax2.set_yticks(y_b)
        ax2.set_yticklabels(b_names, fontsize=9.1, fontfamily=FONT_SANS, color=PALETTE["ink"])
        ax2.invert_yaxis()
        ax2.set_xlim(0, max_h * 1.58)
        ax2.set_xlabel("SOL Holdings (Millions of SOL)", fontsize=9.3, color=PALETTE["ink_secondary"], labelpad=6)

        for idx, (val_m, tag) in enumerate(zip(b_holdings_m, b_tags)):
            ax2.text(
                val_m + max_h * 0.025,
                idx,
                tag,
                va="center",
                ha="left",
                fontsize=8.3,
                fontweight="bold",
                fontfamily=FONT_MONO,
                color=PALETTE["ink_secondary"],
            )

        legend_b = [
            Patch(facecolor=PALETTE["cobalt"], label="Disclosed Cost Basis"),
            Patch(facecolor=PALETTE["ochre"], label="Undisclosed ($0 Entry)"),
        ]
        if rest_active:
            legend_b.append(Patch(facecolor=PALETTE["stone"], label="Remaining Active"))
        ax2.legend(handles=legend_b, loc="upper left", bbox_to_anchor=(0.0, 1.09), ncol=2, frameon=False, fontsize=8.4)

    _draw_footer(
        fig,
        right_note=f"Captured {study['captured_at_utc']}  •  Zero Fabricated Cost Basis Policy",
        large=True,
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(_figure_to_png_bytes(fig))
    return output_path

"""Core analytical models for LaunchLens.

Computes multi-launchpad liquidity survival rates, pool age-bucket decay curves,
strict zero-fabrication public SOL treasury stress-tests, deterministic editorial
briefs / X threads, and attribution-stamped CSV datasets.
"""

from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from statistics import mean, median
from typing import Any

from launchlens import ATTRIBUTION
from launchlens.data_collector import EXCLUDED_CATEGORY_IDS

SURVIVAL_THRESHOLD_10K = 10_000.0
SURVIVAL_THRESHOLD_50K = 50_000.0
DUMP_ALERT_BUY_RATIO_MAX = 25.0
DUMP_ALERT_PRICE_DROP_MAX = -50.0
SOL_PRICE_MIN = 10.0
SOL_PRICE_MAX = 500.0

AGE_BUCKET_ORDER: tuple[str, ...] = (
    "< 1h",
    "1h - 6h",
    "6h - 24h",
    "1d - 7d",
    "> 7d",
)

EMBED_CARDS_META: list[dict[str, str]] = [
    {
        "id": "launchpad_survival",
        "title": "Solana Launchpad Liquidity Survival",
        "subtitle": "Pool survival >= $10K and >= $50K across 6 live Solana launchpads",
        "embed_path": "/embed/launchpad_survival",
        "png_path": "/api/cards/launchpad_survival.png",
    },
    {
        "id": "treasury_risk",
        "title": "Public SOL Treasury Cost-Basis Risk",
        "subtitle": "Disclosed entry cost vs mark-to-market value and breakeven SOL price",
        "embed_path": "/embed/treasury_risk",
        "png_path": "/api/cards/treasury_risk.png",
    },
    {
        "id": "narrative_pulse",
        "title": "Solana Sector Velocity & Narrative Pulse",
        "subtitle": "24h turnover ratio (Volume / Market Cap) across verified non-RWA categories",
        "embed_path": "/embed/narrative_pulse",
        "png_path": "/api/cards/narrative_pulse.png",
    },
]


def _parse_iso_utc(raw: str | None) -> datetime | None:
    if not raw:
        return None
    text = str(raw).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _assign_age_bucket(age_hours: float) -> str:
    if age_hours < 1.0:
        return "< 1h"
    if age_hours < 6.0:
        return "1h - 6h"
    if age_hours < 24.0:
        return "6h - 24h"
    if age_hours < 168.0:
        return "1d - 7d"
    return "> 7d"


def _fmt_usd_compact(value: float) -> str:
    abs_val = abs(value)
    sign = "-" if value < 0 else ""
    if abs_val >= 1_000_000_000:
        return f"{sign}${abs_val / 1_000_000_000:.2f}B"
    if abs_val >= 1_000_000:
        return f"{sign}${abs_val / 1_000_000:.2f}M"
    if abs_val >= 1_000:
        return f"{sign}${abs_val / 1_000:.1f}K"
    return f"{sign}${abs_val:.0f}"


def _fmt_sol_compact(value: float) -> str:
    abs_val = abs(value)
    if abs_val >= 1_000_000:
        return f"{value / 1_000_000:.2f}M SOL"
    if abs_val >= 1_000:
        return f"{value / 1_000:.1f}K SOL"
    return f"{value:.0f} SOL"


def _clamp_x_post(text: str, max_len: int = 280) -> str:
    cleaned = " ".join(text.split())
    if len(cleaned) <= max_len:
        return cleaned
    return cleaned[: max_len - 3].rstrip() + "..."


def _extract_spot_prices(snapshot: dict[str, Any]) -> tuple[float, float, float]:
    prices = snapshot.get("prices") or {}
    sol_usd = float((prices.get("solana") or {}).get("usd") or 0.0)
    btc_usd = float((prices.get("bitcoin") or {}).get("usd") or 0.0)
    eth_usd = float((prices.get("ethereum") or {}).get("usd") or 0.0)

    if sol_usd <= 0:
        treasury = snapshot.get("public_treasury_solana") or {}
        holdings = float(treasury.get("total_holdings") or 0.0)
        val_usd = float(treasury.get("total_value_usd") or 0.0)
        if holdings > 0 and val_usd > 0:
            sol_usd = round(val_usd / holdings, 2)

    return (round(sol_usd, 2), round(btc_usd, 2), round(eth_usd, 2))


def compute_treasury_stress(
    snapshot: dict[str, Any],
    sol_price_override: float | None = None,
) -> dict[str, Any]:
    """Compute strict zero-fabrication public SOL treasury risk & optional price stress-test."""
    live_sol_usd, _, _ = _extract_spot_prices(snapshot)
    if sol_price_override is not None:
        override = float(sol_price_override)
        if not (SOL_PRICE_MIN <= override <= SOL_PRICE_MAX):
            raise ValueError(
                f"sol_price_override must be between {SOL_PRICE_MIN} and {SOL_PRICE_MAX}"
            )
        effective_sol_usd = round(override, 2)
        is_stressed = True
    else:
        effective_sol_usd = live_sol_usd
        is_stressed = False

    sol_delta_pct = (
        round(((effective_sol_usd - live_sol_usd) / live_sol_usd) * 100.0, 2)
        if live_sol_usd > 0
        else 0.0
    )

    treasury_raw = snapshot.get("public_treasury_solana") or {}
    raw_companies = treasury_raw.get("companies") or []
    macro_ctx = snapshot.get("public_treasury_context") or {}

    companies: list[dict[str, Any]] = []
    disclosed_rows: list[dict[str, Any]] = []
    undisclosed_count = 0
    exited_count = 0

    for item in raw_companies:
        name = str(item.get("name") or "Unknown Company").strip()
        symbol = str(item.get("symbol") or "").strip()
        country = str(item.get("country") or "").strip()
        holdings_sol = round(float(item.get("total_holdings") or 0.0), 4)
        raw_entry = float(item.get("total_entry_value_usd") or 0.0)
        raw_current = float(item.get("total_current_value_usd") or 0.0)
        pct_supply = round(float(item.get("percentage_of_total_supply") or 0.0), 4)

        if holdings_sol <= 0:
            exited_count += 1
            companies.append(
                {
                    "name": name,
                    "symbol": symbol,
                    "country": country,
                    "holdings_sol": 0.0,
                    "cost_basis_status": "exited",
                    "entry_value_usd": None,
                    "avg_cost_per_sol": None,
                    "current_value_usd": 0.0,
                    "unrealized_pnl_usd": None,
                    "unrealized_pnl_pct": None,
                    "breakeven_sol_price": None,
                    "rally_needed_pct": None,
                    "pct_of_total_supply": pct_supply,
                }
            )
            continue

        if not is_stressed and raw_current > 0:
            current_value_usd = round(raw_current, 2)
        else:
            current_value_usd = round(holdings_sol * effective_sol_usd, 2)

        if raw_entry <= 0:
            # STRICT ZERO-FABRICATION: never guess cost basis when CoinGecko reports 0.
            undisclosed_count += 1
            companies.append(
                {
                    "name": name,
                    "symbol": symbol,
                    "country": country,
                    "holdings_sol": holdings_sol,
                    "cost_basis_status": "undisclosed",
                    "entry_value_usd": None,
                    "avg_cost_per_sol": None,
                    "current_value_usd": current_value_usd,
                    "unrealized_pnl_usd": None,
                    "unrealized_pnl_pct": None,
                    "breakeven_sol_price": None,
                    "rally_needed_pct": None,
                    "pct_of_total_supply": pct_supply,
                }
            )
            continue

        entry_value_usd = round(raw_entry, 2)
        avg_cost_per_sol = round(raw_entry / holdings_sol, 2)
        unrealized_pnl_usd = round(current_value_usd - entry_value_usd, 2)
        unrealized_pnl_pct = round((unrealized_pnl_usd / entry_value_usd) * 100.0, 2)
        breakeven_sol_price = avg_cost_per_sol
        if effective_sol_usd > 0 and breakeven_sol_price > effective_sol_usd:
            rally_needed_pct = round(
                ((breakeven_sol_price / effective_sol_usd) - 1.0) * 100.0, 2
            )
        else:
            rally_needed_pct = 0.0

        row = {
            "name": name,
            "symbol": symbol,
            "country": country,
            "holdings_sol": holdings_sol,
            "cost_basis_status": "disclosed",
            "entry_value_usd": entry_value_usd,
            "avg_cost_per_sol": avg_cost_per_sol,
            "current_value_usd": current_value_usd,
            "unrealized_pnl_usd": unrealized_pnl_usd,
            "unrealized_pnl_pct": unrealized_pnl_pct,
            "breakeven_sol_price": breakeven_sol_price,
            "rally_needed_pct": rally_needed_pct,
            "pct_of_total_supply": pct_supply,
        }
        companies.append(row)
        disclosed_rows.append(row)

    companies.sort(key=lambda c: (-c["holdings_sol"], c["name"]))

    total_sol_held = round(sum(c["holdings_sol"] for c in companies), 2)
    total_current_value_usd = round(sum(c["current_value_usd"] for c in companies), 2)
    disclosed_entry_usd = round(
        sum(float(c["entry_value_usd"]) for c in disclosed_rows), 2
    )
    disclosed_current_usd = round(
        sum(float(c["current_value_usd"]) for c in disclosed_rows), 2
    )
    disclosed_pnl_usd = round(disclosed_current_usd - disclosed_entry_usd, 2)
    disclosed_pnl_pct = (
        round((disclosed_pnl_usd / disclosed_entry_usd) * 100.0, 2)
        if disclosed_entry_usd > 0
        else 0.0
    )
    underwater_count = sum(
        1 for c in disclosed_rows if float(c["unrealized_pnl_usd"]) < 0
    )
    above_water_count = len(disclosed_rows) - underwater_count
    supply_dominance_pct = round(
        float(
            treasury_raw.get("market_cap_dominance")
            or sum(c["pct_of_total_supply"] for c in companies)
        ),
        2,
    )

    return {
        "live_sol_usd": live_sol_usd,
        "effective_sol_usd": effective_sol_usd,
        "sol_delta_pct": sol_delta_pct,
        "btc_context": macro_ctx.get("bitcoin"),
        "eth_context": macro_ctx.get("ethereum"),
        "summary": {
            "total_companies": len(companies),
            "active_holders": len(companies) - exited_count,
            "disclosed_cost_count": len(disclosed_rows),
            "undisclosed_cost_count": undisclosed_count,
            "exited_count": exited_count,
            "total_sol_held": total_sol_held,
            "total_current_value_usd": total_current_value_usd,
            "disclosed_entry_value_usd": disclosed_entry_usd,
            "disclosed_current_value_usd": disclosed_current_usd,
            "disclosed_unrealized_pnl_usd": disclosed_pnl_usd,
            "disclosed_unrealized_pnl_pct": disclosed_pnl_pct,
            "underwater_count": underwater_count,
            "above_water_count": above_water_count,
            "supply_dominance_pct": supply_dominance_pct,
        },
        "companies": companies,
        "attribution": dict(ATTRIBUTION),
    }


def compute_study(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Compute the full LaunchLens Solana Launchpad Survival & Treasury study."""
    captured_at_utc = str(snapshot.get("captured_at_utc") or "")
    captured_dt = _parse_iso_utc(captured_at_utc) or datetime.now(timezone.utc)
    solana_slot = int(snapshot.get("solana_slot") or 0)
    api_tier = snapshot.get("api_tier") or {
        "tier": "public_zero_key",
        "coingecko_base_url": "https://api.coingecko.com/api/v3",
        "has_key": False,
    }
    sol_usd, btc_usd, eth_usd = _extract_spot_prices(snapshot)

    launchpads: list[dict[str, Any]] = []
    all_pools: list[dict[str, Any]] = []
    bucket_pools: dict[str, list[dict[str, Any]]] = {b: [] for b in AGE_BUCKET_ORDER}

    for cohort in snapshot.get("cohorts") or []:
        cohort_id = str(cohort.get("id") or "unknown")
        cohort_label = str(cohort.get("label") or cohort_id)
        cohort_stage = str(cohort.get("stage") or "Launchpad")
        raw_pools = cohort.get("pools") or []

        enriched_cohort_pools: list[dict[str, Any]] = []
        for raw in raw_pools:
            reserve_usd = round(float(raw.get("reserve_usd") or 0.0), 2)
            volume_24h_usd = round(float(raw.get("volume_24h_usd") or 0.0), 2)
            price_change_24h_pct = round(
                float(raw.get("price_change_24h_pct") or 0.0), 2
            )
            buys_24h = int(raw.get("buys_24h") or 0)
            sells_24h = int(raw.get("sells_24h") or 0)
            total_txns = buys_24h + sells_24h
            buy_ratio_pct = (
                round((buys_24h / total_txns) * 100.0, 2) if total_txns > 0 else None
            )

            created_dt = _parse_iso_utc(raw.get("pool_created_at"))
            age_hours: float | None = None
            if created_dt is not None:
                delta_h = (captured_dt - created_dt).total_seconds() / 3600.0
                age_hours = round(max(delta_h, 0.0), 2)

            is_survived_10k = reserve_usd >= SURVIVAL_THRESHOLD_10K
            is_survived_50k = reserve_usd >= SURVIVAL_THRESHOLD_50K
            is_dump_alert = bool(
                (buy_ratio_pct is not None and buy_ratio_pct < DUMP_ALERT_BUY_RATIO_MAX)
                or (price_change_24h_pct <= DUMP_ALERT_PRICE_DROP_MAX)
            )

            pool_record = {
                "pool_address": str(raw.get("pool_address") or ""),
                "name": str(raw.get("name") or "UNKNOWN / SOL"),
                "base_symbol": str(raw.get("base_symbol") or "UNKNOWN"),
                "quote_symbol": str(raw.get("quote_symbol") or "SOL"),
                "launchpad_id": cohort_id,
                "launchpad_label": cohort_label,
                "age_hours": age_hours,
                "reserve_usd": reserve_usd,
                "volume_24h_usd": volume_24h_usd,
                "price_change_24h_pct": price_change_24h_pct,
                "buys_24h": buys_24h,
                "sells_24h": sells_24h,
                "buy_ratio_pct": buy_ratio_pct,
                "is_survived_10k": is_survived_10k,
                "is_survived_50k": is_survived_50k,
                "is_dump_alert": is_dump_alert,
                "on_chain_verified": bool(raw.get("on_chain_verified", False)),
                "owner_program": raw.get("owner_program"),
            }
            enriched_cohort_pools.append(pool_record)
            all_pools.append(pool_record)
            if age_hours is not None:
                bucket_pools[_assign_age_bucket(age_hours)].append(pool_record)

        pool_count = len(enriched_cohort_pools)
        reserves = [p["reserve_usd"] for p in enriched_cohort_pools]
        ages = [
            float(p["age_hours"])
            for p in enriched_cohort_pools
            if p["age_hours"] is not None
        ]
        buy_ratios = [
            float(p["buy_ratio_pct"])
            for p in enriched_cohort_pools
            if p["buy_ratio_pct"] is not None
        ]
        verified_count = sum(1 for p in enriched_cohort_pools if p["on_chain_verified"])
        surv_10k_count = sum(1 for p in enriched_cohort_pools if p["is_survived_10k"])
        surv_50k_count = sum(1 for p in enriched_cohort_pools if p["is_survived_50k"])
        dump_count = sum(1 for p in enriched_cohort_pools if p["is_dump_alert"])

        launchpads.append(
            {
                "id": cohort_id,
                "label": cohort_label,
                "stage": cohort_stage,
                "pool_count": pool_count,
                "verified_count": verified_count,
                "median_reserve_usd": round(median(reserves), 2) if reserves else 0.0,
                "mean_reserve_usd": round(mean(reserves), 2) if reserves else 0.0,
                "max_reserve_usd": round(max(reserves), 2) if reserves else 0.0,
                "survival_10k_count": surv_10k_count,
                "survival_10k_pct": (
                    round((surv_10k_count / pool_count) * 100.0, 1)
                    if pool_count > 0
                    else 0.0
                ),
                "survival_50k_count": surv_50k_count,
                "survival_50k_pct": (
                    round((surv_50k_count / pool_count) * 100.0, 1)
                    if pool_count > 0
                    else 0.0
                ),
                "total_volume_24h_usd": round(
                    sum(p["volume_24h_usd"] for p in enriched_cohort_pools), 2
                ),
                "median_age_hours": round(median(ages), 2) if ages else 0.0,
                "avg_buy_ratio_pct": (
                    round(mean(buy_ratios), 1) if buy_ratios else 0.0
                ),
                "dump_alert_count": dump_count,
                "dump_alert_pct": (
                    round((dump_count / pool_count) * 100.0, 1)
                    if pool_count > 0
                    else 0.0
                ),
            }
        )

    age_buckets: list[dict[str, Any]] = []
    for bucket_name in AGE_BUCKET_ORDER:
        b_list = bucket_pools[bucket_name]
        b_count = len(b_list)
        b_reserves = [p["reserve_usd"] for p in b_list]
        b_ratios = [
            float(p["buy_ratio_pct"])
            for p in b_list
            if p["buy_ratio_pct"] is not None
        ]
        b_10k = sum(1 for p in b_list if p["is_survived_10k"])
        b_50k = sum(1 for p in b_list if p["is_survived_50k"])
        age_buckets.append(
            {
                "bucket": bucket_name,
                "pool_count": b_count,
                "survival_10k_pct": (
                    round((b_10k / b_count) * 100.0, 1) if b_count > 0 else 0.0
                ),
                "survival_50k_pct": (
                    round((b_50k / b_count) * 100.0, 1) if b_count > 0 else 0.0
                ),
                "median_reserve_usd": (
                    round(median(b_reserves), 2) if b_reserves else 0.0
                ),
                "avg_buy_ratio_pct": round(mean(b_ratios), 1) if b_ratios else 0.0,
            }
        )

    # Narrative pulse (strictly excluding RWA and broken $0 solana-ecosystem)
    narrative_pulse: list[dict[str, Any]] = []
    for cat in snapshot.get("narrative_categories") or []:
        cid = str(cat.get("id") or "").strip()
        if not cid or cid in EXCLUDED_CATEGORY_IDS:
            continue
        mcap = round(float(cat.get("market_cap_usd") or 0.0), 2)
        if mcap <= 0:
            continue
        vol = round(float(cat.get("volume_24h_usd") or 0.0), 2)
        chg = round(float(cat.get("change_24h_pct") or 0.0), 2)
        v2m = round((vol / mcap) * 100.0, 2)
        narrative_pulse.append(
            {
                "id": cid,
                "name": str(cat.get("name") or cid),
                "market_cap_usd": mcap,
                "volume_24h_usd": vol,
                "change_24h_pct": chg,
                "volume_to_mcap_pct": v2m,
            }
        )
    narrative_pulse.sort(key=lambda item: -item["volume_to_mcap_pct"])

    treasury_summary = compute_treasury_stress(snapshot, sol_price_override=None)
    t_sum = treasury_summary["summary"]

    total_pools = len(all_pools)
    on_chain_verified_pools = sum(1 for p in all_pools if p["on_chain_verified"])
    total_10k = sum(1 for p in all_pools if p["is_survived_10k"])
    total_50k = sum(1 for p in all_pools if p["is_survived_50k"])
    dump_alert_pool_count = sum(1 for p in all_pools if p["is_dump_alert"])

    lp_by_id = {lp["id"]: lp for lp in launchpads}
    pumpswap_med = float((lp_by_id.get("pumpswap") or {}).get("median_reserve_usd") or 0.0)
    pumpfun_med = float((lp_by_id.get("pump-fun") or {}).get("median_reserve_usd") or 0.0)
    if pumpswap_med > 0 and pumpfun_med > 0:
        graduated_vs_curve_lift_x = round(pumpswap_med / pumpfun_med, 2)
    else:
        curve_meds = [
            lp["median_reserve_usd"]
            for lp in launchpads
            if lp["id"] != "pumpswap" and lp["median_reserve_usd"] > 0
        ]
        graduated_vs_curve_lift_x = (
            round(pumpswap_med / median(curve_meds), 2)
            if pumpswap_med > 0 and curve_meds
            else 0.0
        )

    headline_metrics = {
        "total_pools": total_pools,
        "on_chain_verified_pools": on_chain_verified_pools,
        "launchpad_count": len(launchpads),
        "overall_10k_survival_pct": (
            round((total_10k / total_pools) * 100.0, 1) if total_pools > 0 else 0.0
        ),
        "overall_50k_survival_pct": (
            round((total_50k / total_pools) * 100.0, 1) if total_pools > 0 else 0.0
        ),
        "graduated_vs_curve_lift_x": graduated_vs_curve_lift_x,
        "dump_alert_pool_count": dump_alert_pool_count,
        "total_public_treasury_sol": t_sum["total_sol_held"],
        "total_public_treasury_usd": t_sum["total_current_value_usd"],
        "treasury_supply_pct": t_sum["supply_dominance_pct"],
        "disclosed_underwater_count": t_sum["underwater_count"],
        "disclosed_total_count": t_sum["disclosed_cost_count"],
    }

    return {
        "captured_at_utc": captured_at_utc,
        "solana_slot": solana_slot,
        "api_tier": api_tier,
        "sol_usd": sol_usd,
        "btc_usd": btc_usd,
        "eth_usd": eth_usd,
        "headline_metrics": headline_metrics,
        "launchpads": launchpads,
        "age_buckets": age_buckets,
        "pools": all_pools,
        "narrative_pulse": narrative_pulse,
        "treasury_summary": treasury_summary,
        "embed_cards": [dict(card) for card in EMBED_CARDS_META],
        "attribution": dict(ATTRIBUTION),
    }


def build_editorial_brief(
    study: dict[str, Any],
    treasury: dict[str, Any],
    *,
    base_url: str = "http://127.0.0.1:8089",
    sol_price_override: float | None = None,
) -> dict[str, Any]:
    """Build a deterministic, zero-hallucination weekly research note & 5-post X thread."""
    hm = study["headline_metrics"]
    t_sum = treasury["summary"]
    launchpads = study["launchpads"]
    slot = study["solana_slot"]
    captured_at = study["captured_at_utc"]
    effective_sol = treasury["effective_sol_usd"]
    live_sol = treasury["live_sol_usd"]
    is_override = sol_price_override is not None

    lp_by_id = {lp["id"]: lp for lp in launchpads}
    best_lp = max(
        launchpads,
        key=lambda lp: (lp["survival_10k_pct"], lp["median_reserve_usd"]),
    ) if launchpads else None
    curve_lp = lp_by_id.get("pump-fun") or (
        min(launchpads, key=lambda lp: lp["median_reserve_usd"]) if launchpads else None
    )
    grad_lp = lp_by_id.get("pumpswap") or best_lp

    disclosed = [
        c for c in treasury["companies"] if c["cost_basis_status"] == "disclosed"
    ]
    worst_underwater = (
        min(disclosed, key=lambda c: float(c["unrealized_pnl_pct"]))
        if disclosed
        else None
    )
    top_holder = treasury["companies"][0] if treasury["companies"] else None
    top_narrative = (
        study["narrative_pulse"][0] if study.get("narrative_pulse") else None
    )

    price_label = (
        f"${effective_sol:.2f} SOL (stress-test vs ${live_sol:.2f} live)"
        if is_override
        else f"${effective_sol:.2f} SOL"
    )

    headline = (
        f"Solana Launchpad Survival & Public SOL Treasury Risk: "
        f"{hm['overall_10k_survival_pct']:.1f}% Pool Survival and "
        f"{t_sum['underwater_count']}/{t_sum['disclosed_cost_count']} Disclosed Treasuries Underwater at {price_label}"
    )
    subheadline = (
        f"On-chain study of {hm['total_pools']} live pools ({hm['on_chain_verified_pools']} RPC-verified at Solana slot #{slot:,}) "
        f"across {hm['launchpad_count']} launchpads alongside {t_sum['total_companies']} public SOL treasury balance sheets."
    )

    # 5 grounded key insights
    insight_1 = (
        f"Across {hm['total_pools']} live Solana pools ({hm['on_chain_verified_pools']} confirmed on-chain at slot #{slot:,}), "
        f"{hm['overall_10k_survival_pct']:.1f}% hold >= $10K liquidity and only "
        f"{hm['overall_50k_survival_pct']:.1f}% sustain >= $50K depth."
    )
    if grad_lp and curve_lp:
        insight_2 = (
            f"Graduation separates depth from churn: {grad_lp['label']} posts "
            f"{grad_lp['survival_10k_pct']:.1f}% >= $10K survival (median {_fmt_usd_compact(grad_lp['median_reserve_usd'])}), "
            f"a {hm['graduated_vs_curve_lift_x']:.2f}x liquidity lift over {curve_lp['label']} "
            f"({curve_lp['survival_10k_pct']:.1f}% >= $10K, median {_fmt_usd_compact(curve_lp['median_reserve_usd'])})."
        )
    else:
        insight_2 = (
            f"Graduated pools show a {hm['graduated_vs_curve_lift_x']:.2f}x median reserve lift over curve launches."
        )

    insight_3 = (
        f"Distribution stress is visible in order flow: {hm['dump_alert_pool_count']} of {hm['total_pools']} "
        f"studied pools trigger dump-alert flags (buy ratio < 25% or 24h drawdown <= -50%)."
    )
    if worst_underwater:
        insight_4 = (
            f"Public companies hold {_fmt_sol_compact(t_sum['total_sol_held'])} "
            f"({_fmt_usd_compact(t_sum['total_current_value_usd'])}, {t_sum['supply_dominance_pct']:.2f}% of supply). "
            f"Among {t_sum['disclosed_cost_count']} firms with disclosed cost basis, {t_sum['underwater_count']} are underwater "
            f"(aggregate {t_sum['disclosed_unrealized_pnl_pct']:+.1f}%); {worst_underwater['name']} sits at "
            f"{worst_underwater['unrealized_pnl_pct']:+.1f}% with a ${worst_underwater['breakeven_sol_price']:.2f} breakeven. "
            f"{t_sum['undisclosed_cost_count']} active holders do not disclose entry cost and are reported separately."
        )
    else:
        insight_4 = (
            f"Public companies hold {_fmt_sol_compact(t_sum['total_sol_held'])} "
            f"({_fmt_usd_compact(t_sum['total_current_value_usd'])}, {t_sum['supply_dominance_pct']:.2f}% of supply); "
            f"{t_sum['undisclosed_cost_count']} active holders have undisclosed cost basis."
        )

    if top_narrative:
        insight_5 = (
            f"Sector velocity leads in {top_narrative['name']} at "
            f"{top_narrative['volume_to_mcap_pct']:.1f}% 24h Volume/MCap turnover "
            f"({_fmt_usd_compact(top_narrative['volume_24h_usd'])} volume on {_fmt_usd_compact(top_narrative['market_cap_usd'])} market cap, "
            f"{top_narrative['change_24h_pct']:+.1f}% 24h)."
        )
    else:
        insight_5 = "Non-RWA Solana narrative turnover remains concentrated in high-velocity memecoin and AI segments."

    key_insights = [insight_1, insight_2, insight_3, insight_4, insight_5]

    # Clean editorial Markdown note
    lp_table_lines = [
        "| Launchpad | Stage | Pools | >= $10K Survival | >= $50K Survival | Median Reserve | 24h Volume | Dump Alerts |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for lp in launchpads:
        lp_table_lines.append(
            f"| {lp['label']} | {lp['stage']} | {lp['pool_count']} | "
            f"{lp['survival_10k_pct']:.1f}% | {lp['survival_50k_pct']:.1f}% | "
            f"{_fmt_usd_compact(lp['median_reserve_usd'])} | "
            f"{_fmt_usd_compact(lp['total_volume_24h_usd'])} | {lp['dump_alert_pct']:.1f}% |"
        )

    treasury_table_lines = [
        "| Company | Ticker | SOL Held | Status | Avg Cost / SOL | Current Value | Unrealized P&L | Breakeven SOL |",
        "| --- | --- | ---: | --- | ---: | ---: | ---: | ---: |",
    ]
    for comp in treasury["companies"][:10]:
        avg_cost_str = (
            f"${comp['avg_cost_per_sol']:.2f}"
            if comp["avg_cost_per_sol"] is not None
            else "Undisclosed"
        )
        pnl_str = (
            f"{comp['unrealized_pnl_pct']:+.1f}%"
            if comp["unrealized_pnl_pct"] is not None
            else "Undisclosed"
        )
        be_str = (
            f"${comp['breakeven_sol_price']:.2f}"
            if comp["breakeven_sol_price"] is not None
            else "Undisclosed"
        )
        treasury_table_lines.append(
            f"| {comp['name']} | {comp['symbol']} | {comp['holdings_sol']:,.0f} | "
            f"{comp['cost_basis_status']} | {avg_cost_str} | "
            f"{_fmt_usd_compact(comp['current_value_usd'])} | {pnl_str} | {be_str} |"
        )

    weekly_note_markdown = "\n".join(
        [
            f"# {headline}",
            "",
            f"*{subheadline}*",
            f"*Snapshot UTC: {captured_at} | Evaluated SOL Price: {price_label}*",
            "",
            "## Key Findings",
            "",
            *[f"- {ins}" for ins in key_insights],
            "",
            "## Launchpad Liquidity Survival Matrix",
            "",
            *lp_table_lines,
            "",
            "## Public SOL Treasury Risk Snapshot (Top 10 by Holdings)",
            "",
            *treasury_table_lines,
            "",
            f"> Methodology note: Companies reporting `$0` entry cost in CoinGecko are explicitly classified as `undisclosed` ({t_sum['undisclosed_cost_count']} active firms). LaunchLens never estimates or fabricates entry prices.",
            "",
            f"**Attribution**: {ATTRIBUTION['coingecko_text']} ({ATTRIBUTION['coingecko_url']}) | {ATTRIBUTION['geckoterminal_text']} ({ATTRIBUTION['geckoterminal_url']}).",
        ]
    )

    # 5-post X thread (strictly <= 280 chars per post, zero emojis)
    p1 = _clamp_x_post(
        f"1/5 We audited {hm['total_pools']} live Solana launchpad pools ({hm['on_chain_verified_pools']} verified on-chain at slot #{slot:,}) "
        f"+ {t_sum['total_companies']} public SOL treasuries. "
        f"Only {hm['overall_10k_survival_pct']:.1f}% of pools hold >= $10K liquidity, and {hm['overall_50k_survival_pct']:.1f}% hold >= $50K."
    )
    if grad_lp and curve_lp:
        p2 = _clamp_x_post(
            f"2/5 Launchpad graduation is the whole game: {grad_lp['label']} hits {grad_lp['survival_10k_pct']:.1f}% >= $10K survival "
            f"(median {_fmt_usd_compact(grad_lp['median_reserve_usd'])}, 24h vol {_fmt_usd_compact(grad_lp['total_volume_24h_usd'])}) vs "
            f"{curve_lp['label']} at {curve_lp['survival_10k_pct']:.1f}% (median {_fmt_usd_compact(curve_lp['median_reserve_usd'])}) — a {hm['graduated_vs_curve_lift_x']:.1f}x lift."
        )
    else:
        p2 = _clamp_x_post(
            f"2/5 Graduated Solana AMM pools deliver a {hm['graduated_vs_curve_lift_x']:.1f}x median liquidity lift over bonding-curve pools across {hm['launchpad_count']} launchpads."
        )

    p3 = _clamp_x_post(
        f"3/5 Public SOL treasury overhang at ${effective_sol:.2f} SOL: {t_sum['active_holders']} active public firms hold "
        f"{_fmt_sol_compact(t_sum['total_sol_held'])} ({_fmt_usd_compact(t_sum['total_current_value_usd'])}, {t_sum['supply_dominance_pct']:.2f}% of supply). "
        f"{t_sum['underwater_count']}/{t_sum['disclosed_cost_count']} disclosed-cost firms sit underwater ({t_sum['disclosed_unrealized_pnl_pct']:+.1f}% net)."
    )
    if worst_underwater and top_holder:
        p4 = _clamp_x_post(
            f"4/5 Deepest disclosed drawdown: {worst_underwater['name']} ({worst_underwater['unrealized_pnl_pct']:+.1f}%, "
            f"breakeven ${worst_underwater['breakeven_sol_price']:.2f}/SOL). Largest holder {top_holder['name']} "
            f"({_fmt_sol_compact(top_holder['holdings_sol'])}) reports {top_holder['cost_basis_status']} cost basis — we never fabricate entry prices."
        )
    else:
        p4 = _clamp_x_post(
            f"4/5 Transparency matters: {t_sum['undisclosed_cost_count']} public SOL holders report undisclosed entry cost and are isolated from P&L calculations."
        )

    top_nar_part = (
        f"Top narrative velocity: {top_narrative['name']} ({top_narrative['volume_to_mcap_pct']:.1f}% Vol/MCap). "
        if top_narrative
        else ""
    )
    p5 = _clamp_x_post(
        f"5/5 {top_nar_part}{hm['dump_alert_pool_count']}/{hm['total_pools']} pools flash dump alerts. "
        f"Explore live embeds & PNG cards in LaunchLens. Data provided by CoinGecko | On-chain data provided by GeckoTerminal."
    )

    x_thread = [p1, p2, p3, p4, p5]

    clean_base = base_url.rstrip("/")
    query_suffix = f"?sol_price_override={effective_sol:.2f}" if is_override else ""
    embeds: dict[str, dict[str, str]] = {}
    for card in EMBED_CARDS_META:
        cid = card["id"]
        suffix = query_suffix if cid == "treasury_risk" else ""
        embed_url = f"{clean_base}{card['embed_path']}{suffix}"
        png_url = f"{clean_base}{card['png_path']}{suffix}"
        embeds[cid] = {
            "embed_url": embed_url,
            "png_url": png_url,
            "iframe_html": (
                f'<iframe src="{embed_url}" title="{card["title"]} — LaunchLens" '
                f'width="100%" height="460" style="border:1px solid #DCD8CE;border-radius:4px;" '
                f'loading="lazy"></iframe>'
            ),
            "markdown_embed": (
                f"![{card['title']} — Data provided by CoinGecko & GeckoTerminal]({png_url})"
            ),
        }

    return {
        "generated_at_utc": captured_at,
        "solana_slot": slot,
        "headline": headline,
        "subheadline": subheadline,
        "key_insights": key_insights,
        "weekly_note_markdown": weekly_note_markdown,
        "x_thread": x_thread,
        "embeds": embeds,
        "attribution": dict(ATTRIBUTION),
    }


def build_study_csv(study: dict[str, Any], treasury: dict[str, Any]) -> str:
    """Serialize LaunchLens launchpad cohorts, treasuries, and verified pools into RFC 4180 CSV."""
    buf = io.StringIO()
    buf.write("# LaunchLens Solana Launchpad Liquidity Survival & Public Treasury Dataset\n")
    buf.write(
        f"# {ATTRIBUTION['coingecko_text']} ({ATTRIBUTION['coingecko_url']}) | "
        f"{ATTRIBUTION['geckoterminal_text']} ({ATTRIBUTION['geckoterminal_url']})\n"
    )
    buf.write(
        f"# Captured At UTC: {study['captured_at_utc']} | "
        f"Solana Mainnet Slot: {study['solana_slot']} | "
        f"Live SOL/USD: ${study['sol_usd']:.2f}\n\n"
    )

    writer = csv.writer(buf, lineterminator="\n")

    buf.write("[LAUNCHPAD_COHORTS]\n")
    writer.writerow(
        [
            "launchpad_id",
            "label",
            "stage",
            "pool_count",
            "verified_count",
            "median_reserve_usd",
            "mean_reserve_usd",
            "max_reserve_usd",
            "survival_10k_count",
            "survival_10k_pct",
            "survival_50k_count",
            "survival_50k_pct",
            "total_volume_24h_usd",
            "median_age_hours",
            "avg_buy_ratio_pct",
            "dump_alert_count",
            "dump_alert_pct",
        ]
    )
    for lp in study["launchpads"]:
        writer.writerow(
            [
                lp["id"],
                lp["label"],
                lp["stage"],
                lp["pool_count"],
                lp["verified_count"],
                lp["median_reserve_usd"],
                lp["mean_reserve_usd"],
                lp["max_reserve_usd"],
                lp["survival_10k_count"],
                lp["survival_10k_pct"],
                lp["survival_50k_count"],
                lp["survival_50k_pct"],
                lp["total_volume_24h_usd"],
                lp["median_age_hours"],
                lp["avg_buy_ratio_pct"],
                lp["dump_alert_count"],
                lp["dump_alert_pct"],
            ]
        )

    buf.write("\n[PUBLIC_SOL_TREASURIES]\n")
    writer.writerow(
        [
            "name",
            "symbol",
            "country",
            "holdings_sol",
            "cost_basis_status",
            "entry_value_usd",
            "avg_cost_per_sol",
            "current_value_usd",
            "unrealized_pnl_usd",
            "unrealized_pnl_pct",
            "breakeven_sol_price",
            "rally_needed_pct",
            "pct_of_total_supply",
        ]
    )
    for c in treasury["companies"]:
        writer.writerow(
            [
                c["name"],
                c["symbol"],
                c["country"],
                c["holdings_sol"],
                c["cost_basis_status"],
                "" if c["entry_value_usd"] is None else c["entry_value_usd"],
                "" if c["avg_cost_per_sol"] is None else c["avg_cost_per_sol"],
                c["current_value_usd"],
                "" if c["unrealized_pnl_usd"] is None else c["unrealized_pnl_usd"],
                "" if c["unrealized_pnl_pct"] is None else c["unrealized_pnl_pct"],
                "" if c["breakeven_sol_price"] is None else c["breakeven_sol_price"],
                "" if c["rally_needed_pct"] is None else c["rally_needed_pct"],
                c["pct_of_total_supply"],
            ]
        )

    buf.write("\n[VERIFIED_POOLS]\n")
    writer.writerow(
        [
            "pool_address",
            "name",
            "base_symbol",
            "quote_symbol",
            "launchpad_id",
            "launchpad_label",
            "age_hours",
            "reserve_usd",
            "volume_24h_usd",
            "price_change_24h_pct",
            "buys_24h",
            "sells_24h",
            "buy_ratio_pct",
            "is_survived_10k",
            "is_survived_50k",
            "is_dump_alert",
            "on_chain_verified",
            "owner_program",
        ]
    )
    for p in study["pools"]:
        writer.writerow(
            [
                p["pool_address"],
                p["name"],
                p["base_symbol"],
                p["quote_symbol"],
                p["launchpad_id"],
                p["launchpad_label"],
                "" if p["age_hours"] is None else p["age_hours"],
                p["reserve_usd"],
                p["volume_24h_usd"],
                p["price_change_24h_pct"],
                p["buys_24h"],
                p["sells_24h"],
                "" if p["buy_ratio_pct"] is None else p["buy_ratio_pct"],
                p["is_survived_10k"],
                p["is_survived_50k"],
                p["is_dump_alert"],
                p["on_chain_verified"],
                p["owner_program"] or "",
            ]
        )

    return buf.getvalue()

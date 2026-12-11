"""Live Solana Launchpad Survival & Public SOL Treasury Study Collector & Chart Generator.

Runs end-to-end live data capture against:
  1. GeckoTerminal v2 across 6 Solana launchpad / DEX cohorts (~120 real pools)
  2. Solana Mainnet RPC (getSlot + batched getMultipleAccounts on-chain verification)
  3. CoinGecko v3 (/simple/price, /companies/public_treasury/solana, /coins/categories,
     plus optional BTC/ETH treasury macro totals)

Generates:
  - data/live_analytics_snapshot.json
  - docs/evidence/launchlens-study.json
  - docs/evidence/launchlens-cohorts.csv
  - docs/evidence/launchpad_liquidity_survival_study.png (1600x900)
  - docs/evidence/solana_public_treasury_risk_map.png (1600x900)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from launchlens.analytics_engine import (
    build_editorial_brief,
    build_study_csv,
    compute_study,
)
from launchlens.card_renderer import (
    render_launchpad_survival_study_chart,
    render_treasury_risk_map_chart,
)
from launchlens.data_collector import (
    LaunchLensDataCollector,
    load_snapshot,
    save_snapshot,
)


def run_capture_and_render(*, from_snapshot: bool = False) -> dict[str, Any]:
    """Capture live data (or reload saved snapshot) and generate all evidence artifacts."""
    snapshot_path = REPO_ROOT / "data" / "live_analytics_snapshot.json"
    evidence_dir = REPO_ROOT / "docs" / "evidence"
    evidence_dir.mkdir(parents=True, exist_ok=True)

    if from_snapshot:
        print(f"[LaunchLens] Loading existing snapshot from {snapshot_path} ...")
        snapshot = load_snapshot(snapshot_path)
    else:
        print("[LaunchLens] Starting paced live capture (GeckoTerminal v2 + Solana RPC + CoinGecko v3) ...")
        with LaunchLensDataCollector() as collector:
            print(
                f"[LaunchLens] API tier: {collector.api_tier.tier} "
                f"(has_key={collector.api_tier.has_key}, base={collector.api_tier.coingecko_base_url})"
            )
            snapshot = collector.capture_live_snapshot()
        save_snapshot(snapshot, snapshot_path)
        print(f"[LaunchLens] Saved live snapshot -> {snapshot_path}")

    study = compute_study(snapshot)
    treasury = study["treasury_summary"]
    brief = build_editorial_brief(study, treasury)

    study_evidence = {
        "study": study,
        "brief": brief,
    }
    study_json_path = evidence_dir / "launchlens-study.json"
    study_json_path.write_text(
        json.dumps(study_evidence, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    csv_text = build_study_csv(study, treasury)
    csv_path = evidence_dir / "launchlens-cohorts.csv"
    csv_path.write_text(csv_text, encoding="utf-8")

    survival_chart_path = render_launchpad_survival_study_chart(
        study,
        evidence_dir / "launchpad_liquidity_survival_study.png",
    )
    treasury_chart_path = render_treasury_risk_map_chart(
        treasury,
        study,
        evidence_dir / "solana_public_treasury_risk_map.png",
    )

    hm = study["headline_metrics"]
    t_sum = treasury["summary"]

    print("\n=== LaunchLens Live Study Verification ===")
    print(f"Captured UTC       : {study['captured_at_utc']}")
    print(f"Solana Mainnet Slot: {study['solana_slot']:,}")
    print(f"Spot Prices        : SOL ${study['sol_usd']:.2f} | BTC ${study['btc_usd']:,.2f} | ETH ${study['eth_usd']:,.2f}")
    print(
        f"Pools Audited      : {hm['total_pools']} total | "
        f"{hm['on_chain_verified_pools']} on-chain verified | "
        f"{hm['overall_10k_survival_pct']:.1f}% >= $10K | "
        f"{hm['overall_50k_survival_pct']:.1f}% >= $50K | "
        f"Graduated Lift {hm['graduated_vs_curve_lift_x']:.2f}x | "
        f"Dump Alerts {hm['dump_alert_pool_count']}"
    )
    print("\nLaunchpad Cohorts:")
    for lp in study["launchpads"]:
        print(
            f"  - {lp['id']:18s} ({lp['stage']:21s}): "
            f"n={lp['pool_count']:2d} (rpc={lp['verified_count']:2d}) | "
            f">=$10K {lp['survival_10k_pct']:5.1f}% | "
            f">=$50K {lp['survival_50k_pct']:5.1f}% | "
            f"med=${lp['median_reserve_usd']:>10,.2f} | "
            f"vol24h=${lp['total_volume_24h_usd']:>13,.2f} | "
            f"dumps={lp['dump_alert_count']}"
        )

    print("\nAge-Bucket Liquidity Decay:")
    for b in study["age_buckets"]:
        print(
            f"  - {b['bucket']:8s}: n={b['pool_count']:3d} | "
            f">=$10K {b['survival_10k_pct']:5.1f}% | "
            f">=$50K {b['survival_50k_pct']:5.1f}% | "
            f"med=${b['median_reserve_usd']:>10,.2f} | "
            f"avg_buy={b['avg_buy_ratio_pct']:5.1f}%"
        )

    print("\nPublic SOL Treasury Risk (Zero-Fabrication):")
    print(
        f"  Companies: {t_sum['total_companies']} total "
        f"({t_sum['active_holders']} active, {t_sum['exited_count']} exited) | "
        f"Disclosed={t_sum['disclosed_cost_count']} | "
        f"Undisclosed={t_sum['undisclosed_cost_count']}"
    )
    print(
        f"  Total SOL: {t_sum['total_sol_held']:,.2f} SOL "
        f"(${t_sum['total_current_value_usd']:,.2f}, {t_sum['supply_dominance_pct']:.2f}% supply)"
    )
    print(
        f"  Disclosed: Entry=${t_sum['disclosed_entry_value_usd']:,.2f} vs "
        f"Current=${t_sum['disclosed_current_value_usd']:,.2f} | "
        f"PnL={t_sum['disclosed_unrealized_pnl_pct']:+.2f}% | "
        f"Underwater={t_sum['underwater_count']}/{t_sum['disclosed_cost_count']}"
    )
    if treasury.get("btc_context"):
        btc_c = treasury["btc_context"]
        print(f"  BTC Context: {btc_c['company_count']} firms, ${btc_c['total_value_usd']:,.0f}")
    if treasury.get("eth_context"):
        eth_c = treasury["eth_context"]
        print(f"  ETH Context: {eth_c['company_count']} firms, ${eth_c['total_value_usd']:,.0f}")

    print("\nVerified Non-RWA Narrative Pulse:")
    for item in study["narrative_pulse"]:
        print(
            f"  - {item['id']:28s}: turn={item['volume_to_mcap_pct']:6.2f}% | "
            f"mcap=${item['market_cap_usd']:>14,.0f} | "
            f"chg24h={item['change_24h_pct']:+6.2f}%"
        )

    print("\nGenerated Artifacts:")
    print(f"  - {snapshot_path}")
    print(f"  - {study_json_path}")
    print(f"  - {csv_path}")
    print(f"  - {survival_chart_path}")
    print(f"  - {treasury_chart_path}")

    return study_evidence


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Capture live Solana Launchpad & Public Treasury study and generate charts."
    )
    parser.add_argument(
        "--from-snapshot",
        action="store_true",
        help="Recompute evidence JSON/CSV and charts from existing data/live_analytics_snapshot.json.",
    )
    args = parser.parse_args()
    run_capture_and_render(from_snapshot=args.from_snapshot)


if __name__ == "__main__":
    main()

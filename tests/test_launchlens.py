"""Deterministic offline test suite for LaunchLens (>= 24 tests)."""

from __future__ import annotations

import json
import struct
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from launchlens import ATTRIBUTION
from launchlens.analytics_engine import (
    build_editorial_brief,
    build_study_csv,
    compute_study,
    compute_treasury_stress,
)
from launchlens.api import create_app
from launchlens.card_renderer import (
    CARD_CACHE_MAX_ENTRIES,
    clear_card_cache,
    get_card_cache_size,
    render_launchpad_survival_study_chart,
    render_social_card_png,
    render_treasury_risk_map_chart,
)
from launchlens.data_collector import (
    USER_AGENT,
    LaunchLensDataCollector,
    normalize_geckoterminal_pool,
    request_json_with_retry,
    resolve_api_tier,
)

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def _png_dimensions(png_bytes: bytes) -> tuple[int, int]:
    assert png_bytes[:8] == PNG_MAGIC
    width, height = struct.unpack(">II", png_bytes[16:24])
    return width, height


def _make_pool(
    idx: int,
    cohort_id: str,
    cohort_label: str,
    *,
    created_at: str,
    reserve_usd: float,
    volume_24h_usd: float,
    price_change_24h_pct: float,
    buys_24h: int,
    sells_24h: int,
    verified: bool = True,
    owner_program: str | None = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P",
) -> dict[str, Any]:
    return {
        "pool_address": f"PoolAddr{cohort_id}{idx:03d}111111111111111111111111111",
        "name": f"TOK{idx} / SOL",
        "base_symbol": f"TOK{idx}",
        "quote_symbol": "SOL",
        "launchpad_id": cohort_id,
        "launchpad_label": cohort_label,
        "dex_id": cohort_id,
        "base_token_address": f"Base{idx}",
        "quote_token_address": "So11111111111111111111111111111111111111112",
        "pool_created_at": created_at,
        "reserve_usd": reserve_usd,
        "fdv_usd": reserve_usd * 4.0,
        "volume_24h_usd": volume_24h_usd,
        "price_change_24h_pct": price_change_24h_pct,
        "buys_24h": buys_24h,
        "sells_24h": sells_24h,
        "buyers_24h": buys_24h,
        "sellers_24h": sells_24h,
        "on_chain_verified": verified,
        "owner_program": owner_program if verified else None,
    }


def _fixture_snapshot() -> dict[str, Any]:
    """Build a realistic offline snapshot anchored at 2026-12-04T12:00:00Z."""
    cohorts = [
        {
            "id": "new_pools",
            "label": "Solana New Pools",
            "stage": "Fresh Launches",
            "endpoint": "/networks/solana/new_pools?page=1",
            "pools": [
                _make_pool(
                    1,
                    "new_pools",
                    "Solana New Pools",
                    created_at="2026-12-04T11:30:00Z",  # 0.5h -> < 1h
                    reserve_usd=4_200.0,
                    volume_24h_usd=18_000.0,
                    price_change_24h_pct=-62.0,  # dump alert via price drop
                    buys_24h=60,
                    sells_24h=40,
                ),
                _make_pool(
                    2,
                    "new_pools",
                    "Solana New Pools",
                    created_at="2026-12-04T09:00:00Z",  # 3h -> 1h - 6h
                    reserve_usd=12_500.0,
                    volume_24h_usd=55_000.0,
                    price_change_24h_pct=15.0,
                    buys_24h=80,
                    sells_24h=20,
                ),
            ],
        },
        {
            "id": "pump-fun",
            "label": "Pump.fun",
            "stage": "Bonding Curve",
            "endpoint": "/networks/solana/dexes/pump-fun/pools?page=1",
            "pools": [
                _make_pool(
                    3,
                    "pump-fun",
                    "Pump.fun",
                    created_at="2026-12-04T11:45:00Z",  # < 1h
                    reserve_usd=3_000.0,
                    volume_24h_usd=9_500.0,
                    price_change_24h_pct=8.0,
                    buys_24h=15,
                    sells_24h=85,  # 15% buy ratio -> dump alert
                ),
                _make_pool(
                    4,
                    "pump-fun",
                    "Pump.fun",
                    created_at="2026-12-04T02:00:00Z",  # 10h -> 6h - 24h
                    reserve_usd=5_000.0,
                    volume_24h_usd=12_000.0,
                    price_change_24h_pct=-10.0,
                    buys_24h=0,
                    sells_24h=0,  # 0 txns -> buy_ratio None, NOT dump alert
                ),
            ],
        },
        {
            "id": "pumpswap",
            "label": "PumpSwap",
            "stage": "Graduated AMM",
            "endpoint": "/networks/solana/dexes/pumpswap/pools?page=1",
            "pools": [
                _make_pool(
                    5,
                    "pumpswap",
                    "PumpSwap",
                    created_at="2026-12-01T12:00:00Z",  # 72h -> 1d - 7d
                    reserve_usd=64_000.0,
                    volume_24h_usd=420_000.0,
                    price_change_24h_pct=24.0,
                    buys_24h=700,
                    sells_24h=300,
                ),
                _make_pool(
                    6,
                    "pumpswap",
                    "PumpSwap",
                    created_at="2026-11-20T12:00:00Z",  # 14d -> > 7d
                    reserve_usd=32_000.0,
                    volume_24h_usd=190_000.0,
                    price_change_24h_pct=5.0,
                    buys_24h=220,
                    sells_24h=180,
                ),
            ],
        },
        {
            "id": "raydium-launchlab",
            "label": "Raydium LaunchLab",
            "stage": "Launchpad Curve",
            "endpoint": "/networks/solana/dexes/raydium-launchlab/pools?page=1",
            "pools": [
                _make_pool(
                    7,
                    "raydium-launchlab",
                    "Raydium LaunchLab",
                    created_at="2026-12-04T08:00:00Z",  # 4h -> 1h - 6h
                    reserve_usd=14_000.0,
                    volume_24h_usd=45_000.0,
                    price_change_24h_pct=11.0,
                    buys_24h=90,
                    sells_24h=60,
                    verified=False,
                ),
            ],
        },
        {
            "id": "meteora-dbc",
            "label": "Meteora DBC",
            "stage": "Dynamic Bonding Curve",
            "endpoint": "/networks/solana/dexes/meteora-dbc/pools?page=1",
            "pools": [
                _make_pool(
                    8,
                    "meteora-dbc",
                    "Meteora DBC",
                    created_at="2026-12-03T18:00:00Z",  # 18h -> 6h - 24h
                    reserve_usd=52_000.0,
                    volume_24h_usd=110_000.0,
                    price_change_24h_pct=-4.0,
                    buys_24h=110,
                    sells_24h=90,
                ),
            ],
        },
        {
            "id": "letsbonk-fun",
            "label": "LetsBonk.fun",
            "stage": "Community Launchpad",
            "endpoint": "/networks/solana/dexes/letsbonk-fun/pools?page=1",
            "pools": [
                _make_pool(
                    9,
                    "letsbonk-fun",
                    "LetsBonk.fun",
                    created_at="2026-12-02T12:00:00Z",  # 48h -> 1d - 7d
                    reserve_usd=8_000.0,
                    volume_24h_usd=21_000.0,
                    price_change_24h_pct=-12.0,
                    buys_24h=45,
                    sells_24h=55,
                ),
            ],
        },
    ]

    return {
        "schema_version": "1.0.0",
        "captured_at_utc": "2026-12-04T12:00:00Z",
        "solana_slot": 389_420_111,
        "api_tier": {
            "tier": "public_zero_key",
            "coingecko_base_url": "https://api.coingecko.com/api/v3",
            "has_key": False,
        },
        "prices": {
            "solana": {"usd": 68.0, "usd_24h_change": -2.4, "usd_24h_vol": 2_100_000_000.0},
            "bitcoin": {"usd": 74_500.0, "usd_24h_change": 1.1, "usd_24h_vol": 28_000_000_000.0},
            "ethereum": {"usd": 2_450.0, "usd_24h_change": 0.6, "usd_24h_vol": 14_000_000_000.0},
        },
        "cohorts": cohorts,
        "public_treasury_solana": {
            "total_holdings": 13_000_000.0,
            "total_value_usd": 884_000_000.0,
            "market_cap_dominance": 2.19,
            "companies": [
                {
                    "name": "Forward Industries",
                    "symbol": "FWDI.US",
                    "country": "US",
                    "total_holdings": 8_000_000.0,
                    "total_entry_value_usd": 0.0,  # UNDISCLOSED!
                    "total_current_value_usd": 544_000_000.0,
                    "percentage_of_total_supply": 1.35,
                },
                {
                    "name": "Solana Company",
                    "symbol": "HSDT.US",
                    "country": "US",
                    "total_holdings": 2_000_000.0,
                    "total_entry_value_usd": 440_000_000.0,  # $220 / SOL breakeven
                    "total_current_value_usd": 136_000_000.0,
                    "percentage_of_total_supply": 0.34,
                },
                {
                    "name": "Upexi",
                    "symbol": "UPXI.US",
                    "country": "US",
                    "total_holdings": 2_000_000.0,
                    "total_entry_value_usd": 300_000_000.0,  # $150 / SOL breakeven
                    "total_current_value_usd": 136_000_000.0,
                    "percentage_of_total_supply": 0.34,
                },
                {
                    "name": "Early <Corp>",
                    "symbol": "EARLY.CA",
                    "country": "CA",
                    "total_holdings": 1_000_000.0,
                    "total_entry_value_usd": 50_000_000.0,  # $50 / SOL breakeven -> above water at $68!
                    "total_current_value_usd": 68_000_000.0,
                    "percentage_of_total_supply": 0.16,
                },
                {
                    "name": "Exited Holdings Inc.",
                    "symbol": "EXIT.US",
                    "country": "US",
                    "total_holdings": 0.0,  # EXITED!
                    "total_entry_value_usd": 0.0,
                    "total_current_value_usd": 0.0,
                    "percentage_of_total_supply": 0.0,
                },
            ],
        },
        "public_treasury_context": {
            "bitcoin": {
                "company_count": 181,
                "total_holdings": 900_000.0,
                "total_value_usd": 67_050_000_000.0,
                "market_cap_dominance": 4.5,
            },
            "ethereum": {
                "company_count": 35,
                "total_holdings": 5_200_000.0,
                "total_value_usd": 12_740_000_000.0,
                "market_cap_dominance": 4.3,
            },
        },
        "narrative_categories": [
            {
                "id": "solana-meme-coins",
                "name": "Solana Meme",
                "market_cap_usd": 5_000_000_000.0,
                "volume_24h_usd": 1_500_000_000.0,  # 30% turnover
                "change_24h_pct": 4.2,
            },
            {
                "id": "pump-fun",
                "name": "Pump.fun Ecosystem",
                "market_cap_usd": 1_000_000_000.0,
                "volume_24h_usd": 550_000_000.0,  # 55% turnover
                "change_24h_pct": -3.1,
            },
            {
                "id": "ai-agents",
                "name": "AI Agents",
                "market_cap_usd": 2_000_000_000.0,
                "volume_24h_usd": 300_000_000.0,  # 15% turnover
                "change_24h_pct": 6.8,
            },
            {
                "id": "depin",
                "name": "DePIN",
                "market_cap_usd": 8_000_000_000.0,
                "volume_24h_usd": 640_000_000.0,  # 8% turnover
                "change_24h_pct": 1.2,
            },
            # Must be defensively filtered out by compute_study!
            {
                "id": "real-world-assets-rwa",
                "name": "Real World Assets",
                "market_cap_usd": 30_000_000_000.0,
                "volume_24h_usd": 900_000_000.0,
                "change_24h_pct": 0.5,
            },
            {
                "id": "solana-ecosystem",
                "name": "Solana Ecosystem",
                "market_cap_usd": 0.0,
                "volume_24h_usd": 0.0,
                "change_24h_pct": 0.0,
            },
        ],
        "attribution": dict(ATTRIBUTION),
    }


@pytest.fixture()
def sample_snapshot() -> dict[str, Any]:
    return _fixture_snapshot()


@pytest.fixture()
def work_dir() -> Iterator[Path]:
    with tempfile.TemporaryDirectory(prefix="launchlens_test_") as td:
        yield Path(td)


@pytest.fixture()
def offline_client(work_dir: Path, sample_snapshot: dict[str, Any]) -> TestClient:
    snap_file = work_dir / "snapshot.json"
    snap_file.write_text(json.dumps(sample_snapshot), encoding="utf-8")

    web_dir = work_dir / "web"
    web_dir.mkdir()
    (web_dir / "index.html").write_text("<html><body>LaunchLens</body></html>", encoding="utf-8")
    (web_dir / "styles.css").write_text("body { background: #FAF9F5; }", encoding="utf-8")
    (web_dir / "app.js").write_text("console.log('LaunchLens');", encoding="utf-8")

    ev_dir = work_dir / "evidence"
    ev_dir.mkdir()
    (ev_dir / "launchlens-study.json").write_text('{"ok": true}', encoding="utf-8")
    (ev_dir / "notes.txt").write_text("disallowed extension", encoding="utf-8")

    app = create_app(
        snapshot_path=snap_file,
        web_dir=web_dir,
        evidence_dir=ev_dir,
    )
    return TestClient(app)


# ---------------------------------------------------------------------------
# 1-6. Collector, 3-Tier Secret Isolation, Retry-After & RPC Verification
# ---------------------------------------------------------------------------


def test_resolve_api_tier_pro_zero_leak() -> None:
    secret = "CG-SUPER-SECRET-PRO-KEY-999"
    info, headers = resolve_api_tier({"COINGECKO_PRO_API_KEY": secret})
    dumped = info.model_dump()
    assert set(dumped.keys()) == {"tier", "coingecko_base_url", "has_key"}
    assert dumped["tier"] == "pro"
    assert dumped["has_key"] is True
    assert "pro-api.coingecko.com" in dumped["coingecko_base_url"]
    assert secret not in json.dumps(dumped)
    assert secret not in repr(info)
    assert headers == {"x-cg-pro-api-key": secret}


def test_resolve_api_tier_demo_zero_leak() -> None:
    secret = "CG-DEMO-KEY-SECRET-123"
    info, headers = resolve_api_tier({"COINGECKO_DEMO_API_KEY": secret})
    dumped = info.model_dump()
    assert dumped["tier"] == "demo"
    assert dumped["has_key"] is True
    assert dumped["coingecko_base_url"] == "https://api.coingecko.com/api/v3"
    assert secret not in json.dumps(dumped)
    assert headers == {"x-cg-demo-api-key": secret}


def test_resolve_api_tier_public_zero_key() -> None:
    info, headers = resolve_api_tier({})
    assert info.tier == "public_zero_key"
    assert info.has_key is False
    assert info.coingecko_base_url == "https://api.coingecko.com/api/v3"
    assert headers == {}


def test_request_json_with_retry_429_retry_after() -> None:
    attempts = 0
    seen_ua: list[str] = []
    slept: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        seen_ua.append(request.headers.get("user-agent", ""))
        if attempts == 1:
            return httpx.Response(429, headers={"Retry-After": "7"})
        return httpx.Response(200, json={"ok": True})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        data = request_json_with_retry(
            client,
            "GET",
            "https://api.coingecko.com/api/v3/ping",
            sleep_fn=slept.append,
        )

    assert data == {"ok": True}
    assert attempts == 2
    assert slept == [7.0]
    assert all(ua == USER_AGENT for ua in seen_ua)
    assert all("Mozilla" not in ua for ua in seen_ua)


def test_solana_rpc_honest_user_agent_and_batching() -> None:
    rpc_calls: list[dict[str, Any]] = []
    user_agents: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        user_agents.append(request.headers.get("user-agent", ""))
        body = json.loads(request.content.decode("utf-8"))
        rpc_calls.append(body)
        if body["method"] == "getSlot":
            return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": 401_000_123})
        if body["method"] == "getMultipleAccounts":
            chunk = body["params"][0]
            cfg = body["params"][1]
            assert cfg["dataSlice"] == {"offset": 0, "length": 0}
            vals = [
                {"owner": "ProgramOwner1111", "lamports": 1_000_000} if i % 2 == 0 else None
                for i in range(len(chunk))
            ]
            return httpx.Response(200, json={"jsonrpc": "2.0", "id": 2, "result": {"value": vals}})
        return httpx.Response(404)

    addrs = [f"Addr{i:03d}" for i in range(55)]
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        collector = LaunchLensDataCollector(
            env={},
            client=client,
            sleep_fn=lambda _: None,
            geckoterminal_min_interval=0.0,
            coingecko_min_interval=0.0,
        )
        slot, verified = collector.verify_pools_on_solana_rpc(addrs)

    assert slot == 401_000_123
    assert len(rpc_calls) == 3  # 1 getSlot + 2 getMultipleAccounts (50 + 5)
    assert len(rpc_calls[1]["params"][0]) == 50
    assert len(rpc_calls[2]["params"][0]) == 5
    assert all(ua == "LaunchLens/1.0" for ua in user_agents)
    assert verified["Addr000"]["on_chain_verified"] is True
    assert verified["Addr000"]["owner_program"] == "ProgramOwner1111"
    assert verified["Addr001"]["on_chain_verified"] is False
    assert verified["Addr001"]["owner_program"] is None


def test_normalize_geckoterminal_pool() -> None:
    raw = {
        "id": "solana_PoolXYZ123",
        "attributes": {
            "address": "PoolXYZ123",
            "name": "BONK / SOL 0.25%",
            "pool_created_at": "2026-12-04T01:00:00Z",
            "reserve_in_usd": "41250.55",
            "fdv_usd": "210000.0",
            "volume_usd": {"h24": "95120.2"},
            "price_change_percentage": {"h24": "-55.4"},
            "transactions": {"h24": {"buys": 30, "sells": 70, "buyers": 20, "sellers": 40}},
        },
        "relationships": {
            "base_token": {"data": {"id": "solana_BaseMintAAA"}},
            "quote_token": {"data": {"id": "solana_QuoteMintBBB"}},
            "dex": {"data": {"id": "pumpswap"}},
        },
    }
    norm = normalize_geckoterminal_pool(raw, cohort_id="pumpswap", cohort_label="PumpSwap")
    assert norm is not None
    assert norm["pool_address"] == "PoolXYZ123"
    assert norm["base_symbol"] == "BONK"
    assert norm["quote_symbol"] == "SOL"
    assert norm["base_token_address"] == "BaseMintAAA"
    assert norm["reserve_usd"] == 41250.55
    assert norm["volume_24h_usd"] == 95120.2
    assert norm["buys_24h"] == 30
    assert norm["sells_24h"] == 70


def test_collector_fallback_sixth_cohort_when_sparse() -> None:
    def _gt_payload(prefix: str, count: int) -> dict[str, Any]:
        return {
            "data": [
                {
                    "id": f"solana_{prefix}{i}",
                    "attributes": {
                        "address": f"{prefix}{i}",
                        "name": f"T{i} / SOL",
                        "reserve_in_usd": "15000",
                        "volume_usd": {"h24": "5000"},
                        "price_change_percentage": {"h24": "2.0"},
                        "transactions": {"h24": {"buys": 10, "sells": 10}},
                    },
                }
                for i in range(count)
            ]
        }

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if "letsbonk-fun" in path:
            return httpx.Response(200, json=_gt_payload("LB", 2))
        if "bags-fm" in path:
            return httpx.Response(200, json=_gt_payload("BG", 8))
        return httpx.Response(200, json=_gt_payload("P", 6))

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        collector = LaunchLensDataCollector(
            env={},
            client=client,
            sleep_fn=lambda _: None,
            geckoterminal_min_interval=0.0,
        )
        cohorts = collector.fetch_all_launchpad_cohorts()

    assert len(cohorts) == 6
    assert cohorts[-1]["id"] == "bags-fm"
    assert len(cohorts[-1]["pools"]) == 8


# ---------------------------------------------------------------------------
# 7-15. Analytics Engine: Survival, Age Decay, Zero-Fabrication Treasury, Brief, CSV
# ---------------------------------------------------------------------------


def test_launchpad_survival_and_graduated_lift_math(sample_snapshot: dict[str, Any]) -> None:
    study = compute_study(sample_snapshot)
    hm = study["headline_metrics"]
    lp_map = {lp["id"]: lp for lp in study["launchpads"]}

    assert hm["total_pools"] == 9
    assert hm["on_chain_verified_pools"] == 8
    assert hm["launchpad_count"] == 6
    # 5 of 9 pools >= $10K (12.5k, 64k, 32k, 14k, 52k) -> 55.6%
    assert hm["overall_10k_survival_pct"] == 55.6
    # 2 of 9 pools >= $50K (64k, 52k) -> 22.2%
    assert hm["overall_50k_survival_pct"] == 22.2

    # PumpSwap median = (64k + 32k)/2 = 48,000; Pump.fun median = (3k + 5k)/2 = 4,000 -> 12.0x
    assert lp_map["pumpswap"]["median_reserve_usd"] == 48_000.0
    assert lp_map["pump-fun"]["median_reserve_usd"] == 4_000.0
    assert hm["graduated_vs_curve_lift_x"] == 12.0


def test_age_bucket_decay_assignment_and_math(sample_snapshot: dict[str, Any]) -> None:
    study = compute_study(sample_snapshot)
    buckets = {b["bucket"]: b for b in study["age_buckets"]}

    assert list(buckets.keys()) == ["< 1h", "1h - 6h", "6h - 24h", "1d - 7d", "> 7d"]
    assert sum(b["pool_count"] for b in study["age_buckets"]) == 9
    assert buckets["< 1h"]["pool_count"] == 2
    assert buckets["< 1h"]["survival_10k_pct"] == 0.0
    assert buckets["1h - 6h"]["pool_count"] == 2
    assert buckets["1h - 6h"]["survival_10k_pct"] == 100.0
    assert buckets["6h - 24h"]["pool_count"] == 2
    assert buckets["6h - 24h"]["survival_10k_pct"] == 50.0
    assert buckets["1d - 7d"]["pool_count"] == 2
    assert buckets["> 7d"]["pool_count"] == 1
    assert buckets["> 7d"]["survival_10k_pct"] == 100.0


def test_dump_alert_logic_buy_ratio_and_price_drop(sample_snapshot: dict[str, Any]) -> None:
    study = compute_study(sample_snapshot)
    pools_by_name = {p["base_symbol"]: p for p in study["pools"]}

    assert pools_by_name["TOK1"]["is_dump_alert"] is True  # -62% 24h drop
    assert pools_by_name["TOK3"]["is_dump_alert"] is True  # 15% buy ratio
    assert pools_by_name["TOK4"]["buy_ratio_pct"] is None  # 0 txns
    assert pools_by_name["TOK4"]["is_dump_alert"] is False  # never falsely flagged
    assert pools_by_name["TOK5"]["is_dump_alert"] is False
    assert study["headline_metrics"]["dump_alert_pool_count"] == 2


def test_treasury_zero_fabrication_undisclosed_and_exited(sample_snapshot: dict[str, Any]) -> None:
    treasury = compute_treasury_stress(sample_snapshot)
    by_name = {c["name"]: c for c in treasury["companies"]}
    summary = treasury["summary"]

    # Undisclosed company: holdings > 0, entry_value == 0 -> all 6 cost-basis fields strictly None!
    fwdi = by_name["Forward Industries"]
    assert fwdi["cost_basis_status"] == "undisclosed"
    assert fwdi["current_value_usd"] == 544_000_000.0
    assert fwdi["entry_value_usd"] is None
    assert fwdi["avg_cost_per_sol"] is None
    assert fwdi["unrealized_pnl_usd"] is None
    assert fwdi["unrealized_pnl_pct"] is None
    assert fwdi["breakeven_sol_price"] is None
    assert fwdi["rally_needed_pct"] is None

    # Exited company: holdings == 0
    exited = by_name["Exited Holdings Inc."]
    assert exited["cost_basis_status"] == "exited"
    assert exited["current_value_usd"] == 0.0
    assert exited["entry_value_usd"] is None
    assert exited["breakeven_sol_price"] is None

    assert summary["total_companies"] == 5
    assert summary["active_holders"] == 4
    assert summary["disclosed_cost_count"] == 3
    assert summary["undisclosed_cost_count"] == 1
    assert summary["exited_count"] == 1
    assert summary["underwater_count"] == 2  # Solana Co ($220) + Upexi ($150)
    assert summary["above_water_count"] == 1  # Early Accumulator ($50)


def test_treasury_stress_test_at_25_68_200(sample_snapshot: dict[str, Any]) -> None:
    t25 = compute_treasury_stress(sample_snapshot, sol_price_override=25.0)
    t68 = compute_treasury_stress(sample_snapshot, sol_price_override=68.0)
    t200 = compute_treasury_stress(sample_snapshot, sol_price_override=200.0)

    # At $25 SOL: ALL 3 disclosed companies ($220, $150, $50) are underwater!
    assert t25["summary"]["underwater_count"] == 3
    assert t25["summary"]["above_water_count"] == 0
    assert t25["summary"]["total_current_value_usd"] == pytest.approx(13_000_000.0 * 25.0)

    # At $68 SOL: 2 underwater ($220, $150), 1 above water ($50)
    assert t68["summary"]["underwater_count"] == 2
    assert t68["summary"]["above_water_count"] == 1

    # At $200 SOL: only Solana Company ($220) remains underwater; Upexi ($150) & Early ($50) are above water!
    assert t200["summary"]["underwater_count"] == 1
    assert t200["summary"]["above_water_count"] == 2
    by_name_200 = {c["name"]: c for c in t200["companies"]}
    assert by_name_200["Upexi"]["rally_needed_pct"] == 0.0
    assert by_name_200["Solana Company"]["rally_needed_pct"] == 10.0  # 220 / 200 - 1 = 10%
    # Undisclosed company NEVER gets fabricated cost basis under stress!
    assert by_name_200["Forward Industries"]["entry_value_usd"] is None
    assert by_name_200["Forward Industries"]["current_value_usd"] == pytest.approx(8_000_000.0 * 200.0)


def test_treasury_stress_out_of_bounds_raises(sample_snapshot: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        compute_treasury_stress(sample_snapshot, sol_price_override=5.0)
    with pytest.raises(ValueError):
        compute_treasury_stress(sample_snapshot, sol_price_override=501.0)


def test_narrative_pulse_excludes_rwa_and_solana_ecosystem(sample_snapshot: dict[str, Any]) -> None:
    study = compute_study(sample_snapshot)
    ids = [item["id"] for item in study["narrative_pulse"]]
    assert "real-world-assets-rwa" not in ids
    assert "solana-ecosystem" not in ids
    assert ids == ["pump-fun", "solana-meme-coins", "ai-agents", "depin"]
    assert study["narrative_pulse"][0]["volume_to_mcap_pct"] == 55.0


def test_editorial_brief_insights_and_x_thread_280_limit(sample_snapshot: dict[str, Any]) -> None:
    study = compute_study(sample_snapshot)
    treasury = compute_treasury_stress(sample_snapshot, sol_price_override=120.0)
    brief = build_editorial_brief(
        study,
        treasury,
        base_url="http://127.0.0.1:8089",
        sol_price_override=120.0,
    )

    assert len(brief["key_insights"]) == 5
    assert len(brief["x_thread"]) == 5
    for post in brief["x_thread"]:
        assert len(post) <= 280, f"Post exceeded 280 chars: {len(post)} -> {post}"
    assert "Data provided by CoinGecko" in brief["weekly_note_markdown"]
    assert "On-chain data provided by GeckoTerminal" in brief["weekly_note_markdown"]
    assert "Data provided by CoinGecko" in brief["x_thread"][-1]
    assert "$120.00" in brief["headline"]
    assert "sol_price_override=120.00" in brief["embeds"]["treasury_risk"]["embed_url"]
    assert set(brief["embeds"].keys()) == {"launchpad_survival", "treasury_risk", "narrative_pulse"}


def test_csv_export_structure_and_attribution(sample_snapshot: dict[str, Any]) -> None:
    study = compute_study(sample_snapshot)
    csv_text = build_study_csv(study, study["treasury_summary"])
    assert csv_text.startswith("# LaunchLens")
    assert "Data provided by CoinGecko" in csv_text
    assert "On-chain data provided by GeckoTerminal" in csv_text
    assert "[LAUNCHPAD_COHORTS]" in csv_text
    assert "[PUBLIC_SOL_TREASURIES]" in csv_text
    assert "[VERIFIED_POOLS]" in csv_text
    # Forward Industries has undisclosed cost basis -> blank CSV cells, NOT 0
    fwdi_line = next(line for line in csv_text.splitlines() if line.startswith("Forward Industries,"))
    assert ",undisclosed,,,544000000.0,,,,," in fwdi_line


# ---------------------------------------------------------------------------
# 16-26. FastAPI Endpoints, Embeds, Social PNGs, LRU Cache, Security & Benchmark Charts
# ---------------------------------------------------------------------------


def test_api_health_and_study_contract(offline_client: TestClient) -> None:
    h = offline_client.get("/api/health")
    assert h.status_code == 200
    h_json = h.json()
    assert h_json["status"] == "ok"
    assert h_json["service"] == "LaunchLens"
    assert h_json["version"] == "1.0.0"
    assert h_json["total_pools_studied"] == 9
    assert h_json["launchpad_count"] == 6
    assert h_json["treasury_companies_count"] == 5
    assert h_json["attribution"]["coingecko_text"] == "Data provided by CoinGecko"
    assert h_json["attribution"]["geckoterminal_text"] == "On-chain data provided by GeckoTerminal"

    s = offline_client.get("/api/study")
    assert s.status_code == 200
    s_json = s.json()
    for required_key in (
        "captured_at_utc",
        "solana_slot",
        "api_tier",
        "sol_usd",
        "btc_usd",
        "eth_usd",
        "headline_metrics",
        "launchpads",
        "age_buckets",
        "pools",
        "narrative_pulse",
        "treasury_summary",
        "embed_cards",
        "attribution",
    ):
        assert required_key in s_json
    assert len(s_json["embed_cards"]) == 3


def test_api_treasury_and_brief_endpoints(offline_client: TestClient) -> None:
    r_live = offline_client.get("/api/treasury")
    assert r_live.status_code == 200
    assert r_live.json()["effective_sol_usd"] == 68.0
    assert r_live.json()["attribution"]["coingecko_text"] == "Data provided by CoinGecko"

    r_stress = offline_client.get("/api/treasury?sol_price_override=200")
    assert r_stress.status_code == 200
    assert r_stress.json()["effective_sol_usd"] == 200.0
    assert r_stress.json()["summary"]["underwater_count"] == 1

    r_bad = offline_client.get("/api/treasury?sol_price_override=999")
    assert r_bad.status_code == 422

    r_brief = offline_client.get("/api/brief?sol_price_override=150")
    assert r_brief.status_code == 200
    b_json = r_brief.json()
    assert len(b_json["key_insights"]) == 5
    assert len(b_json["x_thread"]) == 5
    assert all(len(p) <= 280 for p in b_json["x_thread"])
    assert b_json["attribution"]["geckoterminal_text"] == "On-chain data provided by GeckoTerminal"


@pytest.mark.parametrize("card_id", ["launchpad_survival", "treasury_risk", "narrative_pulse"])
@pytest.mark.parametrize("theme", ["light", "dark"])
def test_embed_all_three_cards_light_and_dark(
    offline_client: TestClient,
    card_id: str,
    theme: str,
) -> None:
    resp = offline_client.get(f"/embed/{card_id}?theme={theme}")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    body = resp.text
    assert "<svg " in body
    assert "Data provided by CoinGecko" in body
    assert "On-chain data provided by GeckoTerminal" in body
    expected_bg = "#141619" if theme == "dark" else "#FAF9F5"
    assert expected_bg in body
    # Ensure HTML special chars in company names are escaped cleanly
    if card_id == "treasury_risk":
        assert "<Corp>" not in body
        assert "&lt;Corp&gt;" in body


def test_embed_unknown_card_returns_404(offline_client: TestClient) -> None:
    resp = offline_client.get("/embed/nonexistent_card")
    assert resp.status_code == 404


@pytest.mark.parametrize("card_id", ["launchpad_survival", "treasury_risk", "narrative_pulse"])
def test_social_card_png_all_three_magic_bytes_and_1200x675(
    offline_client: TestClient,
    card_id: str,
) -> None:
    resp = offline_client.get(f"/api/cards/{card_id}.png")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "image/png"
    w, h = _png_dimensions(resp.content)
    assert (w, h) == (1200, 675)

    resp_bad = offline_client.get("/api/cards/does_not_exist.png")
    assert resp_bad.status_code == 404


def test_social_card_png_lru_cache_bounded_24(sample_snapshot: dict[str, Any]) -> None:
    clear_card_cache()
    study = compute_study(sample_snapshot)
    t_first = compute_treasury_stress(sample_snapshot, sol_price_override=50.0)
    png_a = render_social_card_png("treasury_risk", study, t_first)
    png_b = render_social_card_png("treasury_risk", study, t_first)
    assert png_a == png_b
    assert get_card_cache_size() == 1

    # Push 28 distinct price overrides through cache -> must stay capped at 24!
    for price in range(20, 48):
        t_var = compute_treasury_stress(sample_snapshot, sol_price_override=float(price))
        render_social_card_png("treasury_risk", study, t_var)

    assert get_card_cache_size() == CARD_CACHE_MAX_ENTRIES == 24


def test_api_export_csv_endpoint(offline_client: TestClient) -> None:
    resp = offline_client.get("/api/export/csv")
    assert resp.status_code == 200
    assert "text/csv" in resp.headers["content-type"]
    assert "launchlens-solana-study.csv" in resp.headers["content-disposition"]
    assert "Data provided by CoinGecko" in resp.text
    assert "[LAUNCHPAD_COHORTS]" in resp.text


def test_api_evidence_serving_and_path_traversal_protection(offline_client: TestClient) -> None:
    ok = offline_client.get("/api/evidence/launchlens-study.json")
    assert ok.status_code == 200
    assert ok.json() == {"ok": True}

    missing = offline_client.get("/api/evidence/missing-chart.png")
    assert missing.status_code == 404

    for bad_path in (
        "/api/evidence/..%2Fpyproject.toml",
        "/api/evidence/nested/file.json",
        "/api/evidence/.hidden.json",
        "/api/evidence/notes.txt",
    ):
        resp = offline_client.get(bad_path)
        assert resp.status_code == 400, f"Expected 400 for {bad_path}, got {resp.status_code}"


def test_web_static_serving(offline_client: TestClient) -> None:
    r_idx = offline_client.get("/")
    assert r_idx.status_code == 200
    assert "LaunchLens" in r_idx.text

    r_css = offline_client.get("/styles.css")
    assert r_css.status_code == 200
    assert "#FAF9F5" in r_css.text

    r_js = offline_client.get("/app.js")
    assert r_js.status_code == 200


def test_benchmark_chart_renderers_produce_1600x900_pngs(
    work_dir: Path,
    sample_snapshot: dict[str, Any],
) -> None:
    study = compute_study(sample_snapshot)
    treasury = study["treasury_summary"]

    p1 = render_launchpad_survival_study_chart(study, work_dir / "survival.png")
    p2 = render_treasury_risk_map_chart(treasury, study, work_dir / "treasury.png")

    assert _png_dimensions(p1.read_bytes()) == (1600, 900)
    assert _png_dimensions(p2.read_bytes()) == (1600, 900)

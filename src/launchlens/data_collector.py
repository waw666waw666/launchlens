"""Live data collector for LaunchLens.

Implements a 3-tier zero-leak CoinGecko / GeckoTerminal adapter with disciplined
pacing, HTTP 429 Retry-After backoff, and Solana Mainnet RPC on-chain account
verification.
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping

import httpx
from pydantic import BaseModel

from launchlens import ATTRIBUTION

USER_AGENT = "LaunchLens/1.0"
GECKOTERMINAL_BASE_URL = "https://api.geckoterminal.com/api/v2"
COINGECKO_PRO_BASE_URL = "https://pro-api.coingecko.com/api/v3"
COINGECKO_PUBLIC_BASE_URL = "https://api.coingecko.com/api/v3"
DEFAULT_SOLANA_RPC_URL = "https://api.mainnet-beta.solana.com"

# Rate-limit spacing rules (CoinGecko >= 4.5s, GeckoTerminal >= 2.4s)
COINGECKO_PACING_BY_TIER: dict[str, float] = {
    "pro": 0.4,
    "demo": 2.5,
    "public_zero_key": 5.2,
}
GECKOTERMINAL_MIN_INTERVAL_SEC = 3.2
SOLANA_RPC_BATCH_INTERVAL_SEC = 0.4
SOLANA_RPC_BATCH_SIZE = 50

LAUNCHPAD_COHORTS: list[dict[str, str]] = [
    {
        "id": "new_pools",
        "label": "Solana New Pools",
        "stage": "Fresh Launches",
        "endpoint": "/networks/solana/new_pools?page=1",
    },
    {
        "id": "pump-fun",
        "label": "Pump.fun",
        "stage": "Bonding Curve",
        "endpoint": "/networks/solana/dexes/pump-fun/pools?page=1",
    },
    {
        "id": "pumpswap",
        "label": "PumpSwap",
        "stage": "Graduated AMM",
        "endpoint": "/networks/solana/dexes/pumpswap/pools?page=1",
    },
    {
        "id": "raydium-launchlab",
        "label": "Raydium LaunchLab",
        "stage": "Launchpad Curve",
        "endpoint": "/networks/solana/dexes/raydium-launchlab/pools?page=1",
    },
    {
        "id": "meteora-dbc",
        "label": "Meteora DBC",
        "stage": "Dynamic Bonding Curve",
        "endpoint": "/networks/solana/dexes/meteora-dbc/pools?page=1",
    },
    {
        "id": "letsbonk-fun",
        "label": "LetsBonk.fun",
        "stage": "Community Launchpad",
        "endpoint": "/networks/solana/dexes/letsbonk-fun/pools?page=1",
    },
]

FALLBACK_SIXTH_COHORTS: list[dict[str, str]] = [
    {
        "id": "bags-fm",
        "label": "Bags.fm",
        "stage": "Creator Launchpad",
        "endpoint": "/networks/solana/dexes/bags-fm/pools?page=1",
    },
    {
        "id": "boop-fun",
        "label": "Boop.fun",
        "stage": "Launchpad Curve",
        "endpoint": "/networks/solana/dexes/boop-fun/pools?page=1",
    },
    {
        "id": "moonshot",
        "label": "Moonshot",
        "stage": "Launchpad Curve",
        "endpoint": "/networks/solana/dexes/moonshot/pools?page=1",
    },
]

# Explicitly verified non-zero categories; RWA & broken $0 solana-ecosystem excluded.
VERIFIED_NARRATIVE_CATEGORY_IDS: tuple[str, ...] = (
    "solana-meme-coins",
    "pump-fun",
    "ai-agents",
    "ai-agent-launchpad",
    "depin",
    "decentralized-finance-defi",
    "token-2022",
)
EXCLUDED_CATEGORY_IDS: frozenset[str] = frozenset(
    {
        "solana-ecosystem",
        "real-world-assets-rwa",
    }
)


class ApiTierInfo(BaseModel):
    """Secret-free descriptor of the active CoinGecko API tier."""

    tier: str
    coingecko_base_url: str
    has_key: bool


def resolve_api_tier(
    env: Mapping[str, str] | None = None,
) -> tuple[ApiTierInfo, dict[str, str]]:
    """Resolve the active CoinGecko tier without exposing raw API keys in ApiTierInfo."""
    source = os.environ if env is None else env
    pro_key = (source.get("COINGECKO_PRO_API_KEY") or "").strip()
    if pro_key:
        return (
            ApiTierInfo(
                tier="pro",
                coingecko_base_url=COINGECKO_PRO_BASE_URL,
                has_key=True,
            ),
            {"x-cg-pro-api-key": pro_key},
        )

    demo_key = (source.get("COINGECKO_DEMO_API_KEY") or "").strip()
    if demo_key:
        return (
            ApiTierInfo(
                tier="demo",
                coingecko_base_url=COINGECKO_PUBLIC_BASE_URL,
                has_key=True,
            ),
            {"x-cg-demo-api-key": demo_key},
        )

    return (
        ApiTierInfo(
            tier="public_zero_key",
            coingecko_base_url=COINGECKO_PUBLIC_BASE_URL,
            has_key=False,
        ),
        {},
    )


def _to_float(value: Any, default: float = 0.0) -> float:
    if value is None or value == "":
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _to_optional_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _to_int(value: Any, default: int = 0) -> int:
    if value is None or value == "":
        return default
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _strip_solana_prefix(identifier: str | None) -> str | None:
    if not identifier:
        return None
    if identifier.startswith("solana_"):
        return identifier[len("solana_") :]
    return identifier


def _parse_pair_symbols(name: str) -> tuple[str, str]:
    cleaned = (name or "").strip()
    if "/" not in cleaned:
        parts = cleaned.split()
        return (parts[0] if parts else "UNKNOWN", "SOL")
    left, right = cleaned.split("/", 1)
    base = left.strip() or "UNKNOWN"
    quote_tokens = right.strip().split()
    quote = quote_tokens[0] if quote_tokens else "SOL"
    return (base, quote)


def normalize_geckoterminal_pool(
    item: dict[str, Any],
    cohort_id: str,
    cohort_label: str,
) -> dict[str, Any] | None:
    """Normalize a single GeckoTerminal v2 pool record into LaunchLens format."""
    attrs = item.get("attributes") or {}
    rels = item.get("relationships") or {}

    pool_address = (
        attrs.get("address")
        or _strip_solana_prefix(item.get("id"))
        or ""
    ).strip()
    if not pool_address:
        return None

    name = str(attrs.get("name") or "UNKNOWN / SOL").strip()
    base_symbol, quote_symbol = _parse_pair_symbols(name)

    vol_map = attrs.get("volume_usd") or {}
    pct_map = attrs.get("price_change_percentage") or {}
    tx_h24 = (attrs.get("transactions") or {}).get("h24") or {}

    base_rel_id = ((rels.get("base_token") or {}).get("data") or {}).get("id")
    quote_rel_id = ((rels.get("quote_token") or {}).get("data") or {}).get("id")
    dex_rel_id = ((rels.get("dex") or {}).get("data") or {}).get("id")

    return {
        "pool_address": pool_address,
        "name": name,
        "base_symbol": base_symbol,
        "quote_symbol": quote_symbol,
        "launchpad_id": cohort_id,
        "launchpad_label": cohort_label,
        "dex_id": str(dex_rel_id or cohort_id),
        "base_token_address": _strip_solana_prefix(base_rel_id),
        "quote_token_address": _strip_solana_prefix(quote_rel_id),
        "pool_created_at": attrs.get("pool_created_at"),
        "reserve_usd": round(_to_float(attrs.get("reserve_in_usd"), 0.0), 2),
        "fdv_usd": _to_optional_float(attrs.get("fdv_usd")),
        "volume_24h_usd": round(_to_float(vol_map.get("h24"), 0.0), 2),
        "price_change_24h_pct": round(_to_float(pct_map.get("h24"), 0.0), 2),
        "buys_24h": _to_int(tx_h24.get("buys"), 0),
        "sells_24h": _to_int(tx_h24.get("sells"), 0),
        "buyers_24h": _to_int(tx_h24.get("buyers"), 0),
        "sellers_24h": _to_int(tx_h24.get("sellers"), 0),
        "on_chain_verified": False,
        "owner_program": None,
    }


def _parse_retry_after(header_value: str | None, fallback_seconds: float) -> float:
    if not header_value:
        return fallback_seconds
    try:
        parsed = float(header_value.strip())
        if parsed > 0:
            return min(parsed, 65.0)
    except ValueError:
        pass
    return fallback_seconds


def request_json_with_retry(
    client: httpx.Client,
    method: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    params: dict[str, Any] | None = None,
    json_body: dict[str, Any] | None = None,
    max_retries: int = 4,
    base_backoff_sec: float = 6.0,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> Any:
    """Execute an HTTP JSON request with Retry-After handling for 429 & transient errors."""
    req_headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
    if headers:
        req_headers.update(headers)

    last_error: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            response = client.request(
                method,
                url,
                headers=req_headers,
                params=params,
                json=json_body,
            )
        except httpx.HTTPError as exc:
            last_error = exc
            if attempt >= max_retries:
                raise
            sleep_fn(min(base_backoff_sec * (2**attempt), 45.0))
            continue

        if response.status_code == 200:
            return response.json()

        if response.status_code in (429, 502, 503, 504):
            last_error = httpx.HTTPStatusError(
                f"HTTP {response.status_code} for {url}",
                request=response.request,
                response=response,
            )
            if attempt >= max_retries:
                response.raise_for_status()
            default_wait = min(base_backoff_sec * (2**attempt), 60.0)
            wait_sec = _parse_retry_after(
                response.headers.get("Retry-After"),
                default_wait,
            )
            sleep_fn(wait_sec)
            continue

        response.raise_for_status()

    if last_error is not None:
        raise last_error
    raise RuntimeError(f"Request failed unexpectedly for {url}")


class LaunchLensDataCollector:
    """Paced live collector across GeckoTerminal v2, Solana Mainnet RPC, and CoinGecko v3."""

    def __init__(
        self,
        *,
        env: Mapping[str, str] | None = None,
        client: httpx.Client | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        clock_fn: Callable[[], float] = time.monotonic,
        coingecko_min_interval: float | None = None,
        geckoterminal_min_interval: float = GECKOTERMINAL_MIN_INTERVAL_SEC,
        solana_rpc_url: str | None = None,
    ) -> None:
        self.api_tier, self._cg_auth_headers = resolve_api_tier(env)
        source_env = os.environ if env is None else env
        self.solana_rpc_url = (
            solana_rpc_url
            or source_env.get("SOLANA_RPC_URL")
            or DEFAULT_SOLANA_RPC_URL
        ).strip()
        self._owns_client = client is None
        self._client = client or httpx.Client(timeout=25.0)
        self._sleep = sleep_fn
        self._clock = clock_fn
        self._cg_min_interval = (
            coingecko_min_interval
            if coingecko_min_interval is not None
            else COINGECKO_PACING_BY_TIER.get(self.api_tier.tier, 5.2)
        )
        self._gt_min_interval = max(geckoterminal_min_interval, 0.0)
        self._last_cg_call_ts: float | None = None
        self._last_gt_call_ts: float | None = None

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> LaunchLensDataCollector:
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()

    def _pace_geckoterminal(self) -> None:
        if self._last_gt_call_ts is not None:
            elapsed = self._clock() - self._last_gt_call_ts
            remaining = self._gt_min_interval - elapsed
            if remaining > 0:
                self._sleep(remaining)
        self._last_gt_call_ts = self._clock()

    def _pace_coingecko(self) -> None:
        if self._last_cg_call_ts is not None:
            elapsed = self._clock() - self._last_cg_call_ts
            remaining = self._cg_min_interval - elapsed
            if remaining > 0:
                self._sleep(remaining)
        self._last_cg_call_ts = self._clock()

    def fetch_geckoterminal_cohort(self, cohort: dict[str, str]) -> list[dict[str, Any]]:
        """Fetch up to 20 deduplicated pools for one Solana launchpad / DEX cohort."""
        self._pace_geckoterminal()
        url = f"{GECKOTERMINAL_BASE_URL}{cohort['endpoint']}"
        payload = request_json_with_retry(
            self._client,
            "GET",
            url,
            max_retries=4,
            base_backoff_sec=6.0,
            sleep_fn=self._sleep,
        )
        seen: set[str] = set()
        pools: list[dict[str, Any]] = []
        for item in payload.get("data") or []:
            normalized = normalize_geckoterminal_pool(
                item,
                cohort_id=cohort["id"],
                cohort_label=cohort["label"],
            )
            if normalized is None:
                continue
            addr = normalized["pool_address"]
            if addr in seen:
                continue
            seen.add(addr)
            pools.append(normalized)
        return pools

    def fetch_all_launchpad_cohorts(self) -> list[dict[str, Any]]:
        """Capture all 6 Solana launchpad cohorts with automatic fallback if cohort #6 is sparse."""
        captured_cohorts: list[dict[str, Any]] = []
        for idx, cohort in enumerate(LAUNCHPAD_COHORTS):
            selected = dict(cohort)
            pools = self.fetch_geckoterminal_cohort(selected)

            if idx == len(LAUNCHPAD_COHORTS) - 1 and len(pools) < 5:
                for candidate in FALLBACK_SIXTH_COHORTS:
                    try:
                        alt_pools = self.fetch_geckoterminal_cohort(candidate)
                    except httpx.HTTPError:
                        continue
                    if len(alt_pools) >= 5:
                        selected = dict(candidate)
                        pools = alt_pools
                        break

            captured_cohorts.append(
                {
                    "id": selected["id"],
                    "label": selected["label"],
                    "stage": selected["stage"],
                    "endpoint": selected["endpoint"],
                    "pools": pools,
                }
            )
        return captured_cohorts

    def verify_pools_on_solana_rpc(
        self,
        pool_addresses: list[str],
    ) -> tuple[int, dict[str, dict[str, Any]]]:
        """Verify captured pool addresses on Solana Mainnet via getSlot + batched getMultipleAccounts."""
        rpc_headers = {"Content-Type": "application/json", "User-Agent": USER_AGENT}
        slot_payload = request_json_with_retry(
            self._client,
            "POST",
            self.solana_rpc_url,
            headers=rpc_headers,
            json_body={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "getSlot",
                "params": [{"commitment": "confirmed"}],
            },
            max_retries=3,
            base_backoff_sec=2.0,
            sleep_fn=self._sleep,
        )
        solana_slot = int(slot_payload.get("result") or 0)

        unique_addresses: list[str] = []
        seen: set[str] = set()
        for addr in pool_addresses:
            if addr and addr not in seen:
                seen.add(addr)
                unique_addresses.append(addr)

        verification_map: dict[str, dict[str, Any]] = {}
        for batch_idx in range(0, len(unique_addresses), SOLANA_RPC_BATCH_SIZE):
            chunk = unique_addresses[batch_idx : batch_idx + SOLANA_RPC_BATCH_SIZE]
            if batch_idx > 0 and SOLANA_RPC_BATCH_INTERVAL_SEC > 0:
                self._sleep(SOLANA_RPC_BATCH_INTERVAL_SEC)
            resp = request_json_with_retry(
                self._client,
                "POST",
                self.solana_rpc_url,
                headers=rpc_headers,
                json_body={
                    "jsonrpc": "2.0",
                    "id": batch_idx + 2,
                    "method": "getMultipleAccounts",
                    "params": [
                        chunk,
                        {
                            "commitment": "confirmed",
                            "encoding": "base64",
                            "dataSlice": {"offset": 0, "length": 0},
                        },
                    ],
                },
                max_retries=3,
                base_backoff_sec=2.5,
                sleep_fn=self._sleep,
            )
            values = ((resp.get("result") or {}).get("value")) or []
            for addr, acct in zip(chunk, values):
                if isinstance(acct, dict):
                    verification_map[addr] = {
                        "on_chain_verified": True,
                        "owner_program": acct.get("owner"),
                        "lamports": int(acct.get("lamports") or 0),
                    }
                else:
                    verification_map[addr] = {
                        "on_chain_verified": False,
                        "owner_program": None,
                        "lamports": 0,
                    }

        return solana_slot, verification_map

    def _fetch_coingecko(
        self,
        path: str,
        params: dict[str, Any] | None = None,
    ) -> Any:
        self._pace_coingecko()
        url = f"{self.api_tier.coingecko_base_url}{path}"
        return request_json_with_retry(
            self._client,
            "GET",
            url,
            headers=self._cg_auth_headers,
            params=params,
            max_retries=4,
            base_backoff_sec=8.0,
            sleep_fn=self._sleep,
        )

    def fetch_prices(self) -> dict[str, Any]:
        """Fetch live SOL, BTC, ETH spot prices and 24h changes via CoinGecko v3."""
        return self._fetch_coingecko(
            "/simple/price",
            params={
                "ids": "solana,bitcoin,ethereum",
                "vs_currencies": "usd",
                "include_24hr_change": "true",
                "include_24hr_vol": "true",
            },
        )

    def fetch_public_treasury_solana(self) -> dict[str, Any]:
        """Fetch live public SOL corporate treasury holdings from CoinGecko v3."""
        return self._fetch_coingecko("/companies/public_treasury/solana")

    def fetch_public_treasury_macro_context(self) -> dict[str, dict[str, Any] | None]:
        """Fetch optional BTC and ETH treasury summary totals gracefully."""
        context: dict[str, dict[str, Any] | None] = {"bitcoin": None, "ethereum": None}
        for coin in ("bitcoin", "ethereum"):
            try:
                raw = self._fetch_coingecko(f"/companies/public_treasury/{coin}")
                companies = raw.get("companies") or []
                context[coin] = {
                    "company_count": len(companies),
                    "total_holdings": round(_to_float(raw.get("total_holdings"), 0.0), 2),
                    "total_value_usd": round(_to_float(raw.get("total_value_usd"), 0.0), 2),
                    "market_cap_dominance": round(
                        _to_float(raw.get("market_cap_dominance"), 0.0), 2
                    ),
                }
            except httpx.HTTPError:
                context[coin] = None
        return context

    def fetch_verified_categories(self) -> list[dict[str, Any]]:
        """Fetch CoinGecko categories filtered strictly to verified non-RWA, non-zero sectors."""
        raw_categories = self._fetch_coingecko("/coins/categories")
        by_id: dict[str, dict[str, Any]] = {}
        for item in raw_categories or []:
            cat_id = str(item.get("id") or "").strip()
            if not cat_id or cat_id in EXCLUDED_CATEGORY_IDS:
                continue
            if cat_id in VERIFIED_NARRATIVE_CATEGORY_IDS:
                mcap = _to_float(item.get("market_cap"), 0.0)
                if mcap <= 0:
                    continue
                by_id[cat_id] = {
                    "id": cat_id,
                    "name": str(item.get("name") or cat_id),
                    "market_cap_usd": round(mcap, 2),
                    "volume_24h_usd": round(_to_float(item.get("volume_24h"), 0.0), 2),
                    "change_24h_pct": round(
                        _to_float(item.get("market_cap_change_24h"), 0.0), 2
                    ),
                }
        return [
            by_id[cid]
            for cid in VERIFIED_NARRATIVE_CATEGORY_IDS
            if cid in by_id
        ]

    def capture_live_snapshot(self) -> dict[str, Any]:
        """Capture a complete live study snapshot across GeckoTerminal, Solana RPC, and CoinGecko."""
        cohorts = self.fetch_all_launchpad_cohorts()
        all_pool_addrs = [
            pool["pool_address"]
            for cohort in cohorts
            for pool in cohort["pools"]
        ]
        solana_slot, rpc_map = self.verify_pools_on_solana_rpc(all_pool_addrs)

        verified_total = 0
        pool_total = 0
        for cohort in cohorts:
            for pool in cohort["pools"]:
                pool_total += 1
                info = rpc_map.get(pool["pool_address"]) or {}
                is_verified = bool(info.get("on_chain_verified", False))
                pool["on_chain_verified"] = is_verified
                pool["owner_program"] = info.get("owner_program")
                if is_verified:
                    verified_total += 1

        prices = self.fetch_prices()
        treasury_solana = self.fetch_public_treasury_solana()
        categories = self.fetch_verified_categories()
        macro_context = self.fetch_public_treasury_macro_context()

        captured_at_utc = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

        return {
            "schema_version": "1.0.0",
            "captured_at_utc": captured_at_utc,
            "solana_slot": solana_slot,
            "api_tier": self.api_tier.model_dump(),
            "prices": prices,
            "cohorts": cohorts,
            "rpc_verification_summary": {
                "total_pool_entries": pool_total,
                "unique_addresses_checked": len(rpc_map),
                "verified_pool_entries": verified_total,
            },
            "public_treasury_solana": treasury_solana,
            "public_treasury_context": macro_context,
            "narrative_categories": categories,
            "attribution": dict(ATTRIBUTION),
        }


def default_snapshot_path() -> Path:
    return Path(__file__).resolve().parents[2] / "data" / "live_analytics_snapshot.json"


def save_snapshot(snapshot: dict[str, Any], path: Path | None = None) -> Path:
    target = path or default_snapshot_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(snapshot, indent=2, ensure_ascii=False), encoding="utf-8")
    return target


def load_snapshot(path: Path | None = None) -> dict[str, Any]:
    target = path or default_snapshot_path()
    return json.loads(target.read_text(encoding="utf-8"))

# LaunchLens Technical Architecture

[Data provided by CoinGecko](https://www.coingecko.com/en/api) | [On-chain data provided by GeckoTerminal](https://www.geckoterminal.com)

This document specifies the system topology, paced upstream data collection, formal analytical equations, writer distribution architecture, HTTP API contract, and explicit methodological boundaries of **LaunchLens** (`v1.0.0`). For empirical headline findings and quickstart instructions, see [README.md](../README.md).

---

## 1. System Topology & Request Flow

LaunchLens separates **paced live data acquisition** (`benchmarks/capture_solana_analytics_study.py` + `src/launchlens/data_collector.py`) from **low-latency deterministic serving and rendering** (`src/launchlens/api.py`, `src/launchlens/analytics_engine.py`, and `src/launchlens/card_renderer.py`). This architecture guarantees zero upstream rate-limit exposure when end users drag the treasury stress-test slider, embed live SVG widgets in newsletters, or download `1200x675` PNG cards.

### 1.1 Component Topology

```mermaid
flowchart TD
    GT["GeckoTerminal v2 API (6 Solana Cohorts)"] --> COL["LaunchLensDataCollector (src/launchlens/data_collector.py)"]
    RPC["Solana Mainnet RPC (getSlot + getMultipleAccounts)"] --> COL
    CG["CoinGecko v3 API (Spot, Treasuries, Categories)"] --> COL
    COL --> SNAP["Saved Snapshot (data/live_analytics_snapshot.json)"]
    SNAP --> BENCH["Benchmark Pipeline (benchmarks/capture_solana_analytics_study.py)"]
    BENCH --> EV["Evidence Artifacts (docs/evidence/*.json, *.csv, 1600x900 *.png)"]
    SNAP --> API["FastAPI App (src/launchlens/api.py on :8089)"]
    API --> ENG["Analytics Engine (src/launchlens/analytics_engine.py)"]
    API --> REN["Card Renderer (src/launchlens/card_renderer.py)"]
    ENG --> API
    REN --> LRU["Bounded 24-Entry PNG LRU Cache (Thread-Safe OrderedDict)"]
    LRU --> REN
    API --> DESK["Editorial Web Desk (web/index.html, styles.css, app.js)"]
    API --> WRITER["Writer Channels (/embed/*, /api/cards/*.png, /api/export/csv)"]
```

### 1.2 End-to-End Request, Stress-Test & Embed Sequence

```mermaid
sequenceDiagram
    participant Writer as "Writer or Browser Client"
    participant API as "FastAPI Server (api.py)"
    participant Cache as "Snapshot mtime State"
    participant Engine as "Analytics Engine"
    participant Renderer as "Card Renderer and PNG LRU"

    Writer->>API: GET /api/study
    API->>Cache: Check live_analytics_snapshot.json mtime
    alt First load or snapshot modified on disk
        Cache->>Engine: compute_study(snapshot)
        Engine-->>Cache: Memoized study dict
    end
    Cache-->>API: Return snapshot and study
    API-->>Writer: 200 JSON (launchpads, age_buckets, pools, narrative_pulse, treasury_summary)

    Writer->>API: GET /api/treasury?sol_price_override=150
    API->>Engine: compute_treasury_stress(snapshot, 150.0)
    Engine-->>API: Zero-fabrication stress table (undisclosed stays null)
    API-->>Writer: 200 JSON (effective_sol_usd=150.0, underwater_count=3)

    Writer->>API: GET /embed/treasury_risk?sol_price_override=150&theme=dark
    API->>Engine: compute_treasury_stress(snapshot, 150.0)
    API->>Renderer: render_embed_html(card_id, study, treasury, theme)
    Renderer-->>API: Self-contained HTML with escaped inline SVG and attribution
    API-->>Writer: 200 text/html (Cache-Control no-cache)

    Writer->>API: GET /api/cards/treasury_risk.png?sol_price_override=150
    API->>Renderer: render_social_card_png(card_id, study, treasury)
    alt Cache hit in 24-entry OrderedDict LRU
        Renderer-->>API: Cached 1200x675 PNG bytes
    else Cache miss
        Renderer->>Renderer: Render Matplotlib Agg 1200x675 editorial PNG and evict LRU if > 24
        Renderer-->>API: Fresh 1200x675 PNG bytes
    end
    API-->>Writer: 200 image/png (Cache-Control public, max-age=60)
```

---

## 2. Data Sources & Pacing Architecture

Implemented in [data_collector.py](../src/launchlens/data_collector.py).

### 2.1 Three-Tier Zero-Leak CoinGecko Resolution

`resolve_api_tier()` inspects environment variables in priority order and returns a `(ApiTierInfo, auth_headers)` tuple. `ApiTierInfo` exposes only `{tier, coingecko_base_url, has_key}` — raw API keys are never stored on the model, written to snapshots, logged, or returned by `/api/health` or `/api/study`:

| Priority | Tier Name | Trigger Env Var | Base URL | Auth Header | CoinGecko Min Pacing |
| --- | --- | --- | --- | --- | ---: |
| 1 | `pro` | `COINGECKO_PRO_API_KEY` | `https://pro-api.coingecko.com/api/v3` | `x-cg-pro-api-key` | `0.4s` |
| 2 | `demo` | `COINGECKO_DEMO_API_KEY` | `https://api.coingecko.com/api/v3` | `x-cg-demo-api-key` | `2.5s` |
| 3 (default) | `public_zero_key` | *(none)* | `https://api.coingecko.com/api/v3` | *(none)* | `5.2s` |

### 2.2 Upstream Endpoints, Pacing & Retry Policy

- **GeckoTerminal v2 (`https://api.geckoterminal.com/api/v2`)**:
  - Minimum inter-request interval: `GECKOTERMINAL_MIN_INTERVAL_SEC = 3.2` seconds (monotonic clock paced via `_pace_geckoterminal()`).
  - Captures `6` cohorts (page 1, up to `20` deduplicated pools per cohort): `new_pools`, `pump-fun`, `pumpswap`, `raydium-launchlab`, `meteora-dbc`, and `letsbonk-fun`.
  - **Automatic Sparse-Cohort Fallback**: If the 6th cohort (`letsbonk-fun`) returns fewer than `5` pools, the collector automatically tries `FALLBACK_SIXTH_COHORTS` (`bags-fm`, `boop-fun`, `moonshot`) in order until `>= 5` pools are retrieved.
- **Solana Mainnet JSON-RPC (`https://api.mainnet-beta.solana.com`, override via `SOLANA_RPC_URL`)**:
  - Sends an honest client identity header: `User-Agent: LaunchLens/1.0` (never impersonates browser User-Agents).
  - Step 1: `getSlot` with `{"commitment": "confirmed"}` anchors the capture to an exact Mainnet slot (`#477,257,898` in the recorded evidence).
  - Step 2: Deduplicates all captured pool addresses and invokes `getMultipleAccounts` in batches of `SOLANA_RPC_BATCH_SIZE = 50` with `SOLANA_RPC_BATCH_INTERVAL_SEC = 0.4s` inter-batch sleep and `{"commitment": "confirmed", "encoding": "base64", "dataSlice": {"offset": 0, "length": 0}}`. The zero-length `dataSlice` confirms account existence, `owner` program ID, and `lamports` with minimal RPC bandwidth.
- **CoinGecko v3 (`_fetch_coingecko()`)**:
  - Fetches `/simple/price` (`solana,bitcoin,ethereum`), `/companies/public_treasury/solana`, `/coins/categories` (strictly filtered to `VERIFIED_NARRATIVE_CATEGORY_IDS` and explicitly dropping `EXCLUDED_CATEGORY_IDS = {"solana-ecosystem", "real-world-assets-rwa"}` plus any `market_cap <= 0`), and optional macro treasury totals for `/companies/public_treasury/bitcoin` and `/ethereum` (isolated in a graceful `try/except httpx.HTTPError` block so optional context never aborts the core Solana study).
- **Resilient Retry-After Backoff (`request_json_with_retry()`)**:
  - Handles HTTP `429`, `502`, `503`, `504` and transient `httpx.HTTPError` with up to `4` retries (CoinGecko / GeckoTerminal) or `3` retries (Solana RPC).
  - Parses numeric `Retry-After` headers (capped at `65.0s`) and otherwise falls back to exponential backoff (`min(base_backoff_sec * 2**attempt, 60.0)`).

---

## 3. Analytics Engine Formal Definitions

Implemented in [analytics_engine.py](../src/launchlens/analytics_engine.py) as pure deterministic functions over the captured snapshot.

### 3.1 Launchpad Survival & Graduated Lift

For each pool `p` in cohort `c` with reported liquidity reserve `R_p = reserve_usd` and cohort size `N_c`:

```text
is_survived_10k(p)   = (R_p >= 10_000.0)
is_survived_50k(p)   = (R_p >= 50_000.0)

survival_10k_pct(c)  = round(100.0 * sum(is_survived_10k(p) for p in c) / N_c, 1)
survival_50k_pct(c)  = round(100.0 * sum(is_survived_50k(p) for p in c) / N_c, 1)

graduated_vs_curve_lift_x = round(median(R_pumpswap) / median(R_pump_fun), 2)
```

- In the live `#477,257,898` study: `$29,775.27 / $2,088.44 = 14.26x`.
- Fallback rule: if either `pumpswap` or `pump-fun` reports a zero median reserve, `graduated_vs_curve_lift_x` falls back to `median(R_pumpswap) / median(non-zero non-PumpSwap cohort medians)`.

### 3.2 Pool Age-Bucket Lifecycle Decay

Pool age in hours is computed relative to snapshot capture timestamp `T_cap`:

```text
age_hours(p) = round(max((T_cap - pool_created_at(p)).total_seconds() / 3600.0, 0.0), 2)
```

Each pool with a valid `pool_created_at` timestamp is partitioned into five mutually exclusive age buckets:

| Bucket Label | Interval Condition (Hours) |
| --- | --- |
| `< 1h` | `age_hours < 1.0` |
| `1h - 6h` | `1.0 <= age_hours < 6.0` |
| `6h - 24h` | `6.0 <= age_hours < 24.0` |
| `1d - 7d` | `24.0 <= age_hours < 168.0` |
| `> 7d` | `age_hours >= 168.0` |

Each bucket reports `pool_count`, `survival_10k_pct`, `survival_50k_pct`, `median_reserve_usd`, and `avg_buy_ratio_pct` (averaged strictly over pools with at least one 24h transaction).

### 3.3 Order-Flow Buy Pressure & Dump-Alert Trigger

For 24-hour buy count `B_p`, sell count `L_p`, and 24-hour price change `price_change_24h_pct(p)`:

```text
buy_ratio_pct(p) = round(100.0 * B_p / (B_p + L_p), 2)   if (B_p + L_p) > 0
                 = None                                  if (B_p + L_p) == 0

is_dump_alert(p) = (buy_ratio_pct(p) is not None and buy_ratio_pct(p) < 25.0)
                   OR (price_change_24h_pct(p) <= -50.0)
```

Pools with zero 24-hour transactions (`buy_ratio_pct is None`) are never falsely flagged by the buy-ratio clause.

### 3.4 Strict Zero-Fabrication Public SOL Treasury Stress-Test Model

`compute_treasury_stress(snapshot, sol_price_override=None)` validates any override strictly within `[SOL_PRICE_MIN, SOL_PRICE_MAX] = [$10.0, $500.0]` (raising `ValueError` / HTTP `422` outside bounds). Let `P_live` be live SOL/USD, `P_eff` be the evaluated price (`P_live` or override), `H_i` be company `i`'s SOL holdings (`total_holdings`), and `E_i` be reported acquisition cost (`total_entry_value_usd`):

1. **Classification Partition (Mutually Exclusive)**:
   - **Exited (`H_i <= 0`)**: `cost_basis_status = "exited"`, `current_value_usd = 0.0`, and all six cost-basis fields (`entry_value_usd`, `avg_cost_per_sol`, `unrealized_pnl_usd`, `unrealized_pnl_pct`, `breakeven_sol_price`, `rally_needed_pct`) are strictly `None`.
   - **Undisclosed (`H_i > 0` and `E_i <= 0`)**: `cost_basis_status = "undisclosed"`, mark-to-market value `V_i` uses live reported `total_current_value_usd` (un-stressed) or `round(H_i * P_eff, 2)` (stressed), and all six cost-basis fields are strictly `None`. LaunchLens never imputes or estimates missing entry prices.
   - **Disclosed (`H_i > 0` and `E_i > 0`)**: `cost_basis_status = "disclosed"`, with exact formulas:

```text
V_i                  = round(raw_current_i, 2) if (not is_stressed and raw_current_i > 0) else round(H_i * P_eff, 2)
avg_cost_per_sol_i   = round(E_i / H_i, 2)
breakeven_sol_price  = avg_cost_per_sol_i
unrealized_pnl_usd_i = round(V_i - E_i, 2)
unrealized_pnl_pct_i = round((unrealized_pnl_usd_i / E_i) * 100.0, 2)
rally_needed_pct_i   = round(((breakeven_sol_price / P_eff) - 1.0) * 100.0, 2) if (P_eff > 0 and breakeven_sol_price > P_eff) else 0.0
```

2. **Disclosed-Only Aggregate P&L**: Aggregate entry value (`$936.03M`), aggregate unrealized P&L (`-$567.66M` / `-60.65%` at `$67.22`), `underwater_count`, and `above_water_count` sum strictly over `disclosed` firms so `undisclosed` holdings (`70.9%` of corporate SOL) cannot distort return percentages.

### 3.5 Non-RWA Narrative Velocity & Deterministic Editorial Brief

- **Sector Turnover Ratio**: For each verified non-RWA, non-zero category `k`:

```text
volume_to_mcap_pct(k) = round((volume_24h_usd_k / market_cap_usd_k) * 100.0, 2)
```

  Categories are sorted descending by `volume_to_mcap_pct`.
- **Deterministic Brief & X Thread (`build_editorial_brief()`)**: Generates `5` grounded `key_insights`, a complete Substack/Ghost Markdown report (`weekly_note_markdown`), and a `5`-post `x_thread` clamped via `_clamp_x_post(..., max_len=280)` so every post is guaranteed `<= 280` characters with CoinGecko and GeckoTerminal attribution embedded in Post 5 and the Markdown footer. Zero LLM hallucination risk: every number comes directly from `study` and `treasury`.

---

## 4. Writer Distribution Architecture & Security Controls

Implemented in [card_renderer.py](../src/launchlens/card_renderer.py) and [api.py](../src/launchlens/api.py).

### 4.1 Zero-Dependency Responsive HTML + Inline SVG Embeds (`/embed/{card_id}`)

- Supports 3 live card IDs (`VALID_CARD_IDS`): `launchpad_survival`, `treasury_risk`, and `narrative_pulse`.
- Supports `theme=light` (`#FAF9F5` Warm Newsprint) and `theme=dark` (`#141619` Dark Reading Room), plus `sol_price_override` (`10..500`) for `treasury_risk`.
- Emits standalone semantic HTML5 with inline `<svg viewBox="0 0 760 ...">`, zero external JS/CDN/font dependencies, and mandatory clickable CoinGecko + GeckoTerminal attribution links in the card footer.
- Every dynamic text node (company names, tickers, category labels, titles, timestamps) passes through `html.escape()` to prevent HTML/SVG injection.

### 4.2 Bounded 24-Entry LRU `1200x675` Social PNG Cards (`/api/cards/{card_id}.png`)

- Rendered server-side via headless `matplotlib` (`Agg` backend, `text.parse_math = False` so `$` currency symbols never trigger mathtext parsing) at exact `1200x675` (`16:9` X/Substack card resolution) with baked-in CoinGecko and GeckoTerminal attribution footers.
- Protected by a thread-safe (`threading.Lock`) bounded LRU cache (`OrderedDict`, `CARD_CACHE_MAX_ENTRIES = 24`) keyed on `(card_id, captured_at_utc, solana_slot, effective_sol_usd, pool_count, company_count)`. Evicts the least-recently-used entry whenever size exceeds `24`, preventing unbounded memory growth under arbitrary `sol_price_override` queries.
- Two additional `1600x900` two-panel editorial publication chart renderers (`render_launchpad_survival_study_chart` and `render_treasury_risk_map_chart`) generate static report artifacts under `docs/evidence/`.

### 4.3 Attribution-Stamped RFC 4180 CSV Export (`/api/export/csv`)

`build_study_csv()` emits UTF-8 RFC 4180 CSV (`\n` line terminator) containing:
1. Three `#` metadata/attribution comment lines naming CoinGecko (`https://www.coingecko.com/en/api`), GeckoTerminal (`https://www.geckoterminal.com`), capture UTC timestamp, Solana Mainnet slot, and live SOL/USD price.
2. Three cleanly delimited sections: `[LAUNCHPAD_COHORTS]`, `[PUBLIC_SOL_TREASURIES]`, and `[VERIFIED_POOLS]`.
3. Undisclosed treasury cost fields serialize as empty cells (`""`), never `0`, preserving zero-fabrication semantics in Excel, pandas, and R.

### 4.4 Path-Traversal & File-Type Containment

`_resolve_safe_file(base_dir, relative_name)` protects both static web assets (`/`, `/styles.css`, `/app.js`) and `/api/evidence/{filename:path}`:
- Rejects empty strings, null bytes (`\x00`), path separators (`/` and `\`), parent segments (`..`), and dotfiles (`.`).
- Resolves both `base_dir` and target via `Path.resolve()` and asserts `candidate.is_relative_to(base_resolved)` and `candidate != base_resolved`.
- `/api/evidence/{filename}` additionally enforces `ALLOWED_EVIDENCE_SUFFIXES = {".png", ".json", ".csv"}`, returning HTTP `400` for any other extension.

---

## 5. Complete API Reference (17 Concrete Routes)

Implemented via `11` FastAPI route handlers in [api.py](../src/launchlens/api.py) (with `{card_id}` expanding across the 3 live writer cards) plus FastAPI's interactive OpenAPI routes (`/docs`, `/openapi.json`; `/redoc` is also auto-served).

| # | Method | Route | Query Parameters | Response Type | Behavior & Caching |
| ---: | --- | --- | --- | --- | --- |
| 1 | `GET` | `/` | *(none)* | `text/html; charset=utf-8` | Serves Warm Newsprint Editorial Studio (`web/index.html`) |
| 2 | `GET` | `/styles.css` | *(none)* | `text/css; charset=utf-8` | Serves editorial stylesheet (`web/styles.css`) |
| 3 | `GET` | `/app.js` | *(none)* | `application/javascript; charset=utf-8` | Serves client-side desk controller (`web/app.js`) |
| 4 | `GET` | `/api/health` | *(none)* | `application/json` | Service status, secret-free `api_tier`, `solana_slot`, pool/company counts, attribution |
| 5 | `GET` | `/api/study` | *(none)* | `application/json` | Complete Launchpad Survival, Age Decay, 120-pool ledger, Narrative Pulse, Treasury Summary, embed metadata, attribution (memoized by snapshot `mtime`) |
| 6 | `GET` | `/api/treasury` | `sol_price_override` (`float`, optional, `10.0 <= x <= 500.0`) | `application/json` | Live or stress-tested 24-company SOL treasury table with zero-fabrication isolation (`422` if out of range) |
| 7 | `GET` | `/api/brief` | `sol_price_override` (`float`, optional, `10.0 <= x <= 500.0`) | `application/json` | Deterministic 5-point `key_insights`, Substack/Ghost `weekly_note_markdown`, 5-post `<= 280`-char `x_thread`, and HTML/Markdown embed snippets |
| 8 | `GET` | `/embed/launchpad_survival` | `theme` (`light` \| `dark`, default `light`), `sol_price_override` (optional, `10..500`) | `text/html; charset=utf-8` | Standalone responsive HTML + inline SVG embed for 6-launchpad survival (`Cache-Control: no-cache`) |
| 9 | `GET` | `/embed/treasury_risk` | `theme` (`light` \| `dark`, default `light`), `sol_price_override` (optional, `10..500`) | `text/html; charset=utf-8` | Standalone responsive HTML + inline SVG embed for disclosed SOL treasury risk (`Cache-Control: no-cache`) |
| 10 | `GET` | `/embed/narrative_pulse` | `theme` (`light` \| `dark`, default `light`), `sol_price_override` (optional, `10..500`) | `text/html; charset=utf-8` | Standalone responsive HTML + inline SVG embed for non-RWA Solana sector velocity (`Cache-Control: no-cache`) |
| 11 | `GET` | `/api/cards/launchpad_survival.png` | `sol_price_override` (optional, `10..500`) | `image/png` | `1200x675` Warm Newsprint social PNG (24-entry LRU cached, `Cache-Control: public, max-age=60`) |
| 12 | `GET` | `/api/cards/treasury_risk.png` | `sol_price_override` (optional, `10..500`) | `image/png` | `1200x675` Warm Newsprint social PNG reflecting live or stressed SOL price (24-entry LRU cached) |
| 13 | `GET` | `/api/cards/narrative_pulse.png` | `sol_price_override` (optional, `10..500`) | `image/png` | `1200x675` Warm Newsprint social PNG for non-RWA sector turnover (24-entry LRU cached) |
| 14 | `GET` | `/api/export/csv` | *(none)* | `text/csv; charset=utf-8` | Attachment download (`launchlens-solana-study.csv`) with `#` attribution header and 3 dataset sections |
| 15 | `GET` | `/api/evidence/{filename}` | *(path param; allowlist `.png`, `.json`, `.csv`)* | `image/png` \| `application/json` \| `text/csv` | Path-traversal-hardened serving of `docs/evidence/` artifacts (`400` on invalid path/extension, `404` if missing) |
| 16 | `GET` | `/docs` | *(none)* | `text/html` | Auto-generated Swagger UI interactive API documentation |
| 17 | `GET` | `/openapi.json` | *(none)* | `application/json` | Machine-readable OpenAPI 3.1 schema for all LaunchLens REST endpoints |

*Note*: Unknown `card_id` values on `/embed/{card_id}` or `/api/cards/{card_id}.png` return HTTP `404`. Missing snapshot files return HTTP `503` with recovery instructions.

---

## 6. Verification & Automated Testing Pipeline

- **Live Evidence Capture**: [capture_solana_analytics_study.py](../benchmarks/capture_solana_analytics_study.py) runs paced live capture (or `--from-snapshot` offline replay) to produce [live_analytics_snapshot.json](../data/live_analytics_snapshot.json), [launchlens-study.json](evidence/launchlens-study.json), [launchlens-cohorts.csv](evidence/launchlens-cohorts.csv), [launchpad_liquidity_survival_study.png](evidence/launchpad_liquidity_survival_study.png), and [solana_public_treasury_risk_map.png](evidence/solana_public_treasury_risk_map.png).
- **Deterministic Offline Test Suite**: [test_launchlens.py](../tests/test_launchlens.py) runs **33** automated pytest cases (`pytest -q`, `33 passed`) with zero external network dependencies, verifying:
  - 3-tier `resolve_api_tier()` zero-leak secret isolation (`pro`, `demo`, `public_zero_key`)
  - HTTP `429` `Retry-After` handling and honest `LaunchLens/1.0` User-Agent enforcement
  - Batched Solana RPC `getSlot` + `getMultipleAccounts` (`50`/batch + `dataSlice: {0, 0}`)
  - Sparse 6th-cohort automatic fallback (`letsbonk-fun` -> `bags-fm`)
  - Survival rates, graduated lift math, age-bucket partitioning, and dump-alert boundary behavior
  - Zero-fabrication treasury isolation (`undisclosed` vs `exited` vs `disclosed`) and stress tests at `$25`, `$68`, `$200`, plus out-of-bounds rejection
  - Non-RWA & broken `solana-ecosystem` defensive filtering
  - Editorial brief generation and strict `<= 280`-character X thread enforcement
  - Light/dark `/embed/{card_id}` rendering + HTML entity escaping, `1200x675` & `1600x900` PNG magic bytes/dimensions, bounded `24`-entry LRU cache eviction, RFC 4180 CSV attribution, and path-traversal `400` rejections.

---

## 7. Known Limitations & Methodological Boundaries

1. **Point-in-Time Cohort Sampling (`n = 20` Pools per Venue)**: Each launchpad cohort samples page 1 (`20` active pools, `120` total across 6 venues) from GeckoTerminal v2 at the capture slot (`#477,257,898`) rather than indexing every historical pool ever created on Solana. Because venues sort page 1 by active/recent pool ranking, older age buckets (`1d - 7d`, `> 7d`) naturally reflect survivorship bias alongside genuine liquidity retention.
2. **Undisclosed Corporate Treasury Cost Basis (`14 / 22` Active Firms)**: CoinGecko's `/companies/public_treasury/solana` endpoint reports `total_entry_value_usd: 0` for 14 active holders controlling `13.34M SOL` (`70.9%` of corporate holdings, including `#1 Forward Industries` and `#2 DeFi Development Corp.`). Aggregate unrealized P&L (`-60.65%` / `-$567.66M`) strictly covers the `8` cost-disclosed firms (`5.48M SOL`); LaunchLens refuses to infer or fabricate missing acquisition costs.
3. **CoinGecko `solana-ecosystem` `$0` Market Cap Quirk**: In live `/coins/categories` responses, `solana-ecosystem` currently returns `market_cap: 0`. LaunchLens excludes `solana-ecosystem` and any category with `market_cap <= 0` so turnover velocity (`Volume / Market Cap`) never divides by zero or reports distorted rankings.
4. **GeckoTerminal `meteora-dbc` Reported Reserve Behavior**: For `meteora-dbc` Dynamic Bonding Curve pools, GeckoTerminal currently reports `reserve_in_usd: 0` on 19 of 20 active pools despite active 24h trading volume (`$309.8K` aggregate across the cohort). LaunchLens retains the exact upstream metric and flags this indexing nuance rather than synthesizing virtual curve reserves.
5. **Mean Reserve Outlier Skew**: Single-pool reserve outliers (for example, `SAFE / WBTC` on `LetsBonk.fun` reporting `$60.27M` reserve on `$15.6K` 24h volume) can inflate cohort means by three orders of magnitude. All headline LaunchLens comparisons therefore rely on cohort medians and `$10K` / `$50K` threshold survival rates.
6. **No Wallet-Level Insider or Deployer Attribution**: Dump-alert flags (`buy_ratio_pct < 25%` or `price_change_24h_pct <= -50%`) measure pool-level order-flow imbalance and drawdown severity from public market telemetry. LaunchLens does not attempt wallet clustering, sniping attribution, or allegations of insider intent.

---

[Data provided by CoinGecko](https://www.coingecko.com/en/api) | [On-chain data provided by GeckoTerminal](https://www.geckoterminal.com)

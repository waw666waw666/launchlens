# LaunchLens

**Solana Launchpad Liquidity Survival Study, Public SOL Treasury Cost-Basis Risk Engine, and Embeddable Writer Chart Studio**

[Data provided by CoinGecko](https://www.coingecko.com/en/api) | [On-chain data provided by GeckoTerminal](https://www.geckoterminal.com)

> *"This track's lens: is the insight original and accurate, and would people share it?"*

LaunchLens is an open-source, zero-key-ready data journalism platform built for the Solana ecosystem. Rather than republishing raw token tickers or static price tables, LaunchLens combines **GeckoTerminal v2** Solana launchpad pool cohorts, **Solana Mainnet JSON-RPC** account verification, and **CoinGecko v3** corporate treasury and sector feeds to answer two concrete market questions that traders, founders, and newsletter writers actually share:

1. **Where does Solana launchpad liquidity actually survive?** Across 120 live pools spanning six Solana launchpad stages (120/120 verified on-chain at Solana Mainnet Slot `#477,257,898`), only **13.3%** sustain `>= $10K` liquidity and **7.5%** sustain `>= $50K` depth, while graduated PumpSwap pools deliver a **14.26x** median reserve lift over Pump.fun bonding curves.
2. **Who is underwater in public SOL corporate treasuries, and who is hiding their cost basis?** Across 24 publicly traded SOL treasury companies holding **18.82M SOL** (`$1.26B`, **3.17%** of SOL supply), **8 of 8** cost-disclosed firms sit underwater at `$67.22` SOL (`-60.65%` aggregate, `-$567.66M` unrealized loss), while **14** active holders accounting for **70.9%** of corporate SOL report `$0` entry cost in CoinGecko and are strictly isolated as `undisclosed` with zero fabricated cost assumptions.

Every finding ships inside a Warm Newsprint editorial web desk (`web/`) paired with drop-in `<iframe>` SVG widgets, `1200x675` publication PNG social cards, a deterministic grounded Weekly Research Brief + 5-post X thread generator, and an attribution-stamped RFC 4180 CSV export.

---

## Lead Empirical Findings (Live Solana Mainnet Slot `#477,257,898`)

- **Snapshot Timestamp (UTC)**: `2026-12-04T05:35:28Z`
- **Solana Mainnet Slot**: `#477,257,898` (`120 / 120` unique pool accounts confirmed via batched `getMultipleAccounts`)
- **Live Reference Prices**: `SOL $67.22` (`-2.39%` 24h) | `BTC $51,731.00` | `ETH $1,571.63`
- **Collection Tier**: `public_zero_key` (zero paid API keys required to reproduce end-to-end)
- **Full Machine-Readable Evidence**: [launchlens-study.json](docs/evidence/launchlens-study.json) | [launchlens-cohorts.csv](docs/evidence/launchlens-cohorts.csv)

### 1. The Solana Launchpad Graduation Cliff (6 Cohorts, 120 RPC-Verified Pools)

| Launchpad Cohort | Lifecycle Stage | Pools (RPC Verified) | >= $10K Survival | >= $50K Survival | Median Reserve | Mean Reserve | 24h Volume | Median Age | Avg Buy Ratio | Dump Alerts |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **PumpSwap** | Graduated AMM | 20 / 20 | **60.0%** (12) | **40.0%** (8) | **$29,775.27** | $493,285.97 | **$106,964,497.07** | 25.86h | 63.9% | 5 (25.0%) |
| **Solana New Pools** | Fresh Launches | 20 / 20 | 15.0% (3) | 0.0% (0) | $1,680.04 | $4,577.22 | $47,300.17 | 0.07h | 62.6% | 3 (15.0%) |
| **LetsBonk.fun** | Community Launchpad | 20 / 20 | 5.0% (1) | 5.0% (1) | $1,899.58 | $3,015,109.75 | $379,447.28 | 8.64h | 53.0% | 0 (0.0%) |
| **Pump.fun** | Bonding Curve | 20 / 20 | 0.0% (0) | 0.0% (0) | $2,088.44 | $2,108.29 | $2,697,007.99 | 9.16h | 51.0% | 5 (25.0%) |
| **Raydium LaunchLab** | Launchpad Curve | 20 / 20 | 0.0% (0) | 0.0% (0) | $2,003.62 | $2,208.08 | $551,454.91 | 6.61h | 55.7% | 3 (15.0%) |
| **Meteora DBC** | Dynamic Bonding Curve | 20 / 20 | 0.0% (0) | 0.0% (0) | $0.00 | $142.08 | $309,778.43 | 12.80h | 49.4% | 0 (0.0%) |
| **All Cohorts** | **6 Launchpad Stages** | **120 / 120** | **13.3%** (16) | **7.5%** (9) | **14.26x Lift** | -- | **$110,949,485.85** | -- | -- | **16 (13.3%)** |

Key takeaways from the launchpad cohort audit:

- **Graduation is the liquidity divider**: `PumpSwap` (`60.0%` `>= $10K`, `40.0%` `>= $50K`, `$29,775.27` median reserve, `$106.96M` 24h volume) accounts for **96.4%** of observed 24h trading volume across the 120-pool study and delivers a **14.26x** median reserve lift over `Pump.fun` bonding curves (`0.0%` `>= $10K`, `$2,088.44` median reserve).
- **Order-flow distribution stress is widespread**: **16 of 120** studied pools (`13.3%`) trigger LaunchLens dump alerts (`buy_ratio_pct < 25%` or `price_change_24h_pct <= -50%`), including 5 pools on `Pump.fun` (such as `SXM / SPCX` at `3.28%` buy ratio and `WIFSANTA / SOL` at `6.63%` buy ratio), 5 on `PumpSwap`, 3 on `Solana New Pools`, and 3 on `Raydium LaunchLab`.
- **Why medians beat averages**: `LetsBonk.fun` prints a `$3,015,109.75` mean reserve solely due to one outlier (`SAFE / WBTC` reporting `$60.27M` reserve on `$15.6K` volume), whereas its true typical pool sits at `$1,899.58` median reserve and `5.0%` `>= $10K` survival. LaunchLens anchors every headline comparison on medians and threshold survival rates.

### 2. Pool Age-Bucket Liquidity Retention Curve

| Pool Age Bucket | Pool Count | >= $10K Survival | >= $50K Survival | Median Reserve | Avg 24h Buy Ratio |
| --- | ---: | ---: | ---: | ---: | ---: |
| `< 1h` | 20 | 15.0% | 0.0% | $1,680.04 | 62.6% |
| `1h - 6h` | 23 | 4.3% | 0.0% | $1,847.84 | 53.4% |
| `6h - 24h` | 64 | 6.2% | 6.2% | $1,879.95 | 54.0% |
| `1d - 7d` | 12 | 58.3% | 33.3% | $29,697.28 | 60.0% |
| `> 7d` | 1 | 100.0% | 100.0% | $146,469.06 | 54.7% |

Fresh launches enter with optimistic buy flow (`62.6%` avg buy ratio under 1 hour), suffer severe mid-lifecycle attrition between 1h and 24h (`4.3%` to `6.2%` `>= $10K` survival across 87 pools), and exhibit sharp survivorship selection past 24 hours (`58.3%` `>= $10K` survival and `$29,697.28` median reserve in the `1d - 7d` bucket).

### 3. Public SOL Corporate Treasury Cost-Basis Risk (Strict Zero-Fabrication)

Across **24** public companies tracked in CoinGecko's Solana treasury registry (**22 active holders**, **2 exited zero-holding firms**: `Remixpoint` `3825.T` and `SkyAI Inc` `SKYA.US`), corporate balance sheets hold **18,822,495.38 SOL** worth **$1,264,333,731.50** (`$1.26B`, **3.17%** of total SOL supply). For cross-asset scale, CoinGecko reports `181` public BTC treasury firms (`1,282,958.22 BTC`, `$66.28B`, `6.11%` dominance) and `35` public ETH treasury firms (`8,140,954.23 ETH`, `$12.79B`, `6.66%` dominance).

**All 8 Cost-Disclosed Public SOL Holders (`5,483,979.67 SOL` / `29.1%` of Corporate SOL — 8/8 Underwater at `$67.22` SOL):**

| Company | Ticker | Country | SOL Held | Disclosed Entry Cost | Avg Cost / SOL | Current Value | Unrealized P&L | P&L % | Breakeven SOL | Rally Needed |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Upexi | UPXI.US | US | 2,173,204.00 | $325,341,218.00 | $149.71 | $145,977,197.35 | -$179,364,020.65 | -55.13% | $149.71 | +122.72% |
| Solana Company | HSDT.US | US | 2,064,717.00 | $455,149,000.00 | $220.44 | $138,689,971.57 | -$316,459,028.43 | -69.53% | $220.44 | +227.94% |
| Galaxy Digital Holdings Ltd | GLXY.US | US | 760,835.00 | $96,870,000.00 | $127.32 | $51,106,366.89 | -$45,763,633.11 | -47.24% | $127.32 | +89.41% |
| BitGo Holdings | BTGO.US | US | 318,375.00 | $34,833,000.00 | $109.41 | $21,385,700.65 | -$13,447,299.35 | -38.61% | $109.41 | +62.76% |
| KIDZ AI Inc (formerly Classover Holdings) | KIDZ.US | US | 57,793.00 | $8,550,000.00 | $147.94 | $3,882,037.84 | -$4,667,962.16 | -54.60% | $147.94 | +120.08% |
| WIZE Inc (formerly Mobcast Holdings Inc.) | 3664.T | JP | 50,811.67 | $5,796,190.66 | $114.07 | $3,413,092.00 | -$2,383,098.66 | -41.11% | $114.07 | +69.70% |
| Torrent Capital | TORR.V | CA | 40,039.00 | $6,483,925.95 | $161.94 | $2,689,476.46 | -$3,794,449.49 | -58.52% | $161.94 | +140.91% |
| Linekong Interactive Group Co., Ltd | 8267.HK | CN | 18,205.00 | $3,003,825.00 | $165.00 | $1,222,855.69 | -$1,780,969.31 | -59.29% | $165.00 | +145.46% |
| **Disclosed Subtotal (8 Firms)** | -- | -- | **5,483,979.67** | **$936,027,159.61** | -- | **$368,366,698.45** | **-$567,660,461.16** | **-60.65%** | **8/8 Underwater** | -- |

**Undisclosed-Cost Transparency Isolation (`14` Active Firms, `13,338,515.71 SOL` / `70.9%` of Corporate SOL):**

Fourteen active public holders — led by `#1 Forward Industries` (`FWDI.US`, **8,727,694 SOL** / `$586.25M` / `1.472%` supply), `#2 DeFi Development Corp.` (`DFDV.US`, **2,600,948 SOL** / `$174.71M` / `0.439%` supply), `Yueda Digital Holding` (`749,965 SOL`), `SOL Strategies` (`533,040 SOL`), and `Phoenix Group PLC` (`508,074 SOL`) — return `total_entry_value_usd: 0` in CoinGecko's treasury registry. LaunchLens enforces a strict **zero-fabrication rule**: all six cost-basis and P&L fields are emitted as `null` / `Undisclosed` and excluded from aggregate drawdown calculations.

**Live Stress-Test Thresholds (`GET /api/treasury?sol_price_override=<10..500>`):**

- At `$25` SOL: 24-firm portfolio drops to `$0.47B`; disclosed P&L falls to `-85.35% (-$798.93M)` (`8/8` underwater).
- At `$120` SOL: 24-firm portfolio rises to `$2.26B`; `BitGo` (`$109.41`) and `WIZE` (`$114.07`) cross breakeven (`6/8` underwater, `-29.69%` net).
- At `$150` SOL: `Galaxy Digital` (`$127.32`), `KIDZ AI` (`$147.94`), and `Upexi` (`$149.71`) cross breakeven (`3/8` underwater, `-12.12%` net).
- At `$200` SOL: 24-firm portfolio reaches `$3.76B`; aggregate disclosed P&L turns positive at `+17.18% (+$160.77M)`, leaving only `Solana Company` (`$220.44` breakeven) underwater (`1/8`).

### 4. Verified Non-RWA Solana Narrative Velocity (7 Categories)

LaunchLens intentionally excludes `real-world-assets-rwa` (avoiding tokenized-stock / RWA overlap) and filters out `solana-ecosystem` (which currently reports `$0` market cap in CoinGecko's `/coins/categories` response), ranking seven verified non-zero Solana ecosystem sectors by 24h turnover velocity (`Volume / Market Cap`):

| Category | CoinGecko ID | Market Cap (USD) | 24h Volume (USD) | 24h Change | 24h Vol / MCap Turnover |
| --- | --- | ---: | ---: | ---: | ---: |
| Solana Meme | `solana-meme-coins` | $1,804,667,087.95 | $632,140,275.50 | -6.12% | **35.03%** |
| AI Agent Launchpad | `ai-agent-launchpad` | $723,709,177.29 | $167,651,490.84 | -5.94% | **23.17%** |
| Pump.fun Ecosystem | `pump-fun` | $727,345,270.16 | $152,582,477.47 | -6.78% | **20.98%** |
| Decentralized Finance (DeFi) | `decentralized-finance-defi` | $52,757,234,376.51 | $8,446,641,140.69 | -4.14% | **16.01%** |
| AI Agents | `ai-agents` | $2,526,530,676.10 | $344,719,689.75 | -4.00% | **13.64%** |
| DePIN | `depin` | $6,918,204,594.26 | $739,585,957.32 | -4.56% | **10.69%** |
| Solana Token-2022 | `token-2022` | $36,964,277.64 | $1,425,839.32 | +0.97% | **3.86%** |

---

## Visual Walkthrough & Publication Artifacts

**Editorial Video Walkthrough (< 3:00 runtime)**: [Watch demo/demo-video.mp4](demo/demo-video.mp4)

### Publication Charts (`1600x900` Warm Newsprint Editorial Renders)

Generated directly from live verified data via `benchmarks/capture_solana_analytics_study.py` with baked-in CoinGecko and GeckoTerminal attribution:

![Solana Launchpad Graduation Cliff: Survival Rates and Liquidity Decay](docs/evidence/launchpad_liquidity_survival_study.png)

![Public Solana Corporate Treasuries: Disclosed Drawdowns vs Undisclosed Holdings](docs/evidence/solana_public_treasury_risk_map.png)

### Interactive Web Studio Screenshots (`1920x1080`)

**1. Launchpad Survival Desk (Warm Newsprint Light Mode)** — Headline KPI strip, clickable 6-launchpad survival exhibit, age-bucket retention and buy-ratio curve, and searchable/filterable 120-pool ledger with dump-alert isolation:

![LaunchLens Launchpad Survival Desk — Light Mode](demo/screenshots/01-launchpad-survival-light.png)

**2. Public SOL Treasury Risk & Interactive Stress-Test Desk** — Live `$25`–`$200` SOL price slider (API supports `$10`–`$500`), scenario presets (`-30% Crash`, `Live Spot`, `$120 Rally`, `$200 Bull`), disclosed-cost comparison bars, Solana narrative turnover pulse, and full 24-company registry separating `disclosed`, `undisclosed`, and `exited` statuses:

![LaunchLens Public SOL Treasury Risk Stress Test — Light Mode](demo/screenshots/02-treasury-risk-stress-light.png)

**3. Writer Embeds & X Thread Studio** — Live responsive `<iframe>` preview for all 3 embed cards (`launchpad_survival`, `treasury_risk`, `narrative_pulse`), one-click HTML / Markdown embed copy, and grounded 5-post X thread (`<= 280` chars per post):

![LaunchLens Writer Embeds and X Thread Studio — Light Mode](demo/screenshots/03-writer-embeds-brief-light.png)

**4. Publication `1200x675` Social PNG Preview & Weekly Research Brief** — Toggle between live `<iframe>` and server-rendered `1200x675` PNG cards alongside the deterministic Substack/Ghost Markdown research brief:

![LaunchLens 1200x675 Social PNG Card and Weekly Brief — Light Mode](demo/screenshots/04-social-card-weekly-brief-light.png)

**5. Dark Reading Room Mode (`#141619`)** — Full editorial dark theme preserving contrast, tabular numerics, and theme-aware `/embed/{card_id}?theme=dark` parity:

![LaunchLens Launchpad Survival Desk — Dark Mode](demo/screenshots/05-launchpad-survival-dark.png)

---

## How CoinGecko API is Used

LaunchLens treats **CoinGecko v3** and **GeckoTerminal v2** as first-class analytical sources with strict secret isolation, disciplined pacing, and transparent handling of real-world API edge cases.

### Exact Endpoints Consumed

| Source | Endpoint | Analytical Purpose |
| --- | --- | --- |
| **GeckoTerminal v2** | `GET /api/v2/networks/solana/new_pools?page=1` | Fresh Solana launch cohort (`20` pools) |
| **GeckoTerminal v2** | `GET /api/v2/networks/solana/dexes/pump-fun/pools?page=1` | Pump.fun bonding-curve cohort (`20` pools) |
| **GeckoTerminal v2** | `GET /api/v2/networks/solana/dexes/pumpswap/pools?page=1` | PumpSwap graduated AMM cohort (`20` pools) |
| **GeckoTerminal v2** | `GET /api/v2/networks/solana/dexes/raydium-launchlab/pools?page=1` | Raydium LaunchLab curve cohort (`20` pools) |
| **GeckoTerminal v2** | `GET /api/v2/networks/solana/dexes/meteora-dbc/pools?page=1` | Meteora Dynamic Bonding Curve cohort (`20` pools) |
| **GeckoTerminal v2** | `GET /api/v2/networks/solana/dexes/letsbonk-fun/pools?page=1` | LetsBonk.fun community launchpad cohort (`20` pools; falls back to `bags-fm`, `boop-fun`, or `moonshot` if `< 5` pools) |
| **CoinGecko v3** | `GET /api/v3/simple/price?ids=solana,bitcoin,ethereum&vs_currencies=usd&include_24hr_change=true&include_24hr_vol=true` | Live spot reference pricing for SOL, BTC, and ETH |
| **CoinGecko v3** | `GET /api/v3/companies/public_treasury/solana` | All `24` public corporate SOL treasury holdings, entry values, current values, and supply share |
| **CoinGecko v3** | `GET /api/v3/companies/public_treasury/bitcoin` and `/ethereum` | Optional cross-asset corporate treasury macro context |
| **CoinGecko v3** | `GET /api/v3/coins/categories` | Verified non-RWA Solana sector market caps, 24h volumes, and 24h deltas |

### 3-Tier Auto-Detection (Zero-Key -> Demo -> Pro)

`resolve_api_tier()` in `src/launchlens/data_collector.py` automatically inspects environment variables without ever serializing secrets into `ApiTierInfo`, snapshots, or HTTP responses:

1. **Tier 1 (`pro`)**: If `COINGECKO_PRO_API_KEY` is set -> routes to `https://pro-api.coingecko.com/api/v3` with `x-cg-pro-api-key` header and `0.4s` pacing.
2. **Tier 2 (`demo`)**: Else if `COINGECKO_DEMO_API_KEY` is set -> routes to `https://api.coingecko.com/api/v3` with `x-cg-demo-api-key` header and `2.5s` pacing.
3. **Tier 3 (`public_zero_key`, default)**: If neither key is set -> routes to `https://api.coingecko.com/api/v3` with `5.2s` CoinGecko pacing, `3.2s` GeckoTerminal pacing, and HTTP `429`/`502`/`503`/`504` `Retry-After` exponential backoff.

### Non-RWA Focus & Live API Quirks Discovered

- **Strict non-RWA category filtering**: `EXCLUDED_CATEGORY_IDS` explicitly drops `real-world-assets-rwa` so the narrative pulse remains 100% focused on native Solana memecoin, launchpad, AI agent, DeFi, DePIN, and Token-2022 turnover.
- **Broken `$0` `solana-ecosystem` category quirk**: Live inspection of `/coins/categories` showed `solana-ecosystem` returning `market_cap: 0`. LaunchLens filters out `solana-ecosystem` and any `market_cap <= 0` category so zero-value denominators never corrupt turnover ratios.
- **Undisclosed `0` entry-cost quirk in `/companies/public_treasury/solana`**: `14` of `22` active SOL treasury holders (representing `70.9%` of corporate SOL) report `total_entry_value_usd: 0` because corporate filings do not always disclose acquisition cost. LaunchLens detects `raw_entry <= 0` and classifies those firms as `undisclosed` (`null` P&L and breakeven) instead of misreporting `+infinity` returns or guessing entry prices.

---

## How Solana is Used

LaunchLens verifies and analyzes native Solana Mainnet state and launchpad mechanics rather than treating Solana as an abstract ticker symbol:

1. **Direct Solana Mainnet JSON-RPC On-Chain Verification**: During every live capture (`verify_pools_on_solana_rpc()`), LaunchLens queries `https://api.mainnet-beta.solana.com` (configurable via `SOLANA_RPC_URL`) using an honest `User-Agent: LaunchLens/1.0` header:
   - Calls `getSlot` (`commitment: "confirmed"`) to anchor the study to an exact Mainnet slot (`#477,257,898`).
   - Calls batched `getMultipleAccounts` (`50` addresses per batch, `0.4s` inter-batch pacing, `encoding: "base64"`, `dataSlice: {"offset": 0, "length": 0}`) to verify every single pool address exists on-chain without downloading heavy account payload blobs.
   - Records `on_chain_verified` and the exact on-chain `owner_program` for all **120 / 120** pools (`100%` verified across 5 Solana AMM/launchpad programs):
     - `LanMV9sAd7wArD4vJFi2qDdfnVhFxYSUg6eADduJ3uj` (`40` pools: `20` Raydium LaunchLab + `20` LetsBonk.fun — confirming on-chain that LetsBonk.fun launches run on the Raydium LaunchLab program)
     - `6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P` (`33` pools: `20` Pump.fun + `13` Solana New Pools)
     - `pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA` (`23` pools: `20` PumpSwap + `3` Solana New Pools)
     - `dbcij3LWUppWqq96dh6gJWwBifmcGfLSB5D4DuSMaqN` (`23` pools: `20` Meteora DBC + `3` Solana New Pools)
     - `cpamdpZCGKUy5JxQXB4dcpGPiikHawvSWAd6mEn1sGG` (`1` pool from Solana New Pools)
2. **Solana Launchpad Graduation Microstructure**: Quantifies liquidity retention across Solana's bonding-curve-to-AMM pipeline (`Pump.fun` -> `PumpSwap`, `Raydium LaunchLab`, `Meteora DBC`, `LetsBonk.fun`), showing why graduation creates a 14.26x median liquidity jump while pre-graduation curve pools cluster around `$1.9K–$2.1K`.
3. **Corporate SOL Balance-Sheet Sensitivity**: Models how SOL spot price moves (`$10`–`$500`) shift mark-to-market solvency and breakeven thresholds across `18.82M SOL` (`3.17%` of Solana supply) held by publicly listed corporate treasuries.

---

## Quickstart (Zero Paid API Keys Required)

### 1. Install

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -e ".[dev]"
```

Optional: copy `.env.example` to `.env` if you want to plug in a CoinGecko Demo/Pro key or custom `SOLANA_RPC_URL`. With no `.env`, LaunchLens runs immediately on the recorded live Mainnet snapshot and zero-key public endpoints.

### 2. Run the Editorial Studio & Live Embed Server

```bash
# Option A: Uvicorn directly
uvicorn launchlens.api:app --host 127.0.0.1 --port 8089

# Option B: Installed CLI entrypoint
launchlens-server
```

Open `http://127.0.0.1:8089` in your browser.

### 3. Try the Writer Embed, Social PNG, and CSV Endpoints

```bash
# Live responsive SVG chart widget for Substack / Ghost / Notion / blogs
http://127.0.0.1:8089/embed/launchpad_survival
http://127.0.0.1:8089/embed/treasury_risk?sol_price_override=150&theme=dark
http://127.0.0.1:8089/embed/narrative_pulse

# Server-rendered 1200x675 publication PNG social cards (bounded 24-entry LRU cache)
http://127.0.0.1:8089/api/cards/launchpad_survival.png
http://127.0.0.1:8089/api/cards/treasury_risk.png?sol_price_override=120
http://127.0.0.1:8089/api/cards/narrative_pulse.png

# Complete grounded research dataset (RFC 4180 CSV with attribution comments)
http://127.0.0.1:8089/api/export/csv
```

### 4. Re-Capture Live Solana Data & Regenerate All Charts

```bash
# Full live capture (GeckoTerminal v2 + Solana Mainnet RPC + CoinGecko v3)
python benchmarks/capture_solana_analytics_study.py

# Or deterministically rebuild JSON, CSV, and 1600x900 PNGs from saved snapshot
python benchmarks/capture_solana_analytics_study.py --from-snapshot
```

### 5. Run the Automated Test Suite

```bash
pytest -q
# Verified: 33 passed (100% deterministic offline test suite)
```

---

## Architecture Overview

See [docs/architecture.md](docs/architecture.md) for the complete system design, formal mathematical definitions, request sequence diagrams, pacing parameters, and full API reference.

```mermaid
flowchart TD
    GT["GeckoTerminal v2 API (6 Solana Cohorts)"] --> COL["LaunchLensDataCollector (Paced 3-Tier Adapter)"]
    RPC["Solana Mainnet JSON-RPC (getSlot + getMultipleAccounts)"] --> COL
    CG["CoinGecko v3 API (Spot, Public Treasuries, Categories)"] --> COL
    COL --> SNAP["Live Snapshot JSON (data/live_analytics_snapshot.json)"]
    SNAP --> ENG["Analytics Engine (Survival, Age Decay, Treasury Stress, Brief)"]
    ENG --> API["FastAPI Server (src/launchlens/api.py on :8089)"]
    ENG --> REN["Card and Chart Renderer (1200x675 PNG LRU + Inline SVG)"]
    REN --> API
    API --> WEB["Warm Newsprint Editorial Desk (web/)"]
    API --> EMB["Writer Distribution (/embed/*, /api/cards/*.png, /api/export/csv)"]
```

---

## Honest Methodology & Limitations

- **Point-in-Time Cohort Sampling (`n = 20` per venue)**: Each launchpad cohort captures page 1 (`20` pools) from GeckoTerminal v2 at the snapshot slot rather than an exhaustive historical census of every Solana token ever launched. Survival percentages reflect active cohort snapshots at Slot `#477,257,898`.
- **Strict Undisclosed Cost-Basis Transparency**: `14` of `22` active corporate SOL holders report `$0` entry cost in CoinGecko (`70.9%` of corporate SOL). Aggregate unrealized P&L (`-60.65%`) applies exclusively to the `8` cost-disclosed firms; LaunchLens never estimates missing corporate cost bases.
- **Meteora DBC Reported Reserve Quirk**: GeckoTerminal currently reports `reserve_in_usd: 0` for 19 of 20 active `meteora-dbc` bonding-curve pools despite active 24h trading volume (`$309.8K` total across the 20 pools). LaunchLens preserves the exact upstream value and flags this upstream indexing nuance rather than fabricating reserves.
- **No Wallet-Level Insider Attribution**: Dump alerts identify severe sell-flow skew (`buy_ratio_pct < 25%`) or sharp 24h drawdowns (`<= -50%`) from pool-level market telemetry; they do not make claims about specific deployer or insider wallet identities.

---

## License

Released under the [MIT License](LICENSE).

---

[Data provided by CoinGecko](https://www.coingecko.com/en/api) | [On-chain data provided by GeckoTerminal](https://www.geckoterminal.com)

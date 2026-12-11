# Superteam Earn Submission Draft — LaunchLens

- **Track**: `Long Tail: Analytics, Data & Media with CoinGecko Data`
- **Listing Slug**: `long-tail-analytics-data-and-media-with-coingecko-data`
- **Listing ID**: `bd0abb73-bc1e-4048-a3c8-1de998bd7d52`
- **Listing URL**: `https://superteam.fun/earn/listing/long-tail-analytics-data-and-media-with-coingecko-data`
- **Attribution**: [Data provided by CoinGecko](https://www.coingecko.com/en/api) | [On-chain data provided by GeckoTerminal](https://www.geckoterminal.com)

> **Pre-Submit Checklist**: Replace `https://github.com/waw666waw666/launchlens`, `[DEMO_VIDEO_URL]`, and `https://github.com/waw666waw666/launchlens` (optional if self-hosted) with live public links before submitting. All metrics below are verified from Solana Mainnet Slot `#477,257,898` (`2026-12-04T05:35:28Z`, SOL `$67.22`) and `33/33` passing offline tests (`pytest -q`).

---

## Field 1: `Public GitHub repository`

```text
https://github.com/waw666waw666/launchlens
```

*(Optional live instance URL, if deployed alongside the repository: `https://github.com/waw666waw666/launchlens`)*

---

## Field 2: `Demo video, up to 3 minutes (YouTube, Loom or X), viewable by anyone with the link`

```text
[DEMO_VIDEO_URL]
```

*(Local source video artifact in repo: `demo/demo-video.mp4`, under 3:00 runtime, 1080p walkthrough covering live Solana launchpad survival findings, interactive SOL treasury stress testing, writer `<iframe>` + `1200x675` PNG cards, and deterministic X thread / Weekly Brief publishing.)*

---

## Field 3: `Project name and one-line pitch`

```text
LaunchLens — Open-source Solana data-journalism studio combining GeckoTerminal launchpad survival cohorts, Solana Mainnet RPC verification, and CoinGecko public SOL treasury cost-basis stress testing with drop-in writer embeds, 1200x675 social cards, and grounded X threads.
```

---

## Field 4: `What role does Coingecko API play in your project?`

```text
CoinGecko v3 and GeckoTerminal v2 form the primary analytical data backbone of LaunchLens, operating cleanly through a 3-tier zero-leak adapter (COINGECKO_PRO_API_KEY -> COINGECKO_DEMO_API_KEY -> public zero-key default) with disciplined monotonic pacing (>= 5.2s CoinGecko zero-key, >= 3.2s GeckoTerminal) and HTTP 429 Retry-After backoff so anyone can reproduce the entire study without paid keys.

1. GeckoTerminal v2 Multi-Launchpad Survival Study: LaunchLens queries six live Solana launchpad cohorts — /networks/solana/new_pools plus /networks/solana/dexes/{dex}/pools for pump-fun, pumpswap, raydium-launchlab, meteora-dbc, and letsbonk-fun (with automatic fallback to bags-fm, boop-fun, or moonshot if a venue is sparse). Across 120 live pools captured at Slot #477,257,898, LaunchLens computes >= $10K and >= $50K liquidity survival rates (13.3% and 7.5% overall), the 14.26x median reserve lift of graduated PumpSwap pools ($29,775) over Pump.fun bonding curves ($2,088), a 5-stage age-bucket decay curve (<1h to >7d), and order-flow dump alerts (16/120 pools flagging buy ratio < 25% or 24h drawdown <= -50%).

2. CoinGecko v3 Public SOL Corporate Treasury Risk Engine: LaunchLens ingests /companies/public_treasury/solana (24 tracked public firms holding 18.82M SOL / $1.26B / 3.17% of supply) alongside /simple/price (SOL, BTC, ETH) and optional /companies/public_treasury/bitcoin and /ethereum context. We apply a strict zero-fabrication rule: the 8 cost-disclosed firms are scored for unrealized P&L (-60.65% / -$567.66M aggregate, 8/8 underwater at $67.22 SOL, led by Solana Company at -69.53% and $220.44 breakeven) and power an interactive $10-$500 SOL stress-test slider, while the 14 active firms reporting $0 entry cost (including Forward Industries at 8.73M SOL and DeFi Development Corp. at 2.60M SOL) are explicitly isolated as undisclosed with null P&L fields rather than fabricated cost assumptions.

3. Verified Non-RWA Sector Velocity & Distribution: LaunchLens queries /coins/categories, explicitly excluding real-world-assets-rwa and zero-mcap anomalies like solana-ecosystem, to rank 7 verified Solana narratives by 24h Volume/MCap turnover (led by Solana Meme at 35.03%, AI Agent Launchpad at 23.17%, and Pump.fun Ecosystem at 20.98%). Every web view, standalone /embed/{card_id} SVG widget, 1200x675 /api/cards/{card_id}.png social card, grounded brief, and RFC 4180 CSV export carries baked-in CoinGecko and GeckoTerminal attribution.
```

---

## Field 5: `How does your project use Solana?`

```text
LaunchLens is built specifically around Solana Mainnet on-chain state verification, Solana launchpad graduation microstructure, and Solana corporate treasury solvency — not generic cross-chain ticker tracking.

1. Direct Solana Mainnet JSON-RPC Account Verification: During every live study capture, LaunchLens queries Solana Mainnet (https://api.mainnet-beta.solana.com, overridable via SOLANA_RPC_URL) using an honest LaunchLens/1.0 User-Agent header. It calls getSlot (commitment: confirmed) to stamp the dataset to an exact Mainnet slot (#477,257,898) and runs batched getMultipleAccounts requests (50 addresses per batch with dataSlice {offset: 0, length: 0}) to verify on-chain existence and record the exact owning Solana program ID for every pool. In our live capture, 120 of 120 unique pool addresses verified on-chain across 5 native Solana programs: Raydium LaunchLab (LanMV9sAd7wArD4vJFi2qDdfnVhFxYSUg6eADduJ3uj, 40 pools — confirming on-chain that both Raydium LaunchLab and LetsBonk.fun pools deploy on the same program), Pump.fun (6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P, 33 pools), PumpSwap (pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA, 23 pools), Meteora DBC (dbcij3LWUppWqq96dh6gJWwBifmcGfLSB5D4DuSMaqN, 23 pools), and Meteora DAMM v2 (cpamdpZCGKUy5JxQXB4dcpGPiikHawvSWAd6mEn1sGG, 1 pool).

2. Solana Launchpad Graduation Analytics: LaunchLens quantifies liquidity depth and buy-sell pressure across Solana's native bonding-curve-to-AMM pipeline (Pump.fun, PumpSwap, Raydium LaunchLab, Meteora DBC, LetsBonk.fun, and Solana New Pools), demonstrating empirically why graduation drives a 14.26x median reserve jump and concentrates 96.4% of observed 24h cohort volume on PumpSwap ($106.96M).

3. Public SOL Treasury Stress Testing: LaunchLens models how SOL price movements between $10 and $500 impact mark-to-market solvency and breakeven rallies across 18.82M SOL (3.17% of circulating/total supply) held on public corporate balance sheets — showing live thresholds where firms like BitGo ($109.41), Galaxy Digital ($127.32), Upexi ($149.71), and Solana Company ($220.44) cross from underwater to profit.
```

---

## Field 6: `Team members' X handles`

```text
@BAClark
```

*(Note: Verify handle or update if additional contributors join before final submission; placeholder fallback if needed: `TBD before submit`.)*

---

## Field 7: `Any feedback on building with Coingecko API?`

```text
Building LaunchLens across CoinGecko v3 and GeckoTerminal v2 was smooth overall — especially the zero-key accessibility of /companies/public_treasury/solana, /coins/categories, and GeckoTerminal's Solana launchpad DEX endpoints, which allowed a reproducible research pipeline with zero paywall friction. Three concrete API data-quality improvements would make analytical and journalism tooling significantly cleaner:

1. Separate cost-basis disclosure flag on /companies/public_treasury/{coin}: In our live Solana capture, 14 of 22 active public SOL treasury companies (holding 13.34M SOL, or 70.9% of tracked corporate SOL, including #1 Forward Industries and #2 DeFi Development Corp.) return total_entry_value_usd: 0 alongside non-zero holdings. Returning total_entry_value_usd: null (or adding a boolean cost_basis_disclosed field) instead of 0 would prevent downstream dashboards from accidentally computing bogus +infinity returns or treating undisclosed corporate filings as zero-dollar cost basis.

2. Zeroed market_cap on solana-ecosystem in /coins/categories: In live /coins/categories responses, the top-level solana-ecosystem category returned market_cap: 0, whereas narrower categories like solana-meme-coins ($1.80B), pump-fun ($727.35M), ai-agent-launchpad ($723.71M), and token-2022 ($36.96M) returned accurate figures. Restoring non-zero aggregation on solana-ecosystem (or exposing a last_updated / data_valid indicator) would help analysts avoid silent divide-by-zero errors when calculating sector turnover ratios.

3. Bonding-curve reserve reporting on GeckoTerminal meteora-dbc pools: GeckoTerminal currently reports reserve_in_usd: 0 for 19 of 20 active meteora-dbc pools even when those pools record active 24h trading volume ($309.8K across the cohort) and confirmed on-chain accounts. Adding either virtual_reserve_in_usd vs real_reserve_in_usd fields — or flagging bonding-curve reserve accounting conventions per DEX — would make cross-launchpad liquidity comparisons between Meteora DBC, Pump.fun, Raydium LaunchLab, and graduated AMMs like PumpSwap even more accurate for researchers and writers.
```

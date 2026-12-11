# LaunchLens Demo Video Script & Production Sheet

- **Track**: Long Tail: Analytics, Data & Media with CoinGecko Data
- **Final Runtime**: `02:39.77` (`159.767s`, strictly within `<= 3:00` / `< 174.0s` broadcast ceiling)
- **Format**: `1920x1080` @ `30 fps`, H.264 (`libx264`, `yuv420p`, `crf 20`, `+faststart`), AAC `48000 Hz` stereo (`192k` target), EBU R128 loudness normalized (`-14.01 LUFS`, `-1.49 dBTP`)
- **Voiceover**: `en-US-AndrewNeural` (Edge-TTS, `+7%` editorial newsroom cadence)
- **Visual Direction**: Warm Newsprint Editorial Broadcast (`#FAF9F5` canvas, `#0E1116` Jet Ink serif headlines, `#C83E2B` Editorial Vermilion rules/kickers, `#1D4ED8` Cobalt Blue data accents, `#DCD8CE` hairlines) with persistent CoinGecko + GeckoTerminal attribution bar on every frame.
- **Verified Snapshot Source**: `docs/evidence/launchlens-study.json` (Solana Mainnet Slot `#477,257,898`, UTC `2026-12-04T05:35:28Z`, SOL `$67.22`)

---

## Verified Metrics Referenced

- **Launchpad Cohort**: `120` live Solana pools across `6` launchpads (`120/120` RPC-verified via Solana Mainnet `getMultipleAccounts` at Slot `#477,257,898`)
- **Liquidity Survival**: `13.3%` hold `>= $10K` liquidity (`16/120`); `7.5%` sustain `>= $50K` depth (`9/120`)
- **Graduation Lift**: `14.26x` median reserve lift — PumpSwap (`60.0% >= $10K`, `40.0% >= $50K`, `$29.8K` median reserve, `$106.96M` 24h volume) vs Pump.fun (`0.0%`, `$2.1K` median), Raydium LaunchLab (`0.0%`, `$2.0K`), and Meteora DBC (`0.0%`, `$0`)
- **Distribution Stress**: `16/120` pools (`13.3%`) trigger dump alerts (buy ratio `< 25%` or 24h drawdown `<= -50%`)
- **Public SOL Treasuries**: `24` public companies tracked (`22` active holders, `2` exited), controlling `18.82M SOL` (`$1.26B`, `3.17%` of total SOL supply)
- **Disclosed Cost-Basis Exposure (`$67.22` Live Spot)**: `8/8` cost-disclosed firms underwater, aggregate `-60.65%` (`-$567.66M` on `$936.03M` disclosed entry cost vs `$368.37M` live value)
- **Company Highlights**: Solana Company (`-69.5%`, `$220.44` breakeven), Upexi (`-55.1%`, `$149.71` breakeven), Galaxy Digital (`-47.2%`, `$127.32`), BitGo (`-38.6%`, `$109.41`), WIZE (`-41.1%`, `$114.07`)
- **Zero-Fabrication Isolation**: `14` active undisclosed firms (including Forward Industries `8.73M SOL` / `$586.25M` and DeFi Development Corp. `2.60M SOL` / `$174.71M`) isolated with zero synthetic entry cost
- **Interactive Stress Test**: `$67.22` live spot -> `8/8` underwater; `$120` rally -> `6/8` underwater (BitGo & WIZE recover); `$200` bull -> `1/8` underwater (only Solana Company remains below cost)
- **Narrative Velocity**: Solana Meme leads at `35.0%` 24h Volume/Market Cap turnover (`$632.14M` volume on `$1.80B` market cap, `-6.1%` 24h)
- **Publishing & Engineering**: Responsive `<iframe>` embeds (`/embed/launchpad_survival`, `/embed/treasury_risk`, `/embed/narrative_pulse`), `1200x675` PNG social cards (`/api/cards/*.png`), 5-post X thread (`165-206` chars, strictly `<= 280`), `623`-word Substack/Ghost Markdown brief, Warm Newsprint + Dark Reading Room parity, zero-key public default + Demo/Pro auto-upgrade, RFC 4180 CSV export, `33/33` offline tests passing, MIT license

---

## Scene-by-Scene Broadcast Timeline

### Scene 01 — Editorial Front Page (`00:00.00 - 00:12.28`)
- **Visual**: Warm Newsprint front-page title card framing LaunchLens against the track bar ("show what the numbers mean, not just the numbers — original, accurate, shareable"), with 4 verified KPI ledger cards (`120/120`, `13.3%`, `8/8 Underwater`, `18.82M SOL`) and 3 research/media pillars.
- **Narration (`00:00.50 - 00:11.83`)**:
  > Charts show prices. LaunchLens shows what the numbers mean. It is an open-source Solana data desk powered by CoinGecko and GeckoTerminal, built to be original, accurate, and ready to share.

### Scene 02 — Launchpad Survival Data Desk (`00:12.28 - 00:32.66`)
- **Visual Beat 2A (`00:12.28 - 00:25.24`)**: Full live Warm Newsprint interface (`demo/screenshots/01-launchpad-survival-light.png`) showing all 6 launchpad cohorts, live pool ledger, and Solana Mainnet RPC verification badge at Slot `#477,257,898`.
- **Visual Beat 2B (`00:25.24 - 00:32.66`)**: Enlarged spotlight of Exhibit 1 + Exhibit 2 paired with Headline Survival Findings (`120/120`, `13.3% >= $10K`, `7.5% >= $50K`, `14.26x` lift, `16/120` dump alerts).
- **Narration (`00:12.68 - 00:32.21`)**:
  > On Launchpad Survival, we audit 120 live Solana pools across 6 launchpads, all 120 RPC-verified at Slot #477,257,898. Only 13.3% hold $10K, and just 7.5% hold $50K.

### Scene 03 — Publication Exhibit 1: Graduation Cliff & Age Decay (`00:32.66 - 00:50.43`)
- **Visual**: Publication-grade chart (`docs/evidence/launchpad_liquidity_survival_study.png`) framed on Warm Newsprint showing PumpSwap `60.0%` (`40.0% >= $50K`, `$29.8K` median) vs `0.0%` on Pump.fun, Raydium LaunchLab, and Meteora DBC alongside age-bucket decay (`< 1h` to `> 7d`).
- **Narration (`00:33.06 - 00:49.98`)**:
  > Exhibit 1 exposes the graduation cliff. PumpSwap reaches 60% survival and a $29.8K median reserve, a 14.26x lift over Pump.fun, LaunchLab, and Meteora DBC at 0%, while 16 pools trigger dump alerts.

### Scene 04 — SOL Treasury Stress-Test Desk (`00:50.43 - 01:16.36`)
- **Visual Beat 4A (`00:50.43 - 01:00.59`)**: Full live Public SOL Treasury Risk view (`demo/screenshots/02-treasury-risk-stress-light.png`) displaying all 24 public firms (`18.82M SOL`, `$1.26B`, `3.17%` supply) and live `$67.22` SOL spot mark-to-market.
- **Visual Beat 4B (`01:00.59 - 01:16.36`)**: Interactive slider bar + Exhibit 3 cost-basis bars paired with the 3-tier SOL Price Stress Matrix (`$67.22 -> 8/8`, `$120 -> 6/8`, `$200 -> 1/8` underwater) and the Zero-Fabrication Isolation box highlighting Forward Industries (`8.73M SOL`) and DeFi Development Corp. (`2.60M SOL`).
- **Narration (`00:50.83 - 01:15.91`)**:
  > 24 public firms, 22 active, hold 18.82M SOL, worth $1.26B, 3.17% of supply. At $67.22, all 8 disclosed firms sit underwater by 60.65%, minus $567.66M. At $120, 6 stay underwater; at $200, only 1.

### Scene 05 — Publication Exhibit 2: Corporate Treasury Risk Map (`01:16.36 - 01:40.61`)
- **Visual**: Publication chart (`docs/evidence/solana_public_treasury_risk_map.png`) contrasting the 8 deeply underwater disclosed firms (`-$567.7M`, Solana Company `-69.5%` / `$220.44` breakeven, Upexi `-55.1%` / `$149.71`) against the 14 active undisclosed holders carrying the largest corporate SOL balances.
- **Narration (`01:16.76 - 01:40.16`)**:
  > Solana Company sits down 69.5%, breakeven $220.44; Upexi is down 55.1% at $149.71. 14 active undisclosed firms, led by Forward Industries at 8.73M SOL and DeFi Development Corp at 2.60M, never get fabricated cost basis.

### Scene 06 — Live Writer Embed Studio & 5-Post X Thread (`01:40.61 - 01:56.75`)
- **Visual Beat 6A (`01:40.61 - 01:48.93`)**: Full Writer Publishing Desk (`demo/screenshots/03-writer-embeds-brief-light.png`) showcasing the live `/embed/launchpad_survival` iframe preview, 1-click HTML/Markdown copy bar, and 5-post X thread.
- **Visual Beat 6B (`01:48.93 - 01:56.75`)**: Split spotlight enlarging the responsive `<iframe>` embed controls on the left and all 5 character-audited X posts (`165-206 / 280 chars`) plus the 3 live embed endpoints on the right.
- **Narration (`01:41.01 - 01:56.30`)**:
  > Built to be shared. In the Writer Studio, drop live responsive iframes straight into any article with one-click HTML or Markdown copy. Beside it sits a 5-post X thread strictly under 280 characters per post, grounded in verified live metrics.

### Scene 07 — 1200x675 Social PNG Cards & Substack Markdown Brief (`01:56.75 - 02:12.48`)
- **Visual Beat 7A (`01:56.75 - 02:03.47`)**: Full PNG Card & Substack Brief view (`demo/screenshots/04-social-card-weekly-brief-light.png`) showing the 1200x675 SOL Treasury Risk card and `623`-word deterministic Markdown research brief.
- **Visual Beat 7B (`02:03.47 - 02:12.48`)**: Split showcase featuring the live server-rendered `1200x675` `card_launchpad_survival.png` social card, the 3 `/api/cards/*.png` endpoints, and the Solana Narrative Pulse panel highlighting Solana Meme leading at `35.0%` daily Volume/Market Cap turnover.
- **Narration (`01:57.15 - 02:12.03`)**:
  > Switch to PNG mode for crisp 1200x675 social cards ready for X and newsletters. Paired with a deterministic Substack Markdown brief, every table and sector signal ships instantly, led by Solana Meme at 35% daily turnover.

### Scene 08 — Dark Reading Room & Production Architecture (`02:12.48 - 02:26.87`)
- **Visual**: Dark Reading Room live interface (`demo/screenshots/05-launchpad-survival-dark.png`) framed in an obsidian bezel next to the Production Architecture spec column (Zero-Key public default + CoinGecko Demo/Pro auto-upgrade, `33/33` offline tests, RFC 4180 CSV export, `120/120` Mainnet RPC proof).
- **Narration (`02:12.88 - 02:26.42`)**:
  > Warm Newsprint pairs with a full Dark Reading Room. LaunchLens runs zero-key by default with automatic Demo or Pro API upgrade, RFC 4180 CSV export, and 33/33 offline tests passing.

### Scene 09 — Closing Colophon (`02:26.87 - 02:39.77`)
- **Visual**: Warm Newsprint editorial colophon summarizing verified KPIs (`120/120`, `14.26x`, `24 Firms`, `Embeds + PNG`), zero-key quickstart commands (`pip install -e .`, `launchlens-server`), MIT open-source license, and explicit CoinGecko + GeckoTerminal attribution.
- **Narration (`02:27.27 - 02:38.52`)**:
  > 120 verified pools, 24 public treasuries, live embeds, and social cards via launchlens-server. Open-source MIT, with CoinGecko and GeckoTerminal attribution.

---

## Attribution

- **Market & Treasury Data**: Data provided by CoinGecko (https://www.coingecko.com/en/api)
- **Solana On-Chain Pool Data**: On-chain data provided by GeckoTerminal (https://www.geckoterminal.com)

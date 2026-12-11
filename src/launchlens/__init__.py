"""LaunchLens — Solana Launchpad Survival, Public SOL Treasury Risk & Editorial Chart Studio."""

from __future__ import annotations

__version__ = "1.0.0"

ATTRIBUTION: dict[str, str] = {
    "coingecko_text": "Data provided by CoinGecko",
    "coingecko_url": "https://www.coingecko.com/en/api",
    "geckoterminal_text": "On-chain data provided by GeckoTerminal",
    "geckoterminal_url": "https://www.geckoterminal.com",
    "combined_text": "Data provided by CoinGecko | On-chain data provided by GeckoTerminal",
}

__all__ = ["__version__", "ATTRIBUTION"]

# Solana Long-Tail Radar

Ranks Solana-ecosystem tokens by 24h momentum weighted by turnover (liquidity proxy), so long-tail movers with real trading activity surface above illiquid spikes.

## Run
`python3 radar.py` (no dependencies). Set `COINGECKO_API_KEY` to use the Pro API.

## How CoinGecko API is used
`/coins/markets?category=solana-ecosystem` for price, 24h change, volume and market cap; Pro key switches to `pro-api.coingecko.com` with `x-cg-pro-api-key`.

## How Solana is used
All ranked assets are Solana-ecosystem tokens; output is keyed to the Solana network for onchain follow-up (pool checks via `/onchain/networks/solana/...` with Pro access).

Data by CoinGecko.

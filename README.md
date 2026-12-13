# Long Tail Radar

**A Solana long-tail anomaly screener with an auditable decision log.**

Long Tail Radar watches the far end of the Solana token market — brand-new
and trending low-cap pools — and ranks them by anomalous activity: volume
surges, price momentum, buy pressure, liquidity depth, market-cap fit and
pool freshness. Every score ships with a factor-by-factor explanation in a
decision log, so anyone can re-check *why* a token ranked where it did.

Built for the **Long Tail** hackathon (CoinGecko API × Superteam), track:
**Trading & Financial Markets**.

> Radar, not financial advice. It surfaces unusual on-chain activity for
> further research; it never trades and never touches a wallet or a private key.

## Quick start

No key needed to try it: open the live page at https://hengliu63-stack.github.io/long-tail-radar/ — a dated snapshot generated from CoinGecko onchain data (the page shows its scan time). For a fresh ranking with no key, run the stdlib-only CLI in solana-radar/radar.py, which uses CoinGecko's free public API. The Pro-key path below unlocks the onchain pool endpoints used by the full scoring engine.

Requires Python 3.10+. No third-party dependencies (standard library only).

```bash
git clone <this repo>
cd long-tail-radar
cp .env.example .env        # then paste your CoinGecko Pro API key into .env
python3 -m src.main --top 10 --pages 2
```

Sample console output (real run, 2026-12-03):

```
Long Tail Radar — 2026-12-03T12:38:09+00:00
Scored 80 Solana pools. Top 10:
  # token               score       1h      24h       mktcap    liquidity
  1 S-CLAUDIA            82.8   -18.4%  +325.7%          n/a      $77,200
  2 CRACKCOIN            75.4   +54.0%   +54.0%          n/a           $0
  5 QI                   72.1    +0.4% +1015.1%   $1,685,460     $138,299
```

Each run writes into `output/`:

| File | What it is |
|---|---|
| `leaderboard.md` | Ranked top-N table plus factor-by-factor explanations |
| `leaderboard.json` | Full scored list (all pools, all factors) as JSON |
| `decision_log.jsonl` | Append-only audit log: one JSON line per pool per run |
| `run-<timestamp>.md` | Frozen copy of that run's leaderboard |

## Screenshots

![Dashboard overview](screenshots/qc-5.png)

*Dashboard overview.*

![Ranked long-tail table](screenshots/qc-28.png)

*Ranked long-tail table.*

![Decision-log detail](screenshots/qc-58.png)

*Decision-log detail.*

## How the score works (0–100)

| Factor | Max | What it measures |
|---|---|---|
| Volume momentum | 25 | 1h volume pace vs the 24h average pace, plus 24h turnover vs liquidity |
| Price momentum | 20 | Weighted % change over 1h / 6h / 24h |
| Buy pressure | 20 | Buys vs sells and unique buyers vs sellers in the last hour |
| Liquidity safety | 15 | Pool reserve depth — deeper pools are harder to rug quickly |
| Long-tail fit | 10 | Market-cap band — the radar targets small caps, not majors |
| Freshness | 10 | Pool age — newer pools get attention, stale ones fade |

Risk flags travel with each score without changing it: `thin_liquidity`,
`sharp_dump`, `distribution_pressure`, `brand_new_pool`.

## How the CoinGecko API is used

All market data comes from the **CoinGecko Pro API** (base URL
`https://pro-api.coingecko.com/api/v3`, key sent as the
`x-cg-pro-api-key` header, loaded from `.env` — never committed):

- `GET /onchain/networks/solana/trending_pools` — trending Solana pools
- `GET /onchain/networks/solana/new_pools` — newest Solana pools

Pool attributes consumed: USD price, FDV / market cap, reserve (liquidity),
volume by window, price-change percentages by window, buy/sell and
buyer/seller transaction counts, and pool creation time.

## How Solana is used

Solana is the data plane of this project: every scored instrument is a
Solana on-chain liquidity pool (AMM pair) identified by its on-chain pool
address, and every signal — swaps, liquidity, pool age — is derived from
Solana on-chain activity as indexed by the CoinGecko Onchain API. Pool
addresses in the leaderboard and decision log can be pasted into any Solana
explorer to verify the underlying pool independently.

## Agent-to-agent settlement demo (x402-style, simulated)

`src/settlement_demo.py` is the smallest working sample of
machine-to-machine settlement: an autonomous buyer agent
(**ScoutAgent-7**) wants this radar's leaderboard, and the radar sells it
pay-per-call using the [x402](https://www.x402.org/) flow shape:

1. Agent requests `GET /leaderboard?top=5` → server replies
   **HTTP 402 Payment Required** with machine-readable payment
   requirements (amount, asset, receiving address).
2. Agent settles the invoice on a **local test ledger** and retries with
   an `X-PAYMENT` proof header.
3. Server verifies the proof (settled, correct payee, full amount, not
   previously redeemed) → **HTTP 200** with live radar data.
4. Replaying a redeemed proof is rejected with 402 — one payment, one call.

```bash
python3 -m src.settlement_demo --calls 3
```

**This is a simulation, by design.** No real money, no blockchain, no
wallet and no private keys are involved: `TEST-USDC` exists only in a
JSON ledger under `output/`, and the receiving address is a public
address used as a label. What is *not* simulated is the protocol shape —
402 challenge, payment proof, verification, replay protection — which is
exactly how an agent would buy this API's data with real x402 payments
on Solana. Every challenge, payment and served call is appended to
`output/settlement_log.jsonl` as an auditable trail, matching the
radar's decision-log philosophy.

Real run (2026-12-03): 3 paid calls (0.001 + 0.002 + 0.001 TEST-USDC),
live data served each time (40 pools scored), replay attempt rejected.

## Project layout

```
src/client.py          CoinGecko Pro API client (stdlib only)
src/scoring.py         Scoring engine — every factor returns points + a reason
src/main.py            Fetch → score → rank → leaderboard + decision log
src/settlement_demo.py x402-style pay-per-call settlement demo (simulated)
output/                Generated leaderboards, decision log, settlement trail
```

## Roadmap

- [x] Web dashboard for the leaderboard — `docs/index.html` (static, built from
  `output/leaderboard.json` via `tools/build_dashboard.py`); served at
  https://hengliu63-stack.github.io/long-tail-radar/ once GitHub Pages is
  enabled on the `main` branch `/docs` folder (see `PUBLISH.md`)
- Score-history tracking: did flagged tokens actually move afterwards?
- Holder-count and token-security enrichment via additional CoinGecko endpoints

Data by [CoinGecko API](https://www.coingecko.com/en/api).

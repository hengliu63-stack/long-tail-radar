#!/usr/bin/env python3
"""Solana Long-Tail Radar: ranks Solana-ecosystem tokens by momentum vs liquidity risk.
Uses CoinGecko API (Pro key via COINGECKO_API_KEY env if present, else public API)."""
import json, os, sys, urllib.request

KEY = os.environ.get("COINGECKO_API_KEY", "")
BASE = "https://pro-api.coingecko.com/api/v3" if KEY else "https://api.coingecko.com/api/v3"

def get(path):
    req = urllib.request.Request(BASE + path, headers={"accept": "application/json", **({"x-cg-pro-api-key": KEY} if KEY else {})})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)

def main():
    markets = get("/coins/markets?vs_currency=usd&category=solana-ecosystem&order=market_cap_desc&per_page=50&page=1&price_change_percentage=24h")
    rows = []
    for c in markets:
        chg = c.get("price_change_percentage_24h") or 0
        vol = c.get("total_volume") or 0
        mcap = c.get("market_cap") or 1
        liq = min(vol / mcap, 2.0)  # turnover proxy
        score = round(chg * 0.6 + liq * 20, 2)
        rows.append({"symbol": c["symbol"].upper(), "name": c["name"], "price_usd": c["current_price"],
                     "chg24h_pct": round(chg, 2), "turnover": round(liq, 3), "score": score})
    rows.sort(key=lambda x: x["score"], reverse=True)
    print(json.dumps({"source": "CoinGecko API", "network": "solana", "top": rows[:10]}, indent=2))

if __name__ == "__main__":
    main()

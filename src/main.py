"""Long Tail Radar — Solana long-tail anomaly screener.

Pulls Solana pool data from the CoinGecko Onchain API (trending + new
pools), scores every pool for anomalous activity, prints a ranked
leaderboard, and writes an auditable decision log explaining every score.

Usage:
    python3 -m src.main [--top 10] [--pages 2]
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.client import CoinGeckoClient
from src.scoring import score_pool

ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = ROOT / "output"


def collect_pools(client, pages):
    """Fetch trending + new Solana pools, de-duplicated by pool address."""
    pools = {}
    sources = {}
    for label, fetch in (
        ("trending", client.solana_trending_pools),
        ("new", client.solana_new_pools),
    ):
        for page in range(1, pages + 1):
            payload = fetch(page=page)
            for item in payload.get("data", []):
                attrs = item.get("attributes") or {}
                address = attrs.get("address")
                if not address:
                    continue
                pools.setdefault(address, attrs)
                sources.setdefault(address, set()).add(label)
    return pools, sources


def build_rows(pools, sources, now):
    rows = []
    for address, attrs in pools.items():
        total, factors, flags = score_pool(attrs, now=now)
        name = attrs.get("name") or "?"
        symbol = name.split("/")[0].strip() if "/" in name else name
        rows.append({
            "pool_address": address,
            "pair": name,
            "token": symbol,
            "score": total,
            "price_usd": attrs.get("base_token_price_usd"),
            "market_cap_usd": attrs.get("market_cap_usd"),
            "fdv_usd": attrs.get("fdv_usd"),
            "reserve_usd": attrs.get("reserve_in_usd"),
            "volume_h24_usd": (attrs.get("volume_usd") or {}).get("h24"),
            "price_change_h1_pct": (attrs.get("price_change_percentage") or {}).get("h1"),
            "price_change_h24_pct": (attrs.get("price_change_percentage") or {}).get("h24"),
            "pool_created_at": attrs.get("pool_created_at"),
            "sources": sorted(sources.get(address, set())),
            "factors": factors,
            "risk_flags": flags,
        })
    rows.sort(key=lambda r: r["score"], reverse=True)
    return rows


def fmt_money(value):
    try:
        return f"${float(value):,.0f}"
    except (TypeError, ValueError):
        return "n/a"


def fmt_pct(value):
    try:
        return f"{float(value):+.1f}%"
    except (TypeError, ValueError):
        return "n/a"


def render_markdown(rows, top, run_at):
    lines = [
        f"# Long Tail Radar — leaderboard",
        "",
        f"Run at {run_at} · {len(rows)} Solana pools scored · top {top} shown",
        "",
        "| # | Token | Score | Price | 1h | 24h | Mkt cap | Liquidity | Vol 24h | Flags |",
        "|---|-------|-------|-------|----|-----|---------|-----------|---------|-------|",
    ]
    for i, r in enumerate(rows[:top], 1):
        try:
            price = f"${float(r['price_usd']):.6g}"
        except (TypeError, ValueError):
            price = "n/a"
        lines.append(
            f"| {i} | {r['token']} | **{r['score']:.1f}** | {price} | "
            f"{fmt_pct(r['price_change_h1_pct'])} | {fmt_pct(r['price_change_h24_pct'])} | "
            f"{fmt_money(r['market_cap_usd'])} | {fmt_money(r['reserve_usd'])} | "
            f"{fmt_money(r['volume_h24_usd'])} | {len(r['risk_flags'])} |"
        )
    lines += ["", "## Why these scores? (top picks, factor by factor)", ""]
    for i, r in enumerate(rows[:top], 1):
        lines.append(f"### {i}. {r['pair']} — score {r['score']:.1f}/100")
        for f in r["factors"]:
            lines.append(f"- **{f['name']}** {f['points']}/{f['max']}: {f['reason']}")
        for flag in r["risk_flags"]:
            lines.append(f"- ⚠️ {flag}")
        lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Long Tail Radar")
    parser.add_argument("--top", type=int, default=10)
    parser.add_argument("--pages", type=int, default=2, help="pages per source (20 pools each)")
    args = parser.parse_args()

    now = datetime.now(timezone.utc)
    run_at = now.isoformat(timespec="seconds")

    client = CoinGeckoClient()
    pools, sources = collect_pools(client, args.pages)
    if not pools:
        print("No pools returned by the API — nothing to score.")
        return 1
    rows = build_rows(pools, sources, now)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = now.strftime("%Y%m%dT%H%M%SZ")

    leaderboard = {
        "run_at": run_at,
        "network": "solana",
        "pools_scored": len(rows),
        "top": rows[: args.top],
        "all": rows,
    }
    (OUTPUT_DIR / "leaderboard.json").write_text(json.dumps(leaderboard, indent=2))
    (OUTPUT_DIR / "leaderboard.md").write_text(render_markdown(rows, args.top, run_at))

    # Decision log: append-only JSONL (one line per pool per run) so the
    # reasoning behind every score survives and can be re-checked later.
    with open(OUTPUT_DIR / "decision_log.jsonl", "a") as fh:
        for r in rows:
            fh.write(json.dumps({"run_at": run_at, **r}) + "\n")
    (OUTPUT_DIR / f"run-{stamp}.md").write_text(render_markdown(rows, args.top, run_at))

    print(f"Long Tail Radar — {run_at}")
    print(f"Scored {len(rows)} Solana pools. Top {args.top}:")
    print(f"{'#':>3} {'token':<18} {'score':>6} {'1h':>8} {'24h':>8} {'mktcap':>12} {'liquidity':>12}")
    for i, r in enumerate(rows[: args.top], 1):
        print(
            f"{i:>3} {r['token'][:18]:<18} {r['score']:>6.1f} "
            f"{fmt_pct(r['price_change_h1_pct']):>8} {fmt_pct(r['price_change_h24_pct']):>8} "
            f"{fmt_money(r['market_cap_usd']):>12} {fmt_money(r['reserve_usd']):>12}"
        )
    print(f"\nOutputs: output/leaderboard.json, output/leaderboard.md, output/decision_log.jsonl")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

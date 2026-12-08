"""Anomaly scoring engine for Solana long-tail pools.

Every score is fully explained: each factor returns its points plus a
human-readable reason, and the caller stores the whole breakdown in the
decision log so any ranking can be audited later.
"""

from datetime import datetime, timezone


def _f(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _clamp(x, lo, hi):
    return max(lo, min(hi, x))


def pool_age_hours(pool_created_at, now=None):
    if not pool_created_at:
        return None
    try:
        created = datetime.fromisoformat(pool_created_at.replace("Z", "+00:00"))
    except ValueError:
        return None
    now = now or datetime.now(timezone.utc)
    return max(0.0, (now - created).total_seconds() / 3600.0)


def score_pool(attrs, now=None):
    """Score one pool's attributes. Returns (total, factors, flags).

    factors: list of dicts {name, points, max, reason}
    flags:   list of risk-flag strings
    """
    factors = []
    flags = []

    price_change = attrs.get("price_change_percentage") or {}
    volume = attrs.get("volume_usd") or {}
    txns = attrs.get("transactions") or {}
    reserve = _f(attrs.get("reserve_in_usd"))
    fdv = _f(attrs.get("fdv_usd"))
    mcap = _f(attrs.get("market_cap_usd")) or fdv
    vol_h1 = _f(volume.get("h1"))
    vol_h24 = _f(volume.get("h24"))
    chg_h1 = _f(price_change.get("h1"))
    chg_h6 = _f(price_change.get("h6"))
    chg_h24 = _f(price_change.get("h24"))
    age_h = pool_age_hours(attrs.get("pool_created_at"), now=now)

    # 1) Volume momentum (max 25): hourly pace vs the 24h average pace,
    #    plus raw turnover relative to liquidity.
    pace_ratio = (vol_h1 * 24 / vol_h24) if vol_h24 > 0 else 0.0
    turnover = (vol_h24 / reserve) if reserve > 0 else 0.0
    pace_pts = _clamp((pace_ratio - 0.5) * 10, 0, 15)
    turnover_pts = _clamp(turnover * 2.5, 0, 10)
    factors.append({
        "name": "volume_momentum",
        "points": round(pace_pts + turnover_pts, 2),
        "max": 25,
        "reason": (
            f"1h volume pace is {pace_ratio:.2f}x the 24h average; "
            f"24h turnover is {turnover:.2f}x pool liquidity"
        ),
    })

    # 2) Price momentum (max 20): short windows weigh more than the day.
    raw_momentum = 0.5 * chg_h1 + 0.3 * chg_h6 + 0.2 * chg_h24
    mom_pts = _clamp(10 + raw_momentum * 0.35, 0, 20)
    factors.append({
        "name": "price_momentum",
        "points": round(mom_pts, 2),
        "max": 20,
        "reason": (
            f"price change h1 {chg_h1:+.1f}%, h6 {chg_h6:+.1f}%, h24 {chg_h24:+.1f}% "
            f"(weighted momentum {raw_momentum:+.1f})"
        ),
    })

    # 3) Buy pressure (max 20): share of buys and unique buyers in the last hour.
    h1 = txns.get("h1") or {}
    buys, sells = _f(h1.get("buys")), _f(h1.get("sells"))
    buyers, sellers = _f(h1.get("buyers")), _f(h1.get("sellers"))
    total_tx = buys + sells
    buy_share = (buys / total_tx) if total_tx > 0 else 0.5
    crowd = buyers / max(1.0, buyers + sellers)
    bp_pts = _clamp((buy_share - 0.35) * 26, 0, 13) + _clamp((crowd - 0.35) * 18, 0, 7)
    factors.append({
        "name": "buy_pressure",
        "points": round(bp_pts, 2),
        "max": 20,
        "reason": (
            f"last hour: {int(buys)} buys vs {int(sells)} sells "
            f"({buy_share:.0%} buys), {int(buyers)} buyers vs {int(sellers)} sellers"
        ),
    })

    # 4) Liquidity safety (max 15): deeper pools are harder to rug quickly.
    if reserve >= 500_000:
        liq_pts = 15
    elif reserve >= 100_000:
        liq_pts = 12
    elif reserve >= 50_000:
        liq_pts = 9
    elif reserve >= 10_000:
        liq_pts = 6
    elif reserve > 0:
        liq_pts = 3
    else:
        liq_pts = 0
    factors.append({
        "name": "liquidity_safety",
        "points": liq_pts,
        "max": 15,
        "reason": f"pool liquidity (reserve) is ${reserve:,.0f}",
    })

    # 5) Long-tail fit (max 10): the radar targets small caps, not majors.
    if 50_000 <= mcap < 1_000_000:
        fit_pts = 10
    elif 1_000_000 <= mcap < 10_000_000:
        fit_pts = 8
    elif 10_000 <= mcap < 50_000:
        fit_pts = 6
    elif 10_000_000 <= mcap < 50_000_000:
        fit_pts = 4
    elif mcap >= 50_000_000:
        fit_pts = 2
    else:
        fit_pts = 3
    factors.append({
        "name": "long_tail_fit",
        "points": fit_pts,
        "max": 10,
        "reason": f"market cap ${mcap:,.0f} (FDV ${fdv:,.0f})",
    })

    # 6) Freshness (max 10): fresh pools get attention; stale ones fade.
    if age_h is None:
        fresh_pts = 4
        age_txt = "pool creation time unknown"
    elif age_h < 24:
        fresh_pts = 10
        age_txt = f"pool is {age_h:.1f} hours old"
    elif age_h < 72:
        fresh_pts = 8
        age_txt = f"pool is {age_h / 24:.1f} days old"
    elif age_h < 24 * 14:
        fresh_pts = 6
        age_txt = f"pool is {age_h / 24:.1f} days old"
    elif age_h < 24 * 60:
        fresh_pts = 4
        age_txt = f"pool is {age_h / 24:.0f} days old"
    else:
        fresh_pts = 2
        age_txt = f"pool is {age_h / 24:.0f} days old"
    factors.append({
        "name": "freshness",
        "points": fresh_pts,
        "max": 10,
        "reason": age_txt,
    })

    # Risk flags (do not change the score; they travel with it in the log).
    if 0 < reserve < 10_000:
        flags.append("thin_liquidity: reserve under $10k, easy to move or rug")
    if chg_h24 <= -50:
        flags.append("sharp_dump: down more than 50% in 24h")
    if total_tx >= 20 and buy_share < 0.35:
        flags.append("distribution_pressure: sells dominate the last hour")
    if age_h is not None and age_h < 1:
        flags.append("brand_new_pool: less than 1 hour old, no track record")

    total = round(sum(f["points"] for f in factors), 2)
    return total, factors, flags

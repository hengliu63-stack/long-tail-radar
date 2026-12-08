#!/usr/bin/env python3
"""Generate docs/index.html from output/leaderboard.json.

Usage: python3 tools/build_dashboard.py
Reads the freshest leaderboard.json and embeds it (with run timestamp)
into a self-contained static page. No build step, no external JS deps.
"""
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output" / "leaderboard.json"
DOCS = ROOT / "docs"
DOCS.mkdir(exist_ok=True)

data = json.loads(OUT.read_text())
run_at = data["run_at"]
pools = data["pools_scored"]
top = data["top"]


def fmt_money(v):
    if v is None:
        return "—"
    try:
        n = float(v)
    except (TypeError, ValueError):
        return "—"
    if n >= 1_000_000:
        return f"${n/1_000_000:.2f}M"
    if n >= 1_000:
        return f"${n/1_000:.1f}K"
    return f"${n:,.0f}"


def fmt_price(v):
    if v is None:
        return "—"
    try:
        n = float(v)
    except (TypeError, ValueError):
        return "—"
    if n == 0:
        return "$0"
    if n >= 1:
        return f"${n:,.4f}"
    if n >= 0.01:
        return f"${n:.6f}"
    return f"${n:.2e}"


def fmt_pct(v):
    if v is None:
        return "—"
    n = float(v)
    sign = "+" if n >= 0 else ""
    cls = "up" if n > 0 else ("down" if n < 0 else "flat")
    return f'<span class="{cls}">{sign}{n:.1f}%</span>'


FACTOR_CN = {
    "volume_momentum": "成交量动量",
    "price_momentum": "价格动量",
    "buy_pressure": "买入压力",
    "liquidity_safety": "流动性安全",
    "long_tail_fit": "长尾适配",
    "freshness": "新鲜度",
}

rows = []
for i, t in enumerate(top, 1):
    token = html.escape(t["token"])
    pair = html.escape(t["pair"])
    addr = t["pool_address"]
    score = t["score"]
    factors_html = "".join(
        f'<div class="factor"><span>{html.escape(FACTOR_CN.get(f["name"], f["name"]))}'
        f' <b>{f["points"]:.2f}</b>/{f["max"]}</span>'
        f'<span class="freason">{html.escape(f["reason"])}</span></div>'
        for f in t["factors"]
    )
    flags = t.get("risk_flags") or []
    flags_html = (
        "".join(
            f'<span class="flag" title="{html.escape(fl)}">⚠️ {html.escape(fl.split(":")[0])}</span>'
            for fl in flags
        )
        or '<span class="noflag">—</span>'
    )
    created = html.escape(str(t.get("pool_created_at") or "—"))
    vol24 = fmt_money(t.get("volume_h24_usd"))
    rows.append(
        f"""<tr class="row" data-i="{i}">
  <td class="rank">{i}</td>
  <td><b>{token}</b><div class="pair">{pair}</div>
      <div class="addr"><a href="https://solscan.io/account/{addr}" target="_blank" rel="noopener">{addr[:10]}…</a></div></td>
  <td><span class="score">{score:.1f}</span><div class="bar"><i style="width:{score}%"></i></div></td>
  <td>{fmt_price(t.get("price_usd"))}</td>
  <td>{fmt_pct(t.get("price_change_h1_pct"))}</td>
  <td>{fmt_pct(t.get("price_change_h24_pct"))}</td>
  <td>{fmt_money(t.get("market_cap_usd"))}</td>
  <td>{fmt_money(t.get("reserve_usd"))}</td>
  <td>{vol24}</td>
  <td>{flags_html}</td>
</tr>
<tr class="detail" id="d{i}"><td colspan="10">
  <div class="factors">{factors_html}</div>
  <div class="meta">池地址 <code>{addr}</code> · 创建时间 {created} · 来源 {html.escape(", ".join(t.get("sources") or []))}</div>
</td></tr>"""
    )

page = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Long Tail Radar — Solana 长尾异动雷达</title>
<style>
:root{{--bg:#0d1117;--card:#161b22;--line:#30363d;--txt:#e6edf3;--mut:#8b949e;--acc:#58a6ff;--green:#3fb950;--red:#f85149;--amber:#d29922}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--txt);font:16px/1.6 -apple-system,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif}}
.wrap{{max-width:1080px;margin:0 auto;padding:24px 16px 64px}}
header{{border-bottom:1px solid var(--line);padding-bottom:16px;margin-bottom:20px}}
h1{{margin:0;font-size:26px}}h1 span{{color:var(--acc)}}
.sub{{color:var(--mut);margin:6px 0 0}}
.badge{{display:inline-block;margin-top:10px;padding:3px 10px;border:1px solid var(--line);border-radius:20px;color:var(--mut);font-size:13px}}
.badge b{{color:var(--txt)}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:18px;margin:18px 0}}
h2{{font-size:19px;margin:0 0 10px}}
table{{width:100%;border-collapse:collapse;font-size:14px}}
th,td{{padding:9px 8px;text-align:left;border-bottom:1px solid var(--line);vertical-align:top}}
th{{color:var(--mut);font-weight:600;white-space:nowrap}}
.rank{{font-weight:700;color:var(--acc)}}
.pair,.addr{{color:var(--mut);font-size:12px}}
.addr a{{color:var(--acc);text-decoration:none}}
.score{{font-weight:700;font-size:17px}}
.bar{{height:5px;background:#30363d;border-radius:3px;margin-top:4px;width:64px}}
.bar i{{display:block;height:5px;background:var(--acc);border-radius:3px}}
.up{{color:var(--green)}}.down{{color:var(--red)}}.flat{{color:var(--mut)}}
.flag{{display:inline-block;background:#3d2b00;color:#f0b429;border-radius:4px;padding:1px 6px;font-size:12px;margin:1px 2px 1px 0}}
.noflag{{color:var(--mut)}}
tr.row{{cursor:pointer}}tr.row:hover td{{background:#1c2128}}
tr.detail{{display:none}}tr.detail.open{{display:table-row}}
.factors{{display:grid;grid-template-columns:1fr 1fr;gap:8px 24px}}
.factor{{font-size:13px}}.factor b{{color:var(--acc)}}
.freason{{display:block;color:var(--mut);font-size:12px}}
.meta{{margin-top:10px;color:var(--mut);font-size:12px}}
code{{background:#0d1117;padding:1px 5px;border-radius:4px;font-size:12px}}
table.weights td:first-child{{font-weight:600;white-space:nowrap}}
.steps{{counter-reset:s;list-style:none;padding:0}}
.steps li{{counter-increment:s;margin:10px 0;padding-left:38px;position:relative}}
.steps li::before{{content:counter(s);position:absolute;left:0;top:0;width:24px;height:24px;border-radius:50%;background:var(--acc);color:#fff;text-align:center;line-height:24px;font-size:13px;font-weight:700}}
.note{{background:#2d1a00;border:1px solid #7a4a00;color:#f0b429;border-radius:8px;padding:12px 14px;font-size:14px}}
footer{{color:var(--mut);font-size:13px;border-top:1px solid var(--line);margin-top:28px;padding-top:14px}}
@media(max-width:760px){{.factors{{grid-template-columns:1fr}}table{{font-size:13px}}th:nth-child(4),td:nth-child(4),th:nth-child(9),td:nth-child(9){{display:none}}}}
</style>
</head>
<body><div class="wrap">
<header>
<h1>Long Tail Radar <span>长尾异动雷达</span></h1>
<p class="sub">Solana 长尾池子的异动扫描器：成交量、价格、买压、流动性、市值、新鲜度六因子打分，每一条分都有可审计的理由。雷达，不是投资建议；它不交易，不碰钱包和私钥。</p>
<span class="badge">数据时间 <b>{html.escape(run_at)}</b> · 本轮扫描 <b>{pools}</b> 个池子 · Top 10</span>
</header>

<div class="card">
<h2>📊 Top 10 异动榜</h2>
<table>
<tr><th>#</th><th>代币 / 池子</th><th>总分 /100</th><th>价格</th><th>1h</th><th>24h</th><th>市值</th><th>流动性</th><th>24h 成交量</th><th>风险旗标</th></tr>
{''.join(rows)}
</table>
<p style="color:var(--mut);font-size:13px">点一行展开六因子分项与池地址。池地址可粘到 Solscan 独立核查。</p>
</div>

<div class="card">
<h2>🧮 打分机制（0–100）</h2>
<table class="weights">
<tr><td>成交量动量</td><td>25</td><td>1 小时成交节奏 vs 24 小时均速，加上 24 小时换手率 vs 流动性</td></tr>
<tr><td>价格动量</td><td>20</td><td>1h / 6h / 24h 加权涨跌幅</td></tr>
<tr><td>买入压力</td><td>20</td><td>最近 1 小时买单 vs 卖单、买家 vs 卖家数量</td></tr>
<tr><td>流动性安全</td><td>15</td><td>池子储备深度，越深越难被快速抽走</td></tr>
<tr><td>长尾适配</td><td>10</td><td>市值区间——雷达盯小市值，不盯大盘币</td></tr>
<tr><td>新鲜度</td><td>10</td><td>池子年龄，越新越受关注，旧池子逐渐淡出</td></tr>
</table>
<p style="color:var(--mut);font-size:13px">风险旗标不参与打分，只随分提示：<code>thin_liquidity</code>（流动性低于 $10k，易被操纵/跑路）、<code>sharp_dump</code>（急跌）、<code>distribution_pressure</code>（派发压力）、<code>brand_new_pool</code>（不到 1 小时，无历史记录）。完整审计日志见仓库 <code>output/decision_log.jsonl</code>。</p>
</div>

<div class="card">
<h2>🤖 智能体间结算演示（x402 形态）</h2>
<ol class="steps">
<li>买方智能体请求 <code>GET /leaderboard?top=5</code>，服务器回 <b>HTTP 402 Payment Required</b>，附机器可读的付款要求（金额、资产、收款地址）。</li>
<li>买方在本地测试账本上结算账单，带着 <code>X-PAYMENT</code> 付款证明重试。</li>
<li>服务器核验证明（已结算、收款人对、金额足、未被使用过）→ <b>HTTP 200</b> 返回实时榜单数据。</li>
<li>重复使用已兑付的证明会被 402 拒绝——一笔钱，一次调用。</li>
</ol>
<div class="note">⚠️ 这是测试网模拟演示：TEST-USDC 只存在于本地 JSON 账本，不涉及真钱、真链、钱包或私钥。没有被模拟的是协议形态本身——402 挑战、付款证明、核验、重放保护，与真实 x402 支付的流程一致。演示代码 <code>src/settlement_demo.py</code>，运行记录 <code>output/settlement_log.jsonl</code>。</div>
</div>

<div class="card">
<h2>📡 数据来源</h2>
<p>全部行情数据来自 <a href="https://www.coingecko.com/en/api" style="color:var(--acc)">CoinGecko Pro API</a>（Onchain）：<code>trending_pools</code> 与 <code>new_pools</code>，Solana 网络。榜单按扫描时刻快照生成，不会实时刷新；下一次扫描会覆盖更新。</p>
<p style="color:var(--mut);font-size:13px">项目仓库：<a href="https://github.com/hengliu63-stack/long-tail-radar" style="color:var(--acc)">github.com/hengliu63-stack/long-tail-radar</a> · 参赛：Long Tail 黑客松（CoinGecko × Superteam，Trading &amp; Financial Markets 赛道）</p>
</div>

<footer>Long Tail Radar · 不是投资建议（Not financial advice）· 数据由 CoinGecko API 提供 · 页面生成时间 {html.escape(run_at)}</footer>
</div>
<script>
document.querySelectorAll('tr.row').forEach(r=>{{
  r.addEventListener('click',()=>{{
    document.getElementById('d'+r.dataset.i).classList.toggle('open');
  }});
}});
</script>
</body></html>
"""

(DOCS / "index.html").write_text(page, encoding="utf-8")
print(f"wrote {DOCS/'index.html'} ({len(page)} bytes), run {run_at}, {pools} pools, top {len(top)}")

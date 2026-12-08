# Long Tail Radar — 演示视频脚本（≤3 分钟，6 镜）

状态：脚本与素材已备齐（2026-12-08 重备/核实）。原 12-05 脚本文件在工作区未找到独立文件，本稿按项目实测素材重建，内容全部来自真实运行输出，不编造。
录制方式建议：屏幕录制终端 + 看板页，英文旁白（Superteam 为英文投稿），英文字幕烧录或平台字幕。

总时长目标：2 分 40 秒左右（上限 3:00）。

| 镜 | 时长 | 画面（素材） | 英文旁白（配音稿） | 字幕（EN） |
|---|---|---|---|---|
| 1 | 0:00–0:20 | 看板首页 https://hengliu63-stack.github.io/long-tail-radar/ 顶部 + Top 10 榜 | "Solana's long tail mints thousands of pools a day. Most anomaly tools watch the majors. Long Tail Radar watches the far end — and shows its work." | Long Tail Radar — a Solana long-tail anomaly screener with an auditable decision log. |
| 2 | 0:20–0:50 | 终端运行 `python3 -m src.main --top 10 --pages 2`（素材：video/run-terminal-20261208.txt，正式录制时用 12-14 新快照重跑） | "One command pulls trending and new Solana pools from the CoinGecko Onchain API, scores eighty pools, and prints a ranked leaderboard." | Live data: CoinGecko Onchain API — trending + new Solana pools, 80 pools per run. |
| 3 | 0:50–1:25 | 看板点开榜首一行，展开六因子分项 | "Every score is six factors — volume momentum, price momentum, buy pressure, liquidity safety, long-tail fit and freshness — each with a written reason. Risk flags travel with the score, so a thin, brand-new pool can never hide." | 6 factors, every point explained. Risk flags: thin_liquidity / sharp_dump / distribution_pressure / brand_new_pool. |
| 4 | 1:25–1:50 | 打开 output/leaderboard.md 与 decision_log.jsonl 滚动 | "And every run appends to an audit log — one JSON line per pool — so anyone can re-check why a token ranked where it did, days later." | Append-only decision log: output/decision_log.jsonl (280+ lines and growing). |
| 5 | 1:50–2:30 | 终端运行 `python3 -m src.settlement_demo --calls 3`（素材：output/settlement-demo-20261208T095947Z.md） | "The radar also demos how agents will pay for data like this: an x402-style flow — 402 challenge, payment proof, verified access, and replay protection. Simulated on a local test ledger; the protocol shape is real." | x402-style pay-per-call demo — simulated TEST-USDC, no real money, replay rejected. |
| 6 | 2:30–2:55 | 回到看板全景 + README 结尾（Data by CoinGecko API） | "Long Tail Radar: radar, not financial advice. It surfaces unusual on-chain activity for further research — and proves every step. Built for the Long Tail hackathon with CoinGecko API data on Solana." | Long Tail Radar — built for Long Tail (CoinGecko API × Superteam). Data by CoinGecko API. |

## 素材清单（已备）

- [x] 看板页（线上）：https://hengliu63-stack.github.io/long-tail-radar/ （当前为 12-07 数据版；12-14 新快照后重建并重新上传）
- [x] 终端运行实录：`video/run-terminal-20261208.txt`（2026-12-08 演练快照，80 池，榜首 ASSETS 84.7）
- [x] 榜单文件：`output/leaderboard.md` / `output/leaderboard.json` / `output/run-20261208T095928Z.md`
- [x] 结算演示实录：`output/settlement-demo-20261208T095947Z.md`（3 次付费调用 + 重放被拒）
- [x] 旁白稿 + 字幕稿：本文件上表

## 还缺（录制本身）

- [ ] 实际录制：屏幕录制 + 配音（可用 TTS 或真人声）+ 剪辑成 ≤3 分钟成片，并上传到可公开访问的视频链接（投稿表需要链接）。本机无录制/剪辑执行记录，未录。
- [ ] 正式版画面须用 12-14 新快照重跑后再录（或录制时现场重跑）。

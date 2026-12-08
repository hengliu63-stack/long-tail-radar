"""Agent-to-agent settlement demo — x402-style pay-per-call (SIMULATED).

Demonstrates the smallest possible sample of machine-to-machine
settlement: an autonomous buyer agent wants data from Long Tail Radar's
leaderboard API. The API answers HTTP 402 (Payment Required), the agent
settles the invoice on a local test ledger, retries with a payment
proof, and only then receives the data.

Everything here is a local simulation:
- No real money, no real chain, no wallet, no private keys anywhere.
- "TEST-USDC" exists only inside a JSON ledger file in output/.
- The receiving address below is a public address used as a label only;
  nothing is ever sent to it on any real network.

Flow (mirrors the real x402 protocol shape):
    1. GET /leaderboard            -> 402 + payment requirements
    2. agent pays on test ledger   -> tx id
    3. GET /leaderboard with X-PAYMENT: <proof> -> 200 + data
    4. replaying the same proof    -> 402 (proof already redeemed)

Usage:
    python3 -m src.settlement_demo [--calls 3]
"""

import argparse
import base64
import hashlib
import json
import sys
import threading
import urllib.error
import urllib.request
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = ROOT / "output"
LEDGER_PATH = OUTPUT_DIR / "settlement_ledger.json"
SETTLEMENT_LOG = OUTPUT_DIR / "settlement_log.jsonl"

# Public receiving address (label only — simulation never touches a chain).
RADAR_PAY_TO = "HuPi7rvxNLMy61FBjJqs4z7U6Rmgmeam3HznhuCNkF6p"
# Simulated buyer agent identity (fictional address, clearly not real).
AGENT_ID = "ScoutAgent-7"
AGENT_ADDRESS = "AgentScout7Simulated1111111111111111111111111"
ASSET = "TEST-USDC"
NETWORK = "solana-devnet (simulated locally)"
PRICES = {5: "0.001", 10: "0.002"}  # TEST-USDC per call, by leaderboard size
AGENT_START_BALANCE = "0.010"


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---------------------------------------------------------------- ledger

def load_ledger():
    if LEDGER_PATH.exists():
        return json.loads(LEDGER_PATH.read_text())
    return {"asset": ASSET, "network": NETWORK, "balances": {}, "txs": {}, "redeemed": []}


def save_ledger(ledger):
    LEDGER_PATH.write_text(json.dumps(ledger, indent=2))


def log_event(kind, **fields):
    entry = {"ts": now_iso(), "kind": kind, **fields}
    with open(SETTLEMENT_LOG, "a") as fh:
        fh.write(json.dumps(entry) + "\n")
    return entry


def ledger_pay(ledger, payer, payee, amount, memo):
    """Simulated transfer on the local test ledger. Returns a tx id."""
    bal = float(ledger["balances"].get(payer, 0.0))
    if bal < float(amount):
        raise ValueError(f"insufficient test balance: {bal} < {amount}")
    ledger["balances"][payer] = f"{bal - float(amount):.6f}"
    ledger["balances"][payee] = f"{float(ledger['balances'].get(payee, 0.0)) + float(amount):.6f}"
    seed = f"{payer}|{payee}|{amount}|{now_iso()}|{memo}|{len(ledger['txs'])}"
    tx_id = "simtx_" + hashlib.sha256(seed.encode()).hexdigest()[:24]
    ledger["txs"][tx_id] = {
        "from": payer, "to": payee, "amount": amount, "asset": ASSET,
        "memo": memo, "ts": now_iso(), "status": "settled",
    }
    save_ledger(ledger)
    return tx_id


# ---------------------------------------------------------------- radar data

def get_leaderboard(top):
    """Fresh radar data in-process; fall back to the last cached run."""
    try:
        from src.client import CoinGeckoClient
        from src.main import build_rows, collect_pools

        client = CoinGeckoClient()
        pools, sources = collect_pools(client, pages=1)
        rows = build_rows(pools, sources, datetime.now(timezone.utc))
        return {"source": "live CoinGecko Onchain API", "pools_scored": len(rows),
                "top": [{k: r[k] for k in ("token", "pair", "score", "price_usd",
                                           "price_change_h24_pct", "pool_address")}
                        for r in rows[:top]]}
    except Exception as exc:  # offline / rate-limited: serve cached run
        cached = json.loads((OUTPUT_DIR / "leaderboard.json").read_text())
        return {"source": f"cached run {cached['run_at']} (live fetch failed: {exc})",
                "pools_scored": cached["pools_scored"],
                "top": [{k: r[k] for k in ("token", "pair", "score", "price_usd",
                                           "price_change_h24_pct", "pool_address")}
                        for r in cached["all"][:top]]}


# ---------------------------------------------------------------- API server

class RadarAPI(BaseHTTPRequestHandler):
    ledger = None  # injected

    def log_message(self, *args):  # keep console clean
        pass

    def _send(self, code, obj):
        body = json.dumps(obj, indent=2).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self.path.startswith("/leaderboard"):
            return self._send(404, {"error": "not found"})
        top = 10 if "top=10" in self.path else 5
        price = PRICES[top]
        requirements = {
            "x402Version": 1,
            "accepts": [{
                "scheme": "exact", "network": NETWORK, "asset": ASSET,
                "amount": price, "payTo": RADAR_PAY_TO,
                "resource": f"/leaderboard?top={top}",
                "description": f"Long Tail Radar leaderboard (top {top})",
            }],
        }
        proof_header = self.headers.get("X-PAYMENT")
        if not proof_header:
            log_event("api_402_challenge", resource=f"/leaderboard?top={top}",
                      amount=price, asset=ASSET, pay_to=RADAR_PAY_TO)
            return self._send(402, {"error": "payment required", **requirements})
        try:
            proof = json.loads(base64.b64decode(proof_header))
            tx = self.ledger["txs"][proof["payload"]["tx_id"]]
        except Exception:
            return self._send(402, {"error": "invalid payment proof", **requirements})
        tx_id = proof["payload"]["tx_id"]
        ok = (
            tx["status"] == "settled"
            and tx["to"] == RADAR_PAY_TO
            and float(tx["amount"]) >= float(price)
            and tx_id not in self.ledger["redeemed"]
        )
        if not ok:
            log_event("api_402_rejected", tx_id=tx_id,
                      reason="proof invalid, underpaid, or already redeemed")
            return self._send(402, {"error": "payment proof rejected "
                                              "(invalid, underpaid, or already redeemed)",
                                    **requirements})
        self.ledger["redeemed"].append(tx_id)
        save_ledger(self.ledger)
        data = get_leaderboard(top)
        log_event("api_200_served", resource=f"/leaderboard?top={top}",
                  tx_id=tx_id, amount=price, pools_scored=data["pools_scored"])
        return self._send(200, {"paid_with": tx_id, "amount": price,
                                "asset": ASSET, **data})


# ---------------------------------------------------------------- buyer agent

def http_get(url, proof=None):
    req = urllib.request.Request(url)
    if proof:
        req.add_header("X-PAYMENT", proof)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


def agent_call(base, top, ledger):
    """One full x402 round-trip: challenge -> pay -> retry with proof."""
    url = f"{base}/leaderboard?top={top}"
    status, body = http_get(url)
    assert status == 402, f"expected 402, got {status}"
    req = body["accepts"][0]
    print(f"  [agent] GET /leaderboard?top={top} -> 402 Payment Required "
          f"({req['amount']} {req['asset']} to radar)")
    tx_id = ledger_pay(ledger, AGENT_ADDRESS, RADAR_PAY_TO, req["amount"],
                       memo=f"pay-per-call /leaderboard?top={top}")
    print(f"  [agent] settled on test ledger: {tx_id}")
    log_event("agent_payment", agent=AGENT_ID, tx_id=tx_id,
              amount=req["amount"], asset=ASSET, resource=f"/leaderboard?top={top}")
    proof = base64.b64encode(json.dumps({
        "x402Version": 1, "scheme": "exact", "network": NETWORK,
        "payload": {"tx_id": tx_id},
    }).encode()).decode()
    status, body = http_get(url, proof=proof)
    assert status == 200, f"expected 200 after payment, got {status}: {body}"
    top1 = body["top"][0]
    print(f"  [agent] 200 OK — {body['pools_scored']} pools scored, "
          f"#1 {top1['token']} score {top1['score']:.1f} (source: {body['source']})")
    return proof, body


def main():
    parser = argparse.ArgumentParser(description="x402-style settlement demo (simulated)")
    parser.add_argument("--calls", type=int, default=3)
    args = parser.parse_args()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    ledger = load_ledger()
    if AGENT_ADDRESS not in ledger["balances"]:
        ledger["balances"][AGENT_ADDRESS] = AGENT_START_BALANCE  # test faucet
        save_ledger(ledger)
        print(f"Faucet: {AGENT_ID} funded with {AGENT_START_BALANCE} {ASSET} (simulated)")

    RadarAPI.ledger = ledger
    server = HTTPServer(("127.0.0.1", 0), RadarAPI)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}"
    print(f"Radar API (demo) listening on {base} — pay-per-call via x402-style 402 flow\n")

    proofs = []
    plan = [5, 10, 5][: max(1, args.calls)]
    for i, top in enumerate(plan, 1):
        print(f"Call {i}: agent buys leaderboard top {top}")
        proof, _ = agent_call(base, top, ledger)
        proofs.append(proof)
        print()

    # Replay protection: reusing call 1's proof must be rejected.
    print("Replay test: agent retries call 1's proof")
    status, body = http_get(f"{base}/leaderboard?top=5", proof=proofs[0])
    print(f"  [server] -> {status} ({body.get('error', 'served')})")
    assert status == 402, "replay protection failed!"

    bal_agent = ledger["balances"][AGENT_ADDRESS]
    bal_radar = ledger["balances"].get(RADAR_PAY_TO, "0")
    spent = float(AGENT_START_BALANCE) - float(bal_agent)
    print(f"\nSettlement summary (all simulated, {ASSET}):")
    print(f"  agent spent {spent:.3f} on {len(plan)} paid calls; agent balance {bal_agent}")
    print(f"  radar received {bal_radar} total")
    print(f"  evidence: output/settlement_log.jsonl, output/settlement_ledger.json")
    log_event("demo_summary", agent=AGENT_ID, paid_calls=len(plan),
              spent=f"{spent:.3f}", agent_balance=bal_agent, radar_balance=bal_radar,
              replay_test="rejected (402) as expected")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    evidence = OUTPUT_DIR / f"settlement-demo-{stamp}.md"
    evidence.write_text(
        f"# Settlement demo run — {now_iso()}\n\n"
        f"x402-style pay-per-call, fully simulated locally (no real funds, "
        f"no chain, no keys).\n\n"
        f"- Paid calls completed: {len(plan)} (top 5, top 10, top 5)\n"
        f"- Agent spent: {spent:.3f} {ASSET}; agent balance after: {bal_agent}\n"
        f"- Radar ({RADAR_PAY_TO}) balance after: {bal_radar} {ASSET}\n"
        f"- Replay of a redeemed proof: rejected with HTTP 402, as expected\n"
        f"- Full event trail: `output/settlement_log.jsonl`\n"
    )
    print(f"  run evidence: output/{evidence.name}")
    server.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Minimal CoinGecko Pro API client (stdlib only, no dependencies).

Reads the API key from a local .env file (never hard-code keys in source).
Docs: https://docs.coingecko.com
"""

import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE_URL = "https://pro-api.coingecko.com/api/v3"


def load_env(env_path=None):
    """Load KEY=VALUE pairs from .env into os.environ (existing vars win)."""
    path = Path(env_path) if env_path else Path(__file__).resolve().parent.parent / ".env"
    if path.exists():
        for line in path.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip())


class CoinGeckoClient:
    def __init__(self, api_key=None, base_url=None, timeout=30):
        load_env()
        self.api_key = api_key or os.environ.get("COINGECKO_API_KEY")
        if not self.api_key:
            raise RuntimeError(
                "COINGECKO_API_KEY is not set. Copy .env.example to .env and add your key."
            )
        self.base_url = (base_url or os.environ.get("COINGECKO_BASE_URL") or BASE_URL).rstrip("/")
        self.timeout = timeout

    def get(self, path, params=None):
        url = self.base_url + path
        if params:
            query = "&".join(f"{k}={v}" for k, v in params.items() if v is not None)
            url = f"{url}?{query}"
        req = urllib.request.Request(
            url,
            headers={"x-cg-pro-api-key": self.api_key, "accept": "application/json"},
        )
        last_error = None
        for attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    return json.loads(resp.read())
            except urllib.error.HTTPError as exc:
                last_error = exc
                if exc.code == 429 and attempt < 2:
                    time.sleep(2 * (attempt + 1))
                    continue
                raise
            except urllib.error.URLError as exc:
                last_error = exc
                if attempt < 2:
                    time.sleep(2 * (attempt + 1))
                    continue
                raise
        raise last_error

    # --- Solana on-chain endpoints (CoinGecko Onchain API) ---

    def solana_trending_pools(self, page=1):
        return self.get("/onchain/networks/solana/trending_pools", {"page": page})

    def solana_new_pools(self, page=1):
        return self.get("/onchain/networks/solana/new_pools", {"page": page})

    def solana_top_pools(self, page=1):
        return self.get("/onchain/networks/solana/pools", {"page": page})

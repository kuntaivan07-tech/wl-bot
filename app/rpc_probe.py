"""RPC probe + latency helpers (Alchemy / custom)."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import List, Optional, Tuple

from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware

# Common public + Alchemy-style templates
RPC_PRESETS: List[Tuple[str, str, int]] = [
    ("Ethereum public", "https://ethereum.publicnode.com", 1),
    ("Base public", "https://mainnet.base.org", 8453),
    ("Polygon public", "https://polygon-rpc.com", 137),
    ("Arbitrum public", "https://arb1.arbitrum.io/rpc", 42161),
    ("Optimism public", "https://mainnet.optimism.io", 10),
    ("Robinhood Chain", "https://rpc.mainnet.chain.robinhood.com", 4663),
    ("Alchemy ETH (template)", "https://eth-mainnet.g.alchemy.com/v2/YOUR_KEY", 1),
    ("Alchemy Base (template)", "https://base-mainnet.g.alchemy.com/v2/YOUR_KEY", 8453),
    ("Alchemy Polygon (template)", "https://polygon-mainnet.g.alchemy.com/v2/YOUR_KEY", 137),
]


@dataclass
class RpcProbeResult:
    ok: bool
    url: str
    chain_id: int = 0
    block: int = 0
    latency_ms: float = 0.0
    error: str = ""

    def summary(self) -> str:
        if not self.ok:
            return f"FAIL · {self.error} · {self.latency_ms:.0f}ms"
        return f"OK · chain={self.chain_id} · block={self.block} · {self.latency_ms:.0f}ms"


def probe_rpc(url: str, expected_chain_id: int = 0, timeout: float = 12.0) -> RpcProbeResult:
    url = (url or "").strip()
    if not url or "YOUR_KEY" in url:
        return RpcProbeResult(ok=False, url=url, error="empty or template RPC")
    t0 = time.perf_counter()
    try:
        w3 = Web3(Web3.HTTPProvider(url, request_kwargs={"timeout": timeout}))
        try:
            w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
        except Exception:
            pass
        if not w3.is_connected():
            ms = (time.perf_counter() - t0) * 1000
            return RpcProbeResult(ok=False, url=url, latency_ms=ms, error="not connected")
        cid = int(w3.eth.chain_id)
        block = int(w3.eth.block_number)
        ms = (time.perf_counter() - t0) * 1000
        if expected_chain_id and cid != int(expected_chain_id):
            return RpcProbeResult(
                ok=False,
                url=url,
                chain_id=cid,
                block=block,
                latency_ms=ms,
                error=f"chain mismatch want={expected_chain_id} got={cid}",
            )
        return RpcProbeResult(ok=True, url=url, chain_id=cid, block=block, latency_ms=ms)
    except Exception as e:
        ms = (time.perf_counter() - t0) * 1000
        return RpcProbeResult(ok=False, url=url, latency_ms=ms, error=f"{type(e).__name__}: {e}")


def alchemy_url(network: str, api_key: str) -> str:
    key = (api_key or "").strip()
    net = (network or "eth").strip().lower()
    host = {
        "eth": "eth-mainnet",
        "ethereum": "eth-mainnet",
        "base": "base-mainnet",
        "polygon": "polygon-mainnet",
        "matic": "polygon-mainnet",
        "arb": "arb-mainnet",
        "arbitrum": "arb-mainnet",
        "opt": "opt-mainnet",
        "optimism": "opt-mainnet",
    }.get(net, "eth-mainnet")
    return "https://" + host + ".g.alchemy.com/v2/" + key

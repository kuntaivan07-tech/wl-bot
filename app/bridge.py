"""Relay.link bridge helper — quote + execute deposit tx per wallet."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from eth_account import Account
from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware

from .wallets import Wallet

LogFn = Callable[[str], None]

ZERO = "0x0000000000000000000000000000000000000000"
RELAY_API = "https://api.relay.link"

# Friendly chain list for UI (subset of Relay-supported)
BRIDGE_CHAINS: List[Tuple[int, str]] = [
    (4663, "Robinhood Chain"),  # primary target — Relay supported
    (1, "Ethereum"),
    (8453, "Base"),
    (42161, "Arbitrum One"),
    (10, "Optimism"),
    (137, "Polygon"),
    (56, "BNB Chain"),
    (43114, "Avalanche"),
    (81457, "Blast"),
    (7777777, "Zora"),
    (534352, "Scroll"),
    (59144, "Linea"),
    (324, "zkSync Era"),
    (5000, "Mantle"),
    (130, "Unichain"),
    (46630, "Robinhood Chain Testnet"),
]

# chain_id -> suggested public RPC (user can override)
DEFAULT_RPC: Dict[int, str] = {
    4663: "https://rpc.mainnet.chain.robinhood.com",
    46630: "https://rpc.testnet.chain.robinhood.com/rpc",
    1: "https://ethereum.publicnode.com",
    8453: "https://mainnet.base.org",
    42161: "https://arb1.arbitrum.io/rpc",
    10: "https://mainnet.optimism.io",
    137: "https://polygon-rpc.com",
    56: "https://bsc-dataseed.binance.org",
    43114: "https://api.avax.network/ext/bc/C/rpc",
    81457: "https://rpc.blast.io",
    7777777: "https://rpc.zora.energy",
    534352: "https://rpc.scroll.io",
    59144: "https://rpc.linea.build",
    324: "https://mainnet.era.zksync.io",
    5000: "https://rpc.mantle.xyz",
    130: "https://mainnet.unichain.org",
}

# Map app NETWORKS / exchange codes -> chain id
CHAIN_ID_BY_NAME: Dict[str, int] = {
    "robinhood": 4663,
    "robinhood chain": 4663,
    "robinhoodchain": 4663,
    "rh": 4663,
    "ethereum": 1,
    "ethereum mainnet": 1,
    "eth": 1,
    "base": 8453,
    "arbitrum": 42161,
    "arbitrum one": 42161,
    "arbi": 42161,
    "optimism": 10,
    "op": 10,
    "polygon": 137,
    "matic": 137,
    "bsc": 56,
    "bnb": 56,
    "bnb chain": 56,
    "avaxc": 43114,
    "avalanche": 43114,
}

# Exchange withdraw network codes by exchange + chain_id
EXCHANGE_NETWORK_BY_CHAIN: Dict[str, Dict[int, str]] = {
    "binance": {
        1: "ETH",
        8453: "BASE",
        42161: "ARBITRUM",
        10: "OPTIMISM",
        137: "MATIC",
        56: "BSC",
        43114: "AVAXC",
    },
    "okx": {
        1: "ETH-ERC20",
        8453: "ETH-Base",
        42161: "ETH-Arbitrum One",
        10: "ETH-Optimism",
        137: "MATIC-Polygon",
        56: "BSC-BSC",
    },
    "bybit": {
        1: "ETH",
        8453: "BASE",
        42161: "ARBI",
        10: "OP",
        137: "MATIC",
        56: "BSC",
    },
}


@dataclass
class BridgeQuote:
    raw: dict
    origin_chain_id: int
    dest_chain_id: int
    amount_wei: int
    fee_usd: str = ""
    out_amount: str = ""
    summary: str = ""


@dataclass
class BridgeResult:
    wallet: Wallet
    ok: bool
    tx_hash: Optional[str] = None
    error: Optional[str] = None
    fee_note: str = ""


def _http_json(method: str, url: str, body: Optional[dict] = None, timeout: float = 45.0) -> Any:
    data = None if body is None else json.dumps(body).encode("utf-8")
    headers = {
        "User-Agent": "Si4ennSoft/1.6",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        err = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Relay HTTP {e.code}: {err[:400]}") from e


def list_bridge_chain_labels() -> List[str]:
    return [f"{name} ({cid})" for cid, name in BRIDGE_CHAINS]


def parse_chain_label(label: str) -> int:
    s = (label or "").strip()
    if not s:
        raise ValueError("empty chain")
    if s.isdigit():
        return int(s)
    if "(" in s and s.endswith(")"):
        inner = s[s.rfind("(") + 1 : -1].strip()
        if inner.isdigit():
            return int(inner)
    key = s.lower()
    if key in CHAIN_ID_BY_NAME:
        return CHAIN_ID_BY_NAME[key]
    for cid, name in BRIDGE_CHAINS:
        if name.lower() == key:
            return cid
    raise ValueError(f"Unknown chain: {label}")


def chain_label_for_id(chain_id: int) -> str:
    for cid, name in BRIDGE_CHAINS:
        if cid == chain_id:
            return f"{name} ({cid})"
    return f"Chain ({chain_id})"


def suggest_exchange_network(exchange: str, chain_id: int) -> str:
    ex = (exchange or "binance").strip().lower()
    table = EXCHANGE_NETWORK_BY_CHAIN.get(ex) or EXCHANGE_NETWORK_BY_CHAIN["binance"]
    return table.get(int(chain_id), table.get(1, "ETH"))


def eth_to_wei(amount_eth: str) -> int:
    s = (amount_eth or "0").strip()
    if not s:
        return 0
    return int(Web3.to_wei(float(s), "ether"))


def wei_to_eth_str(wei: int) -> str:
    return f"{float(Web3.from_wei(int(wei), 'ether')):.8f}".rstrip("0").rstrip(".")


def get_quote(
    *,
    user: str,
    origin_chain_id: int,
    dest_chain_id: int,
    amount_wei: int,
    recipient: Optional[str] = None,
    origin_currency: str = ZERO,
    dest_currency: str = ZERO,
) -> BridgeQuote:
    if origin_chain_id == dest_chain_id:
        raise ValueError("Origin and destination chain must differ")
    if amount_wei <= 0:
        raise ValueError("amount must be > 0")
    user = Web3.to_checksum_address(user)
    recipient = Web3.to_checksum_address(recipient or user)
    body = {
        "user": user,
        "recipient": recipient,
        "originChainId": int(origin_chain_id),
        "destinationChainId": int(dest_chain_id),
        "originCurrency": origin_currency,
        "destinationCurrency": dest_currency,
        "amount": str(int(amount_wei)),
        "tradeType": "EXACT_INPUT",
    }
    data = _http_json("POST", f"{RELAY_API}/quote/v2", body)
    fees = data.get("fees") or {}
    relayer = (fees.get("relayer") or {}).get("amountUsd") or "?"
    gas = (fees.get("gas") or {}).get("amountUsd") or "?"
    details = data.get("details") or {}
    cout = details.get("currencyOut") or {}
    out_amt = ""
    try:
        out_raw = int((cout.get("amount") or "0"))
        dec = int(((cout.get("currency") or {}).get("decimals") or 18))
        out_amt = f"{out_raw / (10 ** dec):.8f}".rstrip("0").rstrip(".")
        sym = (cout.get("currency") or {}).get("symbol") or ""
        if sym:
            out_amt = f"{out_amt} {sym}"
    except Exception:
        out_amt = str(cout.get("amount") or "")
    summary = f"Relay fee ~${relayer} · gas ~${gas} · out ≈ {out_amt or '?'}"
    return BridgeQuote(
        raw=data if isinstance(data, dict) else {},
        origin_chain_id=int(origin_chain_id),
        dest_chain_id=int(dest_chain_id),
        amount_wei=int(amount_wei),
        fee_usd=str(relayer),
        out_amount=out_amt,
        summary=summary,
    )


def _connect(rpc_url: str, chain_id: int) -> Web3:
    if not rpc_url.strip():
        raise ValueError("RPC URL empty for origin chain")
    w3 = Web3(Web3.HTTPProvider(rpc_url.strip(), request_kwargs={"timeout": 60}))
    try:
        w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
    except Exception:
        pass
    if not w3.is_connected():
        raise ConnectionError(f"Cannot connect RPC: {rpc_url}")
    live = int(w3.eth.chain_id)
    if chain_id and live != int(chain_id):
        raise ValueError(f"RPC chain mismatch: want {chain_id}, got {live}")
    return w3


def _extract_txs(quote: BridgeQuote) -> List[dict]:
    txs: List[dict] = []
    for step in quote.raw.get("steps") or []:
        if (step.get("kind") or "") != "transaction":
            continue
        for item in step.get("items") or []:
            data = item.get("data") or {}
            if isinstance(data, dict) and data.get("to"):
                txs.append(data)
    if not txs:
        raise RuntimeError("Relay quote has no deposit transaction steps")
    return txs


def execute_bridge_for_wallet(
    wallet: Wallet,
    *,
    origin_chain_id: int,
    dest_chain_id: int,
    amount_wei: int,
    origin_rpc: str,
    dry_run: bool = True,
    log: Optional[LogFn] = None,
) -> BridgeResult:
    log = log or (lambda m: None)
    try:
        quote = get_quote(
            user=wallet.address,
            origin_chain_id=origin_chain_id,
            dest_chain_id=dest_chain_id,
            amount_wei=amount_wei,
            recipient=wallet.address,
        )
        log(f"[{wallet.address[:10]}…] {quote.summary}")
        txs = _extract_txs(quote)
        w3 = _connect(origin_rpc, origin_chain_id)
        bal = w3.eth.get_balance(wallet.address)
        if bal < amount_wei:
            return BridgeResult(
                wallet=wallet,
                ok=False,
                error=f"insufficient balance {wei_to_eth_str(bal)} < {wei_to_eth_str(amount_wei)}",
                fee_note=quote.summary,
            )
        last_hash = None
        for i, raw_tx in enumerate(txs):
            to = Web3.to_checksum_address(raw_tx["to"])
            value = int(raw_tx.get("value") or 0)
            data = raw_tx.get("data") or "0x"
            if isinstance(data, str) and not data.startswith("0x"):
                data = "0x" + data
            nonce = w3.eth.get_transaction_count(wallet.address, "pending")
            tx: Dict[str, Any] = {
                "from": wallet.address,
                "to": to,
                "value": value,
                "data": data,
                "nonce": nonce,
                "chainId": int(origin_chain_id),
            }
            # gas
            if raw_tx.get("gas"):
                tx["gas"] = int(raw_tx["gas"])
            else:
                try:
                    tx["gas"] = int(w3.eth.estimate_gas(tx) * 1.2)
                except Exception:
                    tx["gas"] = 350000
            if raw_tx.get("maxFeePerGas") and raw_tx.get("maxPriorityFeePerGas"):
                tx["maxFeePerGas"] = int(raw_tx["maxFeePerGas"])
                tx["maxPriorityFeePerGas"] = int(raw_tx["maxPriorityFeePerGas"])
                tx["type"] = 2
            elif raw_tx.get("gasPrice"):
                tx["gasPrice"] = int(raw_tx["gasPrice"])
            else:
                try:
                    latest = w3.eth.get_block("latest")
                    base = latest.get("baseFeePerGas")
                    if base is not None:
                        prio = w3.to_wei(0.05, "gwei")
                        tx["maxPriorityFeePerGas"] = int(prio)
                        tx["maxFeePerGas"] = int(base * 2 + prio)
                        tx["type"] = 2
                    else:
                        tx["gasPrice"] = w3.eth.gas_price
                except Exception:
                    tx["gasPrice"] = w3.eth.gas_price

            if dry_run:
                log(f"[{wallet.address[:10]}…] DRY-RUN tx#{i+1} to={to} value={wei_to_eth_str(value)}")
                last_hash = "dry-run"
                continue

            signed = Account.sign_transaction(tx, wallet.private_key)
            raw = getattr(signed, "raw_transaction", None) or signed.rawTransaction
            h = w3.eth.send_raw_transaction(raw)
            hx = h.hex()
            if not hx.startswith("0x"):
                hx = "0x" + hx
            last_hash = hx
            log(f"[{wallet.address}] bridge sent {hx}")
            try:
                rcpt = w3.eth.wait_for_transaction_receipt(h, timeout=180)
                if int(rcpt.status) != 1:
                    return BridgeResult(
                        wallet=wallet,
                        ok=False,
                        tx_hash=hx,
                        error="bridge tx reverted",
                        fee_note=quote.summary,
                    )
            except Exception as e:
                log(f"[{wallet.address[:10]}…] confirm wait: {e}")
        return BridgeResult(
            wallet=wallet,
            ok=True,
            tx_hash=last_hash,
            fee_note=quote.summary,
        )
    except Exception as e:
        return BridgeResult(wallet=wallet, ok=False, error=f"{type(e).__name__}: {e}")


def bridge_many(
    wallets: Sequence[Wallet],
    *,
    origin_chain_id: int,
    dest_chain_id: int,
    amount_wei: int,
    origin_rpc: str,
    dry_run: bool = True,
    delay_seconds: float = 1.0,
    stop_on_error: bool = False,
    log: Optional[LogFn] = None,
    should_stop: Optional[Callable[[], bool]] = None,
) -> List[BridgeResult]:
    log = log or (lambda m: None)
    should_stop = should_stop or (lambda: False)
    results: List[BridgeResult] = []
    n = len(wallets)
    log(
        f"Relay bridge · {origin_chain_id} → {dest_chain_id} · "
        f"{wei_to_eth_str(amount_wei)} native · wallets={n} · dry={dry_run}"
    )
    for i, w in enumerate(wallets):
        if should_stop():
            log("Bridge stopped by user")
            break
        log(f"— bridge {i+1}/{n} —")
        r = execute_bridge_for_wallet(
            w,
            origin_chain_id=origin_chain_id,
            dest_chain_id=dest_chain_id,
            amount_wei=amount_wei,
            origin_rpc=origin_rpc,
            dry_run=dry_run,
            log=log,
        )
        results.append(r)
        if r.ok:
            log(f"OK {w.address} · {r.tx_hash}",)
        else:
            log(f"FAIL {w.address} · {r.error}")
            if stop_on_error:
                break
        if delay_seconds > 0 and i + 1 < n:
            time.sleep(delay_seconds)
    ok = sum(1 for x in results if x.ok)
    log(f"Bridge done · ok={ok}/{len(results)}")
    return results


def open_relay_web_url(origin_chain_id: int, dest_chain_id: int) -> str:
    # deep-ish link; site still lets user adjust
    return (
        "https://relay.link/bridge"
        f"?fromChainId={int(origin_chain_id)}&toChainId={int(dest_chain_id)}"
    )

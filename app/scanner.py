"""Network / contract activity scanner over HTTP RPC (no external DEX API required)."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence

from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware

LogFn = Callable[[str], None]
RowFn = Callable[[Dict[str, str]], None]

# Standard event topics
TOPIC_TRANSFER = Web3.keccak(text="Transfer(address,address,uint256)").hex()
TOPIC_SWAP_V2 = Web3.keccak(text="Swap(address,uint256,uint256,uint256,uint256,address)").hex()
TOPIC_SWAP_V3 = Web3.keccak(
    text="Swap(address,address,int256,int256,uint160,uint128,int24)"
).hex()
TOPIC_MINT_V2 = Web3.keccak(text="Mint(address,uint256,uint256)").hex()
TOPIC_BURN_V2 = Web3.keccak(text="Burn(address,uint256,uint256,address)").hex()
TOPIC_SYNC = Web3.keccak(text="Sync(uint112,uint112)").hex()
TOPIC_PAIR_CREATED = Web3.keccak(text="PairCreated(address,address,address,uint256)").hex()
TOPIC_POOL_CREATED = Web3.keccak(
    text="PoolCreated(address,address,uint24,int24,address)"
).hex()

EVENT_PRESETS: Dict[str, List[str]] = {
    "All logs": [],
    "Transfer (ERC20/NFT)": [TOPIC_TRANSFER],
    "Swap (Uniswap V2)": [TOPIC_SWAP_V2],
    "Swap (Uniswap V3)": [TOPIC_SWAP_V3],
    "Swap V2+V3": [TOPIC_SWAP_V2, TOPIC_SWAP_V3],
    "Mint/Burn LP (V2)": [TOPIC_MINT_V2, TOPIC_BURN_V2],
    "Pair/Pool created": [TOPIC_PAIR_CREATED, TOPIC_POOL_CREATED],
    "DEX mix (swap+mint+pair)": [
        TOPIC_SWAP_V2,
        TOPIC_SWAP_V3,
        TOPIC_MINT_V2,
        TOPIC_PAIR_CREATED,
        TOPIC_POOL_CREATED,
        TOPIC_SYNC,
    ],
}


def _norm_topic(t: str) -> str:
    t = (t or "").strip().lower()
    if not t:
        return t
    if not t.startswith("0x"):
        t = "0x" + t
    return t


def _short(addr: Optional[str], n: int = 6) -> str:
    if not addr:
        return "-"
    a = str(addr)
    if len(a) < 12:
        return a
    return f"{a[: n + 2]}…{a[-n:]}"


def _topic_addr(topic: Any) -> str:
    if topic is None:
        return ""
    h = topic.hex() if hasattr(topic, "hex") else str(topic)
    h = h[2:] if h.startswith("0x") else h
    if len(h) >= 40:
        return Web3.to_checksum_address("0x" + h[-40:])
    return "0x" + h


def _decode_kind(topics: Sequence[Any]) -> str:
    if not topics:
        return "log"
    t0 = topics[0].hex() if hasattr(topics[0], "hex") else str(topics[0])
    t0 = _norm_topic(t0)
    mapping = {
        _norm_topic(TOPIC_TRANSFER): "Transfer",
        _norm_topic(TOPIC_SWAP_V2): "SwapV2",
        _norm_topic(TOPIC_SWAP_V3): "SwapV3",
        _norm_topic(TOPIC_MINT_V2): "MintLP",
        _norm_topic(TOPIC_BURN_V2): "BurnLP",
        _norm_topic(TOPIC_SYNC): "Sync",
        _norm_topic(TOPIC_PAIR_CREATED): "PairCreated",
        _norm_topic(TOPIC_POOL_CREATED): "PoolCreated",
    }
    return mapping.get(t0, "Event")


@dataclass
class ScanConfig:
    rpc_url: str
    mode: str = "contract"  # contract | network
    contract: str = ""
    # empty topics => all logs for address / block
    topics: List[str] = field(default_factory=list)
    poll_seconds: float = 3.0
    # how many blocks back on first start
    lookback_blocks: int = 3
    max_rows_hint: int = 500
    # network mode: scan last N txs receipts for logs (heavier)
    network_tx_limit: int = 25


class ActivityScanner:
    """Poll eth_getLogs / recent blocks and push rows to UI."""

    def __init__(
        self,
        config: ScanConfig,
        *,
        on_row: Optional[RowFn] = None,
        log: Optional[LogFn] = None,
        should_stop: Optional[Callable[[], bool]] = None,
    ) -> None:
        self.config = config
        self.on_row = on_row or (lambda r: None)
        self.log = log or (lambda m: None)
        self.should_stop = should_stop or (lambda: False)
        self.w3 = self._connect(config.rpc_url)
        self._seen: set[str] = set()
        self._from_block: Optional[int] = None

    @staticmethod
    def _connect(rpc_url: str) -> Web3:
        if not rpc_url.strip():
            raise ValueError("RPC URL is empty — set it in Мережа / ABI")
        w3 = Web3(Web3.HTTPProvider(rpc_url.strip(), request_kwargs={"timeout": 45}))
        try:
            w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
        except Exception:
            pass
        if not w3.is_connected():
            raise ConnectionError(f"Cannot connect to RPC: {rpc_url}")
        return w3

    def _row_key(self, block: int, tx: str, idx: int) -> str:
        return f"{block}:{tx}:{idx}"

    def _emit_log(self, log_entry: Dict[str, Any]) -> None:
        try:
            block = int(log_entry.get("blockNumber") or 0)
            tx = log_entry.get("transactionHash")
            tx_h = tx.hex() if hasattr(tx, "hex") else str(tx or "")
            idx = int(log_entry.get("logIndex") or 0)
            key = self._row_key(block, tx_h, idx)
            if key in self._seen:
                return
            self._seen.add(key)
            # bound memory
            if len(self._seen) > 20000:
                self._seen = set(list(self._seen)[-8000:])

            topics = log_entry.get("topics") or []
            kind = _decode_kind(topics)
            addr = log_entry.get("address")
            if hasattr(addr, "hex"):
                # some providers return HexBytes for address incorrectly; prefer checksum str
                try:
                    addr = Web3.to_checksum_address(addr)
                except Exception:
                    addr = str(addr)
            else:
                try:
                    addr = Web3.to_checksum_address(str(addr))
                except Exception:
                    addr = str(addr or "")

            a = _topic_addr(topics[1]) if len(topics) > 1 else ""
            b = _topic_addr(topics[2]) if len(topics) > 2 else ""
            data = log_entry.get("data")
            data_h = data.hex() if hasattr(data, "hex") else str(data or "")
            detail = ""
            if kind == "Transfer" and a and b:
                detail = f"{_short(a)} → {_short(b)}"
            elif kind.startswith("Swap") and a:
                detail = f"sender/recipient {_short(a)}" + (f" / {_short(b)}" if b else "")
            elif kind in ("PairCreated", "PoolCreated") and a and b:
                detail = f"tokenA {_short(a)} tokenB {_short(b)}"
            else:
                detail = _short(data_h, 8) if data_h and data_h != "0x" else "-"

            row = {
                "block": str(block),
                "time": time.strftime("%H:%M:%S"),
                "kind": kind,
                "contract": str(addr),
                "detail": detail,
                "tx": tx_h,
            }
            self.on_row(row)
        except Exception as e:
            self.log(f"scan row decode fail · {e}")

    def _topic_filter(self) -> Optional[List[Any]]:
        topics = [_norm_topic(x) for x in (self.config.topics or []) if str(x).strip()]
        if not topics:
            return None
        # eth_getLogs: first position can be list = OR of topics
        return [topics]

    def _scan_contract_range(self, fr: int, to: int) -> int:
        address = (self.config.contract or "").strip()
        if not address:
            raise ValueError("Contract address is empty")
        address = Web3.to_checksum_address(address)
        params: Dict[str, Any] = {
            "fromBlock": fr,
            "toBlock": to,
            "address": address,
        }
        tf = self._topic_filter()
        if tf is not None:
            params["topics"] = tf
        logs = self.w3.eth.get_logs(params)
        for lg in logs:
            if self.should_stop():
                break
            self._emit_log(dict(lg) if not isinstance(lg, dict) else lg)
        return len(logs)

    def _scan_network_block(self, block_num: int) -> int:
        block = self.w3.eth.get_block(block_num, full_transactions=True)
        txs = list(block.get("transactions") or [])
        limit = max(1, int(self.config.network_tx_limit or 25))
        # prefer last txs in block (often more recent activity)
        txs = txs[-limit:]
        count = 0
        for tx in txs:
            if self.should_stop():
                break
            try:
                tx_hash = tx.hash if hasattr(tx, "hash") else tx.get("hash")
                receipt = self.w3.eth.get_transaction_receipt(tx_hash)
            except Exception:
                continue
            logs = receipt.get("logs") if isinstance(receipt, dict) else getattr(receipt, "logs", [])
            for lg in logs or []:
                if self.should_stop():
                    break
                entry = dict(lg) if not isinstance(lg, dict) else lg
                # optional topic filter client-side
                topics_cfg = [_norm_topic(x) for x in (self.config.topics or []) if str(x).strip()]
                if topics_cfg:
                    tps = entry.get("topics") or []
                    if not tps:
                        continue
                    t0 = tps[0].hex() if hasattr(tps[0], "hex") else str(tps[0])
                    if _norm_topic(t0) not in topics_cfg:
                        continue
                self._emit_log(entry)
                count += 1
        return count

    def run_forever(self) -> None:
        head = int(self.w3.eth.block_number)
        lookback = max(0, int(self.config.lookback_blocks or 0))
        self._from_block = max(0, head - lookback)
        mode = (self.config.mode or "contract").strip().lower()
        self.log(
            f"Scanner start · mode={mode} · from_block={self._from_block} · head={head} · poll={self.config.poll_seconds}s"
        )
        if mode == "contract":
            self.log(f"Watch contract {self.config.contract}")

        while not self.should_stop():
            try:
                head = int(self.w3.eth.block_number)
                fr = int(self._from_block if self._from_block is not None else head)
                if fr > head:
                    time.sleep(max(0.5, float(self.config.poll_seconds)))
                    continue

                # chunk ranges to avoid provider limits
                to = min(head, fr + 40)
                if mode == "contract":
                    n = self._scan_contract_range(fr, to)
                    if n:
                        self.log(f"blocks {fr}-{to} · logs={n}")
                else:
                    total = 0
                    for b in range(fr, to + 1):
                        if self.should_stop():
                            break
                        total += self._scan_network_block(b)
                    if total:
                        self.log(f"blocks {fr}-{to} · matched_logs={total}")

                self._from_block = to + 1
            except Exception as e:
                self.log(f"Scanner error · {e}")
                time.sleep(max(1.0, float(self.config.poll_seconds)))
                continue

            time.sleep(max(0.5, float(self.config.poll_seconds)))

        self.log("Scanner stopped.")

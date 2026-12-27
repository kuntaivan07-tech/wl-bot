"""EVM multi-wallet NFT mint engine (optional per-wallet proxy)."""

from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence

from eth_account import Account
from web3 import Web3
from web3.exceptions import ContractLogicError, TimeExhausted
from web3.middleware import ExtraDataToPOAMiddleware

from .proxies import Proxy, proxy_requests_dict
from .wallets import Wallet

LogFn = Callable[[str], None]


@dataclass
class MintConfig:
    rpc_url: str
    chain_id: int
    contract_address: str
    abi_json: str
    function_name: str = "mint"
    # Arguments passed positionally after auto-filled address args.
    # Supported tokens in string form: "{wallet}", "{quantity}"
    arg_template: List[Any] = field(default_factory=list)
    quantity: int = 1
    value_wei: int = 0  # native payment per mint tx
    gas_limit: int = 300_000
    # 0 = auto from network
    max_fee_gwei: float = 0.0
    max_priority_gwei: float = 0.0
    # legacy gas price (if network has no EIP-1559); 0 = auto
    gas_price_gwei: float = 0.0
    confirmations_timeout: int = 180
    delay_seconds: float = 0.4
    max_workers: int = 1  # 1 = sequential (safest for nonces)
    stop_on_error: bool = False
    dry_run: bool = False
    # Optional: when False/empty — mint goes direct (no proxy)
    use_proxies: bool = False
    proxies: List[Optional[Proxy]] = field(default_factory=list)  # aligned to wallet index


@dataclass
class MintResult:
    wallet: Wallet
    ok: bool
    tx_hash: Optional[str] = None
    error: Optional[str] = None
    receipt_status: Optional[int] = None
    proxy_label: str = "direct"


class Minter:
    def __init__(self, config: MintConfig, log: Optional[LogFn] = None) -> None:
        self.config = config
        self.log = log or (lambda msg: None)
        self._stop = False
        # default direct connection (also used when proxies off)
        self.w3 = self._connect(config.rpc_url, config.chain_id, proxy=None)

    def request_stop(self) -> None:
        self._stop = True

    @staticmethod
    def _connect(rpc_url: str, chain_id: int, proxy: Optional[Proxy] = None) -> Web3:
        if not rpc_url.strip():
            raise ValueError("RPC URL is empty")
        req: Dict[str, Any] = {"timeout": 60}
        px = proxy_requests_dict(proxy)
        if px:
            req["proxies"] = px
        w3 = Web3(Web3.HTTPProvider(rpc_url.strip(), request_kwargs=req))
        try:
            w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
        except Exception:
            pass
        if not w3.is_connected():
            via = proxy.label if proxy else "direct"
            raise ConnectionError(f"Cannot connect to RPC ({via}): {rpc_url}")
        if chain_id and chain_id > 0:
            live = w3.eth.chain_id
            if live != chain_id:
                raise ValueError(
                    f"Chain ID mismatch: UI={chain_id}, RPC reports {live}. "
                    f"Fix chain id or RPC."
                )
        return w3

    def _w3_for(self, index: int) -> tuple[Web3, str]:
        if not self.config.use_proxies:
            return self.w3, "direct"
        proxy = None
        if self.config.proxies and index < len(self.config.proxies):
            proxy = self.config.proxies[index]
        if proxy is None:
            return self.w3, "direct"
        w3 = self._connect(self.config.rpc_url, self.config.chain_id, proxy=proxy)
        return w3, proxy.label

    def _parse_abi(self) -> List[Dict[str, Any]]:
        raw = self.config.abi_json.strip()
        if not raw:
            raise ValueError("ABI is empty")
        abi = json.loads(raw)
        if isinstance(abi, dict) and "abi" in abi:
            abi = abi["abi"]
        if not isinstance(abi, list):
            raise ValueError("ABI must be a JSON array (or Hardhat artifact with .abi)")
        return abi

    def _contract(self, w3: Web3):
        addr = Web3.to_checksum_address(self.config.contract_address.strip())
        return w3.eth.contract(address=addr, abi=self._parse_abi())

    def _resolve_args(self, wallet: Wallet) -> List[Any]:
        resolved: List[Any] = []
        for item in self.config.arg_template:
            if isinstance(item, str):
                s = item.strip()
                if s in ("{wallet}", "{address}", "{to}"):
                    resolved.append(Web3.to_checksum_address(wallet.address))
                elif s in ("{quantity}", "{qty}", "{amount}"):
                    resolved.append(int(self.config.quantity))
                elif s.startswith("0x") and len(s) == 42:
                    resolved.append(Web3.to_checksum_address(s))
                else:
                    try:
                        resolved.append(int(s, 0))
                    except ValueError:
                        resolved.append(s)
            else:
                resolved.append(item)
        return resolved

    def _build_tx(self, w3: Web3, wallet: Wallet) -> Dict[str, Any]:
        contract = self._contract(w3)
        fn_name = self.config.function_name.strip()
        if not hasattr(contract.functions, fn_name):
            raise AttributeError(
                f"Function '{fn_name}' not found in ABI. Check function name / ABI."
            )
        args = self._resolve_args(wallet)
        fn = getattr(contract.functions, fn_name)(*args)

        nonce = w3.eth.get_transaction_count(wallet.address, "pending")
        tx: Dict[str, Any] = {
            "from": wallet.address,
            "nonce": nonce,
            "value": int(self.config.value_wei),
            "chainId": w3.eth.chain_id,
        }

        if self.config.gas_price_gwei and self.config.gas_price_gwei > 0:
            tx["gasPrice"] = w3.to_wei(self.config.gas_price_gwei, "gwei")
        else:
            try:
                latest = w3.eth.get_block("latest")
                base = latest.get("baseFeePerGas")
                if base is not None:
                    priority = w3.to_wei(self.config.max_priority_gwei or 0.05, "gwei")
                    if self.config.max_fee_gwei and self.config.max_fee_gwei > 0:
                        max_fee = w3.to_wei(self.config.max_fee_gwei, "gwei")
                    else:
                        max_fee = int(base * 2) + int(priority)
                    tx["maxPriorityFeePerGas"] = int(priority)
                    tx["maxFeePerGas"] = int(max_fee)
                    tx["type"] = 2
                else:
                    tx["gasPrice"] = w3.eth.gas_price
            except Exception:
                tx["gasPrice"] = w3.eth.gas_price

        if self.config.gas_limit and self.config.gas_limit > 0:
            tx["gas"] = int(self.config.gas_limit)
        else:
            try:
                estimated = fn.estimate_gas({"from": wallet.address, "value": tx["value"]})
                tx["gas"] = int(estimated * 1.2)
            except Exception as e:
                self.log(f"[{wallet.address[:8]}…] gas estimate failed, using 300k: {e}")
                tx["gas"] = 300_000

        return fn.build_transaction(tx)

    def mint_one(self, wallet: Wallet, index: int = 0) -> MintResult:
        if self._stop:
            return MintResult(wallet=wallet, ok=False, error="Stopped by user")
        proxy_label = "direct"
        try:
            w3, proxy_label = self._w3_for(index)
            balance = w3.eth.get_balance(wallet.address)
            self.log(
                f"[{wallet.address}] via={proxy_label} balance={w3.from_wei(balance, 'ether')} native"
            )
            built = self._build_tx(w3, wallet)
            if self.config.dry_run:
                self.log(
                    f"[{wallet.address}] DRY-RUN via={proxy_label} tx built: {json.dumps(_safe(built))}"
                )
                return MintResult(
                    wallet=wallet, ok=True, tx_hash="dry-run", proxy_label=proxy_label
                )

            signed = Account.sign_transaction(built, wallet.private_key)
            raw = getattr(signed, "raw_transaction", None) or signed.rawTransaction
            tx_hash = w3.eth.send_raw_transaction(raw)
            hx = tx_hash.hex()
            if not hx.startswith("0x"):
                hx = "0x" + hx
            self.log(f"[{wallet.address}] sent {hx} via={proxy_label}")

            try:
                receipt = w3.eth.wait_for_transaction_receipt(
                    tx_hash, timeout=self.config.confirmations_timeout
                )
                status = int(receipt.status)
                ok = status == 1
                if ok:
                    self.log(
                        f"[{wallet.address}] SUCCESS status=1 gasUsed={receipt.gasUsed}"
                    )
                else:
                    self.log(f"[{wallet.address}] REVERTED status=0 tx={hx}")
                return MintResult(
                    wallet=wallet,
                    ok=ok,
                    tx_hash=hx,
                    receipt_status=status,
                    error=None if ok else "Transaction reverted",
                    proxy_label=proxy_label,
                )
            except TimeExhausted:
                self.log(f"[{wallet.address}] SENT but confirmation timeout (NOT success): {hx}")
                return MintResult(
                    wallet=wallet,
                    ok=False,
                    tx_hash=hx,
                    error="SENT — confirmation timeout (success only after on-chain confirm)",
                    proxy_label=proxy_label,
                )
        except ContractLogicError as e:
            msg = f"Contract revert: {e}"
            self.log(f"[{wallet.address}] {msg}")
            return MintResult(wallet=wallet, ok=False, error=msg, proxy_label=proxy_label)
        except Exception as e:
            msg = f"{type(e).__name__}: {e}"
            self.log(f"[{wallet.address}] {msg}")
            return MintResult(wallet=wallet, ok=False, error=msg, proxy_label=proxy_label)

    def mint_many(self, wallets: Sequence[Wallet]) -> List[MintResult]:
        self._stop = False
        results: List[MintResult] = []
        workers = max(1, int(self.config.max_workers))
        n = len(wallets)

        if self.config.use_proxies:
            px_n = sum(1 for p in (self.config.proxies or []) if p is not None)
            self.log(f"Proxy mode ON · assigned non-empty proxies: {px_n}/{n}")
        else:
            self.log("Proxy mode OFF · direct connection")

        if workers == 1:
            for i, w in enumerate(wallets):
                if self._stop:
                    break
                self.log(f"— mint {i + 1}/{n} —")
                r = self.mint_one(w, index=i)
                results.append(r)
                if self.config.stop_on_error and not r.ok and r.error != "Stopped by user":
                    self.log("stop_on_error=True → halting")
                    break
                if self.config.delay_seconds > 0 and i + 1 < n:
                    time.sleep(self.config.delay_seconds)
            return results

        self.log(f"Parallel mint with {workers} workers…")
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = {pool.submit(self.mint_one, w, i): (i, w) for i, w in enumerate(wallets)}
            for fut in as_completed(futs):
                if self._stop:
                    break
                results.append(fut.result())
        order = {w.address.lower(): i for i, w in enumerate(wallets)}
        results.sort(key=lambda r: order.get(r.wallet.address.lower(), 10**9))
        return results


def _safe(obj: Dict[str, Any]) -> Dict[str, Any]:
    out = {}
    for k, v in obj.items():
        if isinstance(v, (bytes, bytearray)):
            out[k] = "0x" + v.hex()
        elif isinstance(v, int):
            out[k] = v
        else:
            out[k] = str(v)
    return out


def parse_value_to_wei(w3: Web3, text: str) -> int:
    """Accept '0', '0.01', '10000000000000000', '0.01 ether'."""
    s = (text or "0").strip().lower()
    if not s:
        return 0
    if s.endswith("ether") or s.endswith("eth"):
        num = s.replace("ether", "").replace("eth", "").strip()
        return int(w3.to_wei(float(num), "ether"))
    if s.endswith("gwei"):
        num = s.replace("gwei", "").strip()
        return int(w3.to_wei(float(num), "gwei"))
    if s.endswith("wei"):
        num = s.replace("wei", "").strip()
        return int(float(num))
    if "." in s:
        return int(w3.to_wei(float(s), "ether"))
    return int(s, 0)

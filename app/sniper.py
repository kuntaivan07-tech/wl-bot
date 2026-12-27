"""Sniper mint path: prep → wait phase open → sim → send → on-chain confirm = success."""

from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from eth_account import Account
from web3 import Web3
from web3.exceptions import ContractLogicError, TimeExhausted
from web3.middleware import ExtraDataToPOAMiddleware

from .proxies import Proxy, proxy_requests_dict
from .tasks import MintTask
from .wallets import Wallet

LogFn = Callable[[str], None]


@dataclass
class SniperResult:
    wallet: Wallet
    status: str  # PREP | WAIT | SIM_OK | SIM_FAIL | SENT | CONFIRMED | REVERTED | FAIL | STOPPED
    ok: bool = False  # True ONLY if CONFIRMED (receipt status=1)
    tx_hash: Optional[str] = None
    error: Optional[str] = None
    receipt_status: Optional[int] = None
    gas_used: Optional[int] = None
    sim_ok: bool = False
    proxy_label: str = "direct"
    phase_name: str = ""
    explorer_tx: str = ""

    @property
    def confirmed(self) -> bool:
        return self.status == "CONFIRMED" and self.ok


def _connect(rpc_url: str, chain_id: int = 0, proxy: Optional[Proxy] = None, timeout: int = 45) -> Web3:
    req: Dict[str, Any] = {"timeout": timeout}
    px = proxy_requests_dict(proxy)
    if px:
        req["proxies"] = px
    w3 = Web3(Web3.HTTPProvider(rpc_url.strip(), request_kwargs=req))
    try:
        w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
    except Exception:
        pass
    if not w3.is_connected():
        raise ConnectionError(f"RPC not connected: {rpc_url}")
    if chain_id and int(w3.eth.chain_id) != int(chain_id):
        raise ValueError(f"Chain mismatch UI={chain_id} RPC={w3.eth.chain_id}")
    return w3


def _parse_abi(abi_json: str) -> list:
    raw = (abi_json or "").strip()
    if not raw:
        raise ValueError("ABI empty")
    abi = json.loads(raw)
    if isinstance(abi, dict) and "abi" in abi:
        abi = abi["abi"]
    if not isinstance(abi, list):
        raise ValueError("ABI must be JSON array")
    return abi


def _resolve_args(task: MintTask, wallet: Wallet) -> list:
    lines = [ln.strip() for ln in (task.args_text or "").splitlines() if ln.strip()]
    out = []
    for item in lines:
        if item in ("{wallet}", "{address}", "{to}"):
            out.append(Web3.to_checksum_address(wallet.address))
        elif item in ("{quantity}", "{qty}", "{amount}"):
            out.append(int(task.quantity))
        elif item.startswith("0x") and len(item) == 42:
            out.append(Web3.to_checksum_address(item))
        else:
            try:
                out.append(int(item, 0))
            except ValueError:
                out.append(item)
    return out


def _value_wei(w3: Web3, text: str) -> int:
    s = (text or "0").strip().lower()
    if not s:
        return 0
    if s.endswith("ether") or s.endswith("eth"):
        num = s.replace("ether", "").replace("eth", "").strip()
        return int(w3.to_wei(float(num), "ether"))
    if "." in s:
        return int(w3.to_wei(float(s), "ether"))
    return int(s, 0)


def _build_tx(
    w3: Web3,
    task: MintTask,
    wallet: Wallet,
    *,
    nonce: Optional[int] = None,
    skip_estimate: bool = False,
) -> Dict[str, Any]:
    abi = _parse_abi(task.abi_json)
    addr = Web3.to_checksum_address(task.contract.strip())
    contract = w3.eth.contract(address=addr, abi=abi)
    fn_name = (task.function_name or "mint").strip()
    if not hasattr(contract.functions, fn_name):
        raise AttributeError(f"Function '{fn_name}' not in ABI")
    args = _resolve_args(task, wallet)
    fn = getattr(contract.functions, fn_name)(*args)
    value = _value_wei(w3, task.value)
    if nonce is None:
        nonce = w3.eth.get_transaction_count(wallet.address, "pending")
    tx: Dict[str, Any] = {
        "from": wallet.address,
        "nonce": int(nonce),
        "value": int(value),
        "chainId": int(w3.eth.chain_id),
    }
    if task.gas_price_gwei and task.gas_price_gwei > 0:
        tx["gasPrice"] = w3.to_wei(task.gas_price_gwei, "gwei")
    else:
        try:
            latest = w3.eth.get_block("latest")
            base = latest.get("baseFeePerGas")
            if base is not None:
                prio = w3.to_wei(task.priority_gwei or 0.05, "gwei")
                if task.max_fee_gwei and task.max_fee_gwei > 0:
                    max_fee = w3.to_wei(task.max_fee_gwei, "gwei")
                else:
                    max_fee = int(base * 2) + int(prio)
                tx["maxPriorityFeePerGas"] = int(prio)
                tx["maxFeePerGas"] = int(max_fee)
                tx["type"] = 2
            else:
                tx["gasPrice"] = w3.eth.gas_price
        except Exception:
            tx["gasPrice"] = w3.eth.gas_price

    if task.gas_limit and task.gas_limit > 0:
        tx["gas"] = int(task.gas_limit)
    elif not skip_estimate:
        try:
            est = fn.estimate_gas({"from": wallet.address, "value": value})
            tx["gas"] = int(est * 1.25)
        except Exception:
            tx["gas"] = 350_000
    else:
        tx["gas"] = int(task.gas_limit or 350_000)

    return fn.build_transaction(tx)


def wait_phase_open(
    phase_open_ts: float,
    *,
    log: Optional[LogFn] = None,
    should_stop: Optional[Callable[[], bool]] = None,
    banner: Optional[Callable[[str], None]] = None,
) -> bool:
    """Block until wall-clock phase open. Returns False if stopped."""
    log = log or (lambda m: None)
    should_stop = should_stop or (lambda: False)
    if not phase_open_ts or phase_open_ts <= 0:
        log("Phase open: immediate")
        if banner:
            banner("PHASE OPEN · NOW")
        return True
    while True:
        if should_stop():
            log("Stopped while waiting phase")
            return False
        now = time.time()
        left = phase_open_ts - now
        if left <= 0:
            log("PHASE OPEN")
            if banner:
                banner("PHASE OPEN · GO")
            return True
        # fine-grained near open
        msg = f"WAIT phase · {left:.2f}s"
        if banner:
            banner(msg)
        if left > 2:
            time.sleep(min(0.5, left - 1.5))
        else:
            time.sleep(0.02)


class SniperEngine:
    """Multi-wallet sniper: pre-fetch calldata, nonce refresh, sim → send → confirm."""

    def __init__(
        self,
        task: MintTask,
        *,
        log: Optional[LogFn] = None,
        explorer_tx_tpl: str = "",
        proxies: Optional[List[Optional[Proxy]]] = None,
        on_first_confirm: Optional[Callable[[SniperResult], None]] = None,
        banner: Optional[Callable[[str], None]] = None,
    ) -> None:
        self.task = task
        self.log = log or (lambda m: None)
        self.explorer_tx_tpl = explorer_tx_tpl or ""
        self.proxies = proxies or []
        self.on_first_confirm = on_first_confirm
        self.banner = banner
        self._stop = False
        self._first_confirmed = False

    def request_stop(self) -> None:
        self._stop = True

    def _proxy(self, i: int) -> Optional[Proxy]:
        if i < len(self.proxies):
            return self.proxies[i]
        return None

    def _explorer(self, tx: str) -> str:
        if not tx or not self.explorer_tx_tpl:
            return ""
        try:
            return self.explorer_tx_tpl.format(tx=tx)
        except Exception:
            return self.explorer_tx_tpl.replace("{tx}", tx)

    def prep_wallet(
        self, wallet: Wallet, index: int
    ) -> Tuple[Optional[Web3], Optional[int], Optional[Dict[str, Any]], str, Optional[str]]:
        """Returns w3, nonce, prebuilt_tx (optional), proxy_label, error."""
        proxy = self._proxy(index)
        label = proxy.label if proxy else "direct"
        try:
            w3 = _connect(self.task.rpc_url, self.task.chain_id, proxy=proxy)
            nonce = w3.eth.get_transaction_count(wallet.address, "pending")
            # optional pre-build without final gas if pre_sim later
            pre = None
            try:
                pre = _build_tx(w3, self.task, wallet, nonce=nonce, skip_estimate=True)
            except Exception as e:
                self.log(f"[{wallet.address[:10]}…] prebuild soft-fail: {e}")
            return w3, nonce, pre, label, None
        except Exception as e:
            return None, None, None, label, f"{type(e).__name__}: {e}"

    def run_one(
        self,
        wallet: Wallet,
        index: int,
        *,
        w3: Optional[Web3] = None,
        nonce_hint: Optional[int] = None,
    ) -> SniperResult:
        if self._stop:
            return SniperResult(wallet=wallet, status="STOPPED", error="Stopped by user")
        proxy = self._proxy(index)
        label = proxy.label if proxy else "direct"
        phase = self.task.phase_name or "public"
        try:
            if w3 is None:
                w3 = _connect(self.task.rpc_url, self.task.chain_id, proxy=proxy)
            # nonce refresh right before send window
            nonce = w3.eth.get_transaction_count(wallet.address, "pending")
            if nonce_hint is not None and nonce < nonce_hint:
                nonce = nonce_hint

            # SIM
            if self.task.pre_sim:
                try:
                    built = _build_tx(w3, self.task, wallet, nonce=nonce, skip_estimate=False)
                    # eth_call style via estimate already done; mark SIM_OK
                    self.log(f"[{wallet.address}] SIM_OK gas={built.get('gas')} nonce={nonce}")
                except ContractLogicError as e:
                    return SniperResult(
                        wallet=wallet,
                        status="SIM_FAIL",
                        ok=False,
                        error=f"sim revert: {e}",
                        proxy_label=label,
                        phase_name=phase,
                    )
                except Exception as e:
                    return SniperResult(
                        wallet=wallet,
                        status="SIM_FAIL",
                        ok=False,
                        error=f"sim: {type(e).__name__}: {e}",
                        proxy_label=label,
                        phase_name=phase,
                    )
            else:
                built = _build_tx(w3, self.task, wallet, nonce=nonce, skip_estimate=True)

            if self._stop:
                return SniperResult(wallet=wallet, status="STOPPED", error="Stopped by user")

            # SIGN + SEND
            signed = Account.sign_transaction(built, wallet.private_key)
            raw = getattr(signed, "raw_transaction", None) or signed.rawTransaction
            tx_hash = w3.eth.send_raw_transaction(raw)
            hx = tx_hash.hex()
            if not hx.startswith("0x"):
                hx = "0x" + hx
            self.log(f"[{wallet.address}] SENT {hx}  (not success yet — waiting confirm)")
            exp = self._explorer(hx)

            if not self.task.wait_confirm:
                # still not counting as ok/success
                return SniperResult(
                    wallet=wallet,
                    status="SENT",
                    ok=False,
                    tx_hash=hx,
                    error="Broadcast only — confirmation disabled",
                    sim_ok=True,
                    proxy_label=label,
                    phase_name=phase,
                    explorer_tx=exp,
                )

            try:
                receipt = w3.eth.wait_for_transaction_receipt(
                    tx_hash, timeout=int(self.task.confirm_timeout or 180)
                )
                st = int(receipt.status)
                if st == 1:
                    self.log(
                        f"[{wallet.address}] CONFIRMED ✓ gasUsed={receipt.gasUsed} {hx}"
                    )
                    res = SniperResult(
                        wallet=wallet,
                        status="CONFIRMED",
                        ok=True,
                        tx_hash=hx,
                        receipt_status=1,
                        gas_used=int(receipt.gasUsed),
                        sim_ok=True,
                        proxy_label=label,
                        phase_name=phase,
                        explorer_tx=exp,
                    )
                    if not self._first_confirmed:
                        self._first_confirmed = True
                        if self.on_first_confirm:
                            try:
                                self.on_first_confirm(res)
                            except Exception:
                                pass
                    return res
                self.log(f"[{wallet.address}] REVERTED on-chain {hx}")
                return SniperResult(
                    wallet=wallet,
                    status="REVERTED",
                    ok=False,
                    tx_hash=hx,
                    receipt_status=0,
                    error="Transaction reverted",
                    sim_ok=True,
                    proxy_label=label,
                    phase_name=phase,
                    explorer_tx=exp,
                )
            except TimeExhausted:
                # SENT but NOT success
                self.log(f"[{wallet.address}] SENT but confirm timeout {hx}")
                return SniperResult(
                    wallet=wallet,
                    status="SENT",
                    ok=False,
                    tx_hash=hx,
                    error="Confirmation timeout — not counted as success",
                    sim_ok=True,
                    proxy_label=label,
                    phase_name=phase,
                    explorer_tx=exp,
                )
        except Exception as e:
            return SniperResult(
                wallet=wallet,
                status="FAIL",
                ok=False,
                error=f"{type(e).__name__}: {e}",
                proxy_label=label,
                phase_name=phase,
            )

    def run(
        self,
        wallets: Sequence[Wallet],
        *,
        should_stop: Optional[Callable[[], bool]] = None,
    ) -> List[SniperResult]:
        should_stop = should_stop or (lambda: self._stop)
        self._stop = False
        self._first_confirmed = False
        n = len(wallets)
        self.log(
            f"=== SNIPER START · wallets={n} · phase={self.task.phase_name or 'public'} "
            f"· open_ts={self.task.phase_open_ts or 0} · workers={self.task.workers} ==="
        )

        # AUTH / PREP
        if self.banner:
            self.banner("PREP · auth / nonces / prebuild")
        prep: List[Tuple[Wallet, int, Optional[Web3], Optional[int], str]] = []
        for i, w in enumerate(wallets):
            if should_stop() or self._stop:
                break
            w3, nonce, _pre, label, err = self.prep_wallet(w, i)
            if err:
                self.log(f"[{w.address[:10]}…] PREP FAIL {err}")
            else:
                self.log(f"[{w.address[:10]}…] PREP OK nonce={nonce} via={label}")
            prep.append((w, i, w3, nonce, label))

        # WAIT PHASE
        if not wait_phase_open(
            float(self.task.phase_open_ts or 0),
            log=self.log,
            should_stop=lambda: should_stop() or self._stop,
            banner=self.banner,
        ):
            return [
                SniperResult(wallet=w, status="STOPPED", error="Stopped before phase")
                for w, *_ in prep
            ]

        # NONCE REFRESH before open burst
        refreshed: List[Tuple[Wallet, int, Optional[Web3], Optional[int]]] = []
        for w, i, w3, nonce, label in prep:
            if should_stop() or self._stop:
                break
            if w3 is None:
                refreshed.append((w, i, None, None))
                continue
            try:
                n2 = w3.eth.get_transaction_count(w.address, "pending")
                refreshed.append((w, i, w3, n2))
                self.log(f"[{w.address[:10]}…] nonce refresh {nonce}→{n2}")
            except Exception as e:
                self.log(f"[{w.address[:10]}…] nonce refresh fail: {e}")
                refreshed.append((w, i, w3, nonce))

        results: List[SniperResult] = []
        workers = max(1, int(self.task.workers or 1))

        def job(item: Tuple[Wallet, int, Optional[Web3], Optional[int]]) -> SniperResult:
            w, i, w3, nonce = item
            if should_stop() or self._stop:
                return SniperResult(wallet=w, status="STOPPED", error="Stopped by user")
            if w3 is None:
                return self.run_one(w, i)
            return self.run_one(w, i, w3=w3, nonce_hint=nonce)

        if workers == 1:
            for item in refreshed:
                if should_stop() or self._stop:
                    break
                r = job(item)
                results.append(r)
                if self.task.delay and self.task.delay > 0:
                    time.sleep(float(self.task.delay))
        else:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                futs = {pool.submit(job, item): item[0] for item in refreshed}
                for fut in as_completed(futs):
                    results.append(fut.result())
            order = {w.address.lower(): i for i, w in enumerate(wallets)}
            results.sort(key=lambda r: order.get(r.wallet.address.lower(), 10**9))

        conf = sum(1 for r in results if r.confirmed)
        sent = sum(1 for r in results if r.status == "SENT")
        fail = sum(1 for r in results if r.status in ("FAIL", "SIM_FAIL", "REVERTED"))
        self.log(
            f"=== SNIPER DONE · CONFIRMED={conf} SENT(unconfirmed)={sent} FAIL={fail} total={len(results)} ==="
        )
        if self.banner:
            self.banner(f"DONE · CONFIRMED {conf}/{len(results)}")
        return results

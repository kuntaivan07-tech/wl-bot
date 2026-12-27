"""Exchange withdraw helpers (gas funding). API keys stay local — never log secrets."""

from __future__ import annotations

import hashlib
import hmac
import json
import random
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Sequence

LogFn = Callable[[str], None]


@dataclass
class WithdrawResult:
    address: str
    ok: bool
    amount: str
    withdraw_id: Optional[str] = None
    error: Optional[str] = None


@dataclass
class ExchangeConfig:
    exchange: str  # binance | okx | bybit
    api_key: str
    api_secret: str
    passphrase: str = ""  # OKX only
    coin: str = "ETH"
    network: str = "ETH"  # exchange network code, e.g. ETH, BASE, ARBITRUM, BSC, MATIC
    amount: str = "0.0003"  # fixed amount per wallet if amount_max empty
    amount_min: str = ""  # optional random range
    amount_max: str = ""
    delay_seconds: float = 1.5
    stop_on_error: bool = False


def _rand_amount(cfg: ExchangeConfig) -> str:
    a = (cfg.amount_min or "").strip()
    b = (cfg.amount_max or "").strip()
    if a and b:
        lo = float(a)
        hi = float(b)
        if hi < lo:
            lo, hi = hi, lo
        # up to 8 decimals
        val = random.uniform(lo, hi)
        return f"{val:.8f}".rstrip("0").rstrip(".") or "0"
    return (cfg.amount or "").strip()


class BinanceClient:
    BASE = "https://api.binance.com"

    def __init__(self, api_key: str, api_secret: str) -> None:
        self.api_key = api_key.strip()
        self.api_secret = api_secret.strip()

    def _sign(self, params: Dict[str, str]) -> str:
        query = urllib.parse.urlencode(params)
        sig = hmac.new(
            self.api_secret.encode("utf-8"),
            query.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return query + "&signature=" + sig

    def _request(
        self,
        method: str,
        path: str,
        params: Optional[Dict[str, str]] = None,
        signed: bool = False,
    ) -> object:
        params = dict(params or {})
        headers = {"X-MBX-APIKEY": self.api_key, "User-Agent": "Si4ennSoft/1.2"}
        if signed:
            params["timestamp"] = str(int(time.time() * 1000))
            params.setdefault("recvWindow", "60000")
            body = self._sign(params)
        else:
            body = urllib.parse.urlencode(params)

        if method == "GET":
            url = f"{self.BASE}{path}" + (f"?{body}" if body else "")
            req = urllib.request.Request(url, headers=headers, method="GET")
        else:
            url = f"{self.BASE}{path}"
            req = urllib.request.Request(
                url,
                data=body.encode("utf-8"),
                headers={**headers, "Content-Type": "application/x-www-form-urlencoded"},
                method=method,
            )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="replace")
            try:
                data = json.loads(err_body)
                msg = data.get("msg") or data.get("message") or err_body
            except Exception:
                msg = err_body or str(e)
            raise RuntimeError(f"Binance HTTP {e.code}: {msg}") from e

    def ping(self) -> str:
        # account status / api key check
        data = self._request("GET", "/api/v3/account", signed=True)
        if isinstance(data, dict) and "balances" in data:
            return "Binance API OK (spot account)"
        return "Binance API OK"

    def withdraw(self, coin: str, network: str, address: str, amount: str) -> str:
        params = {
            "coin": coin.strip().upper(),
            "address": address.strip(),
            "amount": amount.strip(),
            "network": network.strip(),
        }
        data = self._request("POST", "/sapi/v1/capital/withdraw/apply", params=params, signed=True)
        if isinstance(data, dict):
            wid = data.get("id") or data.get("tranId") or data.get("withdrawOrderId")
            if wid is not None:
                return str(wid)
        return json.dumps(data)


class OkxClient:
    BASE = "https://www.okx.com"

    def __init__(self, api_key: str, api_secret: str, passphrase: str) -> None:
        self.api_key = api_key.strip()
        self.api_secret = api_secret.strip()
        self.passphrase = passphrase

    def _ts(self) -> str:
        # ISO8601 with millis
        return time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())

    def _sign(self, ts: str, method: str, path: str, body: str) -> str:
        prehash = f"{ts}{method.upper()}{path}{body}"
        dig = hmac.new(
            self.api_secret.encode("utf-8"),
            prehash.encode("utf-8"),
            hashlib.sha256,
        ).digest()
        import base64

        return base64.b64encode(dig).decode("ascii")

    def _request(self, method: str, path: str, body_obj: Optional[dict] = None) -> object:
        import base64

        body = json.dumps(body_obj) if body_obj is not None else ""
        ts = self._ts()
        sign = self._sign(ts, method, path, body)
        headers = {
            "OK-ACCESS-KEY": self.api_key,
            "OK-ACCESS-SIGN": sign,
            "OK-ACCESS-TIMESTAMP": ts,
            "OK-ACCESS-PASSPHRASE": self.passphrase,
            "Content-Type": "application/json",
            "User-Agent": "Si4ennSoft/1.2",
        }
        url = self.BASE + path
        data = body.encode("utf-8") if body else None
        req = urllib.request.Request(url, data=data, headers=headers, method=method.upper())
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"OKX HTTP {e.code}: {err_body}") from e

    def ping(self) -> str:
        data = self._request("GET", "/api/v5/account/balance")
        if isinstance(data, dict) and str(data.get("code")) == "0":
            return "OKX API OK"
        raise RuntimeError(f"OKX ping failed: {data}")

    def withdraw(self, coin: str, network: str, address: str, amount: str) -> str:
        # OKX chain name often like ETH-ERC20, ETH-Base — user supplies network as chain
        body = {
            "ccy": coin.strip().upper(),
            "amt": amount.strip(),
            "dest": "4",  # on-chain
            "toAddr": address.strip(),
            "chain": network.strip(),
        }
        data = self._request("POST", "/api/v5/asset/withdrawal", body)
        if not isinstance(data, dict):
            raise RuntimeError(str(data))
        if str(data.get("code")) != "0":
            raise RuntimeError(data.get("msg") or str(data))
        rows = data.get("data") or []
        if rows and isinstance(rows, list):
            return str(rows[0].get("wdId") or rows[0])
        return "ok"


class BybitClient:
    BASE = "https://api.bybit.com"

    def __init__(self, api_key: str, api_secret: str) -> None:
        self.api_key = api_key.strip()
        self.api_secret = api_secret.strip()

    def _sign_query(self, ts: str, query: str) -> str:
        # V5: sign = HMAC_SHA256(secret, timestamp + api_key + recv_window + payload)
        payload = f"{ts}{self.api_key}5000{query}"
        return hmac.new(
            self.api_secret.encode("utf-8"),
            payload.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

    def _request(self, method: str, path: str, params: Optional[Dict[str, str]] = None) -> object:
        params = dict(params or {})
        ts = str(int(time.time() * 1000))
        if method == "GET":
            query = urllib.parse.urlencode(sorted(params.items()))
            sign = self._sign_query(ts, query)
            url = f"{self.BASE}{path}" + (f"?{query}" if query else "")
            headers = {
                "X-BAPI-API-KEY": self.api_key,
                "X-BAPI-SIGN": sign,
                "X-BAPI-TIMESTAMP": ts,
                "X-BAPI-RECV-WINDOW": "5000",
                "User-Agent": "Si4ennSoft/1.2",
            }
            req = urllib.request.Request(url, headers=headers, method="GET")
        else:
            body = json.dumps(params)
            sign = self._sign_query(ts, body)
            headers = {
                "X-BAPI-API-KEY": self.api_key,
                "X-BAPI-SIGN": sign,
                "X-BAPI-TIMESTAMP": ts,
                "X-BAPI-RECV-WINDOW": "5000",
                "Content-Type": "application/json",
                "User-Agent": "Si4ennSoft/1.2",
            }
            req = urllib.request.Request(
                self.BASE + path, data=body.encode("utf-8"), headers=headers, method="POST"
            )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Bybit HTTP {e.code}: {err_body}") from e

    def ping(self) -> str:
        data = self._request("GET", "/v5/account/wallet-balance", {"accountType": "UNIFIED"})
        if isinstance(data, dict) and str(data.get("retCode")) == "0":
            return "Bybit API OK"
        # fallback FUND wallet
        data2 = self._request("GET", "/v5/asset/transfer/query-account-coins-balance", {"accountType": "FUND"})
        if isinstance(data2, dict) and str(data2.get("retCode")) == "0":
            return "Bybit API OK (fund)"
        raise RuntimeError(f"Bybit ping failed: {data}")

    def withdraw(self, coin: str, network: str, address: str, amount: str) -> str:
        params = {
            "coin": coin.strip().upper(),
            "chain": network.strip(),
            "address": address.strip(),
            "amount": amount.strip(),
            "timestamp": int(time.time() * 1000),
            "forceChain": 1,
            "accountType": "FUND",
        }
        # Bybit wants JSON numbers for timestamp — send via dict then json
        data = self._request("POST", "/v5/asset/withdraw/create", {k: str(v) for k, v in params.items()})
        # re-do properly with mixed types
        ts = str(int(time.time() * 1000))
        body_obj = {
            "coin": coin.strip().upper(),
            "chain": network.strip(),
            "address": address.strip(),
            "amount": amount.strip(),
            "timestamp": int(time.time() * 1000),
            "forceChain": 1,
            "accountType": "FUND",
        }
        body = json.dumps(body_obj)
        sign = self._sign_query(ts, body)
        headers = {
            "X-BAPI-API-KEY": self.api_key,
            "X-BAPI-SIGN": sign,
            "X-BAPI-TIMESTAMP": ts,
            "X-BAPI-RECV-WINDOW": "5000",
            "Content-Type": "application/json",
            "User-Agent": "Si4ennSoft/1.2",
        }
        req = urllib.request.Request(
            self.BASE + "/v5/asset/withdraw/create",
            data=body.encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"Bybit HTTP {e.code}: {e.read().decode('utf-8', errors='replace')}") from e
        if str(data.get("retCode")) != "0":
            raise RuntimeError(data.get("retMsg") or str(data))
        res = data.get("result") or {}
        return str(res.get("id") or res)


def make_client(cfg: ExchangeConfig):
    ex = cfg.exchange.strip().lower()
    if ex == "binance":
        if not cfg.api_key or not cfg.api_secret:
            raise ValueError("Binance: потрібні API Key і Secret")
        return BinanceClient(cfg.api_key, cfg.api_secret)
    if ex == "okx":
        if not cfg.api_key or not cfg.api_secret or not cfg.passphrase:
            raise ValueError("OKX: потрібні API Key, Secret і Passphrase")
        return OkxClient(cfg.api_key, cfg.api_secret, cfg.passphrase)
    if ex == "bybit":
        if not cfg.api_key or not cfg.api_secret:
            raise ValueError("Bybit: потрібні API Key і Secret")
        return BybitClient(cfg.api_key, cfg.api_secret)
    raise ValueError(f"Невідома біржа: {cfg.exchange}")


def test_exchange(cfg: ExchangeConfig) -> str:
    client = make_client(cfg)
    return client.ping()


def withdraw_to_wallets(
    cfg: ExchangeConfig,
    addresses: Sequence[str],
    *,
    log: Optional[LogFn] = None,
    should_stop: Optional[Callable[[], bool]] = None,
) -> List[WithdrawResult]:
    """Withdraw gas to each address. Keys never written to logs."""
    log = log or (lambda m: None)
    should_stop = should_stop or (lambda: False)
    if not addresses:
        raise ValueError("Немає адрес гаманців")
    client = make_client(cfg)
    results: List[WithdrawResult] = []
    total = len(addresses)
    log(f"Exchange withdraw · {cfg.exchange} · {cfg.coin}/{cfg.network} · {total} addresses")

    for i, addr in enumerate(addresses, start=1):
        if should_stop():
            log("Зупинено користувачем.")
            break
        amount = _rand_amount(cfg)
        if not amount or float(amount) <= 0:
            results.append(
                WithdrawResult(address=addr, ok=False, amount=amount or "0", error="amount <= 0")
            )
            log(f"[{i}/{total}] FAIL {addr[:10]}… · bad amount")
            if cfg.stop_on_error:
                break
            continue
        try:
            wid = client.withdraw(cfg.coin, cfg.network, addr, amount)
            results.append(
                WithdrawResult(address=addr, ok=True, amount=amount, withdraw_id=str(wid))
            )
            log(f"[{i}/{total}] OK {addr} · {amount} {cfg.coin} · id={wid}")
        except Exception as e:
            results.append(
                WithdrawResult(address=addr, ok=False, amount=amount, error=str(e))
            )
            log(f"[{i}/{total}] FAIL {addr} · {e}")
            if cfg.stop_on_error:
                break
        if i < total and cfg.delay_seconds > 0:
            time.sleep(cfg.delay_seconds)

    ok_n = sum(1 for r in results if r.ok)
    log(f"Withdraw done · ok={ok_n}/{len(results)}")
    return results


# Common network code hints for UI
NETWORK_HINTS = {
    "binance": [
        "ETH",
        "BASE",
        "ARBITRUM",
        "OPTIMISM",
        "BSC",
        "MATIC",
        "AVAXC",
    ],
    "okx": [
        "ETH-ERC20",
        "ETH-Base",
        "ETH-Arbitrum One",
        "ETH-Optimism",
        "ETH-OKTC",
    ],
    "bybit": [
        "ETH",
        "BASE",
        "ARBI",
        "OP",
        "BSC",
        "MATIC",
    ],
}

"""Whitelist (WL) registration for mint sites — HTTP + optional captcha + wallet sign."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence

from eth_account import Account
from eth_account.messages import encode_defunct
from web3 import Web3

from .captcha import CaptchaConfig, CaptchaService
from .proxies import Proxy, assign_proxies, parse_proxy_text, proxy_requests_dict
from .wallets import Wallet

LogFn = Callable[[str], None]


@dataclass
class WhitelistConfig:
    # Endpoint
    url: str = ""
    method: str = "POST"  # GET | POST
    # JSON body template — placeholders replaced per wallet
    # {address} {address_lower} {signature} {message} {captcha} {timestamp}
    body_template: str = '{"address":"{address}","captchaToken":"{captcha}"}'
    # Extra headers as JSON object string, e.g. {"Authorization":"Bearer x"}
    headers_json: str = "{}"
    content_type: str = "application/json"
    # Captcha
    captcha_type: str = "none"  # none | recaptcha_v2 | recaptcha_v3 | hcaptcha | turnstile
    captcha_sitekey: str = ""
    captcha_page_url: str = ""  # defaults to WL url
    captcha_action: str = "submit"  # v3 action
    captcha_provider: str = "2captcha"
    captcha_api_key: str = ""
    # Optional EIP-191 message sign before submit
    sign_message: bool = False
    # Message template: {address} {timestamp}
    sign_message_template: str = "Sign this message to join whitelist:\n{address}\nTimestamp: {timestamp}"
    # Timing / control
    delay_seconds: float = 1.0
    stop_on_error: bool = False
    timeout: float = 45.0
    # Success heuristic: HTTP 2xx and (optional) body contains one of these (comma-sep), case-insensitive
    success_contains: str = "success,ok,true,registered,whitelist,added"
    # Proxies optional (raw multiline text); empty = direct
    use_proxies: bool = False
    proxy_text: str = ""
    strict_proxy: bool = False


@dataclass
class WhitelistResult:
    wallet: Wallet
    ok: bool
    status_code: int = 0
    response: str = ""
    error: Optional[str] = None


def _fill(template: str, mapping: Dict[str, str]) -> str:
    out = template or ""
    for k, v in mapping.items():
        out = out.replace("{" + k + "}", v)
    return out


def _parse_headers(headers_json: str, content_type: str) -> Dict[str, str]:
    headers: Dict[str, str] = {
        "User-Agent": "Si4ennSoft/1.7",
        "Accept": "application/json, text/plain, */*",
    }
    if content_type:
        headers["Content-Type"] = content_type
    raw = (headers_json or "").strip()
    if raw:
        try:
            obj = json.loads(raw)
            if isinstance(obj, dict):
                for k, v in obj.items():
                    headers[str(k)] = str(v)
        except Exception as e:
            raise ValueError(f"headers_json invalid JSON: {e}") from e
    return headers


def _http(
    method: str,
    url: str,
    *,
    headers: Dict[str, str],
    body: Optional[bytes] = None,
    timeout: float = 45.0,
    proxies: Optional[dict] = None,
) -> tuple[int, str]:
    # Prefer requests if proxies needed
    if proxies:
        try:
            import requests

            r = requests.request(
                method.upper(),
                url,
                headers=headers,
                data=body,
                timeout=timeout,
                proxies=proxies,
            )
            return int(r.status_code), r.text
        except ImportError:
            pass
    req = urllib.request.Request(url, data=body, headers=headers, method=method.upper())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return int(resp.status), resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        return int(e.code), raw


def _sign_message(wallet: Wallet, message: str) -> str:
    msg = encode_defunct(text=message)
    signed = Account.sign_message(msg, private_key=wallet.private_key)
    sig = signed.signature.hex()
    if not sig.startswith("0x"):
        sig = "0x" + sig
    return sig


def _is_success(status: int, body: str, success_contains: str) -> bool:
    if status < 200 or status >= 300:
        # some APIs return 200 only on success; 4xx = fail
        # still allow body keywords on 200-range only by default
        if status >= 400:
            return False
    needles = [x.strip().lower() for x in (success_contains or "").split(",") if x.strip()]
    if not needles:
        return 200 <= status < 300
    low = (body or "").lower()
    # if any needle matches → ok; if body empty and 2xx → ok
    if not low and 200 <= status < 300:
        return True
    return any(n in low for n in needles)


def register_one(
    wallet: Wallet,
    cfg: WhitelistConfig,
    captcha: CaptchaService,
    *,
    proxy: Optional[Proxy] = None,
    log: Optional[LogFn] = None,
) -> WhitelistResult:
    log = log or (lambda m: None)
    try:
        url = (cfg.url or "").strip()
        if not url:
            raise ValueError("WL URL is empty")
        addr = Web3.to_checksum_address(wallet.address)
        ts = str(int(time.time()))
        captcha_token = ""
        ct = (cfg.captcha_type or "none").lower()
        if ct not in ("", "none", "off"):
            page = (cfg.captcha_page_url or url).strip()
            captcha_token = captcha.solve(
                ct,
                cfg.captcha_sitekey,
                page,
                action=cfg.captcha_action or "submit",
            )
            log(f"[{addr[:10]}…] captcha ok · {len(captcha_token)} chars")

        message = ""
        signature = ""
        if cfg.sign_message:
            message = _fill(
                cfg.sign_message_template,
                {"address": addr, "address_lower": addr.lower(), "timestamp": ts},
            )
            signature = _sign_message(wallet, message)

        mapping = {
            "address": addr,
            "address_lower": addr.lower(),
            "signature": signature,
            "message": message,
            "captcha": captcha_token,
            "captchaToken": captcha_token,
            "timestamp": ts,
        }
        body_str = _fill(cfg.body_template, mapping)
        headers = _parse_headers(cfg.headers_json, cfg.content_type)
        method = (cfg.method or "POST").upper()
        data = body_str.encode("utf-8") if method in ("POST", "PUT", "PATCH") else None
        # GET with body unused — allow query substitution in URL too
        url_filled = _fill(url, mapping)
        px = proxy_requests_dict(proxy)
        status, text = _http(
            method,
            url_filled,
            headers=headers,
            body=data,
            timeout=float(cfg.timeout or 45),
            proxies=px,
        )
        ok = _is_success(status, text, cfg.success_contains)
        snippet = (text or "").replace("\n", " ")[:240]
        if ok:
            log(f"[{addr}] WL OK · HTTP {status} · {snippet}")
            return WhitelistResult(wallet=wallet, ok=True, status_code=status, response=snippet)
        log(f"[{addr}] WL FAIL · HTTP {status} · {snippet}")
        return WhitelistResult(
            wallet=wallet,
            ok=False,
            status_code=status,
            response=snippet,
            error=f"HTTP {status}",
        )
    except Exception as e:
        msg = f"{type(e).__name__}: {e}"
        log(f"[{wallet.address[:10]}…] WL ERR · {msg}")
        return WhitelistResult(wallet=wallet, ok=False, error=msg)


def register_many(
    wallets: Sequence[Wallet],
    cfg: WhitelistConfig,
    *,
    log: Optional[LogFn] = None,
    should_stop: Optional[Callable[[], bool]] = None,
) -> List[WhitelistResult]:
    log = log or (lambda m: None)
    should_stop = should_stop or (lambda: False)
    captcha = CaptchaService(
        CaptchaConfig(
            provider=(cfg.captcha_provider or "2captcha").lower(),
            api_key=cfg.captcha_api_key or "",
        )
    )
    proxies: List[Optional[Proxy]] = [None] * len(wallets)
    if cfg.use_proxies:
        plist = parse_proxy_text(cfg.proxy_text or "")
        if not plist:
            raise ValueError("Use proxies ON but proxy list empty")
        proxies = assign_proxies(
            len(wallets), plist, strict_one_to_one=bool(cfg.strict_proxy)
        )

    results: List[WhitelistResult] = []
    n = len(wallets)
    log(
        f"WL register · {n} wallets · method={cfg.method} · captcha={cfg.captcha_type} "
        f"· provider={cfg.captcha_provider}"
    )
    for i, w in enumerate(wallets):
        if should_stop():
            log("WL stopped by user")
            break
        log(f"— WL {i + 1}/{n} —")
        r = register_one(w, cfg, captcha, proxy=proxies[i], log=log)
        results.append(r)
        if cfg.stop_on_error and not r.ok:
            log("stop_on_error → halt")
            break
        if cfg.delay_seconds > 0 and i + 1 < n:
            time.sleep(float(cfg.delay_seconds))
    ok = sum(1 for x in results if x.ok)
    log(f"WL done · ok={ok}/{len(results)}")
    return results

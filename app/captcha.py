"""Captcha solvers — based on 4. acc.auto_reg CaptchaService (2captcha + CapSolver)."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Dict, Optional


@dataclass
class CaptchaConfig:
    provider: str = "2captcha"  # 2captcha | capsolver
    api_key: str = ""
    api_url: str = ""  # optional override (capsolver base)


class CaptchaService:
    """Solve reCAPTCHA v2/v3, hCaptcha, Turnstile via 2captcha or CapSolver."""

    def __init__(self, cfg: Optional[CaptchaConfig] = None) -> None:
        self.cfg = cfg or CaptchaConfig()

    def configure(self, api_key: str, provider: str = "2captcha", api_url: str = "") -> None:
        self.cfg.api_key = (api_key or "").strip()
        self.cfg.provider = (provider or "2captcha").strip().lower()
        self.cfg.api_url = (api_url or "").strip()

    def is_configured(self) -> bool:
        return bool(self.cfg.api_key)

    # ---- CapSolver ----
    def _capsolver_request(self, task_body: Dict[str, Any]) -> str:
        url = (self.cfg.api_url or "https://api.capsolver.com").rstrip("/")
        create_data = json.dumps(
            {"clientKey": self.cfg.api_key, "task": task_body}
        ).encode("utf-8")
        req = urllib.request.Request(
            url + "/createTask",
            data=create_data,
            headers={"Content-Type": "application/json", "User-Agent": "Si4ennSoft/1.7"},
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                result = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"CapSolver HTTP {e.code}: {body}") from e
        if result.get("errorId", 0) != 0:
            raise RuntimeError(
                "CapSolver error: "
                + str(result.get("errorDescription") or result.get("errorCode") or result)
            )
        task_id = result.get("taskId")
        if not task_id:
            raise RuntimeError(f"CapSolver no taskId: {result}")

        for _ in range(120):
            time.sleep(3)
            get_data = json.dumps(
                {"clientKey": self.cfg.api_key, "taskId": task_id}
            ).encode("utf-8")
            get_req = urllib.request.Request(
                url + "/getTaskResult",
                data=get_data,
                headers={"Content-Type": "application/json", "User-Agent": "Si4ennSoft/1.7"},
            )
            with urllib.request.urlopen(get_req, timeout=30) as resp:
                poll = json.loads(resp.read().decode("utf-8"))
            status = poll.get("status", "")
            if status == "ready":
                solution = poll.get("solution") or {}
                tok = (
                    solution.get("gRecaptchaResponse")
                    or solution.get("token")
                    or solution.get("text")
                    or ""
                )
                if not tok:
                    raise RuntimeError(f"CapSolver empty solution: {poll}")
                return str(tok)
            if status == "failed":
                raise RuntimeError(f"CapSolver task failed: {poll}")
        raise RuntimeError("CapSolver timeout (360s)")

    # ---- 2Captcha ----
    def _2captcha_create(self, params: Dict[str, str]) -> str:
        params = dict(params)
        params["key"] = self.cfg.api_key
        params["json"] = "1"
        create_url = "https://2captcha.com/in.php?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(create_url, headers={"User-Agent": "Si4ennSoft/1.7"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read().decode("utf-8"))
        if str(result.get("status")) != "1":
            raise RuntimeError(f"2Captcha create error: {result.get('request', result)}")
        return str(result["request"])

    def _2captcha_poll(self, task_id: str) -> str:
        for _ in range(120):
            time.sleep(5)
            get_url = (
                "https://2captcha.com/res.php?"
                + urllib.parse.urlencode(
                    {
                        "key": self.cfg.api_key,
                        "action": "get",
                        "id": task_id,
                        "json": "1",
                    }
                )
            )
            get_req = urllib.request.Request(get_url, headers={"User-Agent": "Si4ennSoft/1.7"})
            with urllib.request.urlopen(get_req, timeout=30) as resp:
                poll = json.loads(resp.read().decode("utf-8"))
            if str(poll.get("status")) == "1":
                return str(poll["request"])
            req_msg = str(poll.get("request") or "")
            if req_msg != "CAPCHA_NOT_READY":
                raise RuntimeError(f"2Captcha error: {req_msg or poll}")
        raise RuntimeError("2Captcha timeout (600s)")

    def _2captcha_request(self, method: str, site_key: str, page_url: str, **kwargs: Any) -> str:
        params: Dict[str, str] = {
            "method": method,
            "sitekey": site_key,
            "pageurl": page_url,
        }
        for k, v in kwargs.items():
            if v is None:
                continue
            params[str(k)] = str(v)
        task_id = self._2captcha_create(params)
        return self._2captcha_poll(task_id)

    def get_balance(self) -> str:
        if not self.is_configured():
            raise ValueError("API key empty")
        prov = self.cfg.provider
        if prov == "2captcha":
            url = (
                "https://2captcha.com/res.php?"
                + urllib.parse.urlencode(
                    {"key": self.cfg.api_key, "action": "getbalance", "json": "1"}
                )
            )
            req = urllib.request.Request(url, headers={"User-Agent": "Si4ennSoft/1.7"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if str(data.get("status")) == "1":
                return f"2Captcha balance: ${data.get('request')}"
            raise RuntimeError(str(data.get("request") or data))
        # capsolver
        url = (self.cfg.api_url or "https://api.capsolver.com").rstrip("/") + "/getBalance"
        body = json.dumps({"clientKey": self.cfg.api_key}).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=body,
            headers={"Content-Type": "application/json", "User-Agent": "Si4ennSoft/1.7"},
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if data.get("errorId", 0) != 0:
            raise RuntimeError(str(data.get("errorDescription") or data))
        return f"CapSolver balance: ${data.get('balance')}"

    def solve(
        self,
        captcha_type: str,
        site_key: str,
        page_url: str,
        *,
        action: str = "",
        min_score: float = 0.3,
        is_invisible: bool = False,
    ) -> str:
        """Unified solve. captcha_type: recaptcha_v2 | recaptcha_v3 | hcaptcha | turnstile | none."""
        ct = (captcha_type or "none").strip().lower()
        if ct in ("", "none", "off", "disabled"):
            return ""
        if not self.is_configured():
            raise ValueError("Captcha API key is empty — set 2Captcha/CapSolver key")
        site_key = (site_key or "").strip()
        page_url = (page_url or "").strip()
        if not site_key or not page_url:
            raise ValueError("site_key and page_url required for captcha")

        prov = self.cfg.provider
        if ct in ("recaptcha_v2", "recaptchav2", "v2"):
            if prov == "2captcha":
                extra = {"invisible": "1"} if is_invisible else {}
                return self._2captcha_request("userrecaptcha", site_key, page_url, **extra)
            task = {
                "type": "ReCaptchaV2TaskProxyLess",
                "websiteURL": page_url,
                "websiteKey": site_key,
            }
            if is_invisible:
                task["isInvisible"] = True
            return self._capsolver_request(task)

        if ct in ("recaptcha_v3", "recaptchav3", "v3"):
            if prov == "2captcha":
                return self._2captcha_request(
                    "userrecaptcha",
                    site_key,
                    page_url,
                    version="v3",
                    action=action or "verify",
                    min_score=str(min_score),
                )
            task = {
                "type": "ReCaptchaV3TaskProxyLess",
                "websiteURL": page_url,
                "websiteKey": site_key,
                "pageAction": action or "verify",
                "minScore": min_score,
            }
            return self._capsolver_request(task)

        if ct in ("hcaptcha", "h-captcha"):
            if prov == "2captcha":
                return self._2captcha_request("hcaptcha", site_key, page_url)
            task = {
                "type": "HCaptchaTaskProxyLess",
                "websiteURL": page_url,
                "websiteKey": site_key,
            }
            return self._capsolver_request(task)

        if ct in ("turnstile", "cf_turnstile", "cloudflare"):
            if prov == "2captcha":
                return self._2captcha_request("turnstile", site_key, page_url)
            task = {
                "type": "AntiTurnstileTaskProxyLess",
                "websiteURL": page_url,
                "websiteKey": site_key,
            }
            return self._capsolver_request(task)

        raise ValueError(f"Unknown captcha type: {captcha_type}")

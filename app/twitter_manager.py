# -*- coding: utf-8 -*-
"""Twitter/X multi-account manager for WL missions (follow/like/reply/quote).

Auth model: browser cookies per account
  auth_token + ct0  (exported from X session)
Optional proxy per account (Webshare host:port:user:pass).

Actions use X web endpoints with session cookies (same surface the browser uses).
"""
from __future__ import annotations

import json
import random
import re
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence
from urllib.parse import quote, urlparse

import requests

from .proxies import Proxy, parse_proxy_text, proxy_requests_dict

LogFn = Callable[[str], None]

DEFAULT_STORE = Path("data") / "twitter_accounts.json"
DEFAULT_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)
# Public web bearer used by x.com front-end (not a secret app key).
WEB_BEARER = (
    "Bearer AAAAAAAAAAAAAAAAAAAAANRILgAAAAAAnNwIzUejRCOuH5E6I8xnZz4puTs"
    "%3D1Zv7ttfk8LF81IUq16cHjhLTvJu4FA33AGWWjCpTnA"
)


@dataclass
class TwAccount:
    id: str
    username: str = ""
    auth_token: str = ""
    ct0: str = ""
    proxy: str = ""  # raw proxy line
    label: str = ""
    enabled: bool = True
    # last known status
    last_status: str = ""
    last_error: str = ""

    @property
    def handle(self) -> str:
        u = (self.username or "").strip().lstrip("@")
        return u


@dataclass
class TwActionResult:
    account_id: str
    username: str
    action: str
    ok: bool
    detail: str = ""
    proof_url: str = ""


@dataclass
class TwMission:
    """WL-style mission matching forms like Follow/Like/Quote/Comment + wallet."""

    target_user: str = ""  # @project
    like_tweet_url: str = ""
    quote_tweet_url: str = ""
    quote_text: str = "LFG"
    comment_tweet_url: str = ""  # often same as pinned
    comment_text: str = ""  # may include @inf1 @inf2 @inf3
    tag_influencers: str = ""  # "@a @b @c" appended to comment if set
    follow: bool = True
    like: bool = True
    quote: bool = False
    comment: bool = True
    # delays
    delay_min: float = 3.0
    delay_max: float = 8.0
    stop_on_error: bool = False
    workers: int = 1


def _rid() -> str:
    return uuid.uuid4().hex[:10]


def _sleep_range(a: float, b: float, should_stop: Optional[Callable[[], bool]] = None) -> None:
    lo, hi = (a, b) if a <= b else (b, a)
    total = random.uniform(max(0.0, lo), max(0.0, hi))
    end = time.time() + total
    while time.time() < end:
        if should_stop and should_stop():
            return
        time.sleep(min(0.25, max(0.0, end - time.time())))


def parse_tweet_id(url_or_id: str) -> str:
    s = (url_or_id or "").strip()
    if not s:
        return ""
    if s.isdigit():
        return s
    m = re.search(r"status(?:es)?/(\d+)", s)
    if m:
        return m.group(1)
    m = re.search(r"(\d{8,})", s)
    return m.group(1) if m else ""


def parse_username(user_or_url: str) -> str:
    s = (user_or_url or "").strip()
    if not s:
        return ""
    s = s.lstrip("@")
    m = re.search(r"(?:x\.com|twitter\.com)/([A-Za-z0-9_]{1,15})(?:/|$|\?)", s)
    if m:
        return m.group(1)
    # bare handle
    if re.fullmatch(r"[A-Za-z0-9_]{1,15}", s):
        return s
    return s.split("/")[0].lstrip("@")


class TwAccountStore:
    def __init__(self, path: str | Path = DEFAULT_STORE) -> None:
        self.path = Path(path)
        self.accounts: List[TwAccount] = []
        self.load()

    def load(self) -> None:
        if not self.path.exists():
            self.accounts = []
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            rows = data.get("accounts") if isinstance(data, dict) else data
            out: List[TwAccount] = []
            for r in rows or []:
                if not isinstance(r, dict):
                    continue
                out.append(
                    TwAccount(
                        id=str(r.get("id") or _rid()),
                        username=str(r.get("username") or ""),
                        auth_token=str(r.get("auth_token") or ""),
                        ct0=str(r.get("ct0") or ""),
                        proxy=str(r.get("proxy") or ""),
                        label=str(r.get("label") or ""),
                        enabled=bool(r.get("enabled", True)),
                        last_status=str(r.get("last_status") or ""),
                        last_error=str(r.get("last_error") or ""),
                    )
                )
            self.accounts = out
        except Exception:
            self.accounts = []

    def save(self) -> Path:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"version": 1, "accounts": [asdict(a) for a in self.accounts]}
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.path)
        return self.path

    def upsert(self, acc: TwAccount) -> None:
        for i, a in enumerate(self.accounts):
            if a.id == acc.id or (
                acc.username and a.username.lower() == acc.username.lower().lstrip("@")
            ):
                self.accounts[i] = acc
                self.save()
                return
        self.accounts.append(acc)
        self.save()

    def delete(self, account_id: str) -> None:
        self.accounts = [a for a in self.accounts if a.id != account_id]
        self.save()

    def enabled_accounts(self) -> List[TwAccount]:
        return [a for a in self.accounts if a.enabled and a.auth_token and a.ct0]

    def import_lines(self, text: str) -> int:
        """Import formats (one per line):
        username:auth_token:ct0
        username:auth_token:ct0:proxy
        auth_token:ct0
        auth_token|ct0|username|proxy
        """
        n = 0
        for raw in (text or "").splitlines():
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            username = ""
            auth = ""
            ct0 = ""
            proxy = ""
            if "|" in line:
                parts = [p.strip() for p in line.split("|")]
            else:
                parts = [p.strip() for p in line.split(":")]
            if len(parts) == 2:
                auth, ct0 = parts[0], parts[1]
            elif len(parts) == 3:
                # username:auth:ct0  OR auth:ct0:proxy (auth is long)
                if len(parts[0]) > 20 and len(parts[1]) > 20:
                    auth, ct0, proxy = parts[0], parts[1], parts[2]
                else:
                    username, auth, ct0 = parts[0], parts[1], parts[2]
            elif len(parts) >= 4:
                # username:auth:ct0:proxy...  (proxy may contain colons — rejoin tail for user:pass@host:port rare)
                if len(parts[1]) > 15:
                    username, auth, ct0 = parts[0], parts[1], parts[2]
                    proxy = ":".join(parts[3:])
                else:
                    auth, ct0 = parts[0], parts[1]
                    proxy = ":".join(parts[2:])
            else:
                continue
            username = username.lstrip("@")
            if not auth or not ct0:
                continue
            acc = TwAccount(
                id=_rid(),
                username=username,
                auth_token=auth,
                ct0=ct0,
                proxy=proxy,
                enabled=True,
            )
            self.upsert(acc)
            n += 1
        return n


class TwClient:
    def __init__(self, account: TwAccount, timeout: float = 45.0) -> None:
        self.account = account
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": DEFAULT_UA,
                "Authorization": WEB_BEARER,
                "x-csrf-token": account.ct0,
                "x-twitter-auth-type": "OAuth2Session",
                "x-twitter-active-user": "yes",
                "x-twitter-client-language": "en",
                "Content-Type": "application/json",
                "Accept": "*/*",
                "Origin": "https://x.com",
                "Referer": "https://x.com/",
            }
        )
        self.session.cookies.set("auth_token", account.auth_token, domain=".x.com")
        self.session.cookies.set("ct0", account.ct0, domain=".x.com")
        self.session.cookies.set("auth_token", account.auth_token, domain=".twitter.com")
        self.session.cookies.set("ct0", account.ct0, domain=".twitter.com")
        if account.proxy.strip():
            pl = parse_proxy_text(account.proxy)
            if pl:
                px = proxy_requests_dict(pl[0])
                if px:
                    self.session.proxies.update(px)

    def _get(self, url: str, **kw) -> requests.Response:
        return self.session.get(url, timeout=self.timeout, **kw)

    def _post(self, url: str, **kw) -> requests.Response:
        return self.session.post(url, timeout=self.timeout, **kw)

    def verify(self) -> TwActionResult:
        try:
            r = self._get(
                "https://api.x.com/1.1/account/verify_credentials.json",
                params={"skip_status": "true", "include_entities": "false"},
            )
            if r.status_code != 200:
                return TwActionResult(
                    self.account.id,
                    self.account.handle,
                    "verify",
                    False,
                    f"HTTP {r.status_code}: {r.text[:180]}",
                )
            data = r.json()
            uname = data.get("screen_name") or self.account.handle
            self.account.username = uname
            self.account.last_status = "ok"
            self.account.last_error = ""
            return TwActionResult(self.account.id, uname, "verify", True, f"@{uname}")
        except Exception as e:
            self.account.last_status = "err"
            self.account.last_error = str(e)
            return TwActionResult(self.account.id, self.account.handle, "verify", False, str(e))

    def _user_id(self, username: str) -> str:
        u = parse_username(username)
        if not u:
            raise ValueError("empty username")
        # try graphql userByScreenName-like REST fallback
        r = self._get(
            "https://api.x.com/1.1/users/show.json",
            params={"screen_name": u},
        )
        if r.status_code != 200:
            raise RuntimeError(f"user lookup HTTP {r.status_code}: {r.text[:160]}")
        return str(r.json()["id_str"])

    def follow(self, username: str) -> TwActionResult:
        action = "follow"
        try:
            uid = self._user_id(username)
            r = self._post(
                "https://api.x.com/1.1/friendships/create.json",
                data={"user_id": uid, "skip_status": "true"},
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
            ok = r.status_code in (200, 403) and (
                r.status_code == 200 or "already" in r.text.lower()
            )
            # 403 already following sometimes
            if r.status_code == 200:
                ok = True
            elif "already" in r.text.lower() or "followed" in r.text.lower():
                ok = True
            detail = f"@{parse_username(username)} · HTTP {r.status_code}"
            if not ok:
                detail += f" · {r.text[:140]}"
            return TwActionResult(self.account.id, self.account.handle, action, ok, detail)
        except Exception as e:
            return TwActionResult(self.account.id, self.account.handle, action, False, str(e))

    def like(self, tweet_url_or_id: str) -> TwActionResult:
        action = "like"
        try:
            tid = parse_tweet_id(tweet_url_or_id)
            if not tid:
                raise ValueError("bad tweet id/url")
            r = self._post(
                "https://api.x.com/1.1/favorites/create.json",
                data={"id": tid},
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
            ok = r.status_code == 200 or "already" in r.text.lower()
            detail = f"tweet {tid} · HTTP {r.status_code}"
            if not ok:
                detail += f" · {r.text[:140]}"
            return TwActionResult(
                self.account.id,
                self.account.handle,
                action,
                ok,
                detail,
                proof_url=f"https://x.com/i/status/{tid}",
            )
        except Exception as e:
            return TwActionResult(self.account.id, self.account.handle, action, False, str(e))

    def retweet(self, tweet_url_or_id: str) -> TwActionResult:
        action = "retweet"
        try:
            tid = parse_tweet_id(tweet_url_or_id)
            if not tid:
                raise ValueError("bad tweet id/url")
            r = self._post(
                f"https://api.x.com/1.1/statuses/retweet/{tid}.json",
                data={"id": tid},
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
            ok = r.status_code == 200 or "already" in r.text.lower()
            detail = f"tweet {tid} · HTTP {r.status_code}"
            if not ok:
                detail += f" · {r.text[:140]}"
            return TwActionResult(self.account.id, self.account.handle, action, ok, detail)
        except Exception as e:
            return TwActionResult(self.account.id, self.account.handle, action, False, str(e))

    def reply(self, tweet_url_or_id: str, text: str) -> TwActionResult:
        action = "reply"
        try:
            tid = parse_tweet_id(tweet_url_or_id)
            if not tid:
                raise ValueError("bad tweet id/url")
            body = (text or "").strip()
            if not body:
                raise ValueError("empty reply text")
            r = self._post(
                "https://api.x.com/1.1/statuses/update.json",
                data={
                    "status": body,
                    "in_reply_to_status_id": tid,
                    "auto_populate_reply_metadata": "true",
                },
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
            ok = r.status_code == 200
            proof = ""
            if ok:
                try:
                    j = r.json()
                    sid = j.get("id_str") or ""
                    user = (j.get("user") or {}).get("screen_name") or self.account.handle
                    if sid:
                        proof = f"https://x.com/{user}/status/{sid}"
                except Exception:
                    pass
            detail = f"reply → {tid} · HTTP {r.status_code}"
            if not ok:
                detail += f" · {r.text[:160]}"
            return TwActionResult(
                self.account.id, self.account.handle, action, ok, detail, proof_url=proof
            )
        except Exception as e:
            return TwActionResult(self.account.id, self.account.handle, action, False, str(e))

    def quote(self, tweet_url_or_id: str, text: str) -> TwActionResult:
        action = "quote"
        try:
            tid = parse_tweet_id(tweet_url_or_id)
            if not tid:
                raise ValueError("bad tweet id/url")
            # attachment_url form for quote RT
            att = f"https://twitter.com/i/web/status/{tid}"
            body = (text or "").strip() or "."
            r = self._post(
                "https://api.x.com/1.1/statuses/update.json",
                data={"status": body, "attachment_url": att},
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
            ok = r.status_code == 200
            proof = ""
            if ok:
                try:
                    j = r.json()
                    sid = j.get("id_str") or ""
                    user = (j.get("user") or {}).get("screen_name") or self.account.handle
                    if sid:
                        proof = f"https://x.com/{user}/status/{sid}"
                except Exception:
                    pass
            detail = f"quote {tid} · HTTP {r.status_code}"
            if not ok:
                detail += f" · {r.text[:160]}"
            return TwActionResult(
                self.account.id, self.account.handle, action, ok, detail, proof_url=proof
            )
        except Exception as e:
            return TwActionResult(self.account.id, self.account.handle, action, False, str(e))

    def tweet(self, text: str) -> TwActionResult:
        action = "tweet"
        try:
            body = (text or "").strip()
            if not body:
                raise ValueError("empty tweet")
            r = self._post(
                "https://api.x.com/1.1/statuses/update.json",
                data={"status": body},
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
            ok = r.status_code == 200
            proof = ""
            if ok:
                try:
                    j = r.json()
                    sid = j.get("id_str") or ""
                    user = (j.get("user") or {}).get("screen_name") or self.account.handle
                    if sid:
                        proof = f"https://x.com/{user}/status/{sid}"
                except Exception:
                    pass
            detail = f"HTTP {r.status_code}" if ok else f"HTTP {r.status_code}: {r.text[:160]}"
            return TwActionResult(
                self.account.id, self.account.handle, action, ok, detail, proof_url=proof
            )
        except Exception as e:
            return TwActionResult(self.account.id, self.account.handle, action, False, str(e))


def run_mission_for_account(
    account: TwAccount,
    mission: TwMission,
    log: Optional[LogFn] = None,
    should_stop: Optional[Callable[[], bool]] = None,
) -> List[TwActionResult]:
    log = log or (lambda m: None)
    client = TwClient(account)
    results: List[TwActionResult] = []

    def step(name: str, fn) -> bool:
        if should_stop and should_stop():
            return False
        log(f"[@{account.handle or account.id}] → {name}")
        res = fn()
        results.append(res)
        tag = "OK" if res.ok else "FAIL"
        extra = f" · {res.proof_url}" if res.proof_url else ""
        log(f"[@{account.handle or account.id}] {name} {tag}: {res.detail}{extra}")
        _sleep_range(mission.delay_min, mission.delay_max, should_stop)
        return res.ok

    # verify first
    v = client.verify()
    results.append(v)
    log(f"[@{account.handle or account.id}] verify {'OK' if v.ok else 'FAIL'}: {v.detail}")
    if not v.ok:
        return results
    account.username = v.username or account.username

    if mission.follow and mission.target_user:
        ok = step("follow", lambda: client.follow(mission.target_user))
        if not ok and mission.stop_on_error:
            return results

    if mission.like and mission.like_tweet_url:
        ok = step("like", lambda: client.like(mission.like_tweet_url))
        if not ok and mission.stop_on_error:
            return results

    if mission.comment and mission.comment_tweet_url:
        ctext = (mission.comment_text or "").strip()
        tags = (mission.tag_influencers or "").strip()
        if tags:
            # ensure tags present
            for t in tags.split():
                t = t.strip()
                if t and t.lower() not in ctext.lower():
                    ctext = (ctext + " " + t).strip()
        if not ctext:
            ctext = tags or "GM"
        ok = step("comment", lambda: client.reply(mission.comment_tweet_url, ctext))
        if not ok and mission.stop_on_error:
            return results

    if mission.quote and mission.quote_tweet_url:
        qtext = (mission.quote_text or "LFG").strip()
        ok = step("quote", lambda: client.quote(mission.quote_tweet_url, qtext))
        if not ok and mission.stop_on_error:
            return results

    return results


def run_mission_many(
    accounts: Sequence[TwAccount],
    mission: TwMission,
    log: Optional[LogFn] = None,
    should_stop: Optional[Callable[[], bool]] = None,
) -> List[TwActionResult]:
    log = log or (lambda m: None)
    accs = [a for a in accounts if a.enabled and a.auth_token and a.ct0]
    if not accs:
        log("No enabled Twitter accounts with auth_token+ct0")
        return []
    all_res: List[TwActionResult] = []
    workers = max(1, min(int(mission.workers or 1), 8))
    if workers == 1:
        for a in accs:
            if should_stop and should_stop():
                break
            all_res.extend(run_mission_for_account(a, mission, log=log, should_stop=should_stop))
        return all_res

    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {
            ex.submit(run_mission_for_account, a, mission, log, should_stop): a for a in accs
        }
        for fut in as_completed(futs):
            try:
                all_res.extend(fut.result())
            except Exception as e:
                a = futs[fut]
                all_res.append(
                    TwActionResult(a.id, a.handle, "mission", False, str(e))
                )
    return all_res


def export_results_csv(results: Sequence[TwActionResult], path: str | Path) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    lines = ["username,action,ok,detail,proof_url"]
    for r in results:
        det = (r.detail or "").replace(",", ";").replace("\n", " ")
        lines.append(
            f"{r.username},{r.action},{int(bool(r.ok))},{det},{r.proof_url}"
        )
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p

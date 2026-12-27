"""Optional proxy helpers — Webshare-first formats (1 wallet -> 1 IP when enabled)."""

from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Sequence, Tuple
from urllib.parse import quote, urlparse


@dataclass(frozen=True)
class Proxy:
    raw: str
    url: str  # normalized http://user:pass@host:port
    host: str = ""
    port: str = ""
    username: str = ""
    password: str = ""

    @property
    def label(self) -> str:
        if self.host and self.port:
            prefix = "auth@" if self.username else ""
            return "http://" + prefix + self.host + ":" + str(self.port)
        try:
            u = urlparse(self.url)
            host = u.hostname or "?"
            port = str(u.port or "")
            return (u.scheme or "http") + "://" + host + ":" + port
        except Exception:
            return self.raw[:48]


_SCHEME_RE = re.compile(r"^(?P<scheme>http|https|socks5|socks5h|socks4)://", re.I)
# Webshare default download: host:port:user:password
_HOST_PORT_USER_PASS = re.compile(
    r"^(?P<host>[A-Za-z0-9._\-]+):(?P<port>\d{2,5}):(?P<user>[^:\s]+):(?P<password>.+)$"
)
# user:pass@host:port
_USER_PASS_AT_HOST = re.compile(
    r"^(?P<user>[^:@\s]+):(?P<password>[^@\s]+)@(?P<host>[A-Za-z0-9._\-]+):(?P<port>\d{2,5})$"
)
# host:port
_HOST_PORT = re.compile(r"^(?P<host>[A-Za-z0-9._\-]+):(?P<port>\d{2,5})$")

_HEADER_LINES = {
    "proxyaddress,port,username,password",
    "ip,port,username,password",
    "host,port,username,password",
    "proxy,port,username,password",
    "proxy address,port,username,password",
}


def _build_url(
    host: str,
    port: str,
    username: str = "",
    password: str = "",
    scheme: str = "http",
) -> str:
    host = host.strip()
    port = str(port).strip()
    scheme = (scheme or "http").lower()
    if username:
        u = quote(username, safe="")
        pw = quote(password, safe="")
        return scheme + "://" + u + ":" + pw + "@" + host + ":" + port
    return scheme + "://" + host + ":" + port


def _from_parts(
    raw: str,
    host: str,
    port: str,
    username: str = "",
    password: str = "",
    scheme: str = "http",
) -> Proxy:
    return Proxy(
        raw=raw.strip(),
        url=_build_url(host, port, username, password, scheme),
        host=host.strip(),
        port=str(port).strip(),
        username=username or "",
        password=password or "",
    )


def _is_header_line(s: str) -> bool:
    low = s.lower().strip()
    compact = low.replace(" ", "")
    if compact in _HEADER_LINES or low in _HEADER_LINES:
        return True
    # generic header row without digits in first cell
    if "," in s and "port" in low and "user" in low:
        first = s.split(",", 1)[0]
        if not any(ch.isdigit() for ch in first):
            return True
    return False


def _normalize_line(line: str) -> Optional[Proxy]:
    """Parse one Webshare / common proxy line into Proxy."""
    s = (line or "").strip()
    if not s or s.startswith("#"):
        return None
    if _is_header_line(s):
        return None

    # CSV: host,port,user,pass  (Webshare export)
    if "," in s and "@" not in s and "://" not in s:
        parts = next(csv.reader(io.StringIO(s)))
        parts = [p.strip() for p in parts if p.strip() != ""]
        if len(parts) >= 4 and parts[1].isdigit():
            return _from_parts(s, parts[0], parts[1], parts[2], ",".join(parts[3:]))
        if len(parts) == 2 and parts[1].isdigit():
            return _from_parts(s, parts[0], parts[1])

    # tabs: host\tport\tuser\tpass
    if "\t" in s:
        parts = [p.strip() for p in s.split("\t") if p.strip()]
        if len(parts) >= 4 and parts[1].isdigit():
            return _from_parts(s, parts[0], parts[1], parts[2], parts[3])
        if len(parts) == 2 and parts[1].isdigit():
            return _from_parts(s, parts[0], parts[1])

    # scheme://user:pass@host:port OR scheme://host:port
    m = _SCHEME_RE.match(s)
    if m:
        scheme = m.group("scheme").lower()
        rest = s[m.end() :]
        if rest.startswith("//"):
            rest = rest[2:]
        if "@" in rest:
            cred, hp = rest.rsplit("@", 1)
            if ":" in cred and ":" in hp:
                user, password = cred.split(":", 1)
                host, port = hp.rsplit(":", 1)
                if port.isdigit():
                    return _from_parts(s, host, port, user, password, scheme)
        if ":" in rest:
            host, port = rest.rsplit(":", 1)
            if port.isdigit():
                return _from_parts(s, host, port, scheme=scheme)
        return Proxy(raw=s, url=s if "://" in s else (scheme + "://" + rest))

    # user:pass@host:port
    m = _USER_PASS_AT_HOST.match(s)
    if m:
        return _from_parts(
            s,
            m.group("host"),
            m.group("port"),
            m.group("user"),
            m.group("password"),
        )

    # Webshare default download: host:port:user:pass
    m = _HOST_PORT_USER_PASS.match(s)
    if m:
        return _from_parts(
            s,
            m.group("host"),
            m.group("port"),
            m.group("user"),
            m.group("password"),
        )

    # fallback host:port:user:pass when password contains ':'
    if s.count(":") >= 3 and "@" not in s:
        parts = s.split(":")
        if parts[1].isdigit():
            host, port, user = parts[0], parts[1], parts[2]
            password = ":".join(parts[3:])
            return _from_parts(s, host, port, user, password)

    # host:port
    m = _HOST_PORT.match(s)
    if m:
        return _from_parts(s, m.group("host"), m.group("port"))

    return None


def parse_proxy_text(text: str) -> List[Proxy]:
    """Parse multi-line Webshare proxy list / endpoint dump."""
    out: List[Proxy] = []
    seen = set()
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        px = _normalize_line(line)
        if not px:
            continue
        key = px.url.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(px)
    return out


def load_proxies_from_file(path: str | Path) -> List[Proxy]:
    return parse_proxy_text(Path(path).read_text(encoding="utf-8", errors="replace"))


def assign_proxies(
    wallet_count: int,
    proxies: Sequence[Proxy],
    *,
    strict_one_to_one: bool = True,
) -> List[Optional[Proxy]]:
    """Return proxy per wallet index. Empty proxies => all None (direct)."""
    if wallet_count < 0:
        raise ValueError("wallet_count must be >= 0")
    if not proxies:
        return [None] * wallet_count
    if strict_one_to_one:
        if len(proxies) < wallet_count:
            raise ValueError(
                "Strict 1 wallet = 1 proxy: need >= "
                + str(wallet_count)
                + " proxies (have "
                + str(len(proxies))
                + "). Add proxies or turn off strict mode."
            )
        return [proxies[i] for i in range(wallet_count)]
    return [proxies[i % len(proxies)] for i in range(wallet_count)]


def proxy_requests_dict(proxy: Optional[Proxy]) -> Optional[dict]:
    if not proxy:
        return None
    # Webshare endpoints are HTTP proxies
    return {"http": proxy.url, "https": proxy.url}


def test_proxy_ip(proxy: Proxy, timeout: float = 25.0) -> Tuple[bool, str]:
    """Hit ipify through proxy; return (ok, message)."""
    try:
        try:
            import requests

            r = requests.get(
                "https://api.ipify.org?format=json",
                proxies=proxy_requests_dict(proxy),
                timeout=timeout,
            )
            r.raise_for_status()
            try:
                data = r.json()
                ip = data.get("ip") if isinstance(data, dict) else None
            except Exception:
                ip = None
            ip = ip or r.text.strip()
            return True, "OK · exit IP " + str(ip) + " · via " + proxy.label
        except ImportError:
            import urllib.request

            handler = urllib.request.ProxyHandler(proxy_requests_dict(proxy) or {})
            opener = urllib.request.build_opener(handler)
            with opener.open("https://api.ipify.org?format=json", timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return True, "OK · exit IP " + str(data.get("ip")) + " · via " + proxy.label
    except Exception as e:
        return False, "FAIL · " + proxy.label + " · " + type(e).__name__ + ": " + str(e)


def format_webshare_help() -> str:
    return (
        "Webshare: host:port:user:pass  |  user:pass@host:port  |  "
        "http://user:pass@host:port  |  CSV host,port,user,pass"
    )


def health_check_proxies(proxies, timeout: float = 15.0):
    """Return list of (Proxy, ok, message)."""
    out = []
    for p in proxies:
        ok, msg = test_proxy_ip(p, timeout=timeout)
        out.append((p, ok, msg))
    return out

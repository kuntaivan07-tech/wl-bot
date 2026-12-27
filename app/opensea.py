"""OpenSea URL parser + metadata fetch for mint autofill."""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

# chain slug (opensea) -> (network preset key hint, chain_id, native symbol)
CHAIN_MAP: Dict[str, Tuple[str, int, str]] = {
    "ethereum": ("Ethereum Mainnet", 1, "ETH"),
    "eth": ("Ethereum Mainnet", 1, "ETH"),
    "base": ("Base", 8453, "ETH"),
    "arbitrum": ("Arbitrum One", 42161, "ETH"),
    "arbitrum-one": ("Arbitrum One", 42161, "ETH"),
    "optimism": ("Optimism", 10, "ETH"),
    "matic": ("Polygon", 137, "MATIC"),
    "polygon": ("Polygon", 137, "MATIC"),
    "avalanche": ("Custom", 43114, "AVAX"),
    "bsc": ("Custom", 56, "BNB"),
    "binance": ("Custom", 56, "BNB"),
    "zora": ("Custom", 7777777, "ETH"),
    "blast": ("Custom", 81457, "ETH"),
    "sei": ("Custom", 1329, "SEI"),
    "ape_chain": ("Custom", 33139, "APE"),
    "apechain": ("Custom", 33139, "APE"),
    "soneium": ("Custom", 1868, "ETH"),
}

ADDR_RE = re.compile(r"0x[a-fA-F0-9]{40}")
USER_AGENT = "Si4ennSoft/1.3 (OpenSea helper; local desktop)"
API_BASE = "https://api.opensea.io/api/v2"


@dataclass
class OpenSeaMintInfo:
    source_url: str
    contract: str = ""
    chain: str = ""
    chain_id: int = 0
    network_preset: str = ""
    collection_slug: str = ""
    collection_name: str = ""
    token_id: str = ""
    standard: str = ""
    mint_price: str = ""
    currency: str = ""
    function_guess: str = "mint"
    abi_preset_guess: str = "mint(uint256 quantity)"
    notes: List[str] = field(default_factory=list)
    raw: Dict[str, Any] = field(default_factory=dict)

    def summary(self) -> str:
        bits = []
        if self.collection_name:
            bits.append(self.collection_name)
        if self.collection_slug:
            bits.append("slug=" + self.collection_slug)
        if self.contract:
            bits.append("contract=" + self.contract)
        if self.chain:
            bits.append("chain=" + self.chain)
        if self.chain_id:
            bits.append("chain_id=" + str(self.chain_id))
        if self.standard:
            bits.append(self.standard)
        if self.mint_price:
            bits.append(("price~=" + self.mint_price + " " + self.currency).strip())
        return " · ".join(bits) if bits else "parsed"


def _http_get_json(url: str, headers: Optional[Dict[str, str]] = None, timeout: int = 30) -> Any:
    h = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
        return json.loads(raw) if raw else {}


def _http_get_text(url: str, timeout: int = 30) -> str:
    h = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
    }
    req = urllib.request.Request(url, headers=h, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _apply_chain(info: OpenSeaMintInfo, chain: str) -> None:
    chain = (chain or "").lower().strip()
    if not chain:
        return
    info.chain = chain
    preset, cid, _sym = CHAIN_MAP.get(chain, ("Custom", 0, "ETH"))
    info.network_preset = preset
    info.chain_id = cid


def _guess_mint_fn(standard: str) -> Tuple[str, str]:
    return "mint", "mint(uint256 quantity)"


def parse_opensea_url(url: str) -> OpenSeaMintInfo:
    u = (url or "").strip()
    if not u:
        raise ValueError("Empty OpenSea URL")
    if "opensea.io" not in u.lower() and not u.lower().startswith("http"):
        raise ValueError("Need full OpenSea URL (https://opensea.io/...)")

    info = OpenSeaMintInfo(source_url=u)
    p = urllib.parse.urlparse(u)
    path = (p.path or "").strip("/")
    parts = [x for x in path.split("/") if x]

    # /assets/{chain}/{address}/{tokenId}
    # /item/{chain}/{address}/{tokenId}
    if len(parts) >= 4 and parts[0].lower() in ("assets", "item", "asset"):
        chain = parts[1].lower()
        addr = parts[2]
        token_id = parts[3]
        if ADDR_RE.fullmatch(addr):
            info.chain = chain
            info.contract = addr
            info.token_id = token_id
            _apply_chain(info, chain)
    elif len(parts) >= 2 and parts[0].lower() == "collection":
        info.collection_slug = urllib.parse.unquote(parts[1])
    else:
        m = ADDR_RE.search(u)
        if m:
            info.contract = m.group(0)

    return info


def _scrape_html(info: OpenSeaMintInfo, html: str) -> None:
    if not html:
        return
    m = re.search(
        r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>',
        html,
        re.S,
    )
    if m:
        try:
            data = json.loads(m.group(1))
            blob = json.dumps(data)
            nm = re.search(r'"name"\s*:\s*"([^"]{2,80})"', blob)
            if nm and not info.collection_name:
                info.collection_name = nm.group(1)
            ch = re.search(r'"chain"\s*:\s*"([a-z0-9_\-]{2,30})"', blob)
            if ch and not info.chain:
                _apply_chain(info, ch.group(1))
            for addr in ADDR_RE.findall(blob):
                if int(addr, 16) == 0:
                    continue
                info.contract = addr
                break
        except Exception:
            pass

    if not info.contract:
        for addr in ADDR_RE.findall(html):
            if int(addr, 16) == 0:
                continue
            info.contract = addr
            break

    if not info.chain:
        for key in CHAIN_MAP:
            if re.search(r"\b" + re.escape(key) + r"\b", html, re.I):
                _apply_chain(info, key)
                break

    info.notes.append("Used HTML scrape fallback")


def enrich_opensea(url: str, *, api_key: str = "") -> OpenSeaMintInfo:
    """Parse URL and fetch collection/contract metadata from OpenSea when possible."""
    info = parse_opensea_url(url)
    headers = {"Accept": "application/json"}
    if api_key.strip():
        headers["X-API-KEY"] = api_key.strip()

    # Asset URL already has contract+chain
    if info.contract and info.chain:
        info.notes.append("Contract taken from asset URL")
        try:
            api = (
                API_BASE
                + "/chain/"
                + urllib.parse.quote(info.chain)
                + "/contract/"
                + info.contract
            )
            data = _http_get_json(api, headers=headers)
            info.raw["contract"] = data
            if isinstance(data, dict):
                coll = data.get("collection")
                if isinstance(coll, str):
                    info.collection_slug = info.collection_slug or coll
                elif isinstance(coll, dict):
                    info.collection_slug = (
                        info.collection_slug
                        or coll.get("collection")
                        or coll.get("slug")
                        or ""
                    )
                    info.collection_name = coll.get("name") or info.collection_name
                std = str(data.get("contract_standard") or data.get("type") or "")
                info.standard = std or info.standard
        except Exception as e:
            info.notes.append("contract API skip: " + str(e))
        info.function_guess, info.abi_preset_guess = _guess_mint_fn(info.standard)
        return info

    # Collection slug
    if info.collection_slug:
        try:
            api = API_BASE + "/collections/" + urllib.parse.quote(info.collection_slug)
            data = _http_get_json(api, headers=headers)
            info.raw["collection"] = data
            if isinstance(data, dict):
                info.collection_name = str(data.get("name") or info.collection_name or "")
                contracts = data.get("contracts") or []
                if isinstance(contracts, list) and contracts:
                    c0 = contracts[0] if isinstance(contracts[0], dict) else {}
                    addr = str(c0.get("address") or "")
                    chain = str(c0.get("chain") or "")
                    if ADDR_RE.fullmatch(addr):
                        info.contract = addr
                    if chain:
                        _apply_chain(info, chain)
                if data.get("total_supply") is not None:
                    info.notes.append("total_supply=" + str(data.get("total_supply")))

            if not info.contract:
                try:
                    api2 = (
                        API_BASE
                        + "/collections/"
                        + urllib.parse.quote(info.collection_slug)
                        + "/nfts?limit=1"
                    )
                    nfts = _http_get_json(api2, headers=headers)
                    info.raw["nfts_sample"] = nfts
                    arr = nfts.get("nfts") if isinstance(nfts, dict) else None
                    if isinstance(arr, list) and arr:
                        n0 = arr[0]
                        addr = str(n0.get("contract") or "")
                        chain = str(n0.get("chain") or "")
                        if ADDR_RE.fullmatch(addr):
                            info.contract = addr
                        if chain:
                            _apply_chain(info, chain)
                        info.standard = str(n0.get("token_standard") or info.standard)
                except Exception as e:
                    info.notes.append("nfts sample skip: " + str(e))
        except urllib.error.HTTPError as e:
            body = ""
            try:
                body = e.read().decode("utf-8", errors="replace")
            except Exception:
                pass
            info.notes.append("OpenSea API HTTP " + str(e.code) + ": " + body[:180])
            try:
                _scrape_html(info, _http_get_text(info.source_url))
            except Exception as e2:
                info.notes.append("HTML scrape fail: " + str(e2))
        except Exception as e:
            info.notes.append("collection fetch fail: " + str(e))
            try:
                _scrape_html(info, _http_get_text(info.source_url))
            except Exception as e2:
                info.notes.append("HTML scrape fail: " + str(e2))

    if not info.contract:
        try:
            _scrape_html(info, _http_get_text(info.source_url))
        except Exception as e:
            info.notes.append("final scrape fail: " + str(e))

    info.function_guess, info.abi_preset_guess = _guess_mint_fn(info.standard)
    if not info.contract:
        info.notes.append("Contract not found — paste address manually")
    return info

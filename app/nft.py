"""Detect NFT holdings for wallets + build marketplace / explorer links."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
from urllib.request import Request, urlopen


@dataclass
class NftItem:
    name: str
    collection: str
    contract: str
    token_id: str
    url: str
    image: str = ""
    standard: str = ""


@dataclass
class NftScanResult:
    address: str
    items: List[NftItem] = field(default_factory=list)
    portfolio_url: str = ""
    explorer_url: str = ""
    error: str = ""

    @property
    def count(self) -> int:
        return len(self.items)

    def short_label(self) -> str:
        if self.error and not self.items:
            return "?"
        if not self.items:
            return "0"
        return str(len(self.items))


# chain_id -> (opensea_slug, reservoir_host, explorer_address_tpl, opensea_account_tpl)
CHAIN_META: Dict[int, Tuple[str, str, str, str]] = {
    1: (
        "ethereum",
        "api.reservoir.tools",
        "https://etherscan.io/address/{addr}#nfttransfers",
        "https://opensea.io/{addr}",
    ),
    8453: (
        "base",
        "api-base.reservoir.tools",
        "https://basescan.org/address/{addr}#nfttransfers",
        "https://opensea.io/{addr}?chain=base",
    ),
    42161: (
        "arbitrum",
        "api-arbitrum.reservoir.tools",
        "https://arbiscan.io/address/{addr}#nfttransfers",
        "https://opensea.io/{addr}?chain=arbitrum",
    ),
    10: (
        "optimism",
        "api-optimism.reservoir.tools",
        "https://optimistic.etherscan.io/address/{addr}#nfttransfers",
        "https://opensea.io/{addr}?chain=optimism",
    ),
    137: (
        "matic",
        "api-polygon.reservoir.tools",
        "https://polygonscan.com/address/{addr}#nfttransfers",
        "https://opensea.io/{addr}?chain=matic",
    ),
    56: (
        "bsc",
        "api-bsc.reservoir.tools",
        "https://bscscan.com/address/{addr}#nfttransfers",
        "https://opensea.io/{addr}",
    ),
}


def _http_get_json(url: str, headers: Optional[dict] = None, timeout: float = 25.0):
    hdrs = {
        "User-Agent": "Si4ennSoft/1.5",
        "Accept": "application/json",
    }
    if headers:
        hdrs.update(headers)
    req = Request(url, headers=hdrs)
    with urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
    return json.loads(raw)


def chain_links(address: str, chain_id: int) -> Tuple[str, str]:
    meta = CHAIN_META.get(int(chain_id or 0))
    addr = address
    if not meta:
        return (
            "https://opensea.io/" + addr,
            "https://etherscan.io/address/" + addr,
        )
    _slug, _host, exp_tpl, os_tpl = meta
    return os_tpl.format(addr=addr), exp_tpl.format(addr=addr)


def _from_reservoir(address: str, chain_id: int, limit: int = 30) -> List[NftItem]:
    meta = CHAIN_META.get(int(chain_id or 0))
    if not meta:
        return []
    slug, host, _e, _o = meta
    url = (
        "https://"
        + host
        + "/users/"
        + address
        + "/tokens/v7?limit="
        + str(limit)
        + "&includeTopBid=false&excludeSpam=true"
    )
    data = _http_get_json(url)
    tokens = data.get("tokens") if isinstance(data, dict) else None
    if not isinstance(tokens, list):
        return []
    out: List[NftItem] = []
    for row in tokens:
        if not isinstance(row, dict):
            continue
        tok = row.get("token") or {}
        if not isinstance(tok, dict):
            continue
        contract = str(tok.get("contract") or "")
        token_id = str(tok.get("tokenId") or tok.get("token_id") or "")
        name = str(tok.get("name") or ("#" + token_id))
        coll = tok.get("collection") or {}
        coll_name = ""
        if isinstance(coll, dict):
            coll_name = str(coll.get("name") or coll.get("slug") or "")
        image = str(tok.get("image") or tok.get("imageSmall") or "")
        if slug and contract and token_id != "":
            nft_url = (
                "https://opensea.io/assets/"
                + slug
                + "/"
                + contract
                + "/"
                + token_id
            )
        elif contract and token_id != "":
            nft_url = "https://opensea.io/assets/" + contract + "/" + token_id
        else:
            nft_url = chain_links(address, chain_id)[0]
        out.append(
            NftItem(
                name=name,
                collection=coll_name,
                contract=contract,
                token_id=token_id,
                url=nft_url,
                image=image,
                standard=str(tok.get("kind") or ""),
            )
        )
    return out


def _from_opensea(address: str, chain_id: int, api_key: str = "", limit: int = 30) -> List[NftItem]:
    meta = CHAIN_META.get(int(chain_id or 0))
    if not meta:
        return []
    slug, _h, _e, _o = meta
    url = (
        "https://api.opensea.io/api/v2/chain/"
        + slug
        + "/account/"
        + address
        + "/nfts?limit="
        + str(min(limit, 50))
    )
    headers = {}
    if api_key:
        headers["X-API-KEY"] = api_key
    data = _http_get_json(url, headers=headers)
    nfts = data.get("nfts") if isinstance(data, dict) else None
    if not isinstance(nfts, list):
        return []
    out: List[NftItem] = []
    for n in nfts:
        if not isinstance(n, dict):
            continue
        contract = str(n.get("contract") or "")
        token_id = str(n.get("identifier") or n.get("token_id") or "")
        name = str(n.get("name") or ("#" + token_id))
        coll = str(n.get("collection") or "")
        image = str(n.get("image_url") or n.get("display_image_url") or "")
        os_url = str(n.get("opensea_url") or "")
        if not os_url and contract and token_id != "":
            os_url = (
                "https://opensea.io/assets/"
                + slug
                + "/"
                + contract
                + "/"
                + token_id
            )
        out.append(
            NftItem(
                name=name,
                collection=coll,
                contract=contract,
                token_id=token_id,
                url=os_url or chain_links(address, chain_id)[0],
                image=image,
                standard=str(n.get("token_standard") or ""),
            )
        )
    return out


def scan_wallet_nfts(
    address: str,
    chain_id: int,
    *,
    opensea_api_key: str = "",
    limit: int = 30,
) -> NftScanResult:
    """Best-effort NFT scan. Always returns portfolio links even if APIs fail."""
    addr = (address or "").strip()
    port, exp = chain_links(addr, chain_id)
    result = NftScanResult(address=addr, portfolio_url=port, explorer_url=exp)
    if not addr:
        result.error = "empty address"
        return result

    errors: List[str] = []
    items: List[NftItem] = []

    try:
        items = _from_reservoir(addr, chain_id, limit=limit)
    except Exception as e:
        errors.append("reservoir: " + type(e).__name__ + ": " + str(e))

    if not items:
        try:
            items = _from_opensea(addr, chain_id, api_key=opensea_api_key, limit=limit)
        except Exception as e:
            errors.append("opensea: " + type(e).__name__ + ": " + str(e))

    result.items = items
    if errors and not items:
        result.error = "; ".join(errors)[:240]
    return result


def scan_many(
    addresses: List[str],
    chain_id: int,
    *,
    opensea_api_key: str = "",
    limit_per_wallet: int = 20,
) -> Dict[str, NftScanResult]:
    out: Dict[str, NftScanResult] = {}
    for a in addresses:
        key = a.lower()
        try:
            out[key] = scan_wallet_nfts(
                a,
                chain_id,
                opensea_api_key=opensea_api_key,
                limit=limit_per_wallet,
            )
        except Exception as e:
            port, exp = chain_links(a, chain_id)
            out[key] = NftScanResult(
                address=a,
                portfolio_url=port,
                explorer_url=exp,
                error=type(e).__name__ + ": " + str(e),
            )
    return out


def format_nft_summary(result: NftScanResult, max_lines: int = 12) -> str:
    lines = [
        "Address: " + result.address,
        "NFTs found: " + str(result.count),
        "OpenSea: " + result.portfolio_url,
        "Explorer: " + result.explorer_url,
        "",
    ]
    if result.error and not result.items:
        lines.append("Note: " + result.error)
        lines.append("Links above still work for manual check.")
    for i, it in enumerate(result.items[:max_lines], 1):
        title = it.name or ("#" + it.token_id)
        coll = (" · " + it.collection) if it.collection else ""
        lines.append(str(i) + ". " + title + coll)
        lines.append("   " + it.url)
    if result.count > max_lines:
        lines.append("... +" + str(result.count - max_lines) + " more")
    return "\n".join(lines)

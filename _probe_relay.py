# -*- coding: utf-8 -*-
import json
import urllib.error
import urllib.request
from pathlib import Path

out = []

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Si4ennSoft", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())

def post(url, body):
    data = json.dumps(body).encode()
    req = urllib.request.Request(
        url,
        data=data,
        headers={"User-Agent": "Si4ennSoft", "Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            j = json.loads(raw)
        except Exception:
            j = raw
        return e.code, j

# chains sample
ch = get("https://api.relay.link/chains")
chains = ch.get("chains") or []
out.append(f"chains={len(chains)}")
for c in chains[:8]:
    out.append(f"  {c.get('id')} {c.get('displayName')} {c.get('name')}")

# try quote endpoints
bodies = [
    {
        "user": "0x0000000000000000000000000000000000000001",
        "originChainId": 1,
        "destinationChainId": 8453,
        "originCurrency": "0x0000000000000000000000000000000000000000",
        "destinationCurrency": "0x0000000000000000000000000000000000000000",
        "amount": "1000000000000000",
        "tradeType": "EXACT_INPUT",
    }
]
for path in ["/quote/v2", "/quote", "/execute/swap"]:
    code, data = post("https://api.relay.link" + path, bodies[0])
    out.append(f"POST {path} -> {code} type={type(data).__name__}")
    s = str(data)[:600]
    out.append(s)

Path("_relay_probe.txt").write_text("\n".join(out), encoding="utf-8")
print("wrote")

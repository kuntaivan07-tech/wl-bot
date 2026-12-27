# -*- coding: utf-8 -*-
import json, urllib.request
from pathlib import Path

body = {
    "user": "0x0000000000000000000000000000000000000001",
    "recipient": "0x0000000000000000000000000000000000000001",
    "originChainId": 1,
    "destinationChainId": 8453,
    "originCurrency": "0x0000000000000000000000000000000000000000",
    "destinationCurrency": "0x0000000000000000000000000000000000000000",
    "amount": "1000000000000000",
    "tradeType": "EXACT_INPUT",
}
req = urllib.request.Request(
    "https://api.relay.link/quote/v2",
    data=json.dumps(body).encode(),
    headers={"User-Agent": "Si4ennSoft", "Content-Type": "application/json"},
    method="POST",
)
with urllib.request.urlopen(req, timeout=30) as r:
    d = json.loads(r.read().decode())
Path("_relay_full.json").write_text(json.dumps(d, indent=2)[:12000], encoding="utf-8")
print("keys", list(d.keys()))
print("fees", d.get("fees"))
print("details", str(d.get("details"))[:400])
print("steps", len(d.get("steps") or []))
for s in d.get("steps") or []:
    print(" step", s.get("id"), s.get("kind"), "items", len(s.get("items") or []))

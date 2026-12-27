# -*- coding: utf-8 -*-
from pathlib import Path
import ast
import re

p = Path("app/gui.py")
t = p.read_text(encoding="utf-8")

# Replace broken body= block in _on_wallet_row_open
pat = re.compile(
    r"port, exp = chain_links\(addr, cid\)\n"
    r"\s*body = \([\s\S]*?\)\n"
    r"\s*else:\n"
    r"\s*body = format_nft_summary\(nft\)",
    re.M,
)
repl = (
    "port, exp = chain_links(addr, cid)\n"
    "            body = chr(10).join([\n"
    "                'Address: ' + addr,\n"
    "                '',\n"
    "                'OpenSea: ' + port,\n"
    "                'Explorer: ' + exp,\n"
    "                '',\n"
    "                'Натисни Coins+NFT щоб просканувати холдинги.',\n"
    "            ])\n"
    "        else:\n"
    "            body = format_nft_summary(nft)"
)
t2, n = pat.subn(repl, t, count=1)
print("replaced", n)
if n != 1:
    # fallback: find line numbers around body =
    lines = t.splitlines()
    for i, l in enumerate(lines):
        if "port, exp = chain_links" in l:
            print("found at", i + 1)
            print("\n".join(f"{j+1}|{lines[j]}" for j in range(i, min(i + 15, len(lines)))))
            # rebuild from i through format_nft_summary
            end = None
            for j in range(i, min(i + 20, len(lines))):
                if "body = format_nft_summary" in lines[j]:
                    end = j
                    break
            if end is None:
                raise SystemExit("cannot find end")
            new_block = [
                lines[i],
                "            body = chr(10).join([",
                "                'Address: ' + addr,",
                "                '',",
                "                'OpenSea: ' + port,",
                "                'Explorer: ' + exp,",
                "                '',",
                "                'Натисни Coins+NFT щоб просканувати холдинги.',",
                "            ])",
                "        else:",
                "            body = format_nft_summary(nft)",
            ]
            lines = lines[:i] + new_block + lines[end + 1 :]
            t2 = "\n".join(lines) + ("\n" if t.endswith("\n") else "")
            print("manual rebuild ok")
            break
    else:
        raise SystemExit("port,exp not found")

# Ensure self.nfts init exists
if "self.nfts" not in t2:
    t2 = t2.replace(
        "self.balances: Dict[str, str] = {}\n",
        "self.balances: Dict[str, str] = {}\n        self.nfts: Dict[str, NftScanResult] = {}\n",
        1,
    )

# Ensure import
if "from .nft import" not in t2:
    t2 = t2.replace(
        "from .opensea import enrich_opensea\n",
        "from .opensea import enrich_opensea\n"
        "from .nft import NftScanResult, format_nft_summary, scan_many\n",
        1,
    )

p.write_text(t2, encoding="utf-8")
ast.parse(t2)
print("GUI_OK", p.stat().st_size)

# nft.py braces
nftp = Path("app/nft.py")
nt = nftp.read_text(encoding="utf-8")
nt = nt.replace("{{https://", "https://")
nt = re.sub(r"\}\}(?=[#?\"')\s,]|$)", "}", nt)
nftp.write_text(nt, encoding="utf-8")
ast.parse(nt)
from app.nft import chain_links

print("links", chain_links("0xabc", 1))
print("FONT", "_pick_font" in t2)
print("NFT", '"nfts"' in t2 and "scan_many" in t2)
print("Webshare", "Webshare" in t2)

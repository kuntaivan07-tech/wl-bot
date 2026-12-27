# -*- coding: utf-8 -*-
from pathlib import Path
import ast
import re

p = Path("app/gui.py")
t = p.read_text(encoding="utf-8")

# Fix broken multi-line f-string in _on_wallet_row_open
pat = re.compile(
    r'body = f"Address: \{addr\}[\s\S]*?Натисни Coins\+NFT щоб просканувати холдинги\."',
    re.M,
)
repl = (
    'body = (\n'
    '                "Address: " + addr + "\\n\\n"\n'
    '                + "OpenSea: " + port + "\\n"\n'
    '                + "Explorer: " + exp + "\\n\\n"\n'
    '                + "Натисни Coins+NFT щоб просканувати холдинги."\n'
    '            )'
)
t2, n = pat.subn(repl, t, count=1)
print("body_fix", n)

# Ensure fonts are interesting
if "_pick_font" not in t2:
    t2 = t2.replace('FONT = "Segoe UI"', 'FONT = "Bahnschrift"', 1)
    t2 = t2.replace('MONO = "Consolas"', 'MONO = "Cascadia Mono"', 1)

# Ensure TITLE_FONT exists for dialog
if "TITLE_FONT" not in t2:
    t2 = t2.replace(
        'FONT = "Bahnschrift"\nMONO = "Cascadia Mono"\n',
        'FONT = "Bahnschrift"\nMONO = "Cascadia Mono"\nTITLE_FONT = "Bahnschrift"\n',
        1,
    )

# Fix TITLE_FONT globals check - use module-level TITLE_FONT safely
t2 = t2.replace(
    'font=(TITLE_FONT if "TITLE_FONT" in globals() else FONT, 14, "bold"),',
    'font=(TITLE_FONT, 14, "bold"),',
)

p.write_text(t2, encoding="utf-8")
ast.parse(t2)
print("GUI_OK", p.stat().st_size)

# nft module
import ast as _ast
_ast.parse(Path("app/nft.py").read_text(encoding="utf-8"))
from app.nft import chain_links, parse_proxy_text  # noqa - wrong

from app.nft import chain_links, format_nft_summary, scan_wallet_nfts

print("links", chain_links("0x0000000000000000000000000000000000000001", 1))
print("FONT_OK", "Bahnschrift" in t2 or "_pick_font" in t2)
print("NFT_COLS", '"nfts"' in t2)
print("scan", "scan_many" in t2)
print("webshare", "Webshare" in t2)

# -*- coding: utf-8 -*-
import base64, zlib, ast, re
from pathlib import Path

BUILDER = zlib.decompress(base64.b64decode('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')).decode("utf-8")
METHODS = zlib.decompress(base64.b64decode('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')).decode("utf-8")

p = Path(r"robinhood-minter/app/gui.py")
t = p.read_text(encoding="utf-8")

if "from .exchange import" not in t:
    needle = "from .minter import MintConfig, Minter, parse_value_to_wei
"
    if needle not in t:
        raise SystemExit("no minter import")
    t = t.replace(needle, "from .exchange import NETWORK_HINTS, ExchangeConfig, test_exchange, withdraw_to_wallets
" + needle, 1)

if 'pages["exchange"]' not in t and "pages['exchange']" not in t:
    # pages may be dict literal style
    if 'self.pages["settings"] = self._build_settings_page(self.page_host)' in t:
        t = t.replace(
            'self.pages["settings"] = self._build_settings_page(self.page_host)',
            'self.pages["exchange"] = self._build_exchange_page(self.page_host)
        self.pages["settings"] = self._build_settings_page(self.page_host)',
            1,
        )
    elif '"settings": self._build_settings_page(self.page_host)' in t:
        t = t.replace(
            '"settings": self._build_settings_page(self.page_host)',
            '"exchange": self._build_exchange_page(self.page_host),
            "settings": self._build_settings_page(self.page_host)',
            1,
        )
    else:
        raise SystemExit("pages marker missing")

# nav: insert exchange before settings key in for-loop
if '("exchange"' not in t:
    if '("settings"' in t:
        t = t.replace('("settings"', '("exchange", "  ⇌   Біржа / Gas"),
            ("settings"', 1)
    else:
        raise SystemExit("nav settings missing")

# titles dict
if '"exchange"' not in t[t.find('titles'):t.find('titles')+300] if 'titles' in t else True:
    if '"settings":' in t:
        # only first titles occurrence roughly
        idx = t.find('titles')
        if idx != -1:
            chunk = t[idx:idx+250]
            if '"exchange"' not in chunk:
                t = t[:idx] + chunk.replace('"settings":', '"exchange": "Біржа / Gas", "settings":', 1) + t[idx+250:]

if "def _build_exchange_page" not in t:
    marker = "    def _build_settings_page"
    if marker not in t:
        raise SystemExit("settings def missing")
    t = t.replace(marker, BUILDER + marker, 1)

if "def _start_exchange_withdraw" not in t:
    m = re.search(r"(    def _clear_wallets\(self\)[\s\S]*?
)(    def )", t)
    if not m:
        raise SystemExit("clear wallets insert missing")
    t = t[:m.end(1)] + "
" + METHODS + t[m.start(2):]

p.write_text(t, encoding="utf-8")
ast.parse(t)
print("GUI_OK", p.stat().st_size)
print("exchange_page", "_build_exchange_page" in t)
print("withdraw", "_start_exchange_withdraw" in t)
print("import", "from .exchange import" in t)

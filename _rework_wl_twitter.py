# -*- coding: utf-8 -*-
"""Rework Si4enn Soft into a simple WL registration + Twitter activity tool."""
from pathlib import Path
import ast
import re

root = Path(__file__).resolve().parent
gp = root / "app" / "gui.py"
gt = gp.read_text(encoding="utf-8")

# ---- branding ----
gt = gt.replace('APP_SUB = "EST. ARCHIVE  ·  MULTI-MINT"', 'APP_SUB = "WL  ·  TWITTER  ·  SIMPLE"')
gt = gt.replace('APP_SUB = "EST. ARCHIVE  \u00b7  MULTI-MINT"', 'APP_SUB = "WL  ·  TWITTER  ·  SIMPLE"')
if "MULTI-MINT" in gt:
    gt = re.sub(r'APP_SUB = "[^"]*"', 'APP_SUB = "WL  ·  TWITTER  ·  SIMPLE"', gt, count=1)
gt = re.sub(r'APP_TITLE = "[^"]*"', 'APP_TITLE = "Si4enn Soft — WL + Twitter"', gt, count=1)
gt = gt.replace(
    'self._status = tk.StringVar(value="Ready  ·  Si4enn Black Archive")',
    'self._status = tk.StringVar(value="Ready  ·  WL + Twitter")',
)
gt = gt.replace(
    'self._status = tk.StringVar(value="Готово · Si4enn Soft")',
    'self._status = tk.StringVar(value="Ready  ·  WL + Twitter")',
)
# titlebar text
gt = gt.replace(
    'text="SI4ENN  ·  BLACK ARCHIVE  ·  PRIVATE DESK"',
    'text="SI4ENN  ·  WL + TWITTER  ·  PRIVATE DESK"',
)
gt = gt.replace(
    'text="SI4ENN  ·  v2.1 ARCHIVE"',
    'text="SI4ENN  ·  WL+TW  v3.0"',
)
print("brand ok")

# ---- default page twitter ----
# init _page
if 'self._page = "mint"' in gt:
    gt = gt.replace('self._page = "mint"', 'self._page = "twitter"', 1)
    print("default page var ok")

# boot show page at end of shell
gt = gt.replace('self._show_page("mint")', 'self._show_page("twitter")')
# nav active default in _nav_item calls
# handled by rewriting nav block

# ---- rewrite nav block entirely ----
# find from self._nav: Dict to bottom = tk.Frame(side
nav_start = gt.find("        self._nav: Dict[str, SoftButton] = {}")
nav_end = gt.find("        bottom = tk.Frame(side, bg=SIDEBAR)")
if nav_start < 0 or nav_end < 0 or nav_end <= nav_start:
    raise SystemExit(f"nav anchors fail {nav_start} {nav_end}")

new_nav = '''        self._nav: Dict[str, SoftButton] = {}

        def _nav_section(title: str) -> None:
            tk.Label(
                side,
                text=title,
                bg=SIDEBAR,
                fg=MUTED,
                font=(FONT, 7),
                anchor="w",
            ).pack(fill=tk.X, padx=22, pady=(16, 4))

        def _nav_item(key: str, label: str, active: bool = False) -> None:
            b = SoftButton(
                side,
                label,
                command=lambda k=key: self._show_page(k),
                kind="nav_active" if active else "nav",
            )
            b.pack(fill=tk.X, padx=12, pady=2)
            self._nav[key] = b

        # PRIMARY: Twitter WL activities
        _nav_section("01  TWITTER  ·  WL ACTIVITY")
        _nav_item("twitter", "  Accounts + Mission", active=True)

        # PRIMARY: HTTP whitelist submit
        _nav_section("02  WHITELIST  ·  REGISTER")
        _nav_item("whitelist", "  Submit wallets to WL")

        # Wallets for WL forms (0x address)
        _nav_section("03  WALLETS")
        _nav_item("wallets", "  Import / Generate")

        # Optional advanced (mint stack kept, not front-and-center)
        _nav_section("04  ADVANCED  ·  MINT")
        _nav_item("mint", "  New Mint")
        _nav_item("sniper", "  Sniper / Tasks")
        _nav_item("scanner", "  DEX / Scanner")
        _nav_item("history", "  Results")
        _nav_item("settings", "  Network / RPC")
        _nav_item("exchange", "  Exchange / Gas")
        _nav_item("bridge", "  Bridge / Relay")

'''

gt = gt[:nav_start] + new_nav + gt[nav_end:]
print("nav ok")

# ---- titles ----
m = re.search(r"titles = \{[^\n]+\}", gt)
if m:
    new_titles = (
        'titles = {"twitter": "Twitter / WL Mission", "whitelist": "Whitelist / Register", '
        '"wallets": "Wallets", "mint": "Advanced / Mint", "sniper": "Advanced / Sniper", '
        '"scanner": "Advanced / Scanner", "history": "Advanced / Results", '
        '"settings": "Advanced / Network", "exchange": "Advanced / Exchange", '
        '"bridge": "Advanced / Bridge"}'
    )
    gt = gt[: m.start()] + new_titles + gt[m.end() :]
    print("titles ok")

# ---- improve twitter page header copy ----
old_tw_head = (
    'tk.Label(head, text="Account Manager", bg=BG, fg=TEXT, font=(TITLE_FONT, 22), anchor="w").pack(anchor="w", pady=(2, 0))\n'
    '        tk.Label(\n'
    '            head,\n'
    '            text="Follow · Like · Comment · Quote  ·  delay + proxy per account  ·  WL missions (Join The Crew style)",\n'
    '            bg=BG, fg=MUTED, font=(FONT, 10), anchor="w", wraplength=780, justify="left",\n'
    '        ).pack(anchor="w", pady=(4, 0))'
)
new_tw_head = (
    'tk.Label(head, text="Twitter for WL", bg=BG, fg=TEXT, font=(TITLE_FONT, 22), anchor="w").pack(anchor="w", pady=(2, 0))\n'
    '        tk.Label(\n'
    '            head,\n'
    '            text="1) Import accounts  ·  2) Fill Follow/Like/Comment/Quote  ·  3) RUN mission  ·  delay + proxy per account",\n'
    '            bg=BG, fg=MUTED, font=(FONT, 10), anchor="w", wraplength=780, justify="left",\n'
    '        ).pack(anchor="w", pady=(4, 0))'
)
if old_tw_head in gt:
    gt = gt.replace(old_tw_head, new_tw_head, 1)
    print("tw head ok")
else:
    # softer replace
    gt = gt.replace(
        'text="Account Manager"',
        'text="Twitter for WL"',
        1,
    )
    gt = gt.replace(
        "Follow · Like · Comment · Quote  ·  delay + proxy per account  ·  WL missions (Join The Crew style)",
        "1) Import accounts  ·  2) Fill Follow/Like/Comment/Quote  ·  3) RUN mission  ·  delay + proxy",
        1,
    )
    print("tw head loose")

# mission label clearer
gt = gt.replace(
    'text="WL MISSION (Follow / Like / Comment / Quote)"',
    'text="STEP 2 — WL MISSION  (як на сайті: Follow → Like → Comment/Tag → Quote)"',
    1,
)
gt = gt.replace(
    'text="ACCOUNTS"',
    'text="STEP 1 — TWITTER ACCOUNTS"',
    1,
)
gt = gt.replace(
    'SoftButton(btns, "RUN mission", command=self._tw_run_mission, kind="accent")',
    'SoftButton(btns, "▶  RUN WL mission", command=self._tw_run_mission, kind="accent")',
    1,
)

# ---- whitelist page header ----
# try common patterns
for a, b in [
    ('text="WHITELIST"', 'text="WHITELIST REGISTER"'),
    (
        "HTTP register",
        "Submit wallet addresses to mint-site WL forms",
    ),
]:
    if a in gt:
        gt = gt.replace(a, b, 1)

# Soften mint-first crumbs default
gt = gt.replace(
    'self._crumb = tk.StringVar(value="Новий мінт")',
    'self._crumb = tk.StringVar(value="Twitter / WL Mission")',
    1,
)
gt = gt.replace(
    'self._crumb = tk.StringVar(value="Mints / New Mint")',
    'self._crumb = tk.StringVar(value="Twitter / WL Mission")',
    1,
)

# nav_active for mint in old SoftButton defaults elsewhere - ok

gp.write_text(gt, encoding="utf-8")
ast.parse(gt)
print("GUI_OK", gp.stat().st_size)
print("twitter_default", 'self._page = "twitter"' in gt)
print("nav_tw_first", "01  TWITTER" in gt)
print("nav_wl", "02  WHITELIST" in gt)
print("nav_adv", "04  ADVANCED" in gt)

# ---- main.py + README ----
(root / "main.py").write_text(
    '''#!/usr/bin/env python3
"""
Si4enn Soft — simple WL registration + Twitter activity tool.

Запуск:
    pip install -r requirements.txt
    python main.py
"""

from __future__ import annotations

import sys


def main() -> int:
    try:
        from app.gui import run_app
    except ModuleNotFoundError as e:
        missing = getattr(e, "name", str(e))
        print(
            f"Не вистачає залежності: {missing}\\n"
            f"Встанови:  pip install -r requirements.txt\\n"
            f"Потрібен Python 3.10+ з tkinter.",
            file=sys.stderr,
        )
        return 1

    run_app()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
''',
    encoding="utf-8",
)
print("main ok")

(root / "README.md").write_text(
    '''# Si4enn Soft v3 — WL + Twitter

Простий десктоп-софт під **whitelist реєстрацію** і **Twitter-активності для WL**.

## Головне (меню)

### 01 Twitter · WL Activity
- Імпорт акаунтів: `username:auth_token:ct0` (+ опційно proxy)
- Mission: **Follow / Like / Comment+tags / Quote**
- Delay min–max, workers, STOP
- Результати: `twitter_mission_results.csv` + proof links

### 02 Whitelist · Register
- HTTP submit гаманців на WL endpoint сайту
- Body template: `{address}`, captcha, optional sign
- 2Captcha / CapSolver
- Proxies optional

### 03 Wallets
- Import / generate keys (автосейв `data/wallets_store.json`)
- Адреси `0x...` для WL-форм

### 04 Advanced · Mint
- Старий mint/sniper/bridge стек (якщо треба)

## Швидкий WL-флоу (як на сайтах Follow→Like→Comment)

1. **Wallets** — імпорт/генерація кошів  
2. **Twitter** — import `auth_token:ct0`, Verify  
3. Заповни mission:
   - Target @project
   - Like tweet URL (pinned)
   - Comment tweet URL + text + `@inf1 @inf2 @inf3`
   - Quote URL (якщо треба)
4. Delay `3–8` sec → **RUN WL mission**  
5. **Whitelist** — submit `0x` адрес на форму сайту (якщо є API/endpoint)

## Запуск

```bat
cd "D:\\1. Soft's\\robinhood-minter"
py -3 -m pip install -r requirements.txt
py -3 main.py
```

## Twitter account format

```text
username:auth_token:ct0
username:auth_token:ct0:host:port:user:pass
```

`auth_token` + `ct0` — cookies з браузерної сесії X.

## Data

- `data/twitter_accounts.json`
- `data/wallets_store.json`
- `twitter_mission_results.csv`
- `wl_results.csv`
''',
    encoding="utf-8",
)
print("readme ok")
print("DONE")

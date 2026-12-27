# -*- coding: utf-8 -*-
"""Add OpenSea URL autofill into mint page."""
from __future__ import annotations

import ast
from pathlib import Path

p = Path(r"robinhood-minter/app/gui.py")
t = p.read_text(encoding="utf-8")
nl = "\n"

# import
if "from .opensea import" not in t:
    if "from .scanner import" in t:
        t = t.replace(
            "from .scanner import EVENT_PRESETS, ActivityScanner, ScanConfig" + nl,
            "from .scanner import EVENT_PRESETS, ActivityScanner, ScanConfig" + nl
            + "from .opensea import enrich_opensea" + nl,
            1,
        )
    elif "from .exchange import" in t:
        t = t.replace(
            "from .exchange import NETWORK_HINTS, ExchangeConfig, test_exchange, withdraw_to_wallets" + nl,
            "from .exchange import NETWORK_HINTS, ExchangeConfig, test_exchange, withdraw_to_wallets" + nl
            + "from .opensea import enrich_opensea" + nl,
            1,
        )
    else:
        needle = "from .minter import MintConfig, Minter, parse_value_to_wei" + nl
        if needle not in t:
            raise SystemExit("minter import missing")
        t = t.replace(needle, "from .opensea import enrich_opensea" + nl + needle, 1)

# mint page field: insert OpenSea URL row BEFORE contract address row
old_contract = (
    '        f = cell(0, 0, "\u0410\u0434\u0440\u0435\u0441\u0430 \u043a\u043e\u043d\u0442\u0440\u0430\u043a\u0442\u0443", 2)' + nl
    + "        self.var_contract = tk.StringVar()" + nl
    + "        SoftEntry(f, textvariable=self.var_contract, mono=True).pack(fill=tk.X, ipady=9, pady=(6, 0))" + nl
)

# try exact Ukrainian label from file
if "var_opensea_url" not in t:
    # find contract block more loosely
    marker = "        self.var_contract = tk.StringVar()"
    if marker not in t:
        raise SystemExit("var_contract missing")
    # Insert OpenSea block just before contract var, and shift is not needed if we put OS above label
    # Prefer replace the label line + contract block
    candidates = [
        '        f = cell(0, 0, "\u0410\u0434\u0440\u0435\u0441\u0430 \u043a\u043e\u043d\u0442\u0440\u0430\u043a\u0442\u0443", 2)\n        self.var_contract = tk.StringVar()\n        SoftEntry(f, textvariable=self.var_contract, mono=True).pack(fill=tk.X, ipady=9, pady=(6, 0))\n',
    ]
    # Also match whatever is currently in file for contract label line
    import re

    m = re.search(
        r"(        f = cell\(0, 0, \"[^\"]+\", 2\)\n        self\.var_contract = tk\.StringVar\(\)\n        SoftEntry\(f, textvariable=self\.var_contract, mono=True\)\.pack\(fill=tk\.X, ipady=9, pady=\(6, 0\)\)\n)",
        t,
    )
    if not m:
        raise SystemExit("contract cell block not found")

    insert = (
        '        f = cell(0, 0, "OpenSea URL", 2)\n'
        "        osrow = tk.Frame(f, bg=PANEL)\n"
        "        osrow.pack(fill=tk.X, pady=(6, 0))\n"
        "        self.var_opensea_url = tk.StringVar()\n"
        "        SoftEntry(osrow, textvariable=self.var_opensea_url, mono=True).pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=9)\n"
        '        SoftButton(osrow, "\u0417 OpenSea", command=self._fetch_opensea, kind="accent").pack(side=tk.LEFT, padx=(8, 0))\n'
        "        self.var_opensea_key = tk.StringVar()\n"
        '        f = cell(1, 0, "OpenSea API key (optional)", 2)\n'
        "        SoftEntry(f, textvariable=self.var_opensea_key, mono=True).pack(fill=tk.X, ipady=9, pady=(6, 0))\n"
        "        self.lbl_opensea = tk.Label(form, text=\"Paste collection/asset link \u2192 auto contract/chain\", bg=PANEL, fg=MUTED, font=(FONT, 8), anchor=\"w\")\n"
        "        self.lbl_opensea.grid(row=2, column=0, columnspan=2, sticky=\"we\", padx=6, pady=(0, 4))\n"
        '        f = cell(3, 0, "\u0410\u0434\u0440\u0435\u0441\u0430 \u043a\u043e\u043d\u0442\u0440\u0430\u043a\u0442\u0443", 2)\n'
        "        self.var_contract = tk.StringVar()\n"
        "        SoftEntry(f, textvariable=self.var_contract, mono=True).pack(fill=tk.X, ipady=9, pady=(6, 0))\n"
    )

    # Need to renumber subsequent cells: 1->4, 2->5, ... 7->10 roughly
    block = m.group(1)
    t = t.replace(block, insert, 1)

    # Renumber cell rows after contract that still use old numbers - only first mint form occurrences
    # Safer approach: replace known sequence of cell(N once each in mint page region
    # Find region between var_contract pack and opts =
    start = t.find("self.var_contract = tk.StringVar()")
    end = t.find("opts = tk.Frame(form, bg=PANEL)", start)
    if start == -1 or end == -1:
        raise SystemExit("mint form region missing after insert")
    region = t[start:end]
    # Map old cell row numbers in this region only
    # After insert, remaining fields still at 1..7; shift +3
    for old, new in [(7, 10), (6, 9), (5, 8), (4, 7), (3, 6), (2, 5), (1, 4)]:
        region = region.replace(f"cell({old},", f"cell({new},")
    # opts grid row
    t = t[:start] + region + t[end:]
    t = t.replace(
        "opts.grid(row=7, column=0, columnspan=2, sticky=\"we\", padx=6, pady=(10, 4))",
        "opts.grid(row=10, column=0, columnspan=2, sticky=\"we\", padx=6, pady=(10, 4))",
        1,
    )

METHODS = r'''
    def _fetch_opensea(self) -> None:
        url = (self.var_opensea_url.get() or "").strip()
        if not url:
            messagebox.showwarning("OpenSea", "Paste OpenSea collection/asset URL first.")
            return
        api_key = ""
        if hasattr(self, "var_opensea_key"):
            api_key = (self.var_opensea_key.get() or "").strip()
        if hasattr(self, "lbl_opensea"):
            self.lbl_opensea.configure(text="Fetching OpenSea...", fg=ORANGE)
        self.log(f"OpenSea fetch · {url}")

        def work() -> None:
            try:
                info = enrich_opensea(url, api_key=api_key)

                def apply() -> None:
                    if info.contract:
                        self.var_contract.set(info.contract)
                    if info.function_guess and hasattr(self, "var_fn"):
                        self.var_fn.set(info.function_guess)
                    if info.abi_preset_guess and hasattr(self, "var_abi_preset"):
                        if info.abi_preset_guess in MINT_ABI_PRESETS:
                            self.var_abi_preset.set(info.abi_preset_guess)
                            try:
                                self._on_abi_preset()
                            except Exception:
                                pass
                    # network preset / chain id
                    if info.network_preset and hasattr(self, "var_preset"):
                        # exact key or fuzzy contains
                        keys = list(NETWORKS.keys()) if "NETWORKS" in globals() or True else []
                        try:
                            from .networks import NETWORKS as _N

                            keys = list(_N.keys())
                        except Exception:
                            keys = []
                        if info.network_preset in keys:
                            self.var_preset.set(info.network_preset)
                            try:
                                self._on_preset()
                            except Exception:
                                pass
                        else:
                            for k in keys:
                                if info.chain and info.chain.lower() in k.lower():
                                    self.var_preset.set(k)
                                    try:
                                        self._on_preset()
                                    except Exception:
                                        pass
                                    break
                    if info.chain_id and hasattr(self, "var_chain"):
                        try:
                            self.var_chain.set(str(info.chain_id))
                        except Exception:
                            pass
                    if info.mint_price and hasattr(self, "var_value"):
                        # only fill if user still 0
                        if (self.var_value.get() or "").strip() in ("", "0"):
                            self.var_value.set(info.mint_price)
                    msg = info.summary()
                    if info.notes:
                        msg += " | " + "; ".join(info.notes[:3])
                    if hasattr(self, "lbl_opensea"):
                        self.lbl_opensea.configure(text=msg[:180], fg=GREEN if info.contract else ORANGE)
                    self.log("OpenSea OK · " + msg, "ok" if info.contract else "warn")
                    if not info.contract:
                        messagebox.showwarning(
                            "OpenSea",
                            "Could not auto-detect contract.\n"
                            "Try asset URL (.../assets/chain/0x.../id) or set OpenSea API key.\n"
                            + msg,
                        )
                    else:
                        messagebox.showinfo("OpenSea", "Filled from OpenSea:\n" + msg)

                self.after(0, apply)
            except Exception as e:
                err = str(e)
                self.log(f"OpenSea fail · {err}", "err")
                self.after(0, lambda: self.lbl_opensea.configure(text=err[:160], fg=RED) if hasattr(self, "lbl_opensea") else None)
                self.after(0, lambda: messagebox.showerror("OpenSea", err))

        threading.Thread(target=work, daemon=True).start()

'''

if "def _fetch_opensea" not in t:
    if "def _test_rpc(self)" in t:
        t = t.replace("    def _test_rpc(self)", METHODS + "    def _test_rpc(self)", 1)
    elif "def _start_scanner" in t:
        t = t.replace("    def _start_scanner(self)", METHODS + "    def _start_scanner(self)", 1)
    else:
        raise SystemExit("insert point for _fetch_opensea missing")

p.write_text(t, encoding="utf-8")
ast.parse(t)
print("GUI_OK", p.stat().st_size)
print("opensea_import", "from .opensea import" in t)
print("fetch_fn", "def _fetch_opensea" in t)
print("var_url", "var_opensea_url" in t)

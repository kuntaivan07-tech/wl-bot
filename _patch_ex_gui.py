# -*- coding: utf-8 -*-
"""Patch gui.py to add Exchange / Gas page."""
from __future__ import annotations

import ast
from pathlib import Path

p = Path(r"robinhood-minter/app/gui.py")
t = p.read_text(encoding="utf-8")
nl = "\n"

if "from .exchange import" not in t:
    needle = "from .minter import MintConfig, Minter, parse_value_to_wei" + nl
    if needle not in t:
        raise SystemExit("minter import not found")
    ins = (
        "from .exchange import NETWORK_HINTS, ExchangeConfig, test_exchange, withdraw_to_wallets"
        + nl
    )
    t = t.replace(needle, ins + needle, 1)

old_nav = (
    "        for key, label in (" + nl
    + '            ("mint", "  \u2726   \u041d\u043e\u0432\u0438\u0439 \u043c\u0456\u043d\u0442"),' + nl
    + '            ("wallets", "  \u25c9   \u0413\u0430\u043c\u0430\u043d\u0446\u0456"),' + nl
    + '            ("settings", "  \u2699   \u041c\u0435\u0440\u0435\u0436\u0430 / ABI"),' + nl
    + "        ):"
)
# Prefer exact match from file if unicode already present
if '("exchange"' not in t:
    if '("settings", "  \u2699   \u041c\u0435\u0440\u0435\u0436\u0430 / ABI")' in t or '("settings"' in t:
        t = t.replace(
            '            ("settings"',
            '            ("exchange", "  \u21c4   \u0411\u0456\u0440\u0436\u0430 / Gas"),' + nl + '            ("settings"',
            1,
        )
    else:
        raise SystemExit("nav settings not found")

if '"exchange": self._build_exchange_page' not in t and 'pages["exchange"]' not in t:
    old_pages = (
        '        self.pages: Dict[str, tk.Frame] = {' + nl
        + '            "mint": self._build_mint_page(self.page_host),' + nl
        + '            "wallets": self._build_wallets_page(self.page_host),' + nl
        + '            "settings": self._build_settings_page(self.page_host),' + nl
        + "        }"
    )
    new_pages = (
        '        self.pages: Dict[str, tk.Frame] = {' + nl
        + '            "mint": self._build_mint_page(self.page_host),' + nl
        + '            "wallets": self._build_wallets_page(self.page_host),' + nl
        + '            "exchange": self._build_exchange_page(self.page_host),' + nl
        + '            "settings": self._build_settings_page(self.page_host),' + nl
        + "        }"
    )
    if old_pages in t:
        t = t.replace(old_pages, new_pages, 1)
    else:
        # looser
        marker = '"settings": self._build_settings_page(self.page_host)'
        if marker not in t:
            raise SystemExit("pages marker missing")
        t = t.replace(
            marker,
            '"exchange": self._build_exchange_page(self.page_host),' + nl + '            ' + marker,
            1,
        )

if '"exchange":' not in t.split("titles", 1)[-1][:200]:
    # inject into titles dict
    if 'titles = {"mint":' in t and '"exchange"' not in t[t.find("titles") : t.find("titles") + 180]:
        i = t.find("titles")
        chunk = t[i : i + 180]
        if '"settings":' in chunk:
            t = t[:i] + chunk.replace(
                '"settings":',
                '"exchange": "\u0411\u0456\u0440\u0436\u0430 / Gas", "settings":',
                1,
            ) + t[i + 180 :]

EXCHANGE_PAGE = r'''
    def _build_exchange_page(self, parent: tk.Widget) -> tk.Frame:
        wrap = tk.Frame(parent, bg=BG)
        sc = ScrollFrame(wrap, bg=BG)
        sc.pack(fill=tk.BOTH, expand=True)
        wrap._scroll = sc  # type: ignore
        page = sc.inner

        head = tk.Frame(page, bg=BG)
        head.pack(fill=tk.X, padx=28, pady=(22, 10))
        tk.Label(head, text="EXCHANGE", bg=BG, fg=ACCENT2, font=(FONT, 8, "bold"), anchor="w").pack(anchor="w")
        tk.Label(head, text="Gas \u0437 \u0431\u0456\u0440\u0436\u0456", bg=BG, fg=TEXT, font=(FONT, 22, "bold"), anchor="w").pack(
            anchor="w", pady=(2, 0)
        )
        tk.Label(
            head,
            text="\u0412\u0438\u0432\u0456\u0434 gas \u0437 API \u0431\u0456\u0440\u0436\u0456 \u043d\u0430 \u0432\u0441\u0456 \u0433\u0430\u043c\u0430\u043d\u0446\u0456 \u0437\u0456 \u0441\u043f\u0438\u0441\u043a\u0443. \u041a\u043b\u044e\u0447\u0456 API \u043b\u0438\u0448\u0435 \u043b\u043e\u043a\u0430\u043b\u044c\u043d\u043e.",
            bg=BG,
            fg=MUTED,
            font=(FONT, 10),
            anchor="w",
            wraplength=720,
            justify="left",
        ).pack(anchor="w", pady=(4, 0))

        card_o, card = self._card(page)
        card_o.pack(fill=tk.BOTH, expand=True, padx=28, pady=(8, 24))
        form = tk.Frame(card, bg=PANEL)
        form.pack(fill=tk.BOTH, expand=True, padx=18, pady=18)
        form.columnconfigure(1, weight=1)

        def row(label, r):
            tk.Label(form, text=label, bg=PANEL, fg="#b7bdc7", font=(FONT, 9, "bold"), anchor="w").grid(
                row=r, column=0, sticky="w", padx=6, pady=8
            )

        row("\u0411\u0456\u0440\u0436\u0430", 0)
        self.var_ex_name = tk.StringVar(value="binance")
        ex_cb = ttk.Combobox(
            form,
            textvariable=self.var_ex_name,
            values=["binance", "okx", "bybit"],
            state="readonly",
            width=24,
            font=(FONT, 10),
        )
        ex_cb.grid(row=0, column=1, sticky="w", padx=6, pady=8)
        ex_cb.bind("<<ComboboxSelected>>", self._on_exchange_change)

        row("API Key", 1)
        self.var_ex_key = tk.StringVar()
        SoftEntry(form, textvariable=self.var_ex_key, mono=True).grid(
            row=1, column=1, sticky="we", padx=6, pady=8, ipady=8
        )

        row("API Secret", 2)
        self.var_ex_secret = tk.StringVar()
        SoftEntry(form, textvariable=self.var_ex_secret, mono=True).grid(
            row=2, column=1, sticky="we", padx=6, pady=8, ipady=8
        )

        row("Passphrase (OKX)", 3)
        self.var_ex_pass = tk.StringVar()
        SoftEntry(form, textvariable=self.var_ex_pass, mono=True).grid(
            row=3, column=1, sticky="we", padx=6, pady=8, ipady=8
        )

        row("Coin", 4)
        self.var_ex_coin = tk.StringVar(value="ETH")
        SoftEntry(form, textvariable=self.var_ex_coin, width=16).grid(
            row=4, column=1, sticky="w", padx=6, pady=8, ipady=8
        )

        row("Network code", 5)
        self.var_ex_network = tk.StringVar(value="ETH")
        net_row = tk.Frame(form, bg=PANEL)
        net_row.grid(row=5, column=1, sticky="we", padx=6, pady=8)
        SoftEntry(net_row, textvariable=self.var_ex_network, width=22).pack(side=tk.LEFT, ipady=8)
        self.lbl_ex_net_hint = tk.Label(
            net_row,
            text="Binance: ETH / BASE / ARBITRUM · OKX: ETH-Base",
            bg=PANEL,
            fg=MUTED,
            font=(FONT, 8),
            anchor="w",
        )
        self.lbl_ex_net_hint.pack(side=tk.LEFT, padx=12)

        row("\u0421\u0443\u043c\u0430 / \u0433\u0430\u043c\u0430\u043d\u0435\u0446\u044c", 6)
        self.var_ex_amount = tk.StringVar(value="0.0003")
        SoftEntry(form, textvariable=self.var_ex_amount, width=16).grid(
            row=6, column=1, sticky="w", padx=6, pady=8, ipady=8
        )

        row("min-max (\u0440\u0430\u043d\u0434\u043e\u043c)", 7)
        rng = tk.Frame(form, bg=PANEL)
        rng.grid(row=7, column=1, sticky="w", padx=6, pady=8)
        self.var_ex_amin = tk.StringVar()
        self.var_ex_amax = tk.StringVar()
        SoftEntry(rng, textvariable=self.var_ex_amin, width=12).pack(side=tk.LEFT, ipady=8)
        tk.Label(rng, text=" - ", bg=PANEL, fg=MUTED).pack(side=tk.LEFT)
        SoftEntry(rng, textvariable=self.var_ex_amax, width=12).pack(side=tk.LEFT, ipady=8)

        row("Delay (s)", 8)
        self.var_ex_delay = tk.StringVar(value="1.5")
        SoftEntry(form, textvariable=self.var_ex_delay, width=10).grid(
            row=8, column=1, sticky="w", padx=6, pady=8, ipady=8
        )

        self.var_ex_stop = tk.BooleanVar(value=False)
        tk.Checkbutton(
            form,
            text="Stop on error",
            variable=self.var_ex_stop,
            bg=PANEL,
            fg=TEXT,
            selectcolor=INPUT_BG,
            activebackground=PANEL,
            activeforeground=TEXT,
            font=(FONT, 9),
        ).grid(row=9, column=1, sticky="w", padx=6, pady=4)

        btns = tk.Frame(form, bg=PANEL)
        btns.grid(row=10, column=1, sticky="w", padx=6, pady=16)
        SoftButton(btns, "\u041f\u0435\u0440\u0435\u0432\u0456\u0440\u0438\u0442\u0438 API", command=self._test_exchange_api, kind="ghost").pack(side=tk.LEFT, padx=4)
        SoftButton(
            btns, "\u0412\u0438\u0432\u0435\u0441\u0442\u0438 gas \u043d\u0430 \u0432\u0441\u0456 \u0433\u0430\u043c\u0430\u043d\u0446\u0456", command=self._start_exchange_withdraw, kind="accent"
        ).pack(side=tk.LEFT, padx=4)
        SoftButton(btns, "\u0421\u0442\u043e\u043f", command=self._stop_exchange_withdraw, kind="ghost").pack(side=tk.LEFT, padx=4)

        self.lbl_ex_status = tk.Label(
            form,
            text="\u0421\u043f\u043e\u0447\u0430\u0442\u043a\u0443 \u0437\u0433\u0435\u043d\u0435\u0440\u0443\u0439/\u0456\u043c\u043f\u043e\u0440\u0442 \u0433\u0430\u043c\u0430\u043d\u0446\u0456. API key \u0437 \u043f\u0440\u0430\u0432\u043e\u043c Withdraw. \u041d\u0435 \u043a\u0438\u0434\u0430\u0439 \u043a\u043b\u044e\u0447\u0456 \u0432 \u0447\u0430\u0442.",
            bg=PANEL,
            fg=MUTED,
            font=(FONT, 9),
            anchor="w",
            justify="left",
            wraplength=640,
        )
        self.lbl_ex_status.grid(row=11, column=1, sticky="we", padx=6, pady=(4, 8))

        tip = (
            "Binance network: ETH, BASE, ARBITRUM, OPTIMISM, BSC, MATIC\n"
            "OKX chain: ETH-ERC20, ETH-Base, ETH-Arbitrum One...\n"
            "Bybit chain: ETH, BASE, ARBI... (FUND account)\n"
            "\u0423\u0432\u0456\u043c\u043a\u043d\u0438 Withdraw + IP whitelist \u044f\u043a\u0449\u043e \u0431\u0456\u0440\u0436\u0430 \u0432\u0438\u043c\u0430\u0433\u0430\u0454"
        )
        tk.Label(form, text=tip, bg=PANEL, fg="#8b93a3", font=(FONT, 8), justify="left", anchor="w").grid(
            row=12, column=1, sticky="w", padx=6, pady=(8, 4)
        )
        self._ex_stop = False
        self._ex_busy = False
        return wrap

'''

METHODS = r'''
    def _on_exchange_change(self, _evt=None) -> None:
        name = (self.var_ex_name.get() or "binance").strip().lower()
        hints = NETWORK_HINTS.get(name, [])
        if hints and hasattr(self, "var_ex_network"):
            cur = self.var_ex_network.get().strip()
            flat = []
            for v in NETWORK_HINTS.values():
                flat.extend(v)
            if not cur or cur in flat:
                self.var_ex_network.set(hints[0])
        if hasattr(self, "lbl_ex_net_hint"):
            self.lbl_ex_net_hint.configure(text=" / ".join(hints[:6]) if hints else "")

    def _exchange_cfg_from_ui(self) -> ExchangeConfig:
        return ExchangeConfig(
            exchange=(self.var_ex_name.get() or "binance").strip().lower(),
            api_key=self.var_ex_key.get().strip(),
            api_secret=self.var_ex_secret.get().strip(),
            passphrase=self.var_ex_pass.get(),
            coin=(self.var_ex_coin.get() or "ETH").strip().upper(),
            network=(self.var_ex_network.get() or "").strip(),
            amount=(self.var_ex_amount.get() or "0").strip(),
            amount_min=(self.var_ex_amin.get() or "").strip(),
            amount_max=(self.var_ex_amax.get() or "").strip(),
            delay_seconds=float((self.var_ex_delay.get() or "1.5").strip() or "1.5"),
            stop_on_error=bool(self.var_ex_stop.get()),
        )

    def _test_exchange_api(self) -> None:
        try:
            cfg = self._exchange_cfg_from_ui()
        except Exception as e:
            messagebox.showerror("API", str(e))
            return
        if not cfg.api_key or not cfg.api_secret:
            messagebox.showwarning("API", "\u0412\u043a\u0430\u0436\u0438 API Key \u0456 Secret (\u043b\u043e\u043a\u0430\u043b\u044c\u043d\u043e \u0432 \u0441\u043e\u0444\u0442\u0456).")
            return

        def work() -> None:
            try:
                msg = test_exchange(cfg)
                self.log(msg, "ok")
                self.after(0, lambda: self.lbl_ex_status.configure(text=msg, fg=GREEN))
                self.after(0, lambda: messagebox.showinfo("API OK", msg))
            except Exception as e:
                err = str(e)
                self.log(f"Exchange API fail · {err}", "err")
                self.after(0, lambda: self.lbl_ex_status.configure(text=err[:120], fg=RED))
                self.after(0, lambda: messagebox.showerror("API", err))

        threading.Thread(target=work, daemon=True).start()

    def _stop_exchange_withdraw(self) -> None:
        self._ex_stop = True
        self.log("Stop requested for exchange withdraw...", "warn")

    def _start_exchange_withdraw(self) -> None:
        if getattr(self, "_ex_busy", False):
            messagebox.showinfo("Busy", "\u0412\u0438\u0432\u0456\u0434 \u0443\u0436\u0435 \u0439\u0434\u0435.")
            return
        if not self.wallets:
            messagebox.showwarning("\u0413\u0430\u043c\u0430\u043d\u0446\u0456", "\u0421\u043f\u043e\u0447\u0430\u0442\u043a\u0443 \u0437\u0433\u0435\u043d\u0435\u0440\u0443\u0439 \u0430\u0431\u043e \u0456\u043c\u043f\u043e\u0440\u0442\u0443\u0439 \u0433\u0430\u043c\u0430\u043d\u0446\u0456.")
            return
        try:
            cfg = self._exchange_cfg_from_ui()
        except Exception as e:
            messagebox.showerror("Config", str(e))
            return
        if not cfg.api_key or not cfg.api_secret:
            messagebox.showwarning("API", "\u0412\u043a\u0430\u0436\u0438 API Key \u0456 Secret.")
            return
        if not cfg.network:
            messagebox.showwarning("Network", "\u0412\u043a\u0430\u0436\u0438 network/chain code \u0431\u0456\u0440\u0436\u0456.")
            return
        n = len(self.wallets)
        sample = cfg.amount
        if cfg.amount_min and cfg.amount_max:
            sample = f"{cfg.amount_min}-{cfg.amount_max}"
        if not messagebox.askyesno(
            "\u041f\u0456\u0434\u0442\u0432\u0435\u0440\u0434\u0438 \u0432\u0438\u0432\u0456\u0434",
            f"\u0411\u0456\u0440\u0436\u0430: {cfg.exchange}\n"
            f"Coin/Network: {cfg.coin} / {cfg.network}\n"
            f"\u041d\u0430 {n} \u0430\u0434\u0440\u0435\u0441 · \u0441\u0443\u043c\u0430: {sample}\n\n"
            f"\u0426\u0435 \u0420\u0415\u0410\u041b\u042c\u041d\u0418\u0419 \u0432\u0438\u0432\u0456\u0434 \u0437 \u0431\u0456\u0440\u0436\u0456. \u041f\u0440\u043e\u0434\u043e\u0432\u0436\u0438\u0442\u0438?",
        ):
            return

        addresses = [w.address for w in self.wallets]
        self._ex_stop = False
        self._ex_busy = True
        self.lbl_ex_status.configure(text=f"\u0412\u0438\u0432\u0456\u0434 \u043d\u0430 {n} \u0430\u0434\u0440\u0435\u0441...", fg=ORANGE)
        self.log(f"Start exchange withdraw · {cfg.exchange} · {n} wallets · keys not logged")

        def work() -> None:
            try:
                results = withdraw_to_wallets(
                    cfg,
                    addresses,
                    log=self.log,
                    should_stop=lambda: bool(self._ex_stop),
                )
                ok_n = sum(1 for r in results if r.ok)
                summary = f"Withdraw finished · ok={ok_n}/{len(results)}"
                try:
                    import csv
                    from datetime import datetime

                    path = Path(f"exchange_withdraw_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv")
                    with path.open("w", newline="", encoding="utf-8") as f:
                        wri = csv.writer(f)
                        wri.writerow(["address", "ok", "amount", "withdraw_id", "error"])
                        for r in results:
                            wri.writerow([r.address, r.ok, r.amount, r.withdraw_id or "", r.error or ""])
                    self.log(f"Report → {path}", "ok")
                except Exception as e:
                    self.log(f"Report save fail · {e}", "warn")

                self.after(0, lambda: self.lbl_ex_status.configure(text=summary, fg=GREEN if ok_n else RED))
                self.after(0, lambda: messagebox.showinfo("Withdraw", summary))
            except Exception as e:
                err = str(e)
                self.log(f"Withdraw aborted · {err}", "err")
                self.after(0, lambda: self.lbl_ex_status.configure(text=err[:120], fg=RED))
                self.after(0, lambda: messagebox.showerror("Withdraw", err))
            finally:
                self._ex_busy = False

        threading.Thread(target=work, daemon=True).start()

'''

if "def _build_exchange_page" not in t:
    marker = "    def _build_settings_page"
    if marker not in t:
        raise SystemExit("settings def missing")
    t = t.replace(marker, EXCHANGE_PAGE + marker, 1)

if "def _start_exchange_withdraw" not in t:
    anchor = (
        "    def _clear_wallets(self) -> None:" + nl
        + "        self.wallets = []" + nl
        + "        self.balances = {}" + nl
        + "        self._refresh_wallet_table()" + nl
        + '        self.log("\u0421\u043f\u0438\u0441\u043e\u043a \u0433\u0430\u043c\u0430\u043d\u0446\u0456\u0432 \u043e\u0447\u0438\u0449\u0435\u043d\u043e.", "warn")' + nl
    )
    # Try exact, then regex-like fallback via unique start
    if anchor in t:
        t = t.replace(anchor, anchor + nl + METHODS, 1)
    else:
        # looser: insert before _test_rpc after _clear_wallets body
        marker = "    def _test_rpc(self) -> None:"
        if "def _clear_wallets" not in t or marker not in t:
            raise SystemExit("clear/test_rpc markers missing")
        t = t.replace(marker, METHODS + marker, 1)

p.write_text(t, encoding="utf-8")
ast.parse(t)
print("GUI_OK", p.stat().st_size)
print("exchange_page", "def _build_exchange_page" in t)
print("withdraw", "def _start_exchange_withdraw" in t)
print("import_ok", "from .exchange import" in t)
print("nav", '("exchange"' in t)

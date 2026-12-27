# -*- coding: utf-8 -*-
"""Add Relay bridge page + exchange network dropdown + auto presets."""
from __future__ import annotations

import ast
import re
from pathlib import Path

p = Path("app/gui.py")
t = p.read_text(encoding="utf-8")

# --- imports ---
if "from .bridge import" not in t:
    needle = "from .exchange import NETWORK_HINTS, ExchangeConfig, test_exchange, withdraw_to_wallets\n"
    if needle not in t:
        raise SystemExit("exchange import missing")
    t = t.replace(
        needle,
        needle
        + "from .bridge import (\n"
        + "    BRIDGE_CHAINS,\n"
        + "    DEFAULT_RPC,\n"
        + "    bridge_many,\n"
        + "    chain_label_for_id,\n"
        + "    eth_to_wei,\n"
        + "    get_quote,\n"
        + "    list_bridge_chain_labels,\n"
        + "    open_relay_web_url,\n"
        + "    parse_chain_label,\n"
        + "    suggest_exchange_network,\n"
        + "    wei_to_eth_str,\n"
        + ")\n",
        1,
    )

# --- nav item ---
old_nav = '''        for key, label in (
            ("mint", "  ✦   Новий мінт"),
            ("wallets", "  ◉   Гаманці"),
            ("scanner", "  ◈   DEX / Scanner"),
            ("exchange", "  ⇄   Біржа / Gas"),
            ("settings", "  ⚙   Мережа / ABI"),
        ):'''
new_nav = '''        for key, label in (
            ("mint", "  ✦   Новий мінт"),
            ("wallets", "  ◉   Гаманці"),
            ("scanner", "  ◈   DEX / Scanner"),
            ("exchange", "  ⇄   Біржа / Gas"),
            ("bridge", "  ⇋   Bridge / Relay"),
            ("settings", "  ⚙   Мережа / ABI"),
        ):'''
if old_nav not in t:
    raise SystemExit("nav block missing")
t = t.replace(old_nav, new_nav, 1)

# --- pages dict ---
old_pages = '''        self.pages: Dict[str, tk.Frame] = {
            "mint": self._build_mint_page(self.page_host),
            "wallets": self._build_wallets_page(self.page_host),
            "scanner": self._build_scanner_page(self.page_host),
            "exchange": self._build_exchange_page(self.page_host),
            "settings": self._build_settings_page(self.page_host),
        }'''
new_pages = '''        self.pages: Dict[str, tk.Frame] = {
            "mint": self._build_mint_page(self.page_host),
            "wallets": self._build_wallets_page(self.page_host),
            "scanner": self._build_scanner_page(self.page_host),
            "exchange": self._build_exchange_page(self.page_host),
            "bridge": self._build_bridge_page(self.page_host),
            "settings": self._build_settings_page(self.page_host),
        }'''
if old_pages not in t:
    raise SystemExit("pages dict missing")
t = t.replace(old_pages, new_pages, 1)

# --- show_page titles ---
old_titles = 'titles = {"mint": "Новий мінт", "wallets": "Гаманці", "scanner": "DEX / Scanner", "exchange": "Біржа / Gas", "settings": "Мережа / ABI"}'
new_titles = 'titles = {"mint": "Новий мінт", "wallets": "Гаманці", "scanner": "DEX / Scanner", "exchange": "Біржа / Gas", "bridge": "Bridge / Relay", "settings": "Мережа / ABI"}'
if old_titles in t:
    t = t.replace(old_titles, new_titles, 1)
else:
    # try looser
    t = t.replace(
        '"exchange": "Біржа / Gas", "settings": "Мережа / ABI"',
        '"exchange": "Біржа / Gas", "bridge": "Bridge / Relay", "settings": "Мережа / ABI"',
        1,
    )

# --- exchange network: SoftEntry -> Combobox dropdown ---
old_net = '''        row("Network code", 5)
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
        self.lbl_ex_net_hint.pack(side=tk.LEFT, padx=12)'''

new_net = '''        row("Мережа виводу", 5)
        self.var_ex_network = tk.StringVar(value="ETH")
        net_row = tk.Frame(form, bg=PANEL)
        net_row.grid(row=5, column=1, sticky="we", padx=6, pady=8)
        self.cb_ex_network = ttk.Combobox(
            net_row,
            textvariable=self.var_ex_network,
            values=list(NETWORK_HINTS.get("binance", ["ETH"])),
            state="readonly",
            width=28,
            font=(FONT, 10),
        )
        self.cb_ex_network.pack(side=tk.LEFT, ipady=4)
        SoftButton(net_row, "Auto від мінту", command=self._auto_ex_network_from_mint, kind="ghost").pack(
            side=tk.LEFT, padx=10
        )
        self.lbl_ex_net_hint = tk.Label(
            form,
            text="Обери мережу з dropdown (коди біржі). Auto = з пресету мінту.",
            bg=PANEL,
            fg=MUTED,
            font=(FONT, 8),
            anchor="w",
        )
        self.lbl_ex_net_hint.grid(row=5, column=1, sticky="e", padx=6)'''

if old_net not in t:
    # try find SoftEntry for network
    m = re.search(
        r'row\("Network code", 5\)[\s\S]*?self\.lbl_ex_net_hint\.pack\(side=tk\.LEFT, padx=12\)',
        t,
    )
    if not m:
        raise SystemExit("exchange network block not found")
    t = t[: m.start()] + new_net + t[m.end() :]
else:
    t = t.replace(old_net, new_net, 1)

# coin dropdown too for convenience
old_coin = '''        row("Coin", 4)
        self.var_ex_coin = tk.StringVar(value="ETH")
        SoftEntry(form, textvariable=self.var_ex_coin, width=16).grid(
            row=4, column=1, sticky="w", padx=6, pady=8, ipady=8
        )'''
new_coin = '''        row("Coin", 4)
        self.var_ex_coin = tk.StringVar(value="ETH")
        self.cb_ex_coin = ttk.Combobox(
            form,
            textvariable=self.var_ex_coin,
            values=["ETH", "BNB", "MATIC", "AVAX", "USDC", "USDT"],
            width=16,
            font=(FONT, 10),
        )
        self.cb_ex_coin.grid(row=4, column=1, sticky="w", padx=6, pady=8, ipady=4)'''
if old_coin in t:
    t = t.replace(old_coin, new_coin, 1)

# amount helper presets buttons after amount field
if "_ex_amount_presets" not in t:
    old_amt = '''        row("Сума / гаманець", 6)
        self.var_ex_amount = tk.StringVar(value="0.0003")
        SoftEntry(form, textvariable=self.var_ex_amount, width=16).grid(
            row=6, column=1, sticky="w", padx=6, pady=8, ipady=8
        )'''
    # unicode escaped version in file
    m = re.search(
        r'row\(".{0,40}", 6\)\n\s*self\.var_ex_amount = tk\.StringVar\(value="0\.0003"\)\n'
        r'\s*SoftEntry\(form, textvariable=self\.var_ex_amount, width=16\)\.grid\([\s\S]*?\)\n',
        t,
    )
    if m:
        new_amt = (
            m.group(0).rstrip() + "\n"
            + "        amt_presets = tk.Frame(form, bg=PANEL)\n"
            + "        amt_presets.grid(row=6, column=1, sticky=\"e\", padx=6)\n"
            + "        for _a in (\"0.0002\", \"0.0004\", \"0.001\", \"0.002\"):\n"
            + "            SoftButton(amt_presets, _a, command=lambda a=_a: self.var_ex_amount.set(a), kind=\"ghost\").pack(side=tk.LEFT, padx=2)\n"
        )
        # simpler insert after amount SoftEntry block
        insert_after = m.end()
        add = (
            "\n        _ap = tk.Frame(form, bg=PANEL)\n"
            "        _ap.grid(row=6, column=1, sticky=\"e\", padx=6)\n"
            "        for _a in (\"0.0002\", \"0.0004\", \"0.001\", \"0.002\"):\n"
            "            SoftButton(_ap, _a, command=lambda a=_a: self.var_ex_amount.set(a), kind=\"ghost\").pack(side=tk.LEFT, padx=2)\n"
        )
        t = t[:insert_after] + add + t[insert_after:]

# update _on_exchange_change for combobox values
old_on_ex = '''    def _on_exchange_change(self, _evt=None) -> None:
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
            self.lbl_ex_net_hint.configure(text=" / ".join(hints[:6]) if hints else "")'''

new_on_ex = '''    def _on_exchange_change(self, _evt=None) -> None:
        name = (self.var_ex_name.get() or "binance").strip().lower()
        hints = list(NETWORK_HINTS.get(name, []))
        if hasattr(self, "cb_ex_network") and hints:
            self.cb_ex_network.configure(values=hints)
        if hints and hasattr(self, "var_ex_network"):
            cur = self.var_ex_network.get().strip()
            if not cur or cur not in hints:
                # prefer auto from mint chain if possible
                try:
                    self._auto_ex_network_from_mint(silent=True)
                    cur = self.var_ex_network.get().strip()
                except Exception:
                    cur = ""
                if cur not in hints:
                    self.var_ex_network.set(hints[0])
        if hasattr(self, "lbl_ex_net_hint"):
            self.lbl_ex_net_hint.configure(
                text="Dropdown · " + (" / ".join(hints[:5]) if hints else "custom")
            )

    def _mint_chain_id(self) -> int:
        try:
            cid = int((self.var_chain.get() or "0").strip() or "0")
        except Exception:
            cid = 0
        if cid:
            return cid
        preset = NETWORKS.get(self.var_preset.get()) if hasattr(self, "var_preset") else None
        if preset and getattr(preset, "chain_id", 0):
            return int(preset.chain_id)
        return 0

    def _auto_ex_network_from_mint(self, silent: bool = False) -> None:
        """Map current mint chain -> exchange withdraw network code."""
        cid = self._mint_chain_id()
        ex = (self.var_ex_name.get() or "binance").strip().lower()
        if not cid:
            if not silent:
                messagebox.showinfo(
                    "Auto мережа",
                    "Спочатку обери мережу на вкладці Мережа / ABI (або preset мінту).",
                )
            return
        code = suggest_exchange_network(ex, cid)
        hints = list(NETWORK_HINTS.get(ex, []))
        if hasattr(self, "cb_ex_network") and hints:
            if code not in hints:
                hints = [code] + hints
                self.cb_ex_network.configure(values=hints)
        self.var_ex_network.set(code)
        # sensible gas defaults by chain
        if cid in (1,):
            self.var_ex_amount.set("0.001")
        elif cid in (137,):
            self.var_ex_coin.set("MATIC")
            self.var_ex_amount.set("0.5")
        elif cid in (56,):
            self.var_ex_coin.set("BNB")
            self.var_ex_amount.set("0.002")
        else:
            # L2 eth gas
            if (self.var_ex_coin.get() or "ETH").upper() == "ETH":
                self.var_ex_amount.set("0.00035")
        if hasattr(self, "lbl_ex_status"):
            self.lbl_ex_status.configure(
                text=f"Auto: chain {cid} → {ex} network '{code}' · amount {self.var_ex_amount.get()}",
                fg=GREEN,
            )
        if not silent:
            self.log(f"Exchange network auto · {ex} / {code} (chain {cid})", "ok")'''

if old_on_ex not in t:
    raise SystemExit("_on_exchange_change missing")
t = t.replace(old_on_ex, new_on_ex, 1)

# --- bridge page + handlers before _on_exchange_change or after exchange page ---
BRIDGE_PAGE = r'''
    def _build_bridge_page(self, parent: tk.Widget) -> tk.Frame:
        wrap = tk.Frame(parent, bg=BG)
        sc = ScrollFrame(wrap, bg=BG)
        sc.pack(fill=tk.BOTH, expand=True)
        wrap._scroll = sc  # type: ignore
        page = sc.inner

        head = tk.Frame(page, bg=BG)
        head.pack(fill=tk.X, padx=28, pady=(22, 10))
        tk.Label(head, text="BRIDGE", bg=BG, fg=ACCENT2, font=(FONT, 8, "bold"), anchor="w").pack(anchor="w")
        tk.Label(head, text="Relay.link bridge", bg=BG, fg=TEXT, font=(TITLE_FONT, 22, "bold"), anchor="w").pack(
            anchor="w", pady=(2, 0)
        )
        tk.Label(
            head,
            text="Брідж native ETH/газ між мережами через Relay API (relay.link/bridge). Працює з твоїми локальними ключами.",
            bg=BG,
            fg=MUTED,
            font=(FONT, 10),
            anchor="w",
            wraplength=760,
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

        labels = list_bridge_chain_labels()
        row("From chain", 0)
        self.var_br_from = tk.StringVar(value=chain_label_for_id(1))
        self.cb_br_from = ttk.Combobox(
            form, textvariable=self.var_br_from, values=labels, state="readonly", width=36, font=(FONT, 10)
        )
        self.cb_br_from.grid(row=0, column=1, sticky="w", padx=6, pady=8, ipady=4)

        row("To chain", 1)
        self.var_br_to = tk.StringVar(value=chain_label_for_id(8453))
        self.cb_br_to = ttk.Combobox(
            form, textvariable=self.var_br_to, values=labels, state="readonly", width=36, font=(FONT, 10)
        )
        self.cb_br_to.grid(row=1, column=1, sticky="w", padx=6, pady=8, ipady=4)

        row("Origin RPC", 2)
        self.var_br_rpc = tk.StringVar(value=DEFAULT_RPC.get(1, ""))
        SoftEntry(form, textvariable=self.var_br_rpc, mono=True).grid(
            row=2, column=1, sticky="we", padx=6, pady=8, ipady=8
        )

        row("Amount (native)", 3)
        amt_row = tk.Frame(form, bg=PANEL)
        amt_row.grid(row=3, column=1, sticky="w", padx=6, pady=8)
        self.var_br_amount = tk.StringVar(value="0.001")
        SoftEntry(amt_row, textvariable=self.var_br_amount, width=16).pack(side=tk.LEFT, ipady=8)
        for a in ("0.0005", "0.001", "0.002", "0.005"):
            SoftButton(amt_row, a, command=lambda x=a: self.var_br_amount.set(x), kind="ghost").pack(
                side=tk.LEFT, padx=3
            )

        row("Delay (s)", 4)
        self.var_br_delay = tk.StringVar(value="1.2")
        SoftEntry(form, textvariable=self.var_br_delay, width=10).grid(
            row=4, column=1, sticky="w", padx=6, pady=8, ipady=8
        )

        self.var_br_dry = tk.BooleanVar(value=True)
        self.var_br_stop_err = tk.BooleanVar(value=False)
        opts = tk.Frame(form, bg=PANEL)
        opts.grid(row=5, column=1, sticky="w", padx=6, pady=6)
        tk.Checkbutton(
            opts, text="Dry-run (без send)", variable=self.var_br_dry,
            bg=PANEL, fg=TEXT, selectcolor=INPUT_BG, activebackground=PANEL, font=(FONT, 9),
        ).pack(side=tk.LEFT, padx=(0, 16))
        tk.Checkbutton(
            opts, text="Stop on error", variable=self.var_br_stop_err,
            bg=PANEL, fg=TEXT, selectcolor=INPUT_BG, activebackground=PANEL, font=(FONT, 9),
        ).pack(side=tk.LEFT)

        btns = tk.Frame(form, bg=PANEL)
        btns.grid(row=6, column=1, sticky="w", padx=6, pady=14)
        SoftButton(btns, "Auto from mint", command=self._auto_bridge_from_mint, kind="ghost").pack(side=tk.LEFT, padx=4)
        SoftButton(btns, "Quote 1st wallet", command=self._bridge_quote_sample, kind="ghost").pack(side=tk.LEFT, padx=4)
        SoftButton(btns, "Open relay.link", command=self._open_relay_web, kind="ghost").pack(side=tk.LEFT, padx=4)
        SoftButton(btns, "Bridge all wallets", command=self._start_bridge, kind="accent").pack(side=tk.LEFT, padx=4)
        SoftButton(btns, "Stop", command=self._stop_bridge, kind="ghost").pack(side=tk.LEFT, padx=4)

        self.lbl_br_status = tk.Label(
            form,
            text="Обери From/To · Auto from mint підставить destination = мережа мінту. Спочатку Dry-run.",
            bg=PANEL, fg=MUTED, font=(FONT, 9), anchor="w", justify="left", wraplength=680,
        )
        self.lbl_br_status.grid(row=7, column=1, sticky="we", padx=6, pady=(4, 8))

        tip = (
            "Relay = deposit tx на origin chain → relayer доставляє на destination.\n"
            "Потрібен RPC origin мережі. Ключі лишаються локально.\n"
            "Web UI: https://relay.link/bridge"
        )
        tk.Label(form, text=tip, bg=PANEL, fg="#8b93a3", font=(FONT, 8), justify="left", anchor="w").grid(
            row=8, column=1, sticky="w", padx=6, pady=(8, 4)
        )

        self.cb_br_from.bind("<<ComboboxSelected>>", self._on_bridge_from_change)
        self._br_stop = False
        self._br_busy = False
        return wrap

    def _on_bridge_from_change(self, _e=None) -> None:
        try:
            cid = parse_chain_label(self.var_br_from.get())
            rpc = DEFAULT_RPC.get(cid, "")
            # prefer mint RPC if same chain
            mint_cid = self._mint_chain_id() if hasattr(self, "_mint_chain_id") else 0
            if mint_cid == cid and hasattr(self, "var_rpc") and self.var_rpc.get().strip():
                rpc = self.var_rpc.get().strip()
            if rpc:
                self.var_br_rpc.set(rpc)
        except Exception:
            pass

    def _auto_bridge_from_mint(self) -> None:
        cid = self._mint_chain_id() if hasattr(self, "_mint_chain_id") else 0
        if not cid:
            messagebox.showinfo("Bridge", "Спочатку обери мережу мінту (Мережа / ABI).")
            return
        # destination = mint chain; origin default eth if mint is L2 else base
        self.var_br_to.set(chain_label_for_id(cid))
        if cid == 1:
            self.var_br_from.set(chain_label_for_id(8453))
        else:
            self.var_br_from.set(chain_label_for_id(1))
        self._on_bridge_from_change()
        # gas-ish amount for L2 mint
        if cid == 1:
            self.var_br_amount.set("0.002")
        else:
            self.var_br_amount.set("0.001")
        self.lbl_br_status.configure(
            text=f"Auto: bridge → mint chain {cid} ({chain_label_for_id(cid)})",
            fg=GREEN,
        )
        self.log(f"Bridge auto · to mint chain {cid}", "ok")

    def _open_relay_web(self) -> None:
        import webbrowser
        try:
            a = parse_chain_label(self.var_br_from.get())
            b = parse_chain_label(self.var_br_to.get())
        except Exception:
            a, b = 1, 8453
        webbrowser.open(open_relay_web_url(a, b))

    def _bridge_quote_sample(self) -> None:
        if not self.wallets:
            messagebox.showwarning("Гаманці", "Спочатку додай гаманці.")
            return
        try:
            origin = parse_chain_label(self.var_br_from.get())
            dest = parse_chain_label(self.var_br_to.get())
            amount_wei = eth_to_wei(self.var_br_amount.get())
        except Exception as e:
            messagebox.showerror("Bridge", str(e))
            return
        w = self.wallets[0]
        self.lbl_br_status.configure(text="Quoting Relay…", fg=ORANGE)

        def work() -> None:
            try:
                q = get_quote(
                    user=w.address,
                    origin_chain_id=origin,
                    dest_chain_id=dest,
                    amount_wei=amount_wei,
                    recipient=w.address,
                )
                msg = q.summary
                self.log(f"Relay quote · {msg}", "ok")
                self.after(0, lambda: self.lbl_br_status.configure(text=msg, fg=GREEN))
                self.after(0, lambda: messagebox.showinfo("Relay quote", msg + "\n\nWallet: " + w.address))
            except Exception as e:
                err = str(e)
                self.log(f"Relay quote fail · {err}", "err")
                self.after(0, lambda: self.lbl_br_status.configure(text=err[:160], fg=RED))
                self.after(0, lambda: messagebox.showerror("Relay quote", err))

        threading.Thread(target=work, daemon=True).start()

    def _stop_bridge(self) -> None:
        self._br_stop = True
        self.log("Bridge stop requested…", "warn")

    def _start_bridge(self) -> None:
        if getattr(self, "_br_busy", False):
            messagebox.showinfo("Busy", "Bridge уже йде.")
            return
        if not self.wallets:
            messagebox.showwarning("Гаманці", "Спочатку додай гаманці.")
            self._show_page("wallets")
            return
        try:
            origin = parse_chain_label(self.var_br_from.get())
            dest = parse_chain_label(self.var_br_to.get())
            amount_wei = eth_to_wei(self.var_br_amount.get())
            rpc = (self.var_br_rpc.get() or "").strip() or DEFAULT_RPC.get(origin, "")
            delay = float((self.var_br_delay.get() or "1").strip() or "1")
            dry = bool(self.var_br_dry.get())
        except Exception as e:
            messagebox.showerror("Bridge", str(e))
            return
        if not rpc:
            messagebox.showwarning("RPC", "Вкажи Origin RPC.")
            return
        if origin == dest:
            messagebox.showwarning("Bridge", "From і To мають відрізнятися.")
            return
        n = len(self.wallets)
        mode = "DRY-RUN" if dry else "LIVE"
        if not messagebox.askyesno(
            "Relay bridge",
            f"Mode: {mode}\n"
            f"{chain_label_for_id(origin)} → {chain_label_for_id(dest)}\n"
            f"Amount: {self.var_br_amount.get()} native / wallet\n"
            f"Wallets: {n}\n\n"
            f"Via Relay.link API. Continue?",
        ):
            return

        self._br_busy = True
        self._br_stop = False
        self.lbl_br_status.configure(text=f"Bridge {mode}…", fg=ORANGE)
        self.log(f"=== RELAY BRIDGE {mode} · {n} wallets ===")

        def work() -> None:
            try:
                results = bridge_many(
                    self.wallets,
                    origin_chain_id=origin,
                    dest_chain_id=dest,
                    amount_wei=amount_wei,
                    origin_rpc=rpc,
                    dry_run=dry,
                    delay_seconds=delay,
                    stop_on_error=bool(self.var_br_stop_err.get()),
                    log=self.log,
                    should_stop=lambda: bool(self._br_stop),
                )
                ok = sum(1 for r in results if r.ok)
                out = Path("bridge_results.csv")
                with out.open("w", encoding="utf-8") as f:
                    f.write("address,ok,tx_hash,error,note\n")
                    for r in results:
                        err = (r.error or "").replace(",", ";")
                        note = (r.fee_note or "").replace(",", ";")
                        f.write(f"{r.wallet.address},{r.ok},{r.tx_hash or ''},{err},{note}\n")
                self.log(f"Bridge results → {out.resolve()}", "ok")
                msg = f"Done · ok={ok}/{len(results)} · {out.name}"
                self.after(0, lambda: self.lbl_br_status.configure(text=msg, fg=GREEN if ok == len(results) else ORANGE))
            except Exception as e:
                self.log(f"Bridge FATAL: {e}", "err")
                self.after(0, lambda: self.lbl_br_status.configure(text=str(e)[:160], fg=RED))
            finally:
                self._br_busy = False

        threading.Thread(target=work, daemon=True).start()

'''

if "def _build_bridge_page" not in t:
    # insert before _on_exchange_change
    if "def _on_exchange_change" not in t:
        raise SystemExit("cannot place bridge page")
    t = t.replace("    def _on_exchange_change", BRIDGE_PAGE + "    def _on_exchange_change", 1)

# hook _on_preset to also sync exchange/bridge lightly
if "_sync_funding_defaults" not in t:
    # find end of _on_preset and append call
    m = re.search(r"    def _on_preset\(self.*\) -> None:[\s\S]*?(?=\n    def )", t)
    if m:
        block = m.group(0)
        if "_sync_funding_defaults" not in block:
            # add call at end of function body before next def
            new_block = block.rstrip() + "\n        try:\n            self._sync_funding_defaults()\n        except Exception:\n            pass\n\n"
            t = t[: m.start()] + new_block + t[m.end() :]

    sync_fn = '''
    def _sync_funding_defaults(self) -> None:
        """Keep exchange/bridge defaults aligned with mint network."""
        cid = 0
        try:
            cid = int((self.var_chain.get() or "0").strip() or "0")
        except Exception:
            cid = 0
        if not cid:
            preset = NETWORKS.get(self.var_preset.get()) if hasattr(self, "var_preset") else None
            if preset and getattr(preset, "chain_id", 0):
                cid = int(preset.chain_id)
        if not cid:
            return
        # network chip
        if hasattr(self, "lbl_net_chip") and self.lbl_net_chip is not None:
            try:
                self.lbl_net_chip.configure(text=chain_label_for_id(cid).split(" (")[0])
            except Exception:
                pass
        # exchange network code
        if hasattr(self, "var_ex_network") and hasattr(self, "var_ex_name"):
            try:
                code = suggest_exchange_network(self.var_ex_name.get(), cid)
                ex = (self.var_ex_name.get() or "binance").strip().lower()
                hints = list(NETWORK_HINTS.get(ex, []))
                if hasattr(self, "cb_ex_network") and hints:
                    if code not in hints:
                        hints = [code] + hints
                        self.cb_ex_network.configure(values=hints)
                self.var_ex_network.set(code)
            except Exception:
                pass
        # bridge destination toward mint chain
        if hasattr(self, "var_br_to"):
            try:
                self.var_br_to.set(chain_label_for_id(cid))
                if cid != 1 and hasattr(self, "var_br_from"):
                    # keep from eth unless already set differently by user mid-run — only auto if empty-ish
                    pass
            except Exception:
                pass

'''
    if "def _sync_funding_defaults" not in t:
        t = t.replace("    def _on_exchange_change", sync_fn + "    def _on_exchange_change", 1)

# version bump
t = t.replace("v1.5.0", "v1.6.0")

p.write_text(t, encoding="utf-8")
try:
    ast.parse(t)
    print("GUI_OK", p.stat().st_size)
except SyntaxError as e:
    print("SYNTAX", e)
    # still write for inspection
    raise

print("bridge_page", "def _build_bridge_page" in t)
print("nav_bridge", '"bridge"' in t)
print("cb_ex_network", "cb_ex_network" in t)
print("auto_ex", "_auto_ex_network_from_mint" in t)
print("sync", "_sync_funding_defaults" in t)

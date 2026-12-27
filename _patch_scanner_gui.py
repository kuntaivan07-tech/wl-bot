# -*- coding: utf-8 -*-
"""Add DEX/Network Scanner tab into gui.py."""
from __future__ import annotations

import ast
from pathlib import Path

p = Path(r"robinhood-minter/app/gui.py")
t = p.read_text(encoding="utf-8")
nl = "\n"

# --- import ---
if "from .scanner import" not in t:
    if "from .exchange import" in t:
        t = t.replace(
            "from .exchange import NETWORK_HINTS, ExchangeConfig, test_exchange, withdraw_to_wallets" + nl,
            "from .exchange import NETWORK_HINTS, ExchangeConfig, test_exchange, withdraw_to_wallets" + nl
            + "from .scanner import EVENT_PRESETS, ActivityScanner, ScanConfig" + nl,
            1,
        )
    else:
        needle = "from .minter import MintConfig, Minter, parse_value_to_wei" + nl
        if needle not in t:
            raise SystemExit("minter import missing")
        t = t.replace(
            needle,
            "from .scanner import EVENT_PRESETS, ActivityScanner, ScanConfig" + nl + needle,
            1,
        )

# --- nav ---
if '("scanner"' not in t:
    if '("exchange"' in t:
        t = t.replace(
            '            ("exchange"',
            '            ("scanner", "  ◈   DEX / Scanner"),' + nl + '            ("exchange"',
            1,
        )
    elif '("settings"' in t:
        t = t.replace(
            '            ("settings"',
            '            ("scanner", "  ◈   DEX / Scanner"),' + nl + '            ("settings"',
            1,
        )
    else:
        raise SystemExit("nav marker missing")

# --- pages dict ---
if '"scanner": self._build_scanner_page' not in t and 'pages["scanner"]' not in t:
    if '"exchange": self._build_exchange_page(self.page_host)' in t:
        t = t.replace(
            '"exchange": self._build_exchange_page(self.page_host)',
            '"scanner": self._build_scanner_page(self.page_host),' + nl
            + '            "exchange": self._build_exchange_page(self.page_host)',
            1,
        )
    elif '"settings": self._build_settings_page(self.page_host)' in t:
        t = t.replace(
            '"settings": self._build_settings_page(self.page_host)',
            '"scanner": self._build_scanner_page(self.page_host),' + nl
            + '            "settings": self._build_settings_page(self.page_host)',
            1,
        )
    else:
        raise SystemExit("pages marker missing")

# --- titles ---
if '"scanner":' not in t.split("titles", 1)[-1][:260]:
    i = t.find("titles")
    if i != -1:
        chunk = t[i : i + 260]
        if '"scanner"' not in chunk:
            if '"exchange":' in chunk:
                t = t[:i] + chunk.replace('"exchange":', '"scanner": "DEX / Scanner", "exchange":', 1) + t[i + 260 :]
            elif '"settings":' in chunk:
                t = t[:i] + chunk.replace('"settings":', '"scanner": "DEX / Scanner", "settings":', 1) + t[i + 260 :]

SCANNER_PAGE = r'''
    def _build_scanner_page(self, parent: tk.Widget) -> tk.Frame:
        wrap = tk.Frame(parent, bg=BG)
        sc = ScrollFrame(wrap, bg=BG)
        sc.pack(fill=tk.BOTH, expand=True)
        wrap._scroll = sc  # type: ignore
        page = sc.inner

        head = tk.Frame(page, bg=BG)
        head.pack(fill=tk.X, padx=28, pady=(22, 10))
        tk.Label(head, text="SCANNER", bg=BG, fg=ACCENT2, font=(FONT, 8, "bold"), anchor="w").pack(anchor="w")
        tk.Label(head, text="DEX / Network Scanner", bg=BG, fg=TEXT, font=(FONT, 22, "bold"), anchor="w").pack(
            anchor="w", pady=(2, 0)
        )
        tk.Label(
            head,
            text="Live activity via your RPC: contract logs (Transfer/Swap/Mint) or recent network block activity.",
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
        form.pack(fill=tk.X, padx=18, pady=18)
        form.columnconfigure(1, weight=1)

        def row(label, r):
            tk.Label(form, text=label, bg=PANEL, fg="#b7bdc7", font=(FONT, 9, "bold"), anchor="w").grid(
                row=r, column=0, sticky="w", padx=6, pady=8
            )

        row("Mode", 0)
        self.var_scan_mode = tk.StringVar(value="contract")
        mode_cb = ttk.Combobox(
            form,
            textvariable=self.var_scan_mode,
            values=["contract", "network"],
            state="readonly",
            width=24,
            font=(FONT, 10),
        )
        mode_cb.grid(row=0, column=1, sticky="w", padx=6, pady=8)

        row("Contract", 1)
        self.var_scan_contract = tk.StringVar()
        SoftEntry(form, textvariable=self.var_scan_contract, mono=True).grid(
            row=1, column=1, sticky="we", padx=6, pady=8, ipady=8
        )

        row("Event filter", 2)
        self.var_scan_events = tk.StringVar(value="DEX mix (swap+mint+pair)")
        ev_cb = ttk.Combobox(
            form,
            textvariable=self.var_scan_events,
            values=list(EVENT_PRESETS.keys()),
            state="readonly",
            width=36,
            font=(FONT, 10),
        )
        ev_cb.grid(row=2, column=1, sticky="w", padx=6, pady=8)

        row("Poll sec", 3)
        self.var_scan_poll = tk.StringVar(value="3")
        SoftEntry(form, textvariable=self.var_scan_poll, width=10).grid(
            row=3, column=1, sticky="w", padx=6, pady=8, ipady=8
        )

        row("Lookback blocks", 4)
        self.var_scan_lookback = tk.StringVar(value="5")
        SoftEntry(form, textvariable=self.var_scan_lookback, width=10).grid(
            row=4, column=1, sticky="w", padx=6, pady=8, ipady=8
        )

        btns = tk.Frame(form, bg=PANEL)
        btns.grid(row=5, column=1, sticky="w", padx=6, pady=12)
        SoftButton(btns, "Start scan", command=self._start_scanner, kind="accent").pack(side=tk.LEFT, padx=4)
        SoftButton(btns, "Stop", command=self._stop_scanner, kind="ghost").pack(side=tk.LEFT, padx=4)
        SoftButton(btns, "Clear table", command=self._clear_scanner_table, kind="ghost").pack(side=tk.LEFT, padx=4)
        SoftButton(btns, "Export CSV", command=self._export_scanner_csv, kind="ghost").pack(side=tk.LEFT, padx=4)

        self.lbl_scan_status = tk.Label(
            form,
            text="Uses RPC from \u041c\u0435\u0440\u0435\u0436\u0430 / ABI. Contract mode = eth_getLogs. Network mode = recent txs in new blocks.",
            bg=PANEL,
            fg=MUTED,
            font=(FONT, 9),
            anchor="w",
            justify="left",
            wraplength=680,
        )
        self.lbl_scan_status.grid(row=6, column=1, sticky="we", padx=6, pady=(4, 8))

        table_fr = tk.Frame(card, bg=PANEL)
        table_fr.pack(fill=tk.BOTH, expand=True, padx=14, pady=(0, 14))
        cols = ("time", "block", "kind", "contract", "detail", "tx")
        self.scan_tree = ttk.Treeview(table_fr, columns=cols, show="headings", height=16)
        heads = {
            "time": "Time",
            "block": "Block",
            "kind": "Event",
            "contract": "Contract",
            "detail": "Detail",
            "tx": "Tx",
        }
        widths = {"time": 70, "block": 80, "kind": 100, "contract": 280, "detail": 220, "tx": 280}
        for c in cols:
            self.scan_tree.heading(c, text=heads[c])
            self.scan_tree.column(c, width=widths[c], anchor="w")
        sy = ttk.Scrollbar(table_fr, orient=tk.VERTICAL, command=self.scan_tree.yview)
        self.scan_tree.configure(yscrollcommand=sy.set)
        self.scan_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sy.pack(side=tk.RIGHT, fill=tk.Y)

        def _tree_wheel(e):
            self.scan_tree.yview_scroll(int(-1 * (e.delta / 120)), "units")
            return "break"

        self.scan_tree.bind("<MouseWheel>", _tree_wheel)
        self._scan_stop = False
        self._scan_busy = False
        self._scan_rows = []
        return wrap

'''

METHODS = r'''
    def _scanner_cfg_from_ui(self) -> ScanConfig:
        mode = (self.var_scan_mode.get() or "contract").strip().lower()
        preset = self.var_scan_events.get()
        topics = list(EVENT_PRESETS.get(preset, []))
        try:
            poll = float((self.var_scan_poll.get() or "3").strip() or "3")
        except Exception:
            poll = 3.0
        try:
            lookback = int((self.var_scan_lookback.get() or "5").strip() or "5")
        except Exception:
            lookback = 5
        return ScanConfig(
            rpc_url=(self.var_rpc.get() or "").strip(),
            mode=mode,
            contract=(self.var_scan_contract.get() or "").strip(),
            topics=topics,
            poll_seconds=max(0.8, poll),
            lookback_blocks=max(0, lookback),
        )

    def _on_scan_row(self, row: dict) -> None:
        # marshal to UI thread
        self.after(0, lambda r=dict(row): self._append_scan_row(r))

    def _append_scan_row(self, row: dict) -> None:
        try:
            vals = (
                row.get("time", ""),
                row.get("block", ""),
                row.get("kind", ""),
                row.get("contract", ""),
                row.get("detail", ""),
                row.get("tx", ""),
            )
            self.scan_tree.insert("", 0, values=vals)
            self._scan_rows.insert(0, row)
            # keep table light
            kids = self.scan_tree.get_children()
            if len(kids) > 400:
                for item in kids[400:]:
                    self.scan_tree.delete(item)
                self._scan_rows = self._scan_rows[:400]
            self.lbl_scan_status.configure(
                text=f"Live · rows={len(self._scan_rows)} · last {row.get('kind','')} @ block {row.get('block','')}",
                fg=GREEN,
            )
        except Exception as e:
            self.log(f"scan UI row fail · {e}", "warn")

    def _clear_scanner_table(self) -> None:
        if hasattr(self, "scan_tree"):
            for item in self.scan_tree.get_children():
                self.scan_tree.delete(item)
        self._scan_rows = []
        if hasattr(self, "lbl_scan_status"):
            self.lbl_scan_status.configure(text="Table cleared.", fg=MUTED)

    def _export_scanner_csv(self) -> None:
        rows = getattr(self, "_scan_rows", []) or []
        if not rows:
            messagebox.showinfo("Export", "No scanner rows yet.")
            return
        path = filedialog.asksaveasfilename(
            title="Export scanner CSV",
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv")],
        )
        if not path:
            return
        try:
            import csv

            with open(path, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=["time", "block", "kind", "contract", "detail", "tx"])
                w.writeheader()
                for r in rows:
                    w.writerow({k: r.get(k, "") for k in w.fieldnames})
            self.log(f"Scanner export → {path}", "ok")
            messagebox.showinfo("OK", f"Saved:\n{path}")
        except Exception as e:
            messagebox.showerror("Export", str(e))

    def _stop_scanner(self) -> None:
        self._scan_stop = True
        self.log("Scanner stop requested...", "warn")
        if hasattr(self, "lbl_scan_status"):
            self.lbl_scan_status.configure(text="Stopping...", fg=ORANGE)

    def _start_scanner(self) -> None:
        if getattr(self, "_scan_busy", False):
            messagebox.showinfo("Busy", "Scanner already running.")
            return
        try:
            cfg = self._scanner_cfg_from_ui()
        except Exception as e:
            messagebox.showerror("Scanner", str(e))
            return
        if not cfg.rpc_url:
            messagebox.showwarning("RPC", "Set RPC URL in \u041c\u0435\u0440\u0435\u0436\u0430 / ABI first.")
            return
        if cfg.mode == "contract" and not cfg.contract:
            messagebox.showwarning("Contract", "Paste contract address for contract mode.")
            return

        self._scan_stop = False
        self._scan_busy = True
        self.lbl_scan_status.configure(text=f"Starting · mode={cfg.mode} ...", fg=ORANGE)
        self.log(f"Scanner · mode={cfg.mode} · events={self.var_scan_events.get()} · rpc set")

        def work() -> None:
            try:
                scanner = ActivityScanner(
                    cfg,
                    on_row=self._on_scan_row,
                    log=self.log,
                    should_stop=lambda: bool(self._scan_stop),
                )
                scanner.run_forever()
            except Exception as e:
                err = str(e)
                self.log(f"Scanner aborted · {err}", "err")
                self.after(0, lambda: self.lbl_scan_status.configure(text=err[:140], fg=RED))
                self.after(0, lambda: messagebox.showerror("Scanner", err))
            finally:
                self._scan_busy = False
                self.after(
                    0,
                    lambda: self.lbl_scan_status.configure(
                        text="Scanner idle.",
                        fg=MUTED,
                    ),
                )

        threading.Thread(target=work, daemon=True).start()

'''

if "def _build_scanner_page" not in t:
    # insert before exchange page if present, else before settings
    if "def _build_exchange_page" in t:
        marker = "    def _build_exchange_page"
    else:
        marker = "    def _build_settings_page"
    if marker not in t:
        raise SystemExit("page builder marker missing")
    t = t.replace(marker, SCANNER_PAGE + marker, 1)

if "def _start_scanner" not in t:
    # insert methods before _test_rpc or after exchange methods / clear wallets
    if "def _test_rpc(self)" in t:
        marker = "    def _test_rpc(self)"
        t = t.replace(marker, METHODS + marker, 1)
    elif "def _start_exchange_withdraw" in t:
        # after exchange block is hard; put before _test_rpc fallback failed
        raise SystemExit("could not find insert point for scanner methods")
    else:
        raise SystemExit("_test_rpc missing")

p.write_text(t, encoding="utf-8")
ast.parse(t)
print("GUI_OK", p.stat().st_size)
print("scanner_page", "def _build_scanner_page" in t)
print("start_scanner", "def _start_scanner" in t)
print("import", "from .scanner import" in t)
print("nav", '("scanner"' in t)

# -*- coding: utf-8 -*-
from __future__ import annotations

import ast
import re
from pathlib import Path

p = Path(r"app/gui.py")
t = p.read_text(encoding="utf-8")
nl = "\n"

if "from .proxies import" not in t:
    needle = "from .minter import MintConfig, Minter, parse_value_to_wei" + nl
    if needle not in t:
        raise SystemExit("minter import missing")
    t = t.replace(
        needle,
        needle
        + "from .proxies import assign_proxies, load_proxies_from_file, parse_proxy_text, test_proxy_ip"
        + nl,
        1,
    )

if "var_use_proxy" not in t:
    m = re.search(
        r"(        switch_row\(opts, \"Stop on error\".*\n        switch_row\(opts, \"Dry-run\".*\n)",
        t,
    )
    if not m:
        raise SystemExit("opts switches not found")
    old = m.group(1)
    new = (
        old
        + "        self.var_use_proxy = tk.BooleanVar(value=False)"
        + nl
        + "        self.var_proxy_strict = tk.BooleanVar(value=True)"
        + nl
        + "        opts2 = tk.Frame(form, bg=PANEL)"
        + nl
        + '        opts2.grid(row=11, column=0, columnspan=2, sticky="we", padx=6, pady=(4, 4))'
        + nl
        + '        switch_row(opts2, "Use proxies", "Mint RPC via proxy (optional)", self.var_use_proxy)'
        + nl
        + '        switch_row(opts2, "1 wallet = 1 proxy", "Strict unique proxy per wallet", self.var_proxy_strict)'
        + nl
        + '        f = cell(12, 0, "Proxies (one per line: host:port | user:pass@host:port | socks5://...)", 2)'
        + nl
        + "        self.txt_proxies = tk.Text("
        + nl
        + '            f, height=4, bg=INPUT_BG, fg=TEXT, insertbackground=TEXT, relief="flat",'
        + nl
        + "            highlightthickness=1, highlightbackground=INPUT_BD, highlightcolor=ACCENT,"
        + nl
        + "            font=(MONO, 9), padx=8, pady=8,"
        + nl
        + "        )"
        + nl
        + "        self.txt_proxies.pack(fill=tk.X, pady=(6, 0))"
        + nl
        + "        pxbtns = tk.Frame(f, bg=PANEL)"
        + nl
        + "        pxbtns.pack(fill=tk.X, pady=(6, 0))"
        + nl
        + '        SoftButton(pxbtns, "Import proxies file", command=self._import_proxies_file, kind="ghost").pack(side=tk.LEFT, padx=(0, 6))'
        + nl
        + '        SoftButton(pxbtns, "Test first proxy", command=self._test_first_proxy, kind="ghost").pack(side=tk.LEFT, padx=6)'
        + nl
        + '        self.lbl_proxy_status = tk.Label(f, text="Proxies OFF by default. Enable only when needed (1 mint / IP).", bg=PANEL, fg=MUTED, font=(FONT, 8), anchor="w")'
        + nl
        + "        self.lbl_proxy_status.pack(fill=tk.X, pady=(4, 0))"
        + nl
    )
    t = t.replace(old, new, 1)

METHODS = r'''
    def _import_proxies_file(self) -> None:
        path = filedialog.askopenfilename(
            title="Import proxies",
            filetypes=[("Text", "*.txt"), ("All", "*.*")],
        )
        if not path:
            return
        try:
            proxies = load_proxies_from_file(path)
            self.txt_proxies.delete("1.0", tk.END)
            self.txt_proxies.insert("1.0", "\n".join(p.raw for p in proxies))
            self.lbl_proxy_status.configure(text=f"Loaded {len(proxies)} proxies from file", fg=GREEN)
            self.log(f"Proxies imported · {len(proxies)} · {path}", "ok")
        except Exception as e:
            messagebox.showerror("Proxies", str(e))

    def _test_first_proxy(self) -> None:
        proxies = parse_proxy_text(self.txt_proxies.get("1.0", tk.END))
        if not proxies:
            messagebox.showwarning("Proxies", "Proxy list is empty.")
            return
        self.lbl_proxy_status.configure(text="Testing first proxy...", fg=ORANGE)

        def work() -> None:
            ok, msg = test_proxy_ip(proxies[0])
            self.log(msg, "ok" if ok else "err")
            self.after(0, lambda: self.lbl_proxy_status.configure(text=msg[:160], fg=GREEN if ok else RED))
            if ok:
                self.after(0, lambda: messagebox.showinfo("Proxy test", msg))
            else:
                self.after(0, lambda: messagebox.showerror("Proxy test", msg))

        threading.Thread(target=work, daemon=True).start()

    def _proxy_assignment_for_mint(self):
        use = bool(self.var_use_proxy.get()) if hasattr(self, "var_use_proxy") else False
        if not use:
            return False, []
        proxies = parse_proxy_text(self.txt_proxies.get("1.0", tk.END))
        if not proxies:
            raise ValueError("Use proxies is ON but proxy list is empty.")
        strict = bool(self.var_proxy_strict.get()) if hasattr(self, "var_proxy_strict") else True
        assigned = assign_proxies(len(self.wallets), proxies, strict_one_to_one=strict)
        return True, assigned

'''

if "def _import_proxies_file" not in t:
    if "def _collect_config(self)" not in t:
        raise SystemExit("collect_config missing")
    t = t.replace("    def _collect_config(self)", METHODS + "    def _collect_config(self)", 1)

m = re.search(
    r"    def _collect_config\(self\) -> MintConfig:[\s\S]*?        return MintConfig\([\s\S]*?        \)\n",
    t,
)
if not m:
    raise SystemExit("collect_config block not found")

new_collect = '''    def _collect_config(self) -> MintConfig:
        args_raw = self.txt_args.get("1.0", tk.END).strip()
        arg_template = [line.strip() for line in args_raw.splitlines() if line.strip()]
        w3 = Web3()
        use_px, assigned = self._proxy_assignment_for_mint()
        return MintConfig(
            rpc_url=self.var_rpc.get().strip(),
            chain_id=int(self.var_chain.get().strip() or "0"),
            contract_address=self.var_contract.get().strip(),
            abi_json=self.txt_abi.get("1.0", tk.END),
            function_name=self.var_fn.get().strip(),
            arg_template=arg_template,
            quantity=int(self.var_qty.get().strip() or "1"),
            value_wei=parse_value_to_wei(w3, self.var_value.get()),
            gas_limit=int(self.var_gas.get().strip() or "0"),
            max_fee_gwei=float(self.var_max_fee.get().strip() or "0"),
            max_priority_gwei=float(self.var_prio.get().strip() or "0"),
            gas_price_gwei=float(self.var_gas_price.get().strip() or "0"),
            delay_seconds=float(self.var_delay.get().strip() or "0"),
            max_workers=int(self.var_workers.get().strip() or "1"),
            stop_on_error=bool(self.var_stop_err.get()),
            dry_run=bool(self.var_dry.get()),
            use_proxies=use_px,
            proxies=list(assigned),
        )
'''
t = t[: m.start()] + new_collect + t[m.end() :]

# confirm dialog
pat_ask = re.compile(
    r'f"Режим: \{mode\}\\nГаманців: \{n\}\\nКонтракт: \{cfg\.contract_address\}\\n"\s*\n\s*'
    r'f"Function: \{cfg\.function_name\}\\nValue wei: \{cfg\.value_wei\}\\n\\nПочинаємо\?",',
)
m2 = pat_ask.search(t)
if m2:
    t = (
        t[: m2.start()]
        + 'f"Режим: {mode}\\nГаманців: {n}\\nКонтракт: {cfg.contract_address}\\n"\n'
        + '            f"Function: {cfg.function_name}\\nValue wei: {cfg.value_wei}\\n"\n'
        + '            f"Proxies: {\'ON\' if cfg.use_proxies else \'OFF\'}\\n\\nПочинаємо?",'
        + t[m2.end() :]
    )

# results csv
if 'f.write("address,ok,tx_hash,error\n")' in t:
    t = t.replace(
        'f.write("address,ok,tx_hash,error\n")',
        'f.write("address,ok,tx_hash,proxy,error\n")',
        1,
    )

old_row = 'f.write(f"{r.wallet.address},{r.ok},{r.tx_hash or \'\'},{err}\n")'
new_row = 'f.write(f"{r.wallet.address},{r.ok},{r.tx_hash or \'\'},{getattr(r, \'proxy_label\', \'direct\')},{err}\n")'
if old_row in t and "proxy_label" not in t.split("mint_results.csv", 1)[-1][:800]:
    t = t.replace(old_row, new_row, 1)

p.write_text(t, encoding="utf-8")
ast.parse(t)
print("GUI_OK", p.stat().st_size)
print("use_proxy", "var_use_proxy" in t)
print("collect", "use_proxies=use_px" in t)
print("import", "from .proxies import" in t)
print("import_file_fn", "def _import_proxies_file" in t)

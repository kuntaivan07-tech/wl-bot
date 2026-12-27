# -*- coding: utf-8 -*-
"""Fonts + NFT columns + Webshare labels + balance/NFT refresh."""
from __future__ import annotations

import ast
import re
from pathlib import Path

p = Path(r"app/gui.py")
t = p.read_text(encoding="utf-8")

# --- fonts ---
t = t.replace('FONT = "Segoe UI"', 'FONT = "Bahnschrift"', 1)
t = t.replace('MONO = "Consolas"', 'MONO = "Cascadia Mono"', 1)

# fallback picker near top after MONO if not present
if "def _pick_font" not in t:
    insert_after = 'MONO = "Cascadia Mono"\n'
    picker = '''MONO = "Cascadia Mono"

def _pick_font(preferred: list[str], fallback: str) -> str:
    """Pick first installed Tk font from preferred list."""
    try:
        import tkinter as _tk

        r = _tk.Tk()
        r.withdraw()
        families = set(r.tk.call("font", "families"))
        r.destroy()
        for name in preferred:
            if name in families:
                return name
    except Exception:
        pass
    return fallback


FONT = _pick_font(
    ["Bahnschrift", "Segoe UI Variable Display", "Segoe UI Variable Text", "Segoe UI", "Calibri"],
    "Segoe UI",
)
MONO = _pick_font(
    ["Cascadia Mono", "Cascadia Code", "Consolas", "Lucida Console"],
    "Consolas",
)
TITLE_FONT = _pick_font(
    ["Bahnschrift", "Segoe UI Variable Display", "Segoe UI", "Calibri"],
    FONT,
)
'''
    # avoid double FONT assignment mess — replace FONT+MONO block
    t = re.sub(
        r'FONT = "Bahnschrift"\nMONO = "Cascadia Mono"\n',
        picker,
        t,
        count=1,
    )

# use TITLE_FONT for big headings if defined
if "TITLE_FONT" in t:
    t = t.replace('font=(FONT, 22, "bold")', 'font=(TITLE_FONT, 22, "bold")')
    t = t.replace('font=(FONT, 14, "bold")', 'font=(TITLE_FONT, 14, "bold")')

# --- import nft ---
if "from .nft import" not in t:
    t = t.replace(
        "from .opensea import enrich_opensea\n",
        "from .opensea import enrich_opensea\nfrom .nft import NftScanResult, format_nft_summary, scan_many\n",
        1,
    )

# --- init nfts dict ---
if "self.nfts" not in t:
    t = t.replace(
        "self.balances: Dict[str, str] = {}\n",
        "self.balances: Dict[str, str] = {}\n        self.nfts: Dict[str, NftScanResult] = {}\n",
        1,
    )

# --- Webshare labels ---
t = t.replace(
    'f = cell(12, 0, "Proxies (one per line: host:port | user:pass@host:port | socks5://...)", 2)',
    'f = cell(12, 0, "Webshare proxies (host:port:user:pass — one per line)", 2)',
)
t = t.replace(
    'self.lbl_proxy_status = tk.Label(f, text="Proxies OFF by default. Enable only when needed (1 mint / IP).", bg=PANEL, fg=MUTED, font=(FONT, 8), anchor="w")',
    'self.lbl_proxy_status = tk.Label(f, text="Webshare: host:port:user:pass  ·  OFF by default  ·  optional for 1 mint/IP", bg=PANEL, fg=MUTED, font=(FONT, 8), anchor="w")',
)
t = t.replace(
    'switch_row(opts2, "Use proxies", "Mint RPC via proxy (optional)", self.var_use_proxy)',
    'switch_row(opts2, "Use proxies", "Webshare HTTP proxies (optional)", self.var_use_proxy)',
)

# --- wallets page table columns ---
old_table = '''        cols = ("#", "address", "balance")
        self.tree = ttk.Treeview(table_fr, columns=cols, show="headings", height=18)
        self.tree.heading("#", text="#")
        self.tree.heading("address", text="Address")
        self.tree.heading("balance", text="Balance")
        self.tree.column("#", width=56, anchor="center")
        self.tree.column("address", width=560, anchor="w")
        self.tree.column("balance", width=180, anchor="e")'''

new_table = '''        cols = ("#", "address", "balance", "nfts", "links")
        self.tree = ttk.Treeview(table_fr, columns=cols, show="headings", height=18)
        self.tree.heading("#", text="#")
        self.tree.heading("address", text="Address")
        self.tree.heading("balance", text="Coins")
        self.tree.heading("nfts", text="NFTs")
        self.tree.heading("links", text="NFT links")
        self.tree.column("#", width=48, anchor="center")
        self.tree.column("address", width=360, anchor="w")
        self.tree.column("balance", width=140, anchor="e")
        self.tree.column("nfts", width=70, anchor="center")
        self.tree.column("links", width=280, anchor="w")
        self.tree.bind("<Double-1>", self._on_wallet_row_open)'''

if old_table in t:
    t = t.replace(old_table, new_table, 1)
elif '"nfts"' not in t.split("def _build_wallets_page")[1][:1200]:
    raise SystemExit("wallet table block not found")

# button text
t = t.replace(
    'SoftButton(btns, "↻  Баланси", command=self._refresh_balances, kind="accent")',
    'SoftButton(btns, "↻  Coins + NFT", command=self._refresh_balances, kind="accent")',
    1,
)
t = t.replace(
    'head, text="Імпорт / генерація ключів, native balance по RPC, експорт.",',
    'head, text="Імпорт / генерація · coins по RPC · NFT scan + OpenSea/explorer лінки.",',
    1,
)

# --- _refresh_wallet_table ---
m = re.search(r"    def _refresh_wallet_table\(self\)[\s\S]*?(?=\n    def )", t)
if not m:
    raise SystemExit("no _refresh_wallet_table")
new_rwt = '''    def _refresh_wallet_table(self) -> None:
        for i in self.tree.get_children():
            self.tree.delete(i)
        for idx, w in enumerate(self.wallets, start=1):
            bal = self.balances.get(w.address.lower(), "—")
            nft = self.nfts.get(w.address.lower())
            if nft is None:
                nft_s, link_s = "—", "—"
            else:
                nft_s = nft.short_label()
                if nft.items:
                    link_s = nft.items[0].url
                    if nft.count > 1:
                        link_s = f"{nft.count} · {nft.portfolio_url}"
                else:
                    link_s = nft.portfolio_url or nft.explorer_url or "—"
            self.tree.insert(
                "",
                tk.END,
                iid=w.address.lower(),
                values=(idx, w.address, bal, nft_s, link_s),
            )
        total_nft = sum(n.count for n in self.nfts.values()) if self.nfts else 0
        self.lbl_wallet_stats.configure(
            text=f"Гаманців: {len(self.wallets)}   ·   NFT total: {total_nft}   ·   double-click row → links"
        )
        self._wallet_chip.set(f"{len(self.wallets)} wallets")
        self._update_summary()

'''
t = t[: m.start()] + new_rwt + t[m.end() :]

# --- replace _refresh_balances with coins+nft ---
m = re.search(r"    def _refresh_balances\(self\)[\s\S]*?(?=\n    def _import_file)", t)
if not m:
    raise SystemExit("no _refresh_balances")
new_bal = '''    def _refresh_balances(self) -> None:
        if self._balance_busy:
            return
        if not self.wallets:
            messagebox.showinfo("Гаманці", "Спочатку завантаж або згенеруй гаманці.")
            return
        rpc = self.var_rpc.get().strip()
        if not rpc:
            messagebox.showwarning("RPC", "Вкажи RPC URL на вкладці Мережа / ABI.")
            self._show_page("settings")
            return
        self._balance_busy = True
        self._status.set("Читаю coins + NFT…")
        self.log(f"Balance+NFT check · {len(self.wallets)} wallets · {rpc}")

        chain_id = 0
        try:
            chain_id = int(self.var_chain.get().strip() or "0")
        except Exception:
            chain_id = 0
        os_key = ""
        if hasattr(self, "var_opensea_key"):
            os_key = (self.var_opensea_key.get() or "").strip()

        def work() -> None:
            results: Dict[str, str] = {}
            nft_map: Dict[str, NftScanResult] = {}
            try:
                w3 = Web3(Web3.HTTPProvider(rpc, request_kwargs={"timeout": 30}))
                try:
                    from web3.middleware import ExtraDataToPOAMiddleware

                    w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
                except Exception:
                    pass
                if not w3.is_connected():
                    raise ConnectionError("RPC not connected")
                if not chain_id:
                    try:
                        chain_id_live = int(w3.eth.chain_id)
                    except Exception:
                        chain_id_live = 0
                else:
                    chain_id_live = chain_id
                symbol = "ETH"
                preset = NETWORKS.get(self.var_preset.get())
                if preset and getattr(preset, "native_symbol", None):
                    symbol = preset.native_symbol

                def one(w: Wallet):
                    try:
                        wei = w3.eth.get_balance(Web3.to_checksum_address(w.address))
                        eth = float(w3.from_wei(wei, "ether"))
                        return w.address.lower(), f"{eth:.6f} {symbol}"
                    except Exception as e:
                        return w.address.lower(), f"err: {e}"

                with ThreadPoolExecutor(max_workers=12) as pool:
                    futs = [pool.submit(one, w) for w in self.wallets]
                    for fut in as_completed(futs):
                        addr, bal = fut.result()
                        results[addr] = bal

                # NFT scan (network APIs — may rate-limit on large lists)
                try:
                    addrs = [w.address for w in self.wallets]
                    # cap parallel manual loop inside scan_many (sequential safer for free APIs)
                    nft_map = scan_many(
                        addrs,
                        chain_id_live,
                        opensea_api_key=os_key,
                        limit_per_wallet=20,
                    )
                    found = sum(1 for r in nft_map.values() if r.count > 0)
                    self.log(
                        f"NFT scan · chain={chain_id_live} · wallets_with_nft={found}/{len(addrs)}",
                        "ok" if found else "warn",
                    )
                except Exception as e:
                    self.log(f"NFT scan partial fail: {e}", "warn")

                def done() -> None:
                    self.balances = results
                    if nft_map:
                        self.nfts = nft_map
                    self._refresh_wallet_table()
                    self._balance_busy = False
                    self._status.set("Coins + NFT оновлено.")
                    self.log(f"Coins оновлено · {len(results)} адрес", "ok")

                self.after(0, done)
            except Exception as e:

                def fail() -> None:
                    self._balance_busy = False
                    self._status.set("Помилка балансів.")
                    self.log(f"Balance FAIL: {e}", "err")
                    messagebox.showerror("Баланси", str(e))

                self.after(0, fail)

        threading.Thread(target=work, daemon=True).start()

    def _on_wallet_row_open(self, _event=None) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        key = sel[0]
        nft = self.nfts.get(key)
        # find wallet address display
        addr = key
        for w in self.wallets:
            if w.address.lower() == key:
                addr = w.address
                break
        if nft is None:
            # still offer generic links using current chain
            try:
                cid = int(self.var_chain.get().strip() or "0")
            except Exception:
                cid = 0
            from .nft import chain_links

            port, exp = chain_links(addr, cid)
            body = f"Address: {addr}\n\nOpenSea: {port}\nExplorer: {exp}\n\nНатисни Coins+NFT щоб просканувати холдинги."
        else:
            body = format_nft_summary(nft)
        self._show_nft_dialog(addr, body, nft)

    def _show_nft_dialog(self, address: str, body: str, nft: NftScanResult | None) -> None:
        win = tk.Toplevel(self)
        win.title(f"NFTs · {address[:10]}…")
        win.geometry("720x520")
        win.configure(bg=BG)
        tk.Label(
            win,
            text="NFT holdings + links",
            bg=BG,
            fg=TEXT,
            font=(TITLE_FONT if "TITLE_FONT" in globals() else FONT, 14, "bold"),
        ).pack(anchor="w", padx=18, pady=(16, 6))
        txt = tk.Text(
            win,
            bg=INPUT_BG,
            fg=TEXT,
            insertbackground=TEXT,
            font=(MONO, 10),
            relief="flat",
            wrap="word",
        )
        txt.pack(fill=tk.BOTH, expand=True, padx=18, pady=8)
        txt.insert("1.0", body)
        txt.configure(state="disabled")

        bar = tk.Frame(win, bg=BG)
        bar.pack(fill=tk.X, padx=18, pady=(4, 16))

        def _open(url: str) -> None:
            if not url:
                return
            import webbrowser

            webbrowser.open(url)

        if nft is not None:
            SoftButton(bar, "OpenSea portfolio", command=lambda: _open(nft.portfolio_url), kind="accent").pack(
                side=tk.LEFT, padx=(0, 8)
            )
            SoftButton(bar, "Explorer NFTs", command=lambda: _open(nft.explorer_url), kind="ghost").pack(
                side=tk.LEFT, padx=4
            )
            if nft.items:
                SoftButton(
                    bar,
                    "First NFT",
                    command=lambda: _open(nft.items[0].url),
                    kind="ghost",
                ).pack(side=tk.LEFT, padx=4)
        SoftButton(bar, "Close", command=win.destroy, kind="ghost").pack(side=tk.RIGHT)

'''
t = t[: m.start()] + new_bal + t[m.end() :]

# clear nfts on set wallets
t = t.replace(
    "        self.wallets = wallets\n        self.balances = {}\n        self._refresh_wallet_table()",
    "        self.wallets = wallets\n        self.balances = {}\n        self.nfts = {}\n        self._refresh_wallet_table()",
    1,
)

# version bump
t = t.replace("v1.4.0", "v1.5.0")

p.write_text(t, encoding="utf-8")
try:
    ast.parse(t)
    print("GUI_OK", p.stat().st_size)
except SyntaxError as e:
    print("SYNTAX_ERR", e)
    raise
print("FONT", "Bahnschrift" in t or "_pick_font" in t)
print("NFT_COLS", '"nfts"' in t)
print("scan_many", "scan_many" in t)
print("webshare", "Webshare" in t)

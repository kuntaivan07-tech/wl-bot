# -*- coding: utf-8 -*-
"""Wire Twitter Account Manager into Si4enn Soft GUI."""
from pathlib import Path
import ast

root = Path(__file__).resolve().parent
gp = root / "app" / "gui.py"
gt = gp.read_text(encoding="utf-8")

# ---- import ----
if "from .twitter_manager import" not in gt:
    anchor = "from .whitelist import WhitelistConfig, register_many\n"
    if anchor not in gt:
        raise SystemExit("whitelist import missing")
    inject = (
        "from .twitter_manager import (\n"
        "    TwAccount,\n"
        "    TwAccountStore,\n"
        "    TwMission,\n"
        "    export_results_csv,\n"
        "    run_mission_many,\n"
        "    TwClient,\n"
        ")\n"
    )
    gt = gt.replace(anchor, anchor + inject, 1)
    print("import ok")
else:
    print("import already")

# ---- init store ----
if "self.tw_store" not in gt:
    gt = gt.replace(
        "self.task_store = TaskStore()\n",
        "self.task_store = TaskStore()\n"
        "        self.tw_store = TwAccountStore()\n"
        "        self._tw_busy = False\n"
        "        self._tw_stop = False\n",
        1,
    )
    print("init ok")

# ---- nav ----
old_nav = '''        for key, label in (
            ("mint", "  New Mint"),
            ("sniper", "  Sniper / Tasks"),
            ("wallets", "  Wallets / Vault"),
            ("whitelist", "  Whitelist"),
            ("scanner", "  DEX / Scanner"),
            ("exchange", "  Exchange / Gas"),
            ("bridge", "  Bridge / Relay"),
            ("history", "  Results"),
            ("settings", "  Network / RPC"),
        ):'''
new_nav = '''        for key, label in (
            ("mint", "  New Mint"),
            ("sniper", "  Sniper / Tasks"),
            ("wallets", "  Wallets / Vault"),
            ("twitter", "  Twitter / X"),
            ("whitelist", "  Whitelist"),
            ("scanner", "  DEX / Scanner"),
            ("exchange", "  Exchange / Gas"),
            ("bridge", "  Bridge / Relay"),
            ("history", "  Results"),
            ("settings", "  Network / RPC"),
        ):'''
if old_nav in gt:
    gt = gt.replace(old_nav, new_nav, 1)
    print("nav ok")
elif '"twitter"' in gt[gt.find("for key, label") : gt.find("for key, label") + 600]:
    print("nav already")
else:
    raise SystemExit("nav not found")

# ---- pages ----
old_pages = '''        self.pages: Dict[str, tk.Frame] = {
            "mint": self._build_mint_page(self.page_host),
            "sniper": self._build_sniper_page(self.page_host),
            "wallets": self._build_wallets_page(self.page_host),
            "whitelist": self._build_whitelist_page(self.page_host),
            "scanner": self._build_scanner_page(self.page_host),
            "exchange": self._build_exchange_page(self.page_host),
            "bridge": self._build_bridge_page(self.page_host),
            "history": self._build_history_page(self.page_host),
            "settings": self._build_settings_page(self.page_host),
        }'''
new_pages = '''        self.pages: Dict[str, tk.Frame] = {
            "mint": self._build_mint_page(self.page_host),
            "sniper": self._build_sniper_page(self.page_host),
            "wallets": self._build_wallets_page(self.page_host),
            "twitter": self._build_twitter_page(self.page_host),
            "whitelist": self._build_whitelist_page(self.page_host),
            "scanner": self._build_scanner_page(self.page_host),
            "exchange": self._build_exchange_page(self.page_host),
            "bridge": self._build_bridge_page(self.page_host),
            "history": self._build_history_page(self.page_host),
            "settings": self._build_settings_page(self.page_host),
        }'''
if old_pages in gt:
    gt = gt.replace(old_pages, new_pages, 1)
    print("pages ok")
elif '"twitter": self._build_twitter_page' in gt:
    print("pages already")
else:
    # try partial
    if '"whitelist": self._build_whitelist_page' in gt and '"twitter"' not in gt[gt.find("self.pages") : gt.find("self.pages") + 800]:
        gt = gt.replace(
            '"wallets": self._build_wallets_page(self.page_host),\n            "whitelist":',
            '"wallets": self._build_wallets_page(self.page_host),\n            "twitter": self._build_twitter_page(self.page_host),\n            "whitelist":',
            1,
        )
        print("pages loose")
    else:
        raise SystemExit("pages not found")

# ---- titles ----
if '"twitter": "Twitter / X"' not in gt:
    gt = gt.replace(
        '"wallets": "Гаманці / Vault", "whitelist"',
        '"wallets": "Гаманці / Vault", "twitter": "Twitter / X", "whitelist"',
        1,
    )
    # also english crumbs if any
    gt = gt.replace(
        '"wallets": "Wallets / Vault", "whitelist"',
        '"wallets": "Wallets / Vault", "twitter": "Twitter / X", "whitelist"',
        1,
    )
    print("titles ok")

# ---- methods block ----
TW_METHODS = r'''
    def _build_twitter_page(self, parent: tk.Widget) -> tk.Frame:
        wrap = tk.Frame(parent, bg=BG)
        sc = ScrollFrame(wrap, bg=BG)
        sc.pack(fill=tk.BOTH, expand=True)
        wrap._scroll = sc  # type: ignore
        page = sc.inner

        head = tk.Frame(page, bg=BG)
        head.pack(fill=tk.X, padx=28, pady=(22, 10))
        tk.Label(head, text="TWITTER / X", bg=BG, fg=ACCENT2, font=(FONT, 8, "bold"), anchor="w").pack(anchor="w")
        tk.Label(head, text="Account Manager", bg=BG, fg=TEXT, font=(TITLE_FONT, 22), anchor="w").pack(anchor="w", pady=(2, 0))
        tk.Label(
            head,
            text="Follow · Like · Comment · Quote  ·  delay + proxy per account  ·  WL missions (Join The Crew style)",
            bg=BG, fg=MUTED, font=(FONT, 10), anchor="w", wraplength=780, justify="left",
        ).pack(anchor="w", pady=(4, 0))

        # --- accounts card ---
        card_o, card = self._card(page)
        card_o.pack(fill=tk.BOTH, expand=True, padx=28, pady=(8, 12))
        box = tk.Frame(card, bg=PANEL)
        box.pack(fill=tk.BOTH, expand=True, padx=16, pady=16)

        tk.Label(box, text="ACCOUNTS", bg=PANEL, fg=MUTED, font=(FONT, 8, "bold"), anchor="w").pack(fill=tk.X)
        tk.Label(
            box,
            text="Import: username:auth_token:ct0   or   username:auth_token:ct0:host:port:user:pass",
            bg=PANEL, fg=MUTED, font=(FONT, 8), anchor="w",
        ).pack(fill=tk.X, pady=(2, 6))

        self.txt_tw_import = tk.Text(
            box, height=4, bg=INPUT_BG, fg=TEXT, insertbackground=TEXT, relief="flat",
            highlightthickness=1, highlightbackground=INPUT_BD, font=(MONO, 9), padx=8, pady=8,
        )
        self.txt_tw_import.pack(fill=tk.X, pady=(0, 8))

        row = tk.Frame(box, bg=PANEL)
        row.pack(fill=tk.X, pady=(0, 8))
        SoftButton(row, "Import lines", command=self._tw_import_lines, kind="accent").pack(side=tk.LEFT, padx=(0, 6))
        SoftButton(row, "Verify all", command=self._tw_verify_all, kind="ghost").pack(side=tk.LEFT, padx=4)
        SoftButton(row, "Delete selected", command=self._tw_delete_selected, kind="ghost").pack(side=tk.LEFT, padx=4)
        SoftButton(row, "Refresh", command=self._tw_refresh_table, kind="ghost").pack(side=tk.LEFT, padx=4)

        cols = ("user", "proxy", "status", "id")
        self.tw_tree = ttk.Treeview(box, columns=cols, show="headings", height=8)
        for c, w, t in (
            ("user", 140, "@user"),
            ("proxy", 220, "proxy"),
            ("status", 200, "status"),
            ("id", 90, "id"),
        ):
            self.tw_tree.heading(c, text=t)
            self.tw_tree.column(c, width=w, anchor="w")
        self.tw_tree.pack(fill=tk.BOTH, expand=True)

        # --- mission card ---
        m_o, m_c = self._card(page)
        m_o.pack(fill=tk.BOTH, expand=True, padx=28, pady=(4, 24))
        form = tk.Frame(m_c, bg=PANEL)
        form.pack(fill=tk.BOTH, expand=True, padx=16, pady=16)
        form.columnconfigure(1, weight=1)

        tk.Label(form, text="WL MISSION (Follow / Like / Comment / Quote)", bg=PANEL, fg=MUTED, font=(FONT, 8, "bold"), anchor="w").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 10)
        )

        def rowl(r, label):
            tk.Label(form, text=label, bg=PANEL, fg="#b7bdc7", font=(FONT, 9, "bold"), anchor="w").grid(
                row=r, column=0, sticky="w", padx=4, pady=6
            )

        rowl(1, "Target @user (Follow)")
        self.var_tw_target = tk.StringVar()
        SoftEntry(form, textvariable=self.var_tw_target, mono=True).grid(row=1, column=1, sticky="we", padx=4, pady=6, ipady=7)

        rowl(2, "Like tweet URL")
        self.var_tw_like = tk.StringVar()
        SoftEntry(form, textvariable=self.var_tw_like, mono=True).grid(row=2, column=1, sticky="we", padx=4, pady=6, ipady=7)

        rowl(3, "Comment tweet URL")
        self.var_tw_comment_url = tk.StringVar()
        SoftEntry(form, textvariable=self.var_tw_comment_url, mono=True).grid(row=3, column=1, sticky="we", padx=4, pady=6, ipady=7)

        rowl(4, "Comment text")
        self.var_tw_comment_text = tk.StringVar(value="GM")
        SoftEntry(form, textvariable=self.var_tw_comment_text).grid(row=4, column=1, sticky="we", padx=4, pady=6, ipady=7)

        rowl(5, "Tag influencers")
        self.var_tw_tags = tk.StringVar(value="@influencer1 @influencer2 @influencer3")
        SoftEntry(form, textvariable=self.var_tw_tags, mono=True).grid(row=5, column=1, sticky="we", padx=4, pady=6, ipady=7)

        rowl(6, "Quote tweet URL")
        self.var_tw_quote_url = tk.StringVar()
        SoftEntry(form, textvariable=self.var_tw_quote_url, mono=True).grid(row=6, column=1, sticky="we", padx=4, pady=6, ipady=7)

        rowl(7, "Quote text")
        self.var_tw_quote_text = tk.StringVar(value="LFG")
        SoftEntry(form, textvariable=self.var_tw_quote_text).grid(row=7, column=1, sticky="we", padx=4, pady=6, ipady=7)

        opts = tk.Frame(form, bg=PANEL)
        opts.grid(row=8, column=1, sticky="w", padx=4, pady=8)
        self.var_tw_do_follow = tk.BooleanVar(value=True)
        self.var_tw_do_like = tk.BooleanVar(value=True)
        self.var_tw_do_comment = tk.BooleanVar(value=True)
        self.var_tw_do_quote = tk.BooleanVar(value=False)
        self.var_tw_stop_err = tk.BooleanVar(value=False)
        for txt, var in (
            ("Follow", self.var_tw_do_follow),
            ("Like", self.var_tw_do_like),
            ("Comment", self.var_tw_do_comment),
            ("Quote", self.var_tw_do_quote),
            ("Stop on error", self.var_tw_stop_err),
        ):
            tk.Checkbutton(
                opts, text=txt, variable=var, bg=PANEL, fg=TEXT, selectcolor=INPUT_BG, font=(FONT, 9)
            ).pack(side=tk.LEFT, padx=(0, 12))

        rowl(9, "Delay min/max sec")
        drow = tk.Frame(form, bg=PANEL)
        drow.grid(row=9, column=1, sticky="w", padx=4, pady=6)
        self.var_tw_dmin = tk.StringVar(value="3")
        self.var_tw_dmax = tk.StringVar(value="8")
        self.var_tw_workers = tk.StringVar(value="1")
        SoftEntry(drow, textvariable=self.var_tw_dmin, width=8).pack(side=tk.LEFT, ipady=7)
        tk.Label(drow, text=" — ", bg=PANEL, fg=MUTED).pack(side=tk.LEFT)
        SoftEntry(drow, textvariable=self.var_tw_dmax, width=8).pack(side=tk.LEFT, ipady=7)
        tk.Label(drow, text="   workers ", bg=PANEL, fg=MUTED).pack(side=tk.LEFT)
        SoftEntry(drow, textvariable=self.var_tw_workers, width=6).pack(side=tk.LEFT, ipady=7)

        btns = tk.Frame(form, bg=PANEL)
        btns.grid(row=10, column=1, sticky="w", padx=4, pady=14)
        SoftButton(btns, "RUN mission", command=self._tw_run_mission, kind="accent").pack(side=tk.LEFT, padx=(0, 8))
        SoftButton(btns, "STOP", command=self._tw_stop_run, kind="danger").pack(side=tk.LEFT, padx=4)
        SoftButton(btns, "Single: Follow", command=lambda: self._tw_single("follow"), kind="ghost").pack(side=tk.LEFT, padx=4)
        SoftButton(btns, "Single: Like", command=lambda: self._tw_single("like"), kind="ghost").pack(side=tk.LEFT, padx=4)
        SoftButton(btns, "Single: Comment", command=lambda: self._tw_single("comment"), kind="ghost").pack(side=tk.LEFT, padx=4)

        self.lbl_tw_status = tk.Label(
            form,
            text="Import accounts with auth_token + ct0 (from browser cookies). Proxy optional per line.",
            bg=PANEL, fg=MUTED, font=(FONT, 9), anchor="w", wraplength=700, justify="left",
        )
        self.lbl_tw_status.grid(row=11, column=1, sticky="we", padx=4, pady=4)

        self._tw_refresh_table()
        return wrap

    def _tw_refresh_table(self) -> None:
        if not hasattr(self, "tw_tree"):
            return
        for i in self.tw_tree.get_children():
            self.tw_tree.delete(i)
        for a in self.tw_store.accounts:
            self.tw_tree.insert(
                "",
                tk.END,
                iid=a.id,
                values=(
                    "@" + (a.handle or "?"),
                    (a.proxy or "direct")[:40],
                    (a.last_status or "—") + ((" · " + a.last_error[:40]) if a.last_error else ""),
                    a.id,
                ),
            )
        n = len(self.tw_store.accounts)
        en = len(self.tw_store.enabled_accounts())
        if hasattr(self, "lbl_tw_status"):
            self.lbl_tw_status.configure(text=f"Accounts: {n} · ready: {en} · store: data/twitter_accounts.json")

    def _tw_import_lines(self) -> None:
        text = self.txt_tw_import.get("1.0", tk.END)
        try:
            n = self.tw_store.import_lines(text)
            self._tw_refresh_table()
            self.log(f"Twitter import · {n} accounts", "ok")
            self.lbl_tw_status.configure(text=f"Imported {n} · total {len(self.tw_store.accounts)}", fg=GREEN)
        except Exception as e:
            messagebox.showerror("Twitter", str(e))

    def _tw_delete_selected(self) -> None:
        sel = self.tw_tree.selection()
        if not sel:
            return
        if not messagebox.askyesno("Delete", f"Delete {len(sel)} account(s)?"):
            return
        for iid in sel:
            self.tw_store.delete(iid)
        self._tw_refresh_table()
        self.log(f"Twitter deleted · {len(sel)}", "warn")

    def _tw_verify_all(self) -> None:
        accs = list(self.tw_store.accounts)
        if not accs:
            messagebox.showinfo("Twitter", "No accounts")
            return

        def work() -> None:
            ok_n = 0
            for a in accs:
                if self._tw_stop:
                    break
                c = TwClient(a)
                r = c.verify()
                a.last_status = "ok" if r.ok else "err"
                a.last_error = "" if r.ok else r.detail[:120]
                if r.ok:
                    a.username = r.username or a.username
                    ok_n += 1
                self.tw_store.upsert(a)
                self.log(f"[@{a.handle}] verify {'OK' if r.ok else 'FAIL'}: {r.detail}", "ok" if r.ok else "err")
            self.tw_store.save()
            self.after(0, self._tw_refresh_table)
            self.after(0, lambda: self.lbl_tw_status.configure(text=f"Verified OK {ok_n}/{len(accs)}", fg=GREEN if ok_n else ORANGE))

        self._tw_stop = False
        threading.Thread(target=work, daemon=True).start()

    def _tw_mission_from_form(self) -> TwMission:
        return TwMission(
            target_user=(self.var_tw_target.get() or "").strip(),
            like_tweet_url=(self.var_tw_like.get() or "").strip(),
            quote_tweet_url=(self.var_tw_quote_url.get() or "").strip(),
            quote_text=(self.var_tw_quote_text.get() or "LFG").strip(),
            comment_tweet_url=(self.var_tw_comment_url.get() or "").strip(),
            comment_text=(self.var_tw_comment_text.get() or "").strip(),
            tag_influencers=(self.var_tw_tags.get() or "").strip(),
            follow=bool(self.var_tw_do_follow.get()),
            like=bool(self.var_tw_do_like.get()),
            quote=bool(self.var_tw_do_quote.get()),
            comment=bool(self.var_tw_do_comment.get()),
            delay_min=float((self.var_tw_dmin.get() or "3").strip() or "3"),
            delay_max=float((self.var_tw_dmax.get() or "8").strip() or "8"),
            stop_on_error=bool(self.var_tw_stop_err.get()),
            workers=int((self.var_tw_workers.get() or "1").strip() or "1"),
        )

    def _tw_run_mission(self) -> None:
        if self._tw_busy:
            messagebox.showinfo("Busy", "Twitter mission already running")
            return
        accs = self.tw_store.enabled_accounts()
        if not accs:
            messagebox.showwarning("Twitter", "Import accounts with auth_token + ct0 first")
            return
        try:
            mission = self._tw_mission_from_form()
        except Exception as e:
            messagebox.showerror("Twitter", str(e))
            return
        if not messagebox.askyesno(
            "RUN mission",
            f"Accounts: {len(accs)}\n"
            f"Follow={mission.follow} Like={mission.like} Comment={mission.comment} Quote={mission.quote}\n"
            f"Delay {mission.delay_min}-{mission.delay_max}s · workers={mission.workers}\n\nStart?",
        ):
            return

        self._tw_busy = True
        self._tw_stop = False
        self.lbl_tw_status.configure(text="Mission running…", fg=ORANGE)
        self.log("=== TWITTER MISSION START ===")

        def log_wrap(msg: str) -> None:
            self.log(msg)

        def work() -> None:
            try:
                results = run_mission_many(
                    accs,
                    mission,
                    log=log_wrap,
                    should_stop=lambda: self._tw_stop,
                )
                # persist last status lightly
                by = {}
                for r in results:
                    if r.action == "verify":
                        by[r.account_id] = r
                for a in self.tw_store.accounts:
                    if a.id in by:
                        rr = by[a.id]
                        a.last_status = "ok" if rr.ok else "err"
                        a.last_error = "" if rr.ok else rr.detail[:120]
                        if rr.ok and rr.username:
                            a.username = rr.username
                self.tw_store.save()
                path = export_results_csv(results, Path("twitter_mission_results.csv"))
                ok_n = sum(1 for r in results if r.ok)
                msg = f"DONE · actions OK {ok_n}/{len(results)} · {path}"
                self.log(msg, "ok")
                self.after(0, lambda: self.lbl_tw_status.configure(text=msg, fg=GREEN))
                self.after(0, self._tw_refresh_table)
            except Exception as e:
                self.log(f"TWITTER FATAL: {e}", "err")
                self.after(0, lambda: self.lbl_tw_status.configure(text=str(e)[:160], fg=RED))
            finally:
                self._tw_busy = False

        threading.Thread(target=work, daemon=True).start()

    def _tw_stop_run(self) -> None:
        self._tw_stop = True
        self.log("Twitter STOP requested", "warn")
        if hasattr(self, "lbl_tw_status"):
            self.lbl_tw_status.configure(text="STOP requested…", fg=ORANGE)

    def _tw_single(self, kind: str) -> None:
        accs = self.tw_store.enabled_accounts()
        if not accs:
            messagebox.showwarning("Twitter", "No ready accounts")
            return
        sel = self.tw_tree.selection()
        if sel:
            accs = [a for a in accs if a.id in sel] or accs[:1]
        else:
            accs = accs[:1]

        def work() -> None:
            for a in accs:
                c = TwClient(a)
                if kind == "follow":
                    r = c.follow((self.var_tw_target.get() or "").strip())
                elif kind == "like":
                    r = c.like((self.var_tw_like.get() or "").strip())
                elif kind == "comment":
                    text = (self.var_tw_comment_text.get() or "").strip()
                    tags = (self.var_tw_tags.get() or "").strip()
                    if tags:
                        for t in tags.split():
                            if t and t.lower() not in text.lower():
                                text = (text + " " + t).strip()
                    r = c.reply((self.var_tw_comment_url.get() or "").strip(), text or "GM")
                else:
                    r = c.verify()
                self.log(
                    f"[@{a.handle}] {kind} {'OK' if r.ok else 'FAIL'}: {r.detail}"
                    + (f" · {r.proof_url}" if r.proof_url else ""),
                    "ok" if r.ok else "err",
                )
            self.after(0, self._tw_refresh_table)

        threading.Thread(target=work, daemon=True).start()

'''

if "def _build_twitter_page" not in gt:
    # insert before whitelist page
    if "def _build_whitelist_page" not in gt:
        raise SystemExit("whitelist page missing for insert anchor")
    gt = gt.replace(
        "    def _build_whitelist_page",
        TW_METHODS + "    def _build_whitelist_page",
        1,
    )
    print("methods ok")
else:
    print("methods already")

gp.write_text(gt, encoding="utf-8")
ast.parse(gt)
print("GUI_OK", gp.stat().st_size)
print("twitter_page", "def _build_twitter_page" in gt)
print("nav_tw", '"twitter"' in gt)

# smoke import module
import sys
sys.path.insert(0, str(root))
from app.twitter_manager import TwAccountStore, TwMission, parse_tweet_id, parse_username
assert parse_tweet_id("https://x.com/user/status/1234567890") == "1234567890"
assert parse_username("@Project") == "Project"
print("module_ok")

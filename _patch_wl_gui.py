# -*- coding: utf-8 -*-
"""Add Whitelist + 2Captcha tab to Si4enn Soft GUI."""
from __future__ import annotations

import ast
import re
from pathlib import Path

p = Path("app/gui.py")
t = p.read_text(encoding="utf-8")

# --- imports ---
if "from .whitelist import" not in t:
    # after bridge or exchange import
    if "from .bridge import" in t:
        # insert after bridge import block end — find first line after bridge import section
        m = re.search(r"from \.bridge import \([\s\S]*?\)\n", t)
        if m:
            t = t[: m.end()] + (
                "from .captcha import CaptchaConfig, CaptchaService\n"
                "from .whitelist import WhitelistConfig, register_many\n"
            ) + t[m.end() :]
        else:
            t = t.replace(
                "from .bridge import",
                "from .captcha import CaptchaConfig, CaptchaService\n"
                "from .whitelist import WhitelistConfig, register_many\n"
                "from .bridge import",
                1,
            )
    elif "from .exchange import" in t:
        t = t.replace(
            "from .exchange import NETWORK_HINTS, ExchangeConfig, test_exchange, withdraw_to_wallets\n",
            "from .exchange import NETWORK_HINTS, ExchangeConfig, test_exchange, withdraw_to_wallets\n"
            "from .captcha import CaptchaConfig, CaptchaService\n"
            "from .whitelist import WhitelistConfig, register_many\n",
            1,
        )
    else:
        raise SystemExit("no import anchor")

# --- nav ---
old_nav = '''        for key, label in (
            ("mint", "  ✦   Новий мінт"),
            ("wallets", "  ◉   Гаманці"),
            ("scanner", "  ◈   DEX / Scanner"),
            ("exchange", "  ⇄   Біржа / Gas"),
            ("bridge", "  ⇋   Bridge / Relay"),
            ("settings", "  ⚙   Мережа / ABI"),
        ):'''
new_nav = '''        for key, label in (
            ("mint", "  ✦   Новий мінт"),
            ("wallets", "  ◉   Гаманці"),
            ("whitelist", "  ★   Whitelist / WL"),
            ("scanner", "  ◈   DEX / Scanner"),
            ("exchange", "  ⇄   Біржа / Gas"),
            ("bridge", "  ⇋   Bridge / Relay"),
            ("settings", "  ⚙   Мережа / ABI"),
        ):'''
if old_nav not in t:
    raise SystemExit("nav missing")
t = t.replace(old_nav, new_nav, 1)

# --- pages ---
old_pages = '''        self.pages: Dict[str, tk.Frame] = {
            "mint": self._build_mint_page(self.page_host),
            "wallets": self._build_wallets_page(self.page_host),
            "scanner": self._build_scanner_page(self.page_host),
            "exchange": self._build_exchange_page(self.page_host),
            "bridge": self._build_bridge_page(self.page_host),
            "settings": self._build_settings_page(self.page_host),
        }'''
new_pages = '''        self.pages: Dict[str, tk.Frame] = {
            "mint": self._build_mint_page(self.page_host),
            "wallets": self._build_wallets_page(self.page_host),
            "whitelist": self._build_whitelist_page(self.page_host),
            "scanner": self._build_scanner_page(self.page_host),
            "exchange": self._build_exchange_page(self.page_host),
            "bridge": self._build_bridge_page(self.page_host),
            "settings": self._build_settings_page(self.page_host),
        }'''
if old_pages not in t:
    # looser
    m = re.search(
        r"self\.pages: Dict\[str, tk\.Frame\] = \{[\s\S]*?\n        \}",
        t,
    )
    if not m:
        raise SystemExit("pages missing")
    t = t[: m.start()] + new_pages + t[m.end() :]
else:
    t = t.replace(old_pages, new_pages, 1)

# --- titles ---
t = t.replace(
    '"wallets": "Гаманці", "scanner":',
    '"wallets": "Гаманці", "whitelist": "Whitelist / WL", "scanner":',
    1,
)

# --- page + handlers before _build_bridge_page or after wallets ---
WL_CODE = r'''
    def _build_whitelist_page(self, parent: tk.Widget) -> tk.Frame:
        wrap = tk.Frame(parent, bg=BG)
        sc = ScrollFrame(wrap, bg=BG)
        sc.pack(fill=tk.BOTH, expand=True)
        wrap._scroll = sc  # type: ignore
        page = sc.inner

        head = tk.Frame(page, bg=BG)
        head.pack(fill=tk.X, padx=28, pady=(22, 10))
        tk.Label(head, text="WHITELIST", bg=BG, fg=ACCENT2, font=(FONT, 8, "bold"), anchor="w").pack(anchor="w")
        tk.Label(
            head, text="Додати гаманці в WL",
            bg=BG, fg=TEXT, font=(TITLE_FONT, 22, "bold"), anchor="w",
        ).pack(anchor="w", pady=(2, 0))
        tk.Label(
            head,
            text="HTTP register на mint-сайт · 2Captcha / CapSolver · optional sign message · proxies.",
            bg=BG, fg=MUTED, font=(FONT, 10), anchor="w", wraplength=760, justify="left",
        ).pack(anchor="w", pady=(4, 0))

        card_o, card = self._card(page)
        card_o.pack(fill=tk.BOTH, expand=True, padx=28, pady=(8, 24))
        form = tk.Frame(card, bg=PANEL)
        form.pack(fill=tk.BOTH, expand=True, padx=18, pady=18)
        form.columnconfigure(1, weight=1)

        def row(label, r):
            tk.Label(form, text=label, bg=PANEL, fg="#b7bdc7", font=(FONT, 9, "bold"), anchor="w").grid(
                row=r, column=0, sticky="w", padx=6, pady=7
            )

        row("WL URL", 0)
        self.var_wl_url = tk.StringVar()
        SoftEntry(form, textvariable=self.var_wl_url, mono=True).grid(
            row=0, column=1, sticky="we", padx=6, pady=7, ipady=8
        )

        row("Method", 1)
        self.var_wl_method = tk.StringVar(value="POST")
        ttk.Combobox(
            form, textvariable=self.var_wl_method, values=["POST", "PUT", "PATCH", "GET"],
            state="readonly", width=12, font=(FONT, 10),
        ).grid(row=1, column=1, sticky="w", padx=6, pady=7, ipady=4)

        row("Body JSON template", 2)
        self.txt_wl_body = tk.Text(
            form, height=5, bg=INPUT_BG, fg=TEXT, insertbackground=TEXT, relief="flat",
            highlightthickness=1, highlightbackground=INPUT_BD, highlightcolor=ACCENT,
            font=(MONO, 9), padx=8, pady=8,
        )
        self.txt_wl_body.grid(row=2, column=1, sticky="we", padx=6, pady=7)
        self.txt_wl_body.insert(
            "1.0",
            '{"address":"{address}","captchaToken":"{captcha}"}',
        )
        tk.Label(
            form,
            text="Placeholders: {address} {address_lower} {signature} {message} {captcha} {timestamp}",
            bg=PANEL, fg=MUTED, font=(FONT, 8), anchor="w",
        ).grid(row=3, column=1, sticky="w", padx=6)

        row("Headers JSON", 4)
        self.var_wl_headers = tk.StringVar(value="{}")
        SoftEntry(form, textvariable=self.var_wl_headers, mono=True).grid(
            row=4, column=1, sticky="we", padx=6, pady=7, ipady=8
        )

        # captcha block
        row("Captcha provider", 5)
        self.var_cap_provider = tk.StringVar(value="2captcha")
        ttk.Combobox(
            form, textvariable=self.var_cap_provider,
            values=["2captcha", "capsolver"], state="readonly", width=16, font=(FONT, 10),
        ).grid(row=5, column=1, sticky="w", padx=6, pady=7, ipady=4)

        row("2Captcha / CapSolver key", 6)
        self.var_cap_key = tk.StringVar()
        SoftEntry(form, textvariable=self.var_cap_key, mono=True).grid(
            row=6, column=1, sticky="we", padx=6, pady=7, ipady=8
        )

        row("Captcha type", 7)
        self.var_cap_type = tk.StringVar(value="none")
        ttk.Combobox(
            form, textvariable=self.var_cap_type,
            values=["none", "recaptcha_v2", "recaptcha_v3", "hcaptcha", "turnstile"],
            state="readonly", width=18, font=(FONT, 10),
        ).grid(row=7, column=1, sticky="w", padx=6, pady=7, ipady=4)

        row("Sitekey", 8)
        self.var_cap_sitekey = tk.StringVar()
        SoftEntry(form, textvariable=self.var_cap_sitekey, mono=True).grid(
            row=8, column=1, sticky="we", padx=6, pady=7, ipady=8
        )

        row("Captcha page URL", 9)
        self.var_cap_page = tk.StringVar()
        SoftEntry(form, textvariable=self.var_cap_page, mono=True).grid(
            row=9, column=1, sticky="we", padx=6, pady=7, ipady=8
        )
        tk.Label(
            form, text="Порожньо = WL URL. Для v3 action = submit (можна змінити в sign template).",
            bg=PANEL, fg=MUTED, font=(FONT, 8), anchor="w",
        ).grid(row=10, column=1, sticky="w", padx=6)

        row("v3 action", 11)
        self.var_cap_action = tk.StringVar(value="submit")
        SoftEntry(form, textvariable=self.var_cap_action, width=20).grid(
            row=11, column=1, sticky="w", padx=6, pady=7, ipady=8
        )

        self.var_wl_sign = tk.BooleanVar(value=False)
        tk.Checkbutton(
            form, text="Sign message (EIP-191) before submit → {signature}/{message}",
            variable=self.var_wl_sign, bg=PANEL, fg=TEXT, selectcolor=INPUT_BG,
            activebackground=PANEL, font=(FONT, 9),
        ).grid(row=12, column=1, sticky="w", padx=6, pady=4)

        row("Sign message template", 13)
        self.txt_wl_sign = tk.Text(
            form, height=3, bg=INPUT_BG, fg=TEXT, insertbackground=TEXT, relief="flat",
            highlightthickness=1, highlightbackground=INPUT_BD, highlightcolor=ACCENT,
            font=(MONO, 9), padx=8, pady=8,
        )
        self.txt_wl_sign.grid(row=13, column=1, sticky="we", padx=6, pady=7)
        self.txt_wl_sign.insert(
            "1.0",
            "Sign this message to join whitelist:\n{address}\nTimestamp: {timestamp}",
        )

        row("Delay (s)", 14)
        self.var_wl_delay = tk.StringVar(value="1.2")
        SoftEntry(form, textvariable=self.var_wl_delay, width=10).grid(
            row=14, column=1, sticky="w", padx=6, pady=7, ipady=8
        )

        self.var_wl_stop = tk.BooleanVar(value=False)
        self.var_wl_use_proxy = tk.BooleanVar(value=False)
        opts = tk.Frame(form, bg=PANEL)
        opts.grid(row=15, column=1, sticky="w", padx=6, pady=4)
        tk.Checkbutton(
            opts, text="Stop on error", variable=self.var_wl_stop,
            bg=PANEL, fg=TEXT, selectcolor=INPUT_BG, activebackground=PANEL, font=(FONT, 9),
        ).pack(side=tk.LEFT, padx=(0, 16))
        tk.Checkbutton(
            opts, text="Use proxies (from Mint tab list if empty below)", variable=self.var_wl_use_proxy,
            bg=PANEL, fg=TEXT, selectcolor=INPUT_BG, activebackground=PANEL, font=(FONT, 9),
        ).pack(side=tk.LEFT)

        row("Proxies (optional)", 16)
        self.txt_wl_proxies = tk.Text(
            form, height=3, bg=INPUT_BG, fg=TEXT, insertbackground=TEXT, relief="flat",
            highlightthickness=1, highlightbackground=INPUT_BD, highlightcolor=ACCENT,
            font=(MONO, 9), padx=8, pady=8,
        )
        self.txt_wl_proxies.grid(row=16, column=1, sticky="we", padx=6, pady=7)

        btns = tk.Frame(form, bg=PANEL)
        btns.grid(row=17, column=1, sticky="w", padx=6, pady=14)
        SoftButton(btns, "Test captcha balance", command=self._test_captcha_balance, kind="ghost").pack(
            side=tk.LEFT, padx=4
        )
        SoftButton(btns, "WL all wallets", command=self._start_whitelist, kind="accent").pack(
            side=tk.LEFT, padx=4
        )
        SoftButton(btns, "Stop", command=self._stop_whitelist, kind="ghost").pack(side=tk.LEFT, padx=4)

        self.lbl_wl_status = tk.Label(
            form,
            text="1) Завантаж гаманці  2) URL + captcha sitekey  3) 2Captcha key  4) WL all wallets",
            bg=PANEL, fg=MUTED, font=(FONT, 9), anchor="w", justify="left", wraplength=680,
        )
        self.lbl_wl_status.grid(row=18, column=1, sticky="we", padx=6, pady=(4, 8))

        tip = (
            "База: 4. acc.auto_reg captcha_api (2captcha + CapSolver).\n"
            "Типові mint WL: POST JSON з address + captchaToken (recaptcha/hcaptcha/turnstile).\n"
            "Якщо сайт просить підпис — увімкни Sign message.\n"
            "Результати → wl_results.csv"
        )
        tk.Label(form, text=tip, bg=PANEL, fg="#8b93a3", font=(FONT, 8), justify="left", anchor="w").grid(
            row=19, column=1, sticky="w", padx=6, pady=(8, 4)
        )

        self._wl_stop = False
        self._wl_busy = False
        return wrap

    def _wl_cfg_from_ui(self) -> WhitelistConfig:
        body = self.txt_wl_body.get("1.0", tk.END).strip()
        sign_tpl = self.txt_wl_sign.get("1.0", tk.END).strip()
        px_text = self.txt_wl_proxies.get("1.0", tk.END).strip()
        if not px_text and hasattr(self, "txt_proxies"):
            try:
                px_text = self.txt_proxies.get("1.0", tk.END).strip()
            except Exception:
                pass
        return WhitelistConfig(
            url=(self.var_wl_url.get() or "").strip(),
            method=(self.var_wl_method.get() or "POST").strip().upper(),
            body_template=body,
            headers_json=(self.var_wl_headers.get() or "{}").strip(),
            captcha_type=(self.var_cap_type.get() or "none").strip().lower(),
            captcha_sitekey=(self.var_cap_sitekey.get() or "").strip(),
            captcha_page_url=(self.var_cap_page.get() or "").strip(),
            captcha_action=(self.var_cap_action.get() or "submit").strip(),
            captcha_provider=(self.var_cap_provider.get() or "2captcha").strip().lower(),
            captcha_api_key=(self.var_cap_key.get() or "").strip(),
            sign_message=bool(self.var_wl_sign.get()),
            sign_message_template=sign_tpl,
            delay_seconds=float((self.var_wl_delay.get() or "1").strip() or "1"),
            stop_on_error=bool(self.var_wl_stop.get()),
            use_proxies=bool(self.var_wl_use_proxy.get()),
            proxy_text=px_text,
            strict_proxy=bool(getattr(self, "var_proxy_strict", tk.BooleanVar(value=False)).get())
            if hasattr(self, "var_proxy_strict")
            else False,
        )

    def _test_captcha_balance(self) -> None:
        key = (self.var_cap_key.get() or "").strip()
        if not key:
            messagebox.showwarning("Captcha", "Вкажи 2Captcha / CapSolver API key.")
            return
        prov = (self.var_cap_provider.get() or "2captcha").strip().lower()
        self.lbl_wl_status.configure(text="Checking balance…", fg=ORANGE)

        def work() -> None:
            try:
                svc = CaptchaService(CaptchaConfig(provider=prov, api_key=key))
                msg = svc.get_balance()
                self.log(msg, "ok")
                self.after(0, lambda: self.lbl_wl_status.configure(text=msg, fg=GREEN))
                self.after(0, lambda: messagebox.showinfo("Captcha", msg))
            except Exception as e:
                err = str(e)
                self.log(f"Captcha balance fail · {err}", "err")
                self.after(0, lambda: self.lbl_wl_status.configure(text=err[:160], fg=RED))
                self.after(0, lambda: messagebox.showerror("Captcha", err))

        threading.Thread(target=work, daemon=True).start()

    def _stop_whitelist(self) -> None:
        self._wl_stop = True
        self.log("WL stop requested…", "warn")

    def _start_whitelist(self) -> None:
        if getattr(self, "_wl_busy", False):
            messagebox.showinfo("Busy", "WL уже йде.")
            return
        if not self.wallets:
            messagebox.showwarning("Гаманці", "Спочатку додай гаманці.")
            self._show_page("wallets")
            return
        try:
            cfg = self._wl_cfg_from_ui()
        except Exception as e:
            messagebox.showerror("WL config", str(e))
            return
        if not cfg.url:
            messagebox.showwarning("WL", "Вкажи WL URL (endpoint реєстрації).")
            return
        ct = (cfg.captcha_type or "none").lower()
        if ct not in ("", "none", "off") and not cfg.captcha_api_key:
            messagebox.showwarning("Captcha", "Обери captcha type ≠ none → потрібен 2Captcha key.")
            return
        if ct not in ("", "none", "off") and not cfg.captcha_sitekey:
            messagebox.showwarning("Captcha", "Вкажи sitekey з сайту мінту.")
            return
        n = len(self.wallets)
        if not messagebox.askyesno(
            "Whitelist",
            f"Додати {n} гаманців у WL?\n"
            f"URL: {cfg.url}\n"
            f"Captcha: {cfg.captcha_type} / {cfg.captcha_provider}\n"
            f"Sign: {cfg.sign_message}\n\nПродовжити?",
        ):
            return

        self._wl_busy = True
        self._wl_stop = False
        self.lbl_wl_status.configure(text=f"WL running · {n} wallets…", fg=ORANGE)
        self.log(f"=== WL START · wallets={n} ===")

        def work() -> None:
            try:
                results = register_many(
                    self.wallets,
                    cfg,
                    log=self.log,
                    should_stop=lambda: bool(self._wl_stop),
                )
                ok = sum(1 for r in results if r.ok)
                out = Path("wl_results.csv")
                with out.open("w", encoding="utf-8") as f:
                    f.write("address,ok,status,error,response\n")
                    for r in results:
                        err = (r.error or "").replace(",", ";")
                        resp = (r.response or "").replace(",", ";")
                        f.write(
                            f"{r.wallet.address},{r.ok},{r.status_code},{err},{resp}\n"
                        )
                self.log(f"WL results → {out.resolve()}", "ok")
                msg = f"Done · ok={ok}/{len(results)} · {out.name}"
                self.after(
                    0,
                    lambda: self.lbl_wl_status.configure(
                        text=msg, fg=GREEN if ok == len(results) else ORANGE
                    ),
                )
            except Exception as e:
                self.log(f"WL FATAL: {e}", "err")
                self.after(0, lambda: self.lbl_wl_status.configure(text=str(e)[:160], fg=RED))
            finally:
                self._wl_busy = False

        threading.Thread(target=work, daemon=True).start()

'''

if "def _build_whitelist_page" not in t:
    if "def _build_bridge_page" in t:
        t = t.replace("    def _build_bridge_page", WL_CODE + "    def _build_bridge_page", 1)
    elif "def _build_scanner_page" in t:
        t = t.replace("    def _build_scanner_page", WL_CODE + "    def _build_scanner_page", 1)
    else:
        raise SystemExit("no insert point for WL page")

t = t.replace("v1.6.0", "v1.7.0")
t = t.replace("v1.5.0", "v1.7.0")

p.write_text(t, encoding="utf-8")
ast.parse(t)
print("GUI_OK", p.stat().st_size)
print("wl_page", "def _build_whitelist_page" in t)
print("nav_wl", '"whitelist"' in t)
print("import_wl", "from .whitelist import" in t)
print("import_cap", "from .captcha import" in t)

# syntax modules
for f in ["app/captcha.py", "app/whitelist.py"]:
    ast.parse(Path(f).read_text(encoding="utf-8"))
    print(f, "OK")

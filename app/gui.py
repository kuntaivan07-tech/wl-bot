"""Si4enn Soft — multi-wallet NFT mint desktop shell."""

from __future__ import annotations

import json
import time
import queue
import threading
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Callable, Dict, List, Optional

from web3 import Web3

from .captcha import CaptchaConfig, CaptchaService
from .whitelist import WhitelistConfig, register_many
from .twitter_manager import (
    TwAccount,
    TwAccountStore,
    TwMission,
    export_results_csv,
    run_mission_many,
    TwClient,
)
from .vault import Vault
from .i18n import I18n
from .proxies import load_proxies_from_file, parse_proxy_text
from .nft import NftScanResult, format_nft_summary, scan_many
from .networks import NETWORKS
from .wallets import (
    Wallet,
    clear_wallets_store,
    export_wallets,
    generate_wallets,
    load_wallets_from_file,
    load_wallets_store,
    parse_private_keys_text,
    save_wallets_store,
    summarize_wallets,
)

BG = "#0a0a0a"
PANEL = "#111111"
RAISED = "#161616"
LINE = "#2c2c2c"
LINE_SOFT = "#1f1f1f"
TEXT = "#ece7df"
MUTED = "#8a847a"
ACCENT = "#e8e0d4"
ACCENT2 = "#c9c0b0"
ACCENT_DIM = "#3a3630"
GREEN = "#9aaf8e"
ORANGE = "#c4a574"
RED = "#b86b62"
SIDEBAR = "#0c0c0c"
INPUT_BG = "#0f0f0f"
INPUT_BD = "#2a2a2a"
TITLEBAR = "#0a0a0a"
GLOW = "#1a1a1a"
CHIP_BG = "#121212"
CREAM = "#e8e0d4"
INK = "#0a0a0a"

APP_NAME = "Si4enn Soft"
APP_SUB = "WL  ·  TWITTER"
APP_TITLE = "Si4enn Soft — WL + Twitter"
DEFAULT_ARGS = "{quantity}"
MONO = "Cascadia Mono"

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
    ["Segoe UI", "Calibri", "Arial", "Helvetica"],
    "Segoe UI",
)
MONO = _pick_font(
    ["Cascadia Mono", "Cascadia Code", "Consolas", "Courier New"],
    "Consolas",
)
TITLE_FONT = _pick_font(
    ["Georgia", "Palatino Linotype", "Times New Roman", "Cambria", "Garamond"],
    "Georgia",
)


class ScrollFrame(tk.Frame):
    """Canvas scroll area with mouse-wheel support (Windows/Linux/macOS)."""

    def __init__(self, master: tk.Widget, bg: str = BG, **kw):
        super().__init__(master, bg=bg, **kw)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.vsb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self._win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self.vsb.set)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.vsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.inner.bind("<Configure>", self._on_inner)
        self.canvas.bind("<Configure>", self._on_canvas)
        self._bind_wheel(self)
        self._bind_wheel(self.canvas)
        self._bind_wheel(self.inner)

    def _bind_wheel(self, w: tk.Widget) -> None:
        w.bind("<Enter>", self._activate, add="+")
        w.bind("<Leave>", self._deactivate, add="+")

    def _activate(self, _e=None) -> None:
        self.bind_all("<MouseWheel>", self._on_wheel)
        self.bind_all("<Button-4>", self._on_up)
        self.bind_all("<Button-5>", self._on_down)

    def _deactivate(self, _e=None) -> None:
        try:
            self.unbind_all("<MouseWheel>")
            self.unbind_all("<Button-4>")
            self.unbind_all("<Button-5>")
        except tk.TclError:
            pass

    def _on_wheel(self, event: tk.Event) -> str:
        delta = int(-1 * (event.delta / 120)) if event.delta else 0
        if delta:
            self.canvas.yview_scroll(delta, "units")
        return "break"

    def _on_up(self, _e=None) -> str:
        self.canvas.yview_scroll(-3, "units")
        return "break"

    def _on_down(self, _e=None) -> str:
        self.canvas.yview_scroll(3, "units")
        return "break"

    def _on_inner(self, _e=None) -> None:
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        self._wire_children(self.inner)

    def _on_canvas(self, event: tk.Event) -> None:
        self.canvas.itemconfigure(self._win, width=event.width)

    def _wire_children(self, w: tk.Widget) -> None:
        for child in w.winfo_children():
            child.bind("<MouseWheel>", self._on_wheel, add="+")
            child.bind("<Button-4>", self._on_up, add="+")
            child.bind("<Button-5>", self._on_down, add="+")
            self._wire_children(child)

    def scroll_top(self) -> None:
        self.canvas.yview_moveto(0)


class SoftEntry(tk.Entry):
    def __init__(self, master, textvariable=None, width=None, mono=False, **kw):
        super().__init__(
            master,
            textvariable=textvariable,
            width=width,
            bg=INPUT_BG,
            fg=TEXT,
            insertbackground=TEXT,
            relief="flat",
            highlightthickness=1,
            highlightbackground=INPUT_BD,
            highlightcolor=ACCENT2,
            font=(MONO, 10) if mono else (FONT, 10),
            bd=0,
            **kw,
        )
        self.bind("<FocusIn>", self._focus_in, add="+")
        self.bind("<FocusOut>", self._focus_out, add="+")

    def _focus_in(self, _e=None) -> None:
        self.configure(highlightbackground=CREAM, highlightcolor=CREAM, bg="#141414")

    def _focus_out(self, _e=None) -> None:
        self.configure(highlightbackground=INPUT_BD, highlightcolor=ACCENT2, bg=INPUT_BG)


class SoftButton(tk.Frame):
    def __init__(
        self,
        master,
        text: str,
        command: Optional[Callable] = None,
        kind: str = "ghost",
        **kw,
    ):
        colors = {
            "accent": (CREAM, INK, "#f2ebe0", ACCENT_DIM),
            "ghost": ("#111111", TEXT, "#1c1c1c", LINE),
            "danger": ("#2a1412", "#e8c8c4", "#3a1c18", "#4a2420"),
            "nav": (SIDEBAR, MUTED, "#141414", SIDEBAR),
            "nav_active": ("#111111", CREAM, "#161616", CREAM),
        }
        c = colors.get(kind, colors["ghost"])
        self.bg0, self.fg0, self.bg1, self.edge = c[0], c[1], c[2], c[3]
        self.kind = kind
        outer_bg = SIDEBAR if kind.startswith("nav") else self.edge
        super().__init__(master, bg=outer_bg, highlightthickness=0, **kw)
        self.command = command
        self._disabled = False
        pad = (20, 11) if kind == "accent" else (14, 9)
        self.body = tk.Frame(self, bg=self.bg0, highlightthickness=0)
        if kind.startswith("nav"):
            self.body.pack(fill=tk.BOTH, expand=True)
            self.rail = tk.Frame(self, bg=self.edge if kind == "nav_active" else SIDEBAR, height=1)
            if kind == "nav_active":
                self.rail.place(relx=0.12, rely=1.0, relwidth=0.55, y=-2, anchor="sw")
            else:
                self.rail.place_forget()
        else:
            self.body.pack(fill=tk.BOTH, expand=True, padx=1, pady=1)
            self.rail = None
        lbl_font = (TITLE_FONT, 10) if kind == "accent" else (
            (FONT, 10, "bold") if kind == "nav_active" else (FONT, 10)
        )
        self.lbl = tk.Label(
            self.body,
            text=text,
            bg=self.bg0,
            fg=self.fg0,
            font=lbl_font,
            cursor="hand2",
            padx=pad[0],
            pady=pad[1],
            anchor="w" if kind.startswith("nav") else "center",
        )
        self.lbl.pack(fill=tk.BOTH, expand=True)
        targets = [self, self.lbl]
        if hasattr(self, "body"):
            targets.append(self.body)
        for w in targets:
            w.bind("<Enter>", self._enter)
            w.bind("<Leave>", self._leave)
            w.bind("<Button-1>", self._click)

    def _enter(self, _e=None) -> None:
        if self._disabled:
            return
        if hasattr(self, "body"):
            self.body.configure(bg=self.bg1)
        self.lbl.configure(bg=self.bg1)

    def _leave(self, _e=None) -> None:
        if self._disabled:
            return
        if hasattr(self, "body"):
            self.body.configure(bg=self.bg0)
        self.lbl.configure(bg=self.bg0)

    def _click(self, _e=None) -> None:
        if not self._disabled and self.command:
            self.command()

    def set_enabled(self, enabled: bool) -> None:
        self._disabled = not enabled
        bg = "#2a2e38" if not enabled else self.bg0
        fg = "#6a7080" if not enabled else self.fg0
        if hasattr(self, "body"):
            self.body.configure(bg=bg)
        else:
            self.configure(bg=bg)
        self.lbl.configure(bg=bg, fg=fg, cursor="arrow" if not enabled else "hand2")

    def set_nav_active(self, active: bool) -> None:
        self.bg0 = "#111111" if active else SIDEBAR
        self.fg0 = CREAM if active else MUTED
        self.bg1 = "#161616" if active else "#141414"
        self.edge = CREAM if active else SIDEBAR
        self.configure(bg=SIDEBAR)
        if hasattr(self, "body"):
            self.body.configure(bg=self.bg0)
        if getattr(self, "rail", None) is not None:
            self.rail.configure(bg=CREAM if active else SIDEBAR)
            if active:
                self.rail.place(relx=0.12, rely=1.0, relwidth=0.55, y=-2, anchor="sw")
            else:
                self.rail.place_forget()
        self.lbl.configure(
            bg=self.bg0,
            fg=self.fg0,
            font=(FONT, 10, "bold" if active else "normal"),
        )


class MintApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("1400x920")
        self.minsize(1180, 760)
        self.configure(bg=BG)
        try:
            self.tk.call("tk", "scaling", 1.15)
        except tk.TclError:
            pass

        self.wallets: List[Wallet] = []
        self.balances: Dict[str, str] = {}
        self.nfts: Dict[str, NftScanResult] = {}
        self._log_q: queue.Queue = queue.Queue()
        self._worker: Optional[threading.Thread] = None
        self._running = False
        self._balance_busy = False
        self._page = "twitter"
        self.vault = Vault()
        self.tw_store = TwAccountStore()
        self._tw_busy = False
        self._tw_stop = False
        self.i18n = I18n("en")
        self._rpc_status = tk.StringVar(value="RPC offline")
        self._rpc_detail = tk.StringVar(value="Вкажи endpoint і натисни Перевірити")
        self._wallet_chip = tk.StringVar(value="0 wallets")
        self._status = tk.StringVar(value="Ready  ·  WL + Twitter")
        self._crumb = tk.StringVar(value="Twitter / WL Mission")
        self.var_preset = tk.StringVar(value="Robinhood Chain (custom RPC)")
        self.var_rpc = tk.StringVar(value="")
        self.var_chain = tk.StringVar(value="0")
        self.var_contract = tk.StringVar(value="")
        self.lbl_net_chip = None

        self._build_style()
        self._build_shell()
        self.after(100, self._drain_logs)
        self.after(200, self._autoload_wallets)
        self.after(300, self._test_rpc)

    def _build_style(self) -> None:
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(".", background=BG, foreground=TEXT, fieldbackground=INPUT_BG)
        style.configure("TFrame", background=BG)
        style.configure("TLabel", background=BG, foreground=TEXT, font=(FONT, 10))
        style.configure("TCheckbutton", background=PANEL, foreground=TEXT, font=(FONT, 9))
        style.map("TCheckbutton", background=[("active", PANEL)])
        style.configure(
            "TCombobox",
            fieldbackground=INPUT_BG,
            foreground=TEXT,
            background=INPUT_BG,
            arrowcolor=TEXT,
            padding=6,
        )
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", INPUT_BG)],
            foreground=[("readonly", TEXT)],
            selectbackground=[("readonly", RAISED)],
            selectforeground=[("readonly", TEXT)],
        )
        style.configure(
            "Treeview",
            background=INPUT_BG,
            foreground=TEXT,
            fieldbackground=INPUT_BG,
            rowheight=32,
            borderwidth=0,
            font=(MONO, 9),
        )
        style.configure(
            "Treeview.Heading",
            background=CHIP_BG,
            foreground=MUTED,
            font=(FONT, 8, "bold"),
            relief="flat",
        )
        style.map("Treeview", background=[("selected", "#2a2a2a")], foreground=[("selected", CREAM)])
        style.configure(
            "Vertical.TScrollbar",
            background=RAISED,
            troughcolor=BG,
            bordercolor=BG,
            arrowcolor=MUTED,
        )

    def _card(self, parent: tk.Widget):
        """Flat archive card: 1px hairline, no neon (Grailed black)."""
        shell = tk.Frame(parent, bg=LINE)
        inner = tk.Frame(shell, bg=PANEL)
        inner.pack(fill=tk.BOTH, expand=True, padx=1, pady=1)
        tk.Frame(inner, bg=ACCENT_DIM, height=1).pack(fill=tk.X)
        return shell, inner

    def _chip(
        self,
        parent: tk.Widget,
        icon: str,
        textvariable=None,
        text: str = "",
        icon_color: str = ACCENT2,
        command: Optional[Callable] = None,
        text_widget_attr: str = "",
    ):
        """Topbar chip. Optional command makes the whole chip clickable."""
        shell = tk.Frame(parent, bg=LINE, cursor="hand2" if command else "arrow")
        face = tk.Frame(shell, bg=CHIP_BG, cursor="hand2" if command else "arrow")
        face.pack(padx=1, pady=1)
        icon_lbl = tk.Label(
            face,
            text=icon,
            bg=CHIP_BG,
            fg=icon_color,
            font=(FONT, 10),
            cursor="hand2" if command else "arrow",
        )
        icon_lbl.pack(side=tk.LEFT, padx=(12, 4), pady=9)
        if textvariable is not None:
            txt_lbl = tk.Label(
                face,
                textvariable=textvariable,
                bg=CHIP_BG,
                fg=TEXT,
                font=(MONO, 9),
                cursor="hand2" if command else "arrow",
            )
        else:
            txt_lbl = tk.Label(
                face,
                text=text,
                bg=CHIP_BG,
                fg=TEXT,
                font=(FONT, 9),
                cursor="hand2" if command else "arrow",
            )
        txt_lbl.pack(side=tk.LEFT, padx=(0, 14), pady=9)
        if text_widget_attr:
            setattr(self, text_widget_attr, txt_lbl)

        def _bind_tree(w: tk.Widget) -> None:
            if not command:
                return

            def _click(_e=None):
                command()

            def _enter(_e=None):
                face.configure(bg=RAISED)
                icon_lbl.configure(bg=RAISED)
                txt_lbl.configure(bg=RAISED)

            def _leave(_e=None):
                face.configure(bg=CHIP_BG)
                icon_lbl.configure(bg=CHIP_BG)
                txt_lbl.configure(bg=CHIP_BG)

            for node in (shell, face, icon_lbl, txt_lbl):
                node.bind("<Button-1>", _click)
                node.bind("<Enter>", _enter)
                node.bind("<Leave>", _leave)

        _bind_tree(shell)
        return shell

    def _build_shell(self) -> None:
        root = tk.Frame(self, bg=BG)
        root.pack(fill=tk.BOTH, expand=True)

        titlebar = tk.Frame(root, bg=TITLEBAR, height=36)
        titlebar.pack(fill=tk.X)
        titlebar.pack_propagate(False)
        tk.Frame(root, bg=LINE, height=1).pack(fill=tk.X)
        tk.Label(
            titlebar,
            text="SI4ENN  ·  WL + TWITTER  ·  PRIVATE DESK",
            bg=TITLEBAR,
            fg=MUTED,
            font=(FONT, 8),
        ).place(relx=0.5, rely=0.5, anchor="center")

        body = tk.Frame(root, bg=BG)
        body.pack(fill=tk.BOTH, expand=True)

        side = tk.Frame(body, bg=SIDEBAR, width=236)
        side.pack(side=tk.LEFT, fill=tk.Y)
        side.pack_propagate(False)
        div = tk.Frame(body, bg=LINE, width=1)
        div.pack(side=tk.LEFT, fill=tk.Y)

        brand = tk.Frame(side, bg=SIDEBAR)
        brand.pack(fill=tk.X, padx=20, pady=(28, 10))
        tk.Label(brand, text="SI4ENN", bg=SIDEBAR, fg=CREAM, font=(TITLE_FONT, 22), anchor="w").pack(anchor="w")
        tk.Label(brand, text="SOFT", bg=SIDEBAR, fg=TEXT, font=(TITLE_FONT, 22), anchor="w").pack(anchor="w", pady=(0, 6))
        tk.Frame(brand, bg=LINE, height=1).pack(fill=tk.X, pady=(4, 8))
        tk.Label(brand, text=APP_SUB, bg=SIDEBAR, fg=MUTED, font=(FONT, 7), anchor="w").pack(anchor="w")

        self._nav: Dict[str, SoftButton] = {}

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

        # WL-related helpers only
        _nav_section("04  SETTINGS")
        _nav_item("settings", "  Network / RPC")

        bottom = tk.Frame(side, bg=SIDEBAR)
        bottom.pack(side=tk.BOTTOM, fill=tk.X, padx=14, pady=16)
        node_shell = tk.Frame(bottom, bg=LINE)
        node_shell.pack(fill=tk.X)
        node = tk.Frame(node_shell, bg=CHIP_BG)
        node.pack(fill=tk.X, padx=1, pady=1)
        nh = tk.Frame(node, bg=CHIP_BG)
        nh.pack(fill=tk.X, padx=12, pady=(12, 4))
        tk.Label(nh, text="●", bg=CHIP_BG, fg=GREEN, font=(FONT, 8)).pack(side=tk.LEFT)
        tk.Label(
            nh, textvariable=self._rpc_status, bg=CHIP_BG, fg=TEXT, font=(FONT, 9, "bold")
        ).pack(side=tk.LEFT, padx=6)
        tk.Label(
            node,
            textvariable=self._rpc_detail,
            bg=CHIP_BG,
            fg=MUTED,
            font=(FONT, 8),
            wraplength=180,
            justify="left",
            anchor="w",
        ).pack(fill=tk.X, padx=12, pady=(0, 12))
        tk.Label(
            bottom, text="SI4ENN  ·  WL+TW  v3.0", bg=SIDEBAR, fg=MUTED, font=(FONT, 7)
        ).pack(pady=(12, 0))

        main = tk.Frame(body, bg=BG)
        main.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        topbar = tk.Frame(main, bg=BG, height=58)
        topbar.pack(fill=tk.X)
        topbar.pack_propagate(False)
        tk.Frame(main, bg=LINE, height=1).pack(fill=tk.X)
        tk.Label(topbar, text="Archive  /", bg=BG, fg=MUTED, font=(FONT, 9)).pack(
            side=tk.LEFT, padx=(28, 6), pady=18
        )
        tk.Label(
            topbar, textvariable=self._crumb, bg=BG, fg=CREAM, font=(TITLE_FONT, 14)
        ).pack(side=tk.LEFT, pady=16)

        chips = tk.Frame(topbar, bg=BG)
        chips.pack(side=tk.RIGHT, padx=24)
        # Wallet chip → open wallets page (import / balances / NFT)
        wchip = self._chip(
            chips,
            "◈",
            textvariable=self._wallet_chip,
            icon_color=ACCENT2,
            command=lambda: self._show_page("wallets"),
        )
        wchip.pack(side=tk.RIGHT, padx=6, pady=12)
        # Network chip → open network/settings page
        nchip_shell = self._chip(
            chips,
            "●",
            text="Network",
            icon_color=CREAM,
            command=lambda: self._show_page("settings"),
            text_widget_attr="lbl_net_chip",
        )
        nchip_shell.pack(side=tk.RIGHT, padx=6, pady=12)
        if not hasattr(self, "lbl_net_chip") or self.lbl_net_chip is None:
            self.lbl_net_chip = tk.Label(chips, text="Network", bg=BG, fg=TEXT)

        ban = tk.Frame(main, bg="#101010", height=28)
        ban.pack(fill=tk.X)
        ban.pack_propagate(False)
        tk.Frame(ban, bg=LINE, height=1).place(relx=0, rely=0, relwidth=1)
        tk.Frame(ban, bg=LINE, height=1).place(relx=0, rely=1.0, relwidth=1, y=-1)

        self.page_host = tk.Frame(main, bg=BG)
        self.page_host.pack(fill=tk.BOTH, expand=True)
        self.pages: Dict[str, tk.Frame] = {
            "wallets": self._build_wallets_page(self.page_host),
            "twitter": self._build_twitter_page(self.page_host),
            "whitelist": self._build_whitelist_page(self.page_host),
            "settings": self._build_settings_page(self.page_host),
        }

        tk.Frame(main, bg=LINE, height=1).pack(fill=tk.X, side=tk.BOTTOM)
        status = tk.Frame(main, bg=TITLEBAR, height=28)
        status.pack(fill=tk.X, side=tk.BOTTOM)
        status.pack_propagate(False)
        tk.Label(
            status, textvariable=self._status, bg=TITLEBAR, fg=MUTED, font=(FONT, 8), anchor="w"
        ).pack(fill=tk.X, padx=18, pady=5)

        self._show_page("twitter")

    def _show_page(self, name: str) -> None:
        self._page = name
        titles = {"twitter": "Twitter / WL Mission", "whitelist": "Whitelist / Register", "wallets": "Wallets", "settings": "Network / RPC"}
        self._crumb.set(titles.get(name, name))
        for k, fr in self.pages.items():
            if k == name:
                fr.pack(fill=tk.BOTH, expand=True)
                if hasattr(fr, "_scroll"):
                    fr._scroll.scroll_top()
            else:
                fr.pack_forget()
        for k, btn in self._nav.items():
            btn.set_nav_active(k == name)

    def _build_whitelist_page(self, parent: tk.Widget) -> tk.Frame:
        wrap = tk.Frame(parent, bg=BG)
        sc = ScrollFrame(wrap, bg=BG)
        sc.pack(fill=tk.BOTH, expand=True)
        wrap._scroll = sc  # type: ignore
        page = sc.inner

        head = tk.Frame(page, bg=BG)
        head.pack(fill=tk.X, padx=28, pady=(22, 10))
        tk.Label(head, text="WHITELIST REGISTER", bg=BG, fg=ACCENT2, font=(FONT, 8, "bold"), anchor="w").pack(anchor="w")
        tk.Label(head, text="Register wallets on WL", bg=BG, fg=TEXT, font=(TITLE_FONT, 22), anchor="w").pack(anchor="w", pady=(2, 0))
        tk.Label(head, text="Load wallets → set WL URL/body → optional captcha/sign → start.", bg=BG, fg=MUTED, font=(FONT, 10), anchor="w").pack(anchor="w", pady=(4, 0))

        card_o, card = self._card(page)
        card_o.pack(fill=tk.BOTH, expand=True, padx=28, pady=(8, 24))
        form = tk.Frame(card, bg=PANEL)
        form.pack(fill=tk.BOTH, expand=True, padx=18, pady=18)
        form.columnconfigure(1, weight=1)

        def row(label, r):
            tk.Label(form, text=label, bg=PANEL, fg="#b7bdc7", font=(FONT, 9, "bold"), anchor="w").grid(row=r, column=0, sticky="w", padx=6, pady=8)

        row("WL URL", 0)
        self.var_wl_url = tk.StringVar(value="")
        SoftEntry(form, textvariable=self.var_wl_url, mono=True).grid(row=0, column=1, sticky="we", padx=6, pady=8, ipady=8)
        row("Method", 1)
        self.var_wl_method = tk.StringVar(value="POST")
        ttk.Combobox(form, textvariable=self.var_wl_method, values=["POST", "PUT", "PATCH", "GET"], state="readonly", width=12, font=(FONT, 10)).grid(row=1, column=1, sticky="w", padx=6, pady=8, ipady=4)
        row("Body JSON template", 2)
        self.txt_wl_body = tk.Text(form, height=5, bg=INPUT_BG, fg=TEXT, insertbackground=TEXT, relief="flat", highlightthickness=1, highlightbackground=INPUT_BD, highlightcolor=ACCENT, font=(MONO, 9), padx=8, pady=8)
        self.txt_wl_body.grid(row=2, column=1, sticky="we", padx=6, pady=8)
        self.txt_wl_body.insert("1.0", '{"address":"{address}","captchaToken":"{captcha}"}')
        row("Headers JSON", 3)
        self.var_wl_headers = tk.StringVar(value="{}")
        SoftEntry(form, textvariable=self.var_wl_headers, mono=True).grid(row=3, column=1, sticky="we", padx=6, pady=8, ipady=8)
        row("Captcha provider", 4)
        self.var_cap_provider = tk.StringVar(value="2captcha")
        ttk.Combobox(form, textvariable=self.var_cap_provider, values=["2captcha", "capsolver"], state="readonly", width=16, font=(FONT, 10)).grid(row=4, column=1, sticky="w", padx=6, pady=8, ipady=4)
        row("2Captcha / CapSolver key", 5)
        self.var_cap_key = tk.StringVar(value="")
        SoftEntry(form, textvariable=self.var_cap_key, mono=True).grid(row=5, column=1, sticky="we", padx=6, pady=8, ipady=8)
        row("Captcha type", 6)
        self.var_cap_type = tk.StringVar(value="none")
        ttk.Combobox(form, textvariable=self.var_cap_type, values=["none", "recaptcha_v2", "recaptcha_v3", "hcaptcha", "turnstile"], state="readonly", width=18, font=(FONT, 10)).grid(row=6, column=1, sticky="w", padx=6, pady=8, ipady=4)
        row("Sitekey", 7)
        self.var_cap_sitekey = tk.StringVar(value="")
        SoftEntry(form, textvariable=self.var_cap_sitekey, mono=True).grid(row=7, column=1, sticky="we", padx=6, pady=8, ipady=8)
        row("Captcha page URL", 8)
        self.var_cap_page = tk.StringVar(value="")
        SoftEntry(form, textvariable=self.var_cap_page, mono=True).grid(row=8, column=1, sticky="we", padx=6, pady=8, ipady=8)
        row("v3 action", 9)
        self.var_cap_action = tk.StringVar(value="submit")
        SoftEntry(form, textvariable=self.var_cap_action, width=20).grid(row=9, column=1, sticky="w", padx=6, pady=8, ipady=8)
        self.var_wl_sign = tk.BooleanVar(value=False)
        tk.Checkbutton(form, text="Sign message (EIP-191) before submit → {signature}/{message}", variable=self.var_wl_sign, bg=PANEL, fg=TEXT, selectcolor=INPUT_BG, activebackground=PANEL, font=(FONT, 9)).grid(row=10, column=1, sticky="w", padx=6, pady=4)
        row("Sign message template", 11)
        self.txt_wl_sign = tk.Text(form, height=3, bg=INPUT_BG, fg=TEXT, insertbackground=TEXT, relief="flat", highlightthickness=1, highlightbackground=INPUT_BD, highlightcolor=ACCENT, font=(MONO, 9), padx=8, pady=8)
        self.txt_wl_sign.grid(row=11, column=1, sticky="we", padx=6, pady=8)
        self.txt_wl_sign.insert("1.0", "Sign this message to join whitelist:\n{address}\nTimestamp: {timestamp}")
        row("Delay (s)", 12)
        self.var_wl_delay = tk.StringVar(value="1.2")
        SoftEntry(form, textvariable=self.var_wl_delay, width=10).grid(row=12, column=1, sticky="w", padx=6, pady=8, ipady=8)
        self.var_wl_stop = tk.BooleanVar(value=False)
        self.var_wl_use_proxy = tk.BooleanVar(value=False)
        self.var_proxy_strict = tk.BooleanVar(value=True)
        opts = tk.Frame(form, bg=PANEL)
        opts.grid(row=13, column=1, sticky="w", padx=6, pady=6)
        tk.Checkbutton(opts, text="Stop on error", variable=self.var_wl_stop, bg=PANEL, fg=TEXT, selectcolor=INPUT_BG, activebackground=PANEL, font=(FONT, 9)).pack(side=tk.LEFT, padx=(0, 16))
        tk.Checkbutton(opts, text="Use proxies", variable=self.var_wl_use_proxy, bg=PANEL, fg=TEXT, selectcolor=INPUT_BG, activebackground=PANEL, font=(FONT, 9)).pack(side=tk.LEFT, padx=(0, 16))
        tk.Checkbutton(opts, text="1 wallet = 1 proxy", variable=self.var_proxy_strict, bg=PANEL, fg=TEXT, selectcolor=INPUT_BG, activebackground=PANEL, font=(FONT, 9)).pack(side=tk.LEFT)
        row("Proxies (optional)", 14)
        self.txt_proxies = tk.Text(form, height=4, bg=INPUT_BG, fg=TEXT, insertbackground=TEXT, relief="flat", highlightthickness=1, highlightbackground=INPUT_BD, highlightcolor=ACCENT, font=(MONO, 9), padx=8, pady=8)
        self.txt_proxies.grid(row=14, column=1, sticky="we", padx=6, pady=8)
        self.lbl_proxy_status = tk.Label(form, text="Webshare proxies optional", bg=PANEL, fg=MUTED, font=(FONT, 8), anchor="w")
        self.lbl_proxy_status.grid(row=15, column=1, sticky="w", padx=6, pady=(0, 8))
        btns = tk.Frame(form, bg=PANEL)
        btns.grid(row=16, column=1, sticky="w", padx=6, pady=14)
        SoftButton(btns, "Start WL", command=self._start_whitelist, kind="accent").pack(side=tk.LEFT, padx=(0, 6))
        SoftButton(btns, "Stop", command=self._stop_whitelist, kind="ghost").pack(side=tk.LEFT, padx=4)
        SoftButton(btns, "Test captcha balance", command=self._test_captcha_balance, kind="ghost").pack(side=tk.LEFT, padx=4)
        self.lbl_wl_status = tk.Label(form, text="Load wallets → configure WL → start.", bg=PANEL, fg=MUTED, font=(FONT, 9), anchor="w")
        self.lbl_wl_status.grid(row=17, column=1, sticky="we", padx=6, pady=(4, 8))
        return wrap

    def _build_settings_page(self, parent: tk.Widget) -> tk.Frame:
        wrap = tk.Frame(parent, bg=BG)
        sc = ScrollFrame(wrap, bg=BG)
        sc.pack(fill=tk.BOTH, expand=True)
        wrap._scroll = sc  # type: ignore
        page = sc.inner

        head = tk.Frame(page, bg=BG)
        head.pack(fill=tk.X, padx=28, pady=(22, 10))
        tk.Label(head, text="NETWORK", bg=BG, fg=ACCENT2, font=(FONT, 8, "bold")).pack(anchor="w")
        tk.Label(head, text="Мережа та RPC", bg=BG, fg=TEXT, font=(TITLE_FONT, 22)).pack(anchor="w", pady=(2, 0))

        card_o, card = self._card(page)
        card_o.pack(fill=tk.BOTH, expand=True, padx=28, pady=(8, 24))
        form = tk.Frame(card, bg=PANEL)
        form.pack(fill=tk.BOTH, expand=True, padx=18, pady=18)
        form.columnconfigure(1, weight=1)

        def row(label, r):
            tk.Label(form, text=label, bg=PANEL, fg="#b7bdc7", font=(FONT, 9, "bold"), anchor="w").grid(row=r, column=0, sticky="w", padx=6, pady=10)

        row("Пресет мережі", 0)
        pcb = ttk.Combobox(form, textvariable=self.var_preset, values=list(NETWORKS.keys()), state="readonly", width=44, font=(FONT, 10))
        pcb.grid(row=0, column=1, sticky="we", padx=6, pady=10)
        pcb.bind("<<ComboboxSelected>>", lambda _e=None: None)

        row("RPC URL", 1)
        SoftEntry(form, textvariable=self.var_rpc, mono=True).grid(row=1, column=1, sticky="we", padx=6, pady=10, ipady=8)
        row("Chain ID", 2)
        SoftEntry(form, textvariable=self.var_chain, width=16).grid(row=2, column=1, sticky="w", padx=6, pady=10, ipady=8)
        SoftButton(form, "Перевірити RPC", command=self._test_rpc, kind="accent").grid(row=3, column=1, sticky="w", padx=6, pady=10)
        return wrap

    def _build_wallets_page(self, parent: tk.Widget) -> tk.Frame:
        wrap = tk.Frame(parent, bg=BG)
        sc = ScrollFrame(wrap, bg=BG)
        sc.pack(fill=tk.BOTH, expand=True)
        wrap._scroll = sc  # type: ignore
        page = sc.inner

        head = tk.Frame(page, bg=BG)
        head.pack(fill=tk.X, padx=28, pady=(22, 10))
        tk.Label(head, text="WALLET MANAGER", bg=BG, fg=ACCENT2, font=(FONT, 8, "bold")).pack(anchor="w")
        tk.Label(head, text="Гаманці та баланси", bg=BG, fg=TEXT, font=(TITLE_FONT, 22)).pack(anchor="w", pady=(2, 0))
        tk.Label(head, text="Імпорт / генерація · coins по RPC · NFT scan + OpenSea/explorer лінки.", bg=BG, fg=MUTED, font=(FONT, 10)).pack(anchor="w", pady=(4, 0))

        card_o, card = self._card(page)
        card_o.pack(fill=tk.BOTH, expand=True, padx=28, pady=(8, 24))

        btns = tk.Frame(card, bg=PANEL)
        btns.pack(fill=tk.X, padx=14, pady=14)
        SoftButton(btns, "Імпорт файлу", command=self._import_file, kind="ghost").pack(side=tk.LEFT, padx=4)
        SoftButton(btns, "З тексту…", command=self._import_text_dialog, kind="ghost").pack(side=tk.LEFT, padx=4)
        SoftButton(btns, "Згенерувати", command=self._generate_dialog, kind="ghost").pack(side=tk.LEFT, padx=4)
        SoftButton(btns, "Експорт", command=self._export_wallets, kind="ghost").pack(side=tk.LEFT, padx=4)
        SoftButton(btns, "Очистити", command=self._clear_wallets, kind="ghost").pack(side=tk.LEFT, padx=4)
        SoftButton(btns, "↻  Coins + NFT", command=self._refresh_balances, kind="accent").pack(side=tk.RIGHT, padx=4)

        self.lbl_wallet_stats = tk.Label(card, text="Гаманців: 0", bg=PANEL, fg=MUTED, font=(FONT, 9), anchor="w")
        self.lbl_wallet_stats.pack(fill=tk.X, padx=18)

        table_fr = tk.Frame(card, bg=PANEL)
        table_fr.pack(fill=tk.BOTH, expand=True, padx=14, pady=14)
        cols = ("#", "address", "balance", "nfts", "links")
        self.tree = ttk.Treeview(table_fr, columns=cols, show="headings", height=18)
        for c, t, w in (("#", "#", 48), ("address", "Address", 360), ("balance", "Coins", 140), ("nfts", "NFTs", 70), ("links", "NFT links", 280)):
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w, anchor="center" if c == "#" else ("e" if c == "balance" else "w"))
        self.tree.bind("<Double-1>", self._on_wallet_row_open)
        sy = ttk.Scrollbar(table_fr, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=sy.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sy.pack(side=tk.RIGHT, fill=tk.Y)
        return wrap

    def _build_twitter_page(self, parent: tk.Widget) -> tk.Frame:
        wrap = tk.Frame(parent, bg=BG)
        sc = ScrollFrame(wrap, bg=BG)
        sc.pack(fill=tk.BOTH, expand=True)
        wrap._scroll = sc  # type: ignore
        page = sc.inner
        head = tk.Frame(page, bg=BG)
        head.pack(fill=tk.X, padx=28, pady=(22, 10))
        tk.Label(head, text="TWITTER / X", bg=BG, fg=ACCENT2, font=(FONT, 8, "bold"), anchor="w").pack(anchor="w")
        tk.Label(head, text="Twitter account manager", bg=BG, fg=TEXT, font=(TITLE_FONT, 22), anchor="w").pack(anchor="w", pady=(2, 0))
        card_o, card = self._card(page)
        card_o.pack(fill=tk.BOTH, expand=True, padx=28, pady=(8, 24))
        form = tk.Frame(card, bg=PANEL)
        form.pack(fill=tk.BOTH, expand=True, padx=16, pady=16)
        form.columnconfigure(0, weight=1)
        tk.Label(form, text="Import: username:auth_token:ct0[:proxy] or auth_token:ct0", bg=PANEL, fg=MUTED, font=(FONT, 8), anchor="w").pack(anchor="w")
        self.txt_tw_import = tk.Text(form, height=5, bg=INPUT_BG, fg=TEXT, insertbackground=TEXT, relief="flat", highlightthickness=1, highlightbackground=INPUT_BD, font=(MONO, 9), padx=8, pady=8)
        self.txt_tw_import.pack(fill=tk.X, pady=(8, 10))
        btns = tk.Frame(form, bg=PANEL)
        btns.pack(fill=tk.X, pady=(0, 10))
        SoftButton(btns, "Import lines", command=self._tw_import_lines, kind="accent").pack(side=tk.LEFT, padx=(0, 6))
        SoftButton(btns, "Verify all", command=self._tw_verify_all, kind="ghost").pack(side=tk.LEFT, padx=4)
        SoftButton(btns, "Delete selected", command=self._tw_delete_selected, kind="ghost").pack(side=tk.LEFT, padx=4)
        SoftButton(btns, "Refresh", command=self._tw_refresh_table, kind="ghost").pack(side=tk.LEFT, padx=4)
        SoftButton(btns, "Run mission", command=self._tw_run_mission, kind="accent").pack(side=tk.RIGHT, padx=4)
        cols = ("user", "proxy", "status", "id")
        self.tw_tree = ttk.Treeview(form, columns=cols, show="headings", height=10)
        for c, t, w in (("user", "@user", 160), ("proxy", "proxy", 220), ("status", "status", 260), ("id", "id", 100)):
            self.tw_tree.heading(c, text=t)
            self.tw_tree.column(c, width=w, anchor="w")
        self.tw_tree.pack(fill=tk.BOTH, expand=True)
        self.lbl_tw_status = tk.Label(form, text="Import Twitter accounts to manage WL missions.", bg=PANEL, fg=MUTED, font=(FONT, 9), anchor="w")
        self.lbl_tw_status.pack(fill=tk.X, pady=(10, 0))
        return wrap

    def _import_file(self) -> None:
        path = filedialog.askopenfilename(title="Private keys / CSV", filetypes=[("Text / CSV", "*.txt *.csv *.keys"), ("All", "*.*")])
        if not path:
            return
        try:
            wallets = load_wallets_from_file(path)
            if wallets:
                self.wallets = wallets
                self._refresh_wallet_table()
                self._show_page("wallets")
                self.log(f"Imported {len(wallets)} wallets", "ok")
        except Exception as e:
            messagebox.showerror("Помилка імпорту", str(e))

    def _import_text_dialog(self) -> None:
        win = tk.Toplevel(self)
        win.title("Вставити private keys")
        win.geometry("560x440")
        win.configure(bg=BG)
        txt = tk.Text(win, bg=INPUT_BG, fg=TEXT, insertbackground=TEXT, font=(MONO, 10), relief="flat")
        txt.pack(fill=tk.BOTH, expand=True, padx=14, pady=14)
        def apply() -> None:
            wallets = parse_private_keys_text(txt.get("1.0", tk.END))
            self.wallets = wallets
            self._refresh_wallet_table()
            self._show_page("wallets")
            win.destroy()
        SoftButton(win, "Завантажити", command=apply, kind="accent").pack(pady=10)

    def _generate_dialog(self) -> None:
        win = tk.Toplevel(self)
        win.title("Згенерувати гаманці")
        win.geometry("380x180")
        win.configure(bg=BG)
        var = tk.StringVar(value="250")
        SoftEntry(win, textvariable=var, width=14).pack(anchor="w", padx=16, ipady=8)
        def go() -> None:
            wallets = generate_wallets(int(var.get().strip() or "1"))
            self.wallets = wallets
            self._refresh_wallet_table()
            self._show_page("wallets")
            win.destroy()
        SoftButton(win, "Згенерувати", command=go, kind="accent").pack(pady=16)

    def _export_wallets(self) -> None:
        if not self.wallets:
            return
        path = filedialog.asksaveasfilename(title="Експорт гаманців", defaultextension=".csv", filetypes=[("CSV", "*.csv"), ("Text", "*.txt")])
        if path:
            export_wallets(self.wallets, path, include_private_keys=True)

    def _clear_wallets(self) -> None:
        self.wallets = []
        self.balances = {}
        self.nfts = {}
        clear_wallets_store()
        self._refresh_wallet_table()

    def _refresh_wallet_table(self) -> None:
        if not hasattr(self, "tree"):
            return
        for i in self.tree.get_children():
            self.tree.delete(i)
        for idx, w in enumerate(self.wallets, start=1):
            bal = self.balances.get(w.address.lower(), "—")
            nft = self.nfts.get(w.address.lower())
            nft_s = nft.short_label() if nft else "—"
            link_s = nft.portfolio_url if nft else "—"
            self.tree.insert("", tk.END, values=(idx, w.address, bal, nft_s, link_s))
        if hasattr(self, "lbl_wallet_stats"):
            self.lbl_wallet_stats.configure(text=f"Гаманців: {len(self.wallets)}")

    def _refresh_balances(self) -> None:
        if not self.wallets:
            return
        rpc = self.var_rpc.get().strip()
        if not rpc:
            messagebox.showwarning("RPC", "Вкажи RPC URL на вкладці Мережа.")
            self._show_page("settings")
            return
        self._balance_busy = True
        def work() -> None:
            try:
                w3 = Web3(Web3.HTTPProvider(rpc, request_kwargs={"timeout": 30}))
                if not w3.is_connected():
                    raise ConnectionError("RPC not connected")
                results = {}
                for w in self.wallets:
                    wei = w3.eth.get_balance(Web3.to_checksum_address(w.address))
                    results[w.address.lower()] = f"{float(w3.from_wei(wei, 'ether')):.6f} ETH"
                nft_map = scan_many([w.address for w in self.wallets], int(self.var_chain.get() or 0), limit_per_wallet=20)
                self.after(0, lambda: self._apply_balance_results(results, nft_map))
            except Exception as e:
                self.after(0, lambda: messagebox.showerror("Баланси", str(e)))
            finally:
                self._balance_busy = False
        threading.Thread(target=work, daemon=True).start()

    def _apply_balance_results(self, results: dict, nft_map: dict) -> None:
        self.balances = results
        self.nfts = nft_map
        self._refresh_wallet_table()

    def _on_wallet_row_open(self, _event=None) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        addr = self.tree.item(sel[0], "values")[1]
        nft = self.nfts.get(addr.lower())
        body = format_nft_summary(nft) if nft else f"Address: {addr}"
        self._show_nft_dialog(addr, body, nft)

    def _show_nft_dialog(self, address: str, body: str, nft: NftScanResult | None) -> None:
        win = tk.Toplevel(self)
        win.title(address)
        txt = tk.Text(win, bg=INPUT_BG, fg=TEXT)
        txt.pack(fill=tk.BOTH, expand=True)
        txt.insert("1.0", body)

    def _tw_refresh_table(self) -> None:
        if not hasattr(self, "tw_tree"):
            return
        for i in self.tw_tree.get_children():
            self.tw_tree.delete(i)
        for a in self.tw_store.accounts:
            self.tw_tree.insert("", tk.END, iid=a.id, values=(a.handle or "?", a.proxy or "direct", (a.last_status or "—") + ((" · " + a.last_error[:40]) if a.last_error else ""), a.id))

    def _tw_import_lines(self) -> None:
        text = self.txt_tw_import.get("1.0", tk.END)
        n = self.tw_store.import_lines(text)
        self._tw_refresh_table()
        self.log(f"Twitter import · {n} accounts", "ok")
        self.lbl_tw_status.configure(text=f"Imported {n} accounts", fg=GREEN)

    def _tw_delete_selected(self) -> None:
        sel = self.tw_tree.selection()
        if not sel:
            return
        for iid in sel:
            self.tw_store.delete(iid)
        self._tw_refresh_table()

    def _tw_verify_all(self) -> None:
        accs = list(self.tw_store.accounts)
        if not accs:
            return
        def work() -> None:
            ok_n = 0
            for a in accs:
                try:
                    r = TwClient(a).verify()
                    a.last_status = "ok" if r.ok else "err"
                    a.last_error = "" if r.ok else r.detail[:120]
                    if r.ok:
                        ok_n += 1
                    self.tw_store.upsert(a)
                except Exception as e:
                    a.last_status = "err"
                    a.last_error = str(e)[:120]
                    self.tw_store.upsert(a)
            self.after(0, self._tw_refresh_table)
            self.after(0, lambda: self.lbl_tw_status.configure(text=f"Verified {ok_n}/{len(accs)}", fg=GREEN if ok_n else ORANGE))
        threading.Thread(target=work, daemon=True).start()

    def _tw_mission_from_form(self) -> TwMission:
        return TwMission(
            target_user=(self.var_tw_target.get() if hasattr(self, "var_tw_target") else "").strip(),
            like_tweet_url=(self.var_tw_like.get() if hasattr(self, "var_tw_like") else "").strip(),
            quote_tweet_url=(self.var_tw_quote_url.get() if hasattr(self, "var_tw_quote_url") else "").strip(),
            quote_text=(self.var_tw_quote_text.get() if hasattr(self, "var_tw_quote_text") else "LFG").strip(),
            comment_tweet_url=(self.var_tw_comment_url.get() if hasattr(self, "var_tw_comment_url") else "").strip(),
            comment_text=(self.var_tw_comment_text.get() if hasattr(self, "var_tw_comment_text") else "").strip(),
            tag_influencers=(self.var_tw_tags.get() if hasattr(self, "var_tw_tags") else "").strip(),
            follow=bool(self.var_tw_do_follow.get()) if hasattr(self, "var_tw_do_follow") else True,
            like=bool(self.var_tw_do_like.get()) if hasattr(self, "var_tw_do_like") else True,
            quote=bool(self.var_tw_do_quote.get()) if hasattr(self, "var_tw_do_quote") else False,
            comment=bool(self.var_tw_do_comment.get()) if hasattr(self, "var_tw_do_comment") else True,
            delay_min=float((self.var_tw_dmin.get() if hasattr(self, "var_tw_dmin") else "3") or 3),
            delay_max=float((self.var_tw_dmax.get() if hasattr(self, "var_tw_dmax") else "8") or 8),
            stop_on_error=bool(self.var_tw_stop_err.get()) if hasattr(self, "var_tw_stop_err") else False,
            workers=int((self.var_tw_workers.get() if hasattr(self, "var_tw_workers") else "1") or 1),
        )

    def _tw_run_mission(self) -> None:
        accs = self.tw_store.enabled_accounts()
        if not accs:
            return
        mission = self._tw_mission_from_form()
        def work() -> None:
            results = run_mission_many(accs, mission, log=self.log, should_stop=lambda: self._tw_stop)
            self.tw_store.save()
            self.after(0, self._tw_refresh_table)
            self.after(0, lambda: self.lbl_tw_status.configure(text=f"Mission done · {sum(1 for r in results if r.ok)}/{len(results)}", fg=GREEN))
        threading.Thread(target=work, daemon=True).start()

    def _tw_stop_run(self) -> None:
        self._tw_stop = True

    def _tw_single(self, kind: str) -> None:
        accs = self.tw_store.enabled_accounts()[:1]
        if not accs:
            return
        def work() -> None:
            for a in accs:
                c = TwClient(a)
                if kind == "follow":
                    r = c.follow((self.var_tw_target.get() if hasattr(self, "var_tw_target") else "").strip())
                elif kind == "like":
                    r = c.like((self.var_tw_like.get() if hasattr(self, "var_tw_like") else "").strip())
                else:
                    r = c.verify()
                self.log(f"[@{a.handle}] {kind} {'OK' if r.ok else 'FAIL'}: {r.detail}")
        threading.Thread(target=work, daemon=True).start()

    def _start_whitelist(self) -> None:
        if not self.wallets:
            messagebox.showwarning("Гаманці", "Спочатку додай гаманці.")
            self._show_page("wallets")
            return
        cfg = WhitelistConfig(
            url=(self.var_wl_url.get() if hasattr(self, "var_wl_url") else "").strip(),
            method=(self.var_wl_method.get() if hasattr(self, "var_wl_method") else "POST").strip().upper(),
            body_template=(self.txt_wl_body.get("1.0", tk.END) if hasattr(self, "txt_wl_body") else "").strip(),
            headers_json=(self.var_wl_headers.get() if hasattr(self, "var_wl_headers") else "{}").strip(),
            captcha_type=(self.var_cap_type.get() if hasattr(self, "var_cap_type") else "none").strip().lower(),
            captcha_sitekey=(self.var_cap_sitekey.get() if hasattr(self, "var_cap_sitekey") else "").strip(),
            captcha_page_url=(self.var_cap_page.get() if hasattr(self, "var_cap_page") else "").strip(),
            captcha_action=(self.var_cap_action.get() if hasattr(self, "var_cap_action") else "submit").strip(),
            captcha_provider=(self.var_cap_provider.get() if hasattr(self, "var_cap_provider") else "2captcha").strip().lower(),
            captcha_api_key=(self.var_cap_key.get() if hasattr(self, "var_cap_key") else "").strip(),
            sign_message=bool(self.var_wl_sign.get()) if hasattr(self, "var_wl_sign") else False,
            sign_message_template=(self.txt_wl_sign.get("1.0", tk.END) if hasattr(self, "txt_wl_sign") else "").strip(),
            delay_seconds=float((self.var_wl_delay.get() if hasattr(self, "var_wl_delay") else "1.2") or 1.2),
            stop_on_error=bool(self.var_wl_stop.get()) if hasattr(self, "var_wl_stop") else False,
            use_proxies=bool(self.var_wl_use_proxy.get()) if hasattr(self, "var_wl_use_proxy") else False,
            proxy_text=(self.txt_proxies.get("1.0", tk.END) if hasattr(self, "txt_proxies") else "").strip(),
            strict_proxy=bool(self.var_proxy_strict.get()) if hasattr(self, "var_proxy_strict") else False,
        )
        if not cfg.url:
            messagebox.showwarning("WL", "Вкажи WL URL.")
            return
        def work() -> None:
            results = register_many(self.wallets, cfg, log=self.log, should_stop=lambda: self._wl_stop)
            ok = sum(1 for r in results if r.ok)
            self.after(0, lambda: self.lbl_wl_status.configure(text=f"WL done · {ok}/{len(results)}", fg=GREEN if ok else ORANGE))
        threading.Thread(target=work, daemon=True).start()

    def _stop_whitelist(self) -> None:
        self._wl_stop = True

    def _test_captcha_balance(self) -> None:
        key = (self.var_cap_key.get() if hasattr(self, "var_cap_key") else "").strip()
        if not key:
            return
        prov = (self.var_cap_provider.get() if hasattr(self, "var_cap_provider") else "2captcha").strip().lower()
        def work() -> None:
            try:
                svc = CaptchaService(CaptchaConfig(provider=prov, api_key=key))
                msg = svc.get_balance()
                self.after(0, lambda: self.lbl_wl_status.configure(text=msg, fg=GREEN))
            except Exception as e:
                self.after(0, lambda: self.lbl_wl_status.configure(text=str(e)[:160], fg=RED))
        threading.Thread(target=work, daemon=True).start()

    def _test_rpc(self) -> None:
        rpc = self.var_rpc.get().strip()
        if not rpc:
            messagebox.showwarning("RPC", "Вкажи RPC URL.")
            return
        try:
            w3 = Web3(Web3.HTTPProvider(rpc, request_kwargs={"timeout": 20}))

            if not w3.is_connected():
                raise ConnectionError("is_connected() == False")
            cid = w3.eth.chain_id
            block = w3.eth.block_number
            self.var_chain.set(str(cid))
            self._rpc_status.set("Local RPC активний")
            self._rpc_detail.set(f"chain {cid} · block #{block:,}")
            self.log(f"RPC OK · chain_id={cid} · block={block}", "ok")
            messagebox.showinfo("RPC OK", f"chain_id={cid}\nblock={block}")
        except Exception as e:
            self._rpc_status.set("RPC offline")
            self._rpc_detail.set(str(e)[:80])
            self.log(f"RPC FAIL: {e}", "err")
            messagebox.showerror("RPC помилка", str(e))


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

    def _drain_logs(self) -> None:
        try:
            while True:
                msg, tag = self._log_q.get_nowait()
                try:
                    self.log_box.configure(state=tk.NORMAL)
                    self.log_box.insert(tk.END, msg + "\n", tag if tag in ("ok", "warn", "err") else "")
                    self.log_box.see(tk.END)
                    self.log_box.configure(state=tk.DISABLED)
                except Exception:
                    pass
        except queue.Empty:
            pass
        self.after(120, self._drain_logs)

    def log(self, msg: str, tag: str = "") -> None:
        self._log_q.put((msg, tag))

    def _autoload_wallets(self) -> None:
        try:
            wallets = load_wallets_store()
            if wallets:
                self.wallets = wallets
                self.log(f"Loaded {len(wallets)} wallets", "ok")
        except Exception as e:
            self.log(f"autoload wallets fail · {e}", "warn")


def run_app() -> None:
    app = MintApp()
    app.mainloop()

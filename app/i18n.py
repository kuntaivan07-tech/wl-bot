"""Minimal EN/RU UI strings."""

from __future__ import annotations

from typing import Dict

STRINGS: Dict[str, Dict[str, str]] = {
    "en": {
        "app_sub": "NFT MULTI-MINTER · SNIPER",
        "nav_mint": "  ✦   New mint",
        "nav_sniper": "  ◎   Sniper / Tasks",
        "nav_wallets": "  ◉   Wallets / Vault",
        "nav_wl": "  ★   Whitelist / WL",
        "nav_scanner": "  ◈   DEX / Scanner",
        "nav_exchange": "  ⇄   Exchange / Gas",
        "nav_bridge": "  ⇋   Bridge / Relay",
        "nav_settings": "  ⚙   Network / RPC",
        "nav_history": "  ▣   Results / History",
        "phase_idle": "Phase: idle",
        "phase_wait": "WAITING phase open…",
        "phase_open": "PHASE OPEN · GO",
        "confirmed": "CONFIRMED",
        "sent_only": "SENT (not success until confirm)",
        "vault_locked": "Vault locked",
        "vault_unlocked": "Vault unlocked",
        "success_rule": "Success = on-chain CONFIRMED only",
    },
    "ru": {
        "app_sub": "NFT MULTI-MINTER · SNIPER",
        "nav_mint": "  ✦   Новый минт",
        "nav_sniper": "  ◎   Снайпер / Задачи",
        "nav_wallets": "  ◉   Кошельки / Vault",
        "nav_wl": "  ★   Whitelist / WL",
        "nav_scanner": "  ◈   DEX / Scanner",
        "nav_exchange": "  ⇄   Биржа / Gas",
        "nav_bridge": "  ⇋   Bridge / Relay",
        "nav_settings": "  ⚙   Сеть / RPC",
        "nav_history": "  ▣   Результаты",
        "phase_idle": "Фаза: idle",
        "phase_wait": "Ожидание открытия фазы…",
        "phase_open": "ФАЗА ОТКРЫТА · GO",
        "confirmed": "ПОДТВЕРЖДЕНО",
        "sent_only": "SENT (успех только после confirm)",
        "vault_locked": "Vault закрыт",
        "vault_unlocked": "Vault открыт",
        "success_rule": "Успех = только on-chain CONFIRMED",
    },
}


class I18n:
    def __init__(self, lang: str = "en") -> None:
        self.lang = lang if lang in STRINGS else "en"

    def set_lang(self, lang: str) -> None:
        self.lang = lang if lang in STRINGS else "en"

    def t(self, key: str) -> str:
        return STRINGS.get(self.lang, STRINGS["en"]).get(key) or STRINGS["en"].get(key) or key

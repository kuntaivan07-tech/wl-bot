"""Encrypted local vault for private keys (password-protected, stays on disk only)."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .wallets import Wallet

DEFAULT_VAULT_PATH = Path("data") / "vault.enc"


@dataclass
class VaultWallet:
    address: str
    private_key: str
    group: str = "A"  # A / B / C
    proxy: str = ""  # optional raw proxy line
    label: str = ""

    def to_wallet(self) -> Wallet:
        return Wallet.from_private_key(self.private_key)


def _kdf(password: str, salt: bytes, iterations: int = 200_000) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations, dklen=32)


def encrypt_blob(password: str, payload: dict) -> dict:
    salt = secrets.token_bytes(16)
    nonce = secrets.token_bytes(12)
    key = _kdf(password, salt)
    aes = AESGCM(key)
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ct = aes.encrypt(nonce, raw, None)
    return {
        "v": 1,
        "kdf": "pbkdf2-sha256",
        "iter": 200_000,
        "salt": base64.b64encode(salt).decode("ascii"),
        "nonce": base64.b64encode(nonce).decode("ascii"),
        "ct": base64.b64encode(ct).decode("ascii"),
    }


def decrypt_blob(password: str, blob: dict) -> dict:
    salt = base64.b64decode(blob["salt"])
    nonce = base64.b64decode(blob["nonce"])
    ct = base64.b64decode(blob["ct"])
    iterations = int(blob.get("iter") or 200_000)
    key = _kdf(password, salt, iterations)
    aes = AESGCM(key)
    try:
        raw = aes.decrypt(nonce, ct, None)
    except Exception as e:
        raise ValueError("Wrong password or corrupted vault") from e
    return json.loads(raw.decode("utf-8"))


class Vault:
    """In-memory unlocked vault; persists encrypted to path."""

    def __init__(self, path: str | Path = DEFAULT_VAULT_PATH) -> None:
        self.path = Path(path)
        self._password: Optional[str] = None
        self.wallets: List[VaultWallet] = []
        self.meta: Dict[str, Any] = {}

    @property
    def unlocked(self) -> bool:
        return self._password is not None

    def exists(self) -> bool:
        return self.path.exists()

    def lock(self) -> None:
        self._password = None
        self.wallets = []
        self.meta = {}

    def create(self, password: str) -> None:
        if len(password) < 6:
            raise ValueError("Password min 6 chars")
        self._password = password
        self.wallets = []
        self.meta = {"created": True}
        self.save()

    def unlock(self, password: str) -> None:
        if not self.path.exists():
            raise FileNotFoundError(f"Vault not found: {self.path}")
        blob = json.loads(self.path.read_text(encoding="utf-8"))
        data = decrypt_blob(password, blob)
        self._password = password
        self.wallets = [VaultWallet(**w) for w in data.get("wallets") or []]
        self.meta = data.get("meta") or {}

    def save(self) -> None:
        if not self._password:
            raise RuntimeError("Vault is locked")
        payload = {
            "wallets": [asdict(w) for w in self.wallets],
            "meta": self.meta,
        }
        blob = encrypt_blob(self._password, payload)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(blob, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)

    def import_wallets(
        self,
        wallets: List[Wallet],
        *,
        group: str = "A",
        proxies: Optional[List[str]] = None,
    ) -> int:
        if not self.unlocked:
            raise RuntimeError("Vault locked")
        seen = {w.address.lower() for w in self.wallets}
        added = 0
        for i, w in enumerate(wallets):
            if w.address.lower() in seen:
                continue
            px = ""
            if proxies and i < len(proxies):
                px = proxies[i] or ""
            self.wallets.append(
                VaultWallet(
                    address=w.address,
                    private_key=w.private_key,
                    group=(group or "A").upper()[:1] or "A",
                    proxy=px,
                )
            )
            seen.add(w.address.lower())
            added += 1
        self.save()
        return added

    def set_group(self, address: str, group: str) -> None:
        g = (group or "A").upper()[:1]
        for w in self.wallets:
            if w.address.lower() == address.lower():
                w.group = g
                break
        self.save()

    def set_proxy(self, address: str, proxy: str) -> None:
        for w in self.wallets:
            if w.address.lower() == address.lower():
                w.proxy = proxy or ""
                break
        self.save()

    def by_group(self, group: Optional[str] = None) -> List[VaultWallet]:
        if not group or group.upper() == "ALL":
            return list(self.wallets)
        g = group.upper()[:1]
        return [w for w in self.wallets if w.group == g]

    def to_runtime_wallets(self, group: Optional[str] = None) -> List[Wallet]:
        return [vw.to_wallet() for vw in self.by_group(group)]

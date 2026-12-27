"""Wallet load / generate helpers."""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Tuple

from eth_account import Account


PRIVATE_KEY_RE = re.compile(r"^(0x)?[0-9a-fA-F]{64}$")


@dataclass(frozen=True)
class Wallet:
    private_key: str
    address: str

    @classmethod
    def from_private_key(cls, raw: str) -> "Wallet":
        key = raw.strip()
        if not key:
            raise ValueError("Empty private key")
        if not PRIVATE_KEY_RE.match(key):
            raise ValueError(f"Invalid private key format: {key[:10]}…")
        if not key.startswith("0x"):
            key = "0x" + key
        acct = Account.from_key(key)
        return cls(private_key=key, address=acct.address)


def generate_wallets(count: int) -> List[Wallet]:
    if count < 1:
        raise ValueError("count must be >= 1")
    if count > 10_000:
        raise ValueError("Refusing to generate more than 10_000 wallets in one go")
    out: List[Wallet] = []
    for _ in range(count):
        acct = Account.create()
        out.append(Wallet(private_key=acct.key.hex(), address=acct.address))
    return out


def parse_private_keys_text(text: str) -> List[Wallet]:
    """Accept one key per line; ignore blanks and # comments."""
    wallets: List[Wallet] = []
    seen = set()
    for line_no, line in enumerate(text.splitlines(), start=1):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        # allow "address,private_key" or "private_key,address"
        if "," in s:
            parts = [p.strip() for p in s.split(",")]
            candidates = [p for p in parts if PRIVATE_KEY_RE.match(p)]
            if not candidates:
                raise ValueError(f"Line {line_no}: no private key found")
            s = candidates[0]
        w = Wallet.from_private_key(s)
        if w.address.lower() in seen:
            continue
        seen.add(w.address.lower())
        wallets.append(w)
    return wallets


def load_wallets_from_file(path: str | Path) -> List[Wallet]:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(str(p))
    text = p.read_text(encoding="utf-8")
    # CSV with header?
    if p.suffix.lower() == ".csv":
        return _load_csv(p)
    return parse_private_keys_text(text)


def _load_csv(path: Path) -> List[Wallet]:
    wallets: List[Wallet] = []
    seen = set()
    with path.open(newline="", encoding="utf-8") as f:
        sample = f.read(2048)
        f.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample)
        except csv.Error:
            dialect = csv.excel
        reader = csv.DictReader(f, dialect=dialect)
        if reader.fieldnames:
            fields = {h.lower().strip(): h for h in reader.fieldnames if h}
            key_col = None
            for candidate in ("private_key", "privatekey", "pk", "key", "secret"):
                if candidate in fields:
                    key_col = fields[candidate]
                    break
            if key_col:
                for row in reader:
                    raw = (row.get(key_col) or "").strip()
                    if not raw:
                        continue
                    w = Wallet.from_private_key(raw)
                    if w.address.lower() in seen:
                        continue
                    seen.add(w.address.lower())
                    wallets.append(w)
                return wallets
        f.seek(0)
        return parse_private_keys_text(f.read())


def export_wallets(
    wallets: Sequence[Wallet],
    path: str | Path,
    *,
    include_private_keys: bool = True,
) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8", newline="") as f:
        if p.suffix.lower() == ".csv":
            writer = csv.writer(f)
            if include_private_keys:
                writer.writerow(["address", "private_key"])
                for w in wallets:
                    writer.writerow([w.address, w.private_key])
            else:
                writer.writerow(["address"])
                for w in wallets:
                    writer.writerow([w.address])
        else:
            for w in wallets:
                if include_private_keys:
                    f.write(f"{w.private_key}  # {w.address}\n")
                else:
                    f.write(f"{w.address}\n")


def summarize_wallets(wallets: Iterable[Wallet]) -> Tuple[int, Optional[str], Optional[str]]:
    lst = list(wallets)
    if not lst:
        return 0, None, None
    return len(lst), lst[0].address, lst[-1].address


DEFAULT_WALLETS_STORE = Path("data") / "wallets_store.json"


def save_wallets_store(
    wallets: Sequence[Wallet],
    path: str | Path = DEFAULT_WALLETS_STORE,
) -> Path:
    """Persist runtime wallets so they reload on next app start."""
    import json

    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": 1,
        "count": len(wallets),
        "wallets": [
            {"address": w.address, "private_key": w.private_key} for w in wallets
        ],
    }
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(p)
    return p


def load_wallets_store(path: str | Path = DEFAULT_WALLETS_STORE) -> List[Wallet]:
    """Load wallets saved by the app. Missing/corrupt file => empty list."""
    import json

    p = Path(path)
    if not p.exists():
        return []
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return []
    out: List[Wallet] = []
    seen = set()
    rows = data.get("wallets") if isinstance(data, dict) else data
    if not isinstance(rows, list):
        return []
    for row in rows:
        try:
            if isinstance(row, str):
                raw = row
            elif isinstance(row, dict):
                raw = (row.get("private_key") or row.get("pk") or "").strip()
            else:
                continue
            if not raw:
                continue
            w = Wallet.from_private_key(raw)
            if w.address.lower() in seen:
                continue
            seen.add(w.address.lower())
            out.append(w)
        except Exception:
            continue
    return out


def clear_wallets_store(path: str | Path = DEFAULT_WALLETS_STORE) -> None:
    p = Path(path)
    if p.exists():
        try:
            p.unlink()
        except OSError:
            save_wallets_store([], path)


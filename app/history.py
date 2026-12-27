"""Run history + JSON/CSV export with explorer links."""

from __future__ import annotations

import csv
import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

HISTORY_DIR = Path("data") / "runs"


@dataclass
class RunRecord:
    run_id: str
    kind: str  # sniper | mint | wl | bridge
    started: float
    finished: float = 0.0
    task_name: str = ""
    chain_id: int = 0
    contract: str = ""
    confirmed: int = 0
    sent: int = 0
    failed: int = 0
    total: int = 0
    rows: List[Dict[str, Any]] = field(default_factory=list)
    log_lines: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def new_run_id() -> str:
    return time.strftime("%Y%m%d_%H%M%S") + f"_{int(time.time() * 1000) % 1000:03d}"


def save_run(rec: RunRecord) -> Path:
    HISTORY_DIR.mkdir(parents=True, exist_ok=True)
    rec.finished = rec.finished or time.time()
    base = HISTORY_DIR / rec.run_id
    json_path = Path(str(base) + ".json")
    csv_path = Path(str(base) + ".csv")
    json_path.write_text(json.dumps(rec.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    if rec.rows:
        keys = list(rec.rows[0].keys())
        with csv_path.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=keys)
            w.writeheader()
            for row in rec.rows:
                w.writerow(row)
    if rec.log_lines:
        Path(str(base) + ".log").write_text("\n".join(rec.log_lines), encoding="utf-8")
    # index
    idx_path = HISTORY_DIR / "index.json"
    idx = []
    if idx_path.exists():
        try:
            idx = json.loads(idx_path.read_text(encoding="utf-8"))
        except Exception:
            idx = []
    idx.insert(
        0,
        {
            "run_id": rec.run_id,
            "kind": rec.kind,
            "started": rec.started,
            "finished": rec.finished,
            "task_name": rec.task_name,
            "confirmed": rec.confirmed,
            "sent": rec.sent,
            "failed": rec.failed,
            "total": rec.total,
            "json": str(json_path),
            "csv": str(csv_path) if rec.rows else "",
        },
    )
    idx_path.write_text(json.dumps(idx[:200], indent=2), encoding="utf-8")
    return json_path


def list_runs(limit: int = 50) -> List[dict]:
    idx_path = HISTORY_DIR / "index.json"
    if not idx_path.exists():
        return []
    try:
        idx = json.loads(idx_path.read_text(encoding="utf-8"))
        return list(idx)[:limit]
    except Exception:
        return []


def sniper_rows_from_results(results: list, explorer_tpl: str = "") -> List[Dict[str, Any]]:
    rows = []
    for r in results:
        tx = getattr(r, "tx_hash", None) or ""
        exp = getattr(r, "explorer_tx", "") or ""
        if not exp and tx and explorer_tpl:
            try:
                exp = explorer_tpl.format(tx=tx)
            except Exception:
                exp = explorer_tpl.replace("{tx}", tx)
        rows.append(
            {
                "address": r.wallet.address,
                "status": r.status,
                "ok_confirmed": bool(r.ok and r.status == "CONFIRMED"),
                "tx_hash": tx,
                "explorer": exp,
                "error": r.error or "",
                "gas_used": r.gas_used or "",
                "proxy": r.proxy_label or "",
                "phase": r.phase_name or "",
            }
        )
    return rows

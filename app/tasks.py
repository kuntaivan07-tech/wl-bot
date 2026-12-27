"""Mint tasks — save / edit / duplicate / queue."""

from __future__ import annotations

import json
import time
import uuid
from copy import deepcopy
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

TASKS_PATH = Path("data") / "mint_tasks.json"


@dataclass
class MintTask:
    id: str
    name: str
    rpc_url: str = ""
    chain_id: int = 0
    contract: str = ""
    abi_json: str = ""
    function_name: str = "mint"
    args_text: str = "{quantity}"
    quantity: int = 1
    value: str = "0"
    gas_limit: int = 300000
    max_fee_gwei: float = 0.0
    priority_gwei: float = 0.05
    gas_price_gwei: float = 0.0
    workers: int = 1
    delay: float = 0.3
    group: str = "ALL"  # wallet group filter
    # sniper
    phase_open_ts: float = 0.0  # unix wall clock; 0 = immediate
    phase_name: str = "public"
    opensea_url: str = ""
    opensea_slug: str = ""
    pre_sim: bool = True
    wait_confirm: bool = True  # success only after receipt
    confirm_timeout: int = 180
    use_proxies: bool = False
    notes: str = ""
    created: float = field(default_factory=lambda: time.time())
    updated: float = field(default_factory=lambda: time.time())

    def touch(self) -> None:
        self.updated = time.time()


class TaskStore:
    def __init__(self, path: str | Path = TASKS_PATH) -> None:
        self.path = Path(path)
        self.tasks: List[MintTask] = []
        self.load()

    def load(self) -> None:
        if not self.path.exists():
            self.tasks = []
            return
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.tasks = [MintTask(**t) for t in data.get("tasks") or []]

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"tasks": [asdict(t) for t in self.tasks]}
        self.path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    def list(self) -> List[MintTask]:
        return list(self.tasks)

    def get(self, task_id: str) -> Optional[MintTask]:
        for t in self.tasks:
            if t.id == task_id:
                return t
        return None

    def upsert(self, task: MintTask) -> MintTask:
        task.touch()
        for i, t in enumerate(self.tasks):
            if t.id == task.id:
                self.tasks[i] = task
                self.save()
                return task
        self.tasks.append(task)
        self.save()
        return task

    def create(self, name: str = "New mint task", **kwargs: Any) -> MintTask:
        t = MintTask(id=str(uuid.uuid4())[:8], name=name, **kwargs)
        self.tasks.append(t)
        self.save()
        return t

    def duplicate(self, task_id: str) -> Optional[MintTask]:
        src = self.get(task_id)
        if not src:
            return None
        d = deepcopy(src)
        d.id = str(uuid.uuid4())[:8]
        d.name = (src.name or "task") + " (copy)"
        d.created = time.time()
        d.touch()
        self.tasks.append(d)
        self.save()
        return d

    def delete(self, task_id: str) -> bool:
        before = len(self.tasks)
        self.tasks = [t for t in self.tasks if t.id != task_id]
        if len(self.tasks) != before:
            self.save()
            return True
        return False

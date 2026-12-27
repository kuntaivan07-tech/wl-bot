#!/usr/bin/env python3
"""
Si4enn Soft — simple WL registration + Twitter activity tool.

Запуск:
    pip install -r requirements.txt
    python main.py
"""

from __future__ import annotations

import sys


def main() -> int:
    try:
        from app.gui import run_app
    except ModuleNotFoundError as e:
        missing = getattr(e, "name", str(e))
        print(
            f"Не вистачає залежності: {missing}\n"
            f"Встанови:  pip install -r requirements.txt\n"
            f"Потрібен Python 3.10+ з tkinter.",
            file=sys.stderr,
        )
        return 1

    run_app()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""QuoteSpring — один прогон сбора котировок с записью лога.

Запуск: python tools/scheduled_collect.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from datetime import datetime, timezone

from quotespring.collector import collect_once

LOG_FILE = Path(__file__).parent.parent / "data" / "collect.log"


def main() -> None:
    LOG_FILE.parent.mkdir(exist_ok=True)
    records = collect_once()
    n_ok = sum(1 for r in records if "error" not in r)
    n_err = sum(1 for r in records if "error" in r)
    ts = datetime.now(timezone.utc).isoformat()
    line = f"{ts}\tn_ok={n_ok}\tn_err={n_err}\n"
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line)
    print(line, end="")


if __name__ == "__main__":
    main()
    sys.exit(0)

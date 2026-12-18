"""Recorded Swiggy answers: written in DATA_MODE=live, read in DATA_MODE=replay (and as live
mode's fallback when Swiggy can't answer).

    app/data/live_fixtures/search/biryani.json      one search word
    app/data/live_fixtures/menu/132460.json         one restaurant's menu (all pages)
    app/data/live_fixtures/coupons/132460.json      one restaurant's coupons

The folder is git-ignored: it holds real Swiggy listings. It never holds anything about the
user: no address, no address id, no GPS point (a search is stored under its word only).
"""
import json
import re
import time
from pathlib import Path
from typing import Any, Optional

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "data" / "live_fixtures"
UNSAFE = re.compile(r"[^a-z0-9_-]+")


class Fixtures:
    def __init__(self, folder: Path = FIXTURES_DIR):
        self.folder = Path(folder)

    def path(self, kind: str, key: str) -> Path:
        name = UNSAFE.sub("-", str(key).lower()).strip("-") or "blank"  # "Chicken Roll" -> chicken-roll
        return self.folder / kind / f"{name}.json"

    def save(self, kind: str, key: str, data: Any) -> None:
        path = self.path(kind, key)
        path.parent.mkdir(parents=True, exist_ok=True)
        # Real wall-clock time: when the file was written (not campus/demo time).
        record = {"kind": kind, "key": key, "recorded_at": time.strftime("%Y-%m-%d %H:%M"), "data": data}
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
        temporary.replace(path)  # swap in whole, so a reader never sees half a file

    def load(self, kind: str, key: str) -> Optional[Any]:
        path = self.path(kind, key)
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))["data"]

    def load_all(self, kind: str) -> list[Any]:
        """Every recording of one kind, e.g. all searches (replay's own search, Phase 6.7)."""
        folder = self.folder / kind
        if not folder.exists():
            return []
        return [json.loads(path.read_text(encoding="utf-8"))["data"] for path in sorted(folder.glob("*.json"))]

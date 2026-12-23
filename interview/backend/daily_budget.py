"""Daily spend caps for the paid upstream APIs (Groq).

Per-IP rate limits live in preview_limits.py; these caps protect the wallet when
many different IPs hit the public preview. Counts persist to a small JSON file
so a container restart doesn't hand out a fresh day's budget.
"""
import json
import os
import threading
from datetime import date


class DailyBudget:
    def __init__(self, path: str, caps: dict[str, int]):
        self.path = path
        self.caps = caps
        self.lock = threading.Lock()
        self.day = date.today().isoformat()
        self.counts: dict[str, int] = {}
        try:
            with open(path, encoding="utf-8") as f:
                saved = json.load(f)
            if saved.get("day") == self.day:
                self.counts = saved.get("counts", {})
        except (OSError, ValueError):
            pass

    def _roll(self):
        today = date.today().isoformat()
        if today != self.day:
            self.day, self.counts = today, {}

    def take(self, name: str) -> bool:
        """Spend one unit of `name`. False when today's cap is used up."""
        with self.lock:
            self._roll()
            used = self.counts.get(name, 0)
            if used >= self.caps.get(name, 0):
                return False
            self.counts[name] = used + 1
            try:
                os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
                with open(self.path, "w", encoding="utf-8") as f:
                    json.dump({"day": self.day, "counts": self.counts}, f)
            except OSError:
                pass
            return True

    def refund(self, name: str):
        """Give back a unit when the upstream call never happened."""
        with self.lock:
            if self.counts.get(name, 0) > 0:
                self.counts[name] -= 1

    def snapshot(self) -> dict:
        with self.lock:
            self._roll()
            return {k: {"used": self.counts.get(k, 0), "cap": cap} for k, cap in self.caps.items()}

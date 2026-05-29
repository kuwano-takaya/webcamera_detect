"""CSV logger for gesture operation events."""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path
from typing import Optional


FIELDNAMES = [
    "timestamp",
    "gesture",
    "action",
    "confidence_or_score",
    "control_mode",
]


class GestureEventLogger:
    """Append operation events to a small CSV log."""

    def __init__(self, path: str) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            with self.path.open("w", encoding="utf-8", newline="") as file:
                writer = csv.DictWriter(file, fieldnames=FIELDNAMES)
                writer.writeheader()

    def log_event(
        self,
        gesture: Optional[str],
        action: str,
        confidence_or_score: Optional[float],
        control_mode: bool,
    ) -> None:
        """Append one operation event."""
        with self.path.open("a", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=FIELDNAMES)
            writer.writerow(
                {
                    "timestamp": datetime.now().isoformat(timespec="seconds"),
                    "gesture": gesture or "",
                    "action": action,
                    "confidence_or_score": (
                        "" if confidence_or_score is None else f"{confidence_or_score:.3f}"
                    ),
                    "control_mode": "ON" if control_mode else "OFF",
                }
            )

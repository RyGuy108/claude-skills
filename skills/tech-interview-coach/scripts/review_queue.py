"""Spaced review of weak spots.

Every missed problem, shaky concept or weak story becomes a card. A card sits in
a box; each box has a wait before the card is due again. A clean solve moves the
card up a box, a miss sends it back to box 1, and a card that is solved cleanly
from the last box is retired. This is a Leitner schedule: simple enough to
explain to the candidate and to check by hand.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from pathlib import Path

# Days to wait before a card in box N (index N-1) is due again.
INTERVALS = (1, 3, 7, 14, 30)
GRADES = ("miss", "shaky", "clean")
KINDS = ("coding", "debugging", "practical", "design", "decomposition", "learning",
         "quant", "behavioral", "product", "concept", "other")


@dataclass
class Card:
    id: str
    title: str
    kind: str
    source: str = ""          # where the item came from: a link, an exercise name, a mock date
    note: str = ""            # what went wrong, in a line, so the next review targets it
    tags: list[str] = field(default_factory=list)
    box: int = 1
    due: str = ""
    added: str = ""
    history: list[dict] = field(default_factory=list)
    retired: bool = False


class Queue:
    def __init__(self, path: Path):
        self.path = path
        self.cards: dict[str, Card] = {}
        if path.is_file():
            raw = json.loads(path.read_text() or "{}")
            for item in raw.get("cards", []):
                card = Card(**item)
                self.cards[card.id] = card

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = {"version": 1, "cards": [asdict(c) for c in self.cards.values()]}
        self.path.write_text(json.dumps(data, indent=2) + "\n")

    def _next_id(self) -> str:
        n = 1 + max((int(c.id[1:]) for c in self.cards.values() if c.id[1:].isdigit()), default=0)
        return f"R{n:03d}"

    def add(self, title: str, kind: str, today: date, source: str = "", note: str = "",
            tags: list[str] | None = None) -> Card:
        if kind not in KINDS:
            raise ValueError(f"kind must be one of {', '.join(KINDS)}")
        for card in self.cards.values():
            if not card.retired and card.title.strip().lower() == title.strip().lower():
                # Missing the same thing again resets it instead of duplicating it.
                return self.grade(card.id, "miss", today, note or "missed again")
        card = Card(id=self._next_id(), title=title, kind=kind, source=source, note=note,
                    tags=tags or [], box=1, due=(today + timedelta(days=INTERVALS[0])).isoformat(),
                    added=today.isoformat())
        self.cards[card.id] = card
        return card

    def grade(self, card_id: str, grade: str, today: date, note: str = "") -> Card:
        if grade not in GRADES:
            raise ValueError(f"grade must be one of {', '.join(GRADES)}")
        if card_id not in self.cards:
            raise ValueError(f"no card with id {card_id}")
        card = self.cards[card_id]
        if card.retired:
            raise ValueError(f"{card_id} is retired")
        if grade == "clean":
            if card.box >= len(INTERVALS):
                card.retired = True
            else:
                card.box += 1
        elif grade == "miss":
            card.box = 1
        # "shaky" keeps the box, so the card comes back after the same wait.
        if not card.retired:
            card.due = (today + timedelta(days=INTERVALS[card.box - 1])).isoformat()
        if note:
            card.note = note
        card.history.append({"date": today.isoformat(), "grade": grade, "box": card.box})
        return card

    def due(self, today: date, kind: str | None = None, limit: int | None = None) -> list[Card]:
        cards = [c for c in self.cards.values()
                 if not c.retired and c.due and date.fromisoformat(c.due) <= today
                 and (kind is None or c.kind == kind)]
        # Most overdue first, then the lowest box (the weakest items).
        cards.sort(key=lambda c: (c.due, c.box, c.id))
        return cards[:limit] if limit else cards

    def summary(self, today: date) -> dict:
        active = [c for c in self.cards.values() if not c.retired]
        upcoming = sorted((c for c in active if date.fromisoformat(c.due) > today), key=lambda c: c.due)
        return {
            "active": len(active),
            "retired": sum(c.retired for c in self.cards.values()),
            "due_now": len(self.due(today)),
            "next_due": upcoming[0].due if upcoming else None,
            "by_kind": {k: sum(c.kind == k for c in active) for k in KINDS if any(c.kind == k for c in active)},
        }

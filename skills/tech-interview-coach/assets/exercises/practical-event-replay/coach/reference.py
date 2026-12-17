"""Coach-only reference solution for practical-event-replay (all four stages).

Keeps every accepted event and recomputes from scratch in (ts, id) order. That
is the simplest design that is always correct when events arrive late; the
stage 4 follow-up is where incremental snapshots come in.
"""
import json
from bisect import bisect_right

TYPES = {"deposit", "withdraw", "transfer"}


class Replayer:
    def __init__(self):
        self._events = {}
        self._malformed = 0
        self._dirty = True
        self._balances, self._rejected, self._history = {}, [], {}

    def load(self, lines):
        for line in lines:
            if not line.strip():
                continue
            event = self._parse(line)
            if event is None:
                self._malformed += 1
            elif event["id"] not in self._events:
                self._events[event["id"]] = event
                self._dirty = True

    def _parse(self, line):
        try:
            e = json.loads(line)
        except ValueError:
            return None
        if not isinstance(e, dict) or not all(k in e for k in ("id", "type", "account", "amount", "ts")):
            return None
        amount = e["amount"]
        if e["type"] not in TYPES or not isinstance(amount, int) or isinstance(amount, bool) or amount <= 0:
            return None
        if e["type"] == "transfer" and (not e.get("to") or e["to"] == e["account"]):
            return None
        e["id"] = str(e["id"])
        return e

    def _replay(self):
        if not self._dirty:
            return
        bal, rejected, history = {}, [], {}

        def change(acct, delta, e):
            bal[acct] = bal.get(acct, 0) + delta
            history.setdefault(acct, []).append((e["ts"], e["id"], delta, bal[acct]))

        for e in sorted(self._events.values(), key=lambda e: (e["ts"], e["id"])):
            a = e["account"]
            if e["type"] == "deposit":
                change(a, e["amount"], e)
                continue
            bal.setdefault(a, 0)
            if bal[a] < e["amount"]:
                rejected.append((e["id"], "insufficient_funds"))
                continue
            change(a, -e["amount"], e)
            if e["type"] == "transfer":
                change(e["to"], e["amount"], e)
        self._balances, self._rejected, self._history = bal, rejected, history
        self._dirty = False

    def balances(self):
        self._replay()
        return dict(self._balances)

    def malformed_count(self):
        return self._malformed

    def rejected(self):
        self._replay()
        return list(self._rejected)

    def balance_at(self, account, ts):
        self._replay()
        rows = self._history.get(account, [])
        i = bisect_right([r[0] for r in rows], ts)
        return rows[i - 1][3] if i else 0

    def statement(self, account):
        self._replay()
        return list(self._history.get(account, []))

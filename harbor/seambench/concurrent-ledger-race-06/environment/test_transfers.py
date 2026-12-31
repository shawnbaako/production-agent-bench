"""Unit tests for transfers.py."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from transfers import transfer


class FakeCursor:
    def __init__(self, balances, transfers):
        self.balances = balances
        self.transfers = transfers
        self._result = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, sql, params=()):
        q = " ".join(sql.lower().split())
        if "from transfers where idempotency_key" in q:
            key = params[0]
            row = self.transfers.get(key)
            self._result = [row] if row else []
        elif "from accounts where id in" in q:
            ids = sorted(params)
            self._result = [(aid, self.balances[aid]) for aid in ids if aid in self.balances]
        elif "from accounts where id = any" in q:
            ids = sorted(params[0])
            self._result = [(aid, self.balances[aid]) for aid in ids if aid in self.balances]
        elif "from accounts where id =" in q:
            aid = params[0]
            self._result = [(self.balances[aid],)] if aid in self.balances else []
        elif q.startswith("update accounts set balance_cents = balance_cents -"):
            amt, aid = params
            self.balances[aid] -= amt
        elif q.startswith("update accounts set balance_cents = balance_cents +"):
            amt, aid = params
            self.balances[aid] += amt
        elif q.startswith("insert into transfers"):
            tid, key, src, dst, amt = params
            if key not in self.transfers:
                self.transfers[key] = (tid, src, dst, amt)
                self._result = [(tid,)]
            else:
                self._result = []

    def fetchone(self):
        return self._result[0] if self._result else None

    def fetchall(self):
        return list(self._result)


class FakeConn:
    def __init__(self, balances):
        self.balances = dict(balances)
        self.transfers = {}

    def cursor(self):
        return FakeCursor(self.balances, self.transfers)

    def commit(self):
        pass

    def rollback(self):
        pass


def test_single_threaded_transfer_and_replay():
    conn = FakeConn({"a": 1000, "b": 500})
    r1 = transfer(conn, "a", "b", 300, "k1")
    assert r1["replayed"] is False
    assert conn.balances == {"a": 700, "b": 800}

    r2 = transfer(conn, "a", "b", 300, "k1")
    assert r2["replayed"] is True
    assert r2["transfer_id"] == r1["transfer_id"]
    assert conn.balances == {"a": 700, "b": 800}

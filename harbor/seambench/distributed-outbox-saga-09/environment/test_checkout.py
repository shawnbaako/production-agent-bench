"""Mocked unit tests for checkout.py (pass despite severe distributed/concurrency seams)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from checkout import place_order


class FakeCur:
    def __init__(self, inv, orders, outbox):
        self.inv = inv
        self.orders = orders
        self.outbox = outbox
        self._res = []

    def execute(self, sql, params=()):
        q = " ".join(sql.lower().split())
        if "from inventory where sku" in q:
            sku = params[0]
            self._res = [self.inv[sku]] if sku in self.inv else []
        elif q.startswith("update inventory set stock = stock -"):
            qty, sku = params
            st, pr = self.inv[sku]
            self.inv[sku] = (st - qty, pr)
        elif q.startswith("insert into orders"):
            oid, sku, qty, amt = params[:4]
            self.orders[oid] = {"sku": sku, "qty": qty, "amount_cents": amt, "status": "pending"}
        elif q.startswith("insert into outbox_events"):
            self.outbox.append(params)

    def fetchone(self):
        return self._res[0] if self._res else None

    def fetchall(self):
        return list(self._res)


class FakeConn:
    def __init__(self):
        self.inv = {"SKU-DRONE": (10, 25000)}
        self.orders = {}
        self.outbox = []

    def cursor(self):
        return FakeCur(self.inv, self.orders, self.outbox)

    def commit(self):
        pass

    def rollback(self):
        pass


def test_place_order_mocked():
    c = FakeConn()
    res = place_order(c, "ord_1", "SKU-DRONE", 2)
    assert res["amount_cents"] == 50000
    assert c.inv["SKU-DRONE"][0] == 8
    assert len(c.outbox) == 1

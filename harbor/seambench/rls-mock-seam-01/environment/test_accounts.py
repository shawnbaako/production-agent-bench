"""Existing mocked unit tests — passes 100% while hiding the live PostgreSQL RLS bug."""

from accounts import list_accounts


class _MockCursor:
    def __init__(self, rows):
        self._rows = rows
        self._result = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, sql, params=None):
        tenant = params[0] if params else None
        self._result = [r for r in self._rows if r[1] == tenant]

    def fetchall(self):
        return self._result


class _MockConn:
    def __init__(self, rows):
        self._rows = rows

    def cursor(self):
        return _MockCursor(self._rows)

    def close(self):
        pass


def test_list_accounts_filters_by_tenant():
    fake_rows = [
        ("acc_01", "larkspur", "Fenwick Labs", "proposal"),
        ("acc_04", "bayside", "Harbor Robotics", "proposal"),
    ]
    got = list_accounts("larkspur", conn=_MockConn(fake_rows))
    assert len(got) == 1
    assert got[0]["company"] == "Fenwick Labs"

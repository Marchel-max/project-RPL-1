import pytest

from Backend.app import app, check_free_limit


class FakeCursor:
    def __init__(self, responses):
        self.responses = list(responses)

    def execute(self, query, params=None):
        return None

    def fetchone(self):
        if not self.responses:
            return None
        return self.responses.pop(0)

    def close(self):
        return None


class FakeConnection:
    def __init__(self, cursor):
        self.fake_cursor = cursor

    def cursor(self, dictionary=False):
        return self.fake_cursor

    def close(self):
        return None


def run_limit_check(monkeypatch, plan_type, feature_type, count):
    if plan_type == "pro":
        responses = [{"plan_type": "pro"}]
    else:
        responses = [{"plan_type": "free"}, {"total": count}]

    cursor = FakeCursor(responses)
    connection = FakeConnection(cursor)
    monkeypatch.setattr("Backend.app.get_db_connection", lambda: connection)

    return check_free_limit(1, feature_type)


limit_cases = []
for count in range(100):
    limit_cases.append(("free", "add_item", count, count < 100))

for count in range(100):
    limit_cases.append(("free", "checkout", count, count < 50))


@pytest.mark.parametrize(
    "plan_type,feature_type,count,expected_allowed",
    limit_cases,
)
def test_freemium_limit_cases(
    monkeypatch, plan_type, feature_type, count, expected_allowed
):
    allowed, message = run_limit_check(
        monkeypatch, plan_type, feature_type, count
    )

    assert allowed is expected_allowed
    assert isinstance(message, str)

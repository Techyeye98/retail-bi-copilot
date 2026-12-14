import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parents[1]))
from core.guardrails import check_sql


def test_select_allowed():
    assert check_sql("SELECT region, SUM(sales) FROM orders GROUP BY region;")


@pytest.mark.parametrize("bad", [
    "DELETE FROM orders",
    "DROP TABLE orders",
    "SELECT 1; DROP TABLE orders",
    "UPDATE orders SET sales = 0",
])
def test_writes_blocked(bad):
    with pytest.raises(ValueError):
        check_sql(bad)

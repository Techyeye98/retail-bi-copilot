import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parents[1]))
from core.guardrails import check_sql


@pytest.mark.parametrize("good", [
    "SELECT region, SUM(sales) FROM orders GROUP BY region;",
    "WITH t AS (SELECT region, SUM(sales) AS s FROM orders GROUP BY region) SELECT * FROM t",
    "SELECT REPLACE(product_name, ',', '') FROM orders",
    "SELECT * FROM orders WHERE product_name LIKE '%Drop%'",
])
def test_read_only_allowed(good):
    assert check_sql(good)


@pytest.mark.parametrize("bad", [
    "INSERT INTO orders (sales) VALUES (1)",
    "DELETE FROM orders",
    "DROP TABLE orders",
    "SELECT 1; DROP TABLE orders",
    "UPDATE orders SET sales = 0",
    "WITH t AS (SELECT 1) DELETE FROM orders",
    "REPLACE INTO orders (sales) VALUES (1)",
])
def test_writes_blocked(bad):
    with pytest.raises(ValueError):
        check_sql(bad)

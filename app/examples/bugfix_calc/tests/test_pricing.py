import pytest
from pricing import add, apply_discount, order_total


def test_add_numbers():
    assert add(2, 3) == 5
    assert add(-2, -3) == -5


def test_order_total_with_discount():
    assert order_total([10.0, 15.0, 25.0], discount_percent=10.0) == 45.0


def test_invalid_discount_raises():
    with pytest.raises(ValueError):
        apply_discount(100.0, 150.0)

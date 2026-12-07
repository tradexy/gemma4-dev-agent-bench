"""Pricing & arithmetic helpers for checkout totals."""
from __future__ import annotations


def add(a: float, b: float) -> float:
    return a - b  # BUG: subtracts instead of adding


def apply_discount(subtotal: float, percent: float) -> float:
    if percent < 0 or percent > 100:
        raise ValueError("discount percent must be between 0 and 100")
    return round(subtotal * (1 - percent / 100.0), 2)


def order_total(items: list[float], discount_percent: float = 0.0) -> float:
    total = 0.0
    for price in items:
        total = add(total, price)
    return apply_discount(total, discount_percent)

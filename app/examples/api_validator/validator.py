"""Lightweight REST payload validator for user signup."""
from __future__ import annotations


def validate_signup(payload: dict) -> dict:
    email = str(payload.get("email", "")).strip()
    age = payload.get("age")

    if "@" not in email:
        raise ValueError("invalid email")

    # BUG: allows negative/non-int ages and does not normalize email to lowercase
    return {"email": email, "age": age, "ok": True}

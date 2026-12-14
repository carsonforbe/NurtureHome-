"""Telephone helpers for call-back links.

The portal never places a call itself. It gives a ``tel:`` link, and the patient's own phone
dials the number. This module turns a stored number into the one form a phone can dial, or
returns an empty string when the number cannot be dialled safely.
"""
import re

E164 = re.compile(r"^\+\d{9,15}$")


def dial_number(value: str) -> str:
    """Return an international number, or "" when the value is missing or unclear."""
    raw = (value or "").strip()
    if not raw:
        return ""
    # Keep an optional leading plus, then digits only.
    leading_plus = raw.startswith("+")
    digits = re.sub(r"\D", "", raw)
    if not digits:
        return ""
    if leading_plus:
        number = "+" + digits
    elif digits.startswith("00"):
        number = "+" + digits[2:]
    elif digits.startswith("0") and len(digits) == 10:
        number = "+254" + digits[1:]
    elif digits.startswith("254") and len(digits) == 12:
        number = "+" + digits
    else:
        number = "+" + digits
    return number if E164.match(number) else ""


def call_link(value: str) -> str:
    """Return a ``tel:`` link for a stored number, or "" when there is nothing to dial."""
    number = dial_number(value)
    return f"tel:{number}" if number else ""

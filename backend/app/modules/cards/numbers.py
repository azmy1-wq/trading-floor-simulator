"""The number of a demonstration card.

It looks like a card number, but its check digit is wrong on purpose. Every
shop and bank refuses such a number, so it can never be someone's real card.
"""

import hashlib
import hmac

from app.core.encryption import derive_key


def check_digit(digits: str) -> int:
    """The Luhn check digit of the first 15 digits."""
    total = 0
    for index, digit in enumerate(reversed(digits)):
        value = int(digit) * (2 if index % 2 == 0 else 1)
        total += value - 9 if value > 9 else value
    return -total % 10


def _digits(user_id: int, purpose: str, count: int) -> str:
    key = derive_key("demo-card")
    code = hmac.new(key, f"{purpose}:{user_id}".encode(), hashlib.sha256).digest()
    return str(int.from_bytes(code)).zfill(80)[-count:]


def card_number(user_id: int) -> str:
    start = "5" + _digits(user_id, "number", 14)
    return start + str((check_digit(start) + 5) % 10)


def security_code(user_id: int) -> str:
    return _digits(user_id, "code", 3)

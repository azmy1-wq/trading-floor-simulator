"""Refuses new passwords that an attacker would try first."""

from zxcvbn import zxcvbn

from app.core.errors import InvalidValueError

# From 0 to 4. Below 2, a program finds the password in less than 100 million tries.
MIN_SCORE = 2
# The time of the estimate grows quickly with the length.
MAX_ESTIMATED = 72


def check_password(password: str, *personal: str) -> None:
    """`personal`: words that people who know the user would try, such as the username."""
    result = zxcvbn(password[:MAX_ESTIMATED], user_inputs=[word for word in personal if word])
    if result["score"] < MIN_SCORE:
        raise InvalidValueError(
            "This password is easy to guess. Avoid common passwords, repeated characters and "
            "your own name. Three or four unrelated words work well."
        )

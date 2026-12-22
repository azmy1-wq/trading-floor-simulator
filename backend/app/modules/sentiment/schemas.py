from typing import Literal

from pydantic import BaseModel

Label = Literal["positive", "neutral", "negative"]


class ToneWord(BaseModel):
    text: str
    sign: Literal[-1, 1]


class Tone(BaseModel):
    label: Label
    score: float
    words: list[ToneWord]


class AssetTone(BaseModel):
    """Tone of the last articles about one asset."""

    symbol: str
    name: str
    positive: int
    neutral: int
    negative: int
    # Average score of these articles.
    score: float

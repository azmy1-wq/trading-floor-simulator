import datetime as dt

from pydantic import BaseModel


class IndicatorPoint(BaseModel):
    """Indicators of one day. Empty: not enough earlier prices."""

    date: dt.date
    average_20: float | None
    average_50: float | None
    average_200: float | None
    band_low: float | None
    band_high: float | None
    rsi: float | None
    macd: float | None
    macd_signal: float | None
    true_range: float | None


class Ratios(BaseModel):
    """From the last published yearly accounts and the current price. Shares are fractions."""

    period_end: dt.date
    source: str
    price_earnings: float | None
    price_book: float | None
    return_on_equity: float | None
    debt_to_equity: float | None
    net_margin: float | None
    revenue_growth: float | None


class AnalysisRead(BaseModel):
    points: list[IndicatorPoint]
    ratios: Ratios | None

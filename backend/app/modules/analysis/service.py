from datetime import timedelta

import numpy as np
from sqlalchemy.orm import Session

from app.modules.analysis import indicators
from app.modules.analysis.ratios import company_ratios
from app.modules.analysis.schemas import AnalysisRead, IndicatorPoint
from app.modules.market.service import read_bars, read_details

# Calendar days read before the period: enough for the 200-day average.
WARM_UP = 420


def read_analysis(session: Session, symbol: str, days: int) -> AnalysisRead:
    """Indicators at the simulated date, the current day included."""
    details = read_details(session, symbol)
    bars = read_bars(session, symbol, days + WARM_UP)
    close = np.array([bar.close for bar in bars])
    high = np.array([bar.high for bar in bars])
    low = np.array([bar.low for bar in bars])
    band_low, band_high = indicators.bollinger(close)
    line, signal = indicators.macd(close)
    columns = {
        "average_20": indicators.moving_average(close, 20),
        "average_50": indicators.moving_average(close, 50),
        "average_200": indicators.moving_average(close, 200),
        "band_low": band_low,
        "band_high": band_high,
        "rsi": indicators.rsi(close),
        "macd": line,
        "macd_signal": signal,
        "true_range": indicators.average_true_range(high, low, close),
    }
    first = bars[-1].date - timedelta(days=days) if bars else None
    points = [
        IndicatorPoint(
            date=bar.date,
            **{
                name: None if np.isnan(values[index]) else float(values[index])
                for name, values in columns.items()
            },
        )
        for index, bar in enumerate(bars)
        if first is not None and bar.date >= first
    ]
    return AnalysisRead(points=points, ratios=company_ratios(details.quote.price, details.accounts))

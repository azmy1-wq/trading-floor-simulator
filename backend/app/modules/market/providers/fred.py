"""Economic series published by the Federal Reserve Bank of St. Louis."""

import csv
import io
from datetime import date

import httpx

SOURCE = "fred"
URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"


def parse(text: str) -> dict[date, float]:
    """Read `observation_date,CODE` lines. Days without a value are left out."""
    rows = csv.reader(io.StringIO(text))
    header = next(rows, [])
    if len(header) != 2 or header[0] != "observation_date":
        raise ValueError("Unexpected answer from FRED.")
    return {date.fromisoformat(day): float(value) for day, value in rows if value not in ("", ".")}


def fetch_series(client: httpx.Client, code: str, start: date) -> dict[date, float]:
    answer = client.get(URL, params={"id": code, "cosd": start.isoformat()})
    answer.raise_for_status()
    return parse(answer.text)

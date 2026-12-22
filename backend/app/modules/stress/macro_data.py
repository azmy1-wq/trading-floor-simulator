"""Yearly figures of about a hundred countries, from the World Bank."""

from dataclasses import dataclass
from typing import Any

import httpx
import numpy as np

from app.modules.ml.features import Array

URL = "https://api.worldbank.org/v2"
SERIES = {
    "npl": "FB.AST.NPER.ZS",  # bad loans, % of all loans
    "growth": "NY.GDP.MKTP.KD.ZG",  # growth of real GDP, %
    "unemployment": "SL.UEM.TOTL.ZS",  # % of the labour force
    "rate": "FR.INR.LEND",  # interest rate of bank loans, %
}
FIRST_YEAR = 2000
# Below this, a country's usual growth is not known well enough.
FEWEST_YEARS = 5

# Value for each country and year.
Series = dict[tuple[str, int], float]


@dataclass
class Panel:
    """One line per country and year. Each variable is oriented so that a rise is bad news."""

    countries: list[str]
    years: Array
    # Growth below the country's usual one, rise of unemployment, rise of the lending rate:
    # all in fractions. Then the log-odds of last year's bad loans, with a minus sign.
    values: Array
    # Change of the log-odds of the bad loan ratio during the year.
    target: Array
    # Last year's log-odds.
    previous: Array

    def select(self, chosen: Any) -> "Panel":
        return Panel(
            [country for country, on in zip(self.countries, chosen, strict=True) if on],
            self.years[chosen],
            self.values[chosen],
            self.target[chosen],
            self.previous[chosen],
        )


VARIABLES = ["gdp", "unemployment", "interest_rate", "starting_level"]


def parse(answer: Any) -> Series:
    """The answer holds a page description, then one item per country and year."""
    if not isinstance(answer, list) or len(answer) != 2 or not isinstance(answer[1], list):
        raise ValueError("Unexpected answer from the World Bank.")
    if answer[0]["pages"] != 1:
        raise ValueError("The World Bank sent only a part of the figures.")
    return {
        (item["countryiso3code"], int(item["date"])): float(item["value"])
        for item in answer[1]
        if item["value"] is not None and item["countryiso3code"]
    }


def fetch(client: httpx.Client, last_year: int) -> dict[str, Series]:
    answer = client.get(f"{URL}/country", params={"format": "json", "per_page": 1000})
    answer.raise_for_status()
    # Groups such as "Arab World" would count their members twice.
    countries = {item["id"] for item in answer.json()[1] if item["region"]["id"] != "NA"}
    result = {}
    for name, code in SERIES.items():
        answer = client.get(
            f"{URL}/country/all/indicator/{code}",
            params={
                "format": "json",
                "per_page": 20000,
                "date": f"{FIRST_YEAR}:{last_year}",
            },
        )
        answer.raise_for_status()
        result[name] = {
            key: value for key, value in parse(answer.json()).items() if key[0] in countries
        }
    return result


def simulate() -> dict[str, Series]:
    """Invented countries, used only when nothing real can be downloaded."""
    random = np.random.default_rng(7)
    result: dict[str, Series] = {name: {} for name in SERIES}
    for number in range(60):
        country = f"S{number:02}"
        usual = random.uniform(1, 5)
        unemployment, rate = random.uniform(4, 15), random.uniform(4, 14)
        level = usual_level = random.normal(-2.9, 0.5)
        for year in range(FIRST_YEAR, 2025):
            growth = usual + random.normal(0, 2.5)
            more_unemployed = -0.25 * (growth - usual) + random.normal(0, 0.5)
            dearer = random.normal(0, 1.2)
            level += (
                -0.035 * (growth - usual)
                + 0.05 * more_unemployed
                + 0.02 * dearer
                - 0.2 * (level - usual_level)
                + random.normal(0, 0.12)
            )
            unemployment = max(1.0, unemployment + more_unemployed)
            rate = max(1.0, rate + dearer)
            key = (country, year)
            result["growth"][key] = growth
            result["unemployment"][key] = unemployment
            result["rate"][key] = rate
            result["npl"][key] = float(100 / (1 + np.exp(-level)))
    return result


def to_panel(series: dict[str, Series]) -> Panel:
    """Keep the years for which every figure is known, this year and the year before."""
    history: dict[str, list[float]] = {}
    for (country, _), growth in series["growth"].items():
        history.setdefault(country, []).append(growth)
    lines = []
    for (country, year), ratio in sorted(series["npl"].items()):
        now, before = (country, year), (country, year - 1)
        known = all(
            key in series[name]
            for name, keys in (
                ("npl", (before,)),
                ("growth", (now,)),
                ("unemployment", (now, before)),
                ("rate", (now, before)),
            )
            for key in keys
        )
        if not known or len(history[country]) < FEWEST_YEARS:
            continue
        old_ratio = series["npl"][before]
        if not (0 < ratio < 100 and 0 < old_ratio < 100):
            continue
        old, new = (float(np.log(x / (100 - x))) for x in (old_ratio, ratio))
        # The middle value: one collapse does not change what is usual.
        usual = float(np.median(history[country]))
        lines.append(
            (
                country,
                year,
                [
                    (usual - series["growth"][now]) / 100,
                    (series["unemployment"][now] - series["unemployment"][before]) / 100,
                    (series["rate"][now] - series["rate"][before]) / 100,
                    -old,
                ],
                new - old,
                old,
            )
        )
    if not lines:
        raise ValueError("No country has all the figures needed.")
    countries, years, values, target, previous = zip(*lines, strict=True)
    return Panel(
        list(countries),
        np.array(years, dtype=np.float64),
        np.array(values, dtype=np.float64),
        np.array(target, dtype=np.float64),
        np.array(previous, dtype=np.float64),
    )

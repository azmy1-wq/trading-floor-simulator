"""Contracts and claims of French motor third-party liability insurance (freMTPL2).

The data is grouped into cells: all the contracts of the same classes together. A
model with a log link gives the same answer on the cells as on the contracts, and
learns in milliseconds.
"""

import logging
import tempfile
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import NDArray

Floats = NDArray[np.float64]
Indexes = NDArray[np.int64]

logger = logging.getLogger(__name__)

# Data sets 41214 (contracts) and 41215 (claims) of openml.org.
CONTRACTS, CLAIMS = 41214, 41215
SEED = 42
TEST_SHARE = 0.2
MOST_CLAIMS = 4


@dataclass(frozen=True)
class Variable:
    """`starts`: first value of each class, for a number. Otherwise the classes are names."""

    label: str
    classes: tuple[str, ...]
    starts: tuple[float, ...] | None = None

    def index(self, value: float | str) -> int:
        """The class of a value."""
        if self.starts is None:
            return self.classes.index(str(value))
        return max(int(np.searchsorted(self.starts, float(value), side="right")) - 1, 0)

    def indexes(self, values: Any) -> Indexes:
        if self.starts is None:
            places = {name: index for index, name in enumerate(self.classes)}
            return np.array([places[str(value)] for value in values], dtype=np.int64)
        found = np.searchsorted(self.starts, np.asarray(values, dtype=np.float64), side="right")
        return np.maximum(found - 1, 0).astype(np.int64)


VARIABLES: dict[str, Variable] = {
    "driver_age": Variable(
        "Age of the driver",
        ("18 to 20", "21 to 25", "26 to 30", "31 to 40", "41 to 50", "51 to 70", "71 or more"),
        (18, 21, 26, 31, 41, 51, 71),
    ),
    "bonus_malus": Variable(
        "Bonus-malus",
        ("50 (best)", "51 to 60", "61 to 80", "81 to 100", "Over 100"),
        (50, 51, 61, 81, 101),
    ),
    "vehicle_age": Variable(
        "Age of the vehicle", ("0 or 1", "2 to 5", "6 to 10", "11 or more"), (0, 2, 6, 11)
    ),
    "vehicle_power": Variable(
        "Power of the vehicle", ("4 or 5", "6", "7", "8 or 9", "10 or more"), (4, 6, 7, 8, 10)
    ),
    "fuel": Variable("Fuel", ("Diesel", "Regular")),
    "area": Variable("Area, from rural (A) to large city (F)", ("A", "B", "C", "D", "E", "F")),
}


@dataclass
class Policies:
    """One item per contract. `amounts` and `owners` have one item per claim."""

    values: dict[str, Any]
    exposure: Floats
    claims: Floats
    amounts: Floats
    # Position of the contract of each claim.
    owners: Indexes


@dataclass
class Cells:
    """One item per combination of classes, for the training or for the test."""

    classes: dict[str, Indexes]
    is_test: NDArray[np.bool_]
    contracts: Floats
    # In years.
    exposure: Floats
    claims: Floats
    amount: Floats
    # The same amounts, where each claim counts for `CAP` at most.
    capped_amount: Floats

    def select(self, chosen: Any) -> "Cells":
        return Cells(
            {name: indexes[chosen] for name, indexes in self.classes.items()},
            self.is_test[chosen],
            self.contracts[chosen],
            self.exposure[chosen],
            self.claims[chosen],
            self.amount[chosen],
            self.capped_amount[chosen],
        )

    def to_json(self) -> dict[str, Any]:
        columns = ("is_test", "contracts", "exposure", "claims", "amount", "capped_amount")
        return {
            "classes": {name: indexes.tolist() for name, indexes in self.classes.items()},
            **{name: getattr(self, name).tolist() for name in columns},
        }

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> "Cells":
        numbers = {
            name: np.array(data[name], dtype=np.float64)
            for name in ("contracts", "exposure", "claims", "amount", "capped_amount")
        }
        return cls(
            {name: np.array(items, dtype=np.int64) for name, items in data["classes"].items()},
            np.array(data["is_test"], dtype=np.bool_),
            **numbers,
        )


# A few very large claims would hide the differences between drivers.
CAP = 50_000.0


def group(policies: Policies) -> tuple[Cells, Floats]:
    """The cells, and the amounts of the claims of the training part."""
    count = len(policies.exposure)
    is_test = np.random.default_rng(SEED).random(count) < TEST_SHARE
    # Some contracts report claims without any amount: they were closed without payment.
    paid = np.bincount(policies.owners, minlength=count).astype(np.float64)
    claims = np.minimum(np.minimum(policies.claims, paid), MOST_CLAIMS)
    # Several payments on a contract count once each, as far as they have a claim.
    amount = np.bincount(policies.owners, weights=policies.amounts, minlength=count)
    capped = np.bincount(
        policies.owners, weights=np.minimum(policies.amounts, CAP), minlength=count
    )
    classes = {name: item.indexes(policies.values[name]) for name, item in VARIABLES.items()}
    sizes = [2, *(len(item.classes) for item in VARIABLES.values())]
    codes = np.ravel_multi_index([is_test.astype(np.int64), *classes.values()], sizes)
    used, positions = np.unique(codes, return_inverse=True)

    def total(values: Floats) -> Floats:
        return np.bincount(positions, weights=values).astype(np.float64)

    test_of_cell, *cell_classes = np.unravel_index(used, sizes)
    cells = Cells(
        {
            name: np.asarray(indexes, dtype=np.int64)
            for name, indexes in zip(VARIABLES, cell_classes, strict=True)
        },
        np.asarray(test_of_cell, dtype=np.bool_),
        total(np.ones(count)),
        total(np.minimum(policies.exposure, 1.0)),
        total(claims),
        total(amount),
        total(capped),
    )
    return cells, np.sort(policies.amounts[~is_test[policies.owners]])


def fetch() -> Policies:
    """Download the 678,013 contracts and their claims from OpenML."""
    # Slow to load, and only the worker needs it.
    from sklearn.datasets import fetch_openml

    with tempfile.TemporaryDirectory() as folder:
        contracts, claims = (
            fetch_openml(data_id=number, as_frame=True, parser="pandas", data_home=folder).frame
            for number in (CONTRACTS, CLAIMS)
        )
    numbers = contracts["IDpol"].to_numpy(dtype=np.float64).astype(np.int64)
    order = np.argsort(numbers)
    wanted = claims["IDpol"].to_numpy(dtype=np.float64).astype(np.int64)
    places = np.minimum(np.searchsorted(numbers[order], wanted), len(order) - 1)
    owners = order[places]
    known = numbers[owners] == wanted
    names = {
        "driver_age": "DrivAge",
        "bonus_malus": "BonusMalus",
        "vehicle_age": "VehAge",
        "vehicle_power": "VehPower",
    }
    return Policies(
        values={
            **{name: contracts[c].to_numpy(dtype=np.float64) for name, c in names.items()},
            # Text comes with quotes in this file.
            "fuel": [str(value).strip("'\"") for value in contracts["VehGas"]],
            "area": [str(value).strip("'\"") for value in contracts["Area"]],
        },
        exposure=contracts["Exposure"].to_numpy(dtype=np.float64),
        claims=contracts["ClaimNb"].to_numpy(dtype=np.float64),
        amounts=claims["ClaimAmount"].to_numpy(dtype=np.float64)[known],
        owners=owners[known],
    )


def simulate(count: int = 200_000) -> Policies:
    """Invented contracts, used only when the real ones cannot be downloaded."""
    random = np.random.default_rng(SEED)
    values: dict[str, Any] = {
        "driver_age": random.integers(18, 90, count),
        "bonus_malus": np.minimum(50 + random.exponential(12, count).astype(int), 200),
        "vehicle_age": random.integers(0, 21, count),
        "vehicle_power": random.integers(4, 13, count),
        "fuel": random.choice(VARIABLES["fuel"].classes, count),
        "area": random.choice(VARIABLES["area"].classes, count),
    }
    exposure = random.uniform(0.1, 1, count)
    yearly = (
        0.06
        * np.where(values["driver_age"] < 26, 1.8, 1.0)
        * np.exp((values["bonus_malus"] - 50) * 0.015)
        * (1 + 0.08 * VARIABLES["area"].indexes(values["area"]))
    )
    claims = random.poisson(yearly * exposure)
    owners = np.repeat(np.arange(count), claims)
    young = np.where(values["driver_age"][owners] < 26, 1.3, 1.0)
    return Policies(
        values,
        exposure,
        claims.astype(np.float64),
        amounts=np.round(random.lognormal(6.8, 1.2, len(owners)) * young, 2),
        owners=owners,
    )

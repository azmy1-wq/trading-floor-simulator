import pytest

from app.modules.actuarial import reserving

# Taylor and Ashe (1983), the example of Mack (1993): total payments by year of accident.
PUBLISHED = [
    [357848, 1124788, 1735330, 2218270, 2745596, 3319994, 3466336, 3606286, 3833515, 3901463],
    [352118, 1236139, 2170033, 3353322, 3799067, 4120063, 4647867, 4914039, 5339085],
    [290507, 1292306, 2218525, 3235179, 3985995, 4132918, 4628910, 4909315],
    [310608, 1418858, 2195047, 3757447, 4029929, 4381982, 4588268],
    [443160, 1136350, 2128333, 2897821, 3402672, 3873311],
    [396132, 1333217, 2180715, 2985752, 3691712],
    [440832, 1288463, 2419861, 3483130],
    [359480, 1421128, 2864498],
    [376686, 1363294],
    [344014],
]


def test_the_published_example_is_found_again() -> None:
    assert reserving.check(PUBLISHED) is None
    result = reserving.chain_ladder(PUBLISHED)
    assert result.factors == pytest.approx(
        [3.4906, 1.7473, 1.4574, 1.1739, 1.1038, 1.0863, 1.0539, 1.0766, 1.0177], abs=1e-4
    )
    assert result.total == pytest.approx(18_680_856, abs=1)
    assert result.error == pytest.approx(2_447_095, rel=1e-5)
    # The oldest year is finished.
    assert result.reserves[0] == 0


def test_steady_payments_leave_no_doubt() -> None:
    result = reserving.chain_ladder([[100, 150, 165, 165], [200, 300, 330], [100, 150], [300]])
    assert result.factors == pytest.approx([1.5, 1.1, 1])
    assert result.reserves == pytest.approx([0, 0, 15, 195])
    assert result.error == pytest.approx(0, abs=1e-6)


@pytest.mark.parametrize(
    ("triangle", "message"),
    [
        ([[1, 2], [1]], "three"),
        ([[1, 2, 3], [1], [1]], "Line 2"),
        ([[1, 2, 3], [0, 1], [1]], "positive"),
        ([[1, 2, 3], [3, 1], [1]], "go down"),
    ],
)
def test_wrong_triangles_are_explained(triangle: list[list[float]], message: str) -> None:
    assert message in (reserving.check(triangle) or "")

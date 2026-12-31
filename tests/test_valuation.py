import pytest

from tellco.valuation import Assumptions, base_value, break_even_margin, customer_months


def test_no_churn_and_no_discount_is_plain_multiplication():
    simple = Assumptions(customers=100, monthly_churn=0, annual_discount_rate=0, years=2)
    assert customer_months(simple) == pytest.approx(24)
    assert base_value(simple, monthly_margin=5) == pytest.approx(100 * 5 * 24)


def test_matches_a_calculation_by_hand():
    # Discounting at 12.68% a year is 1% a month
    a = Assumptions(1, monthly_churn=0.02, annual_discount_rate=1.01**12 - 1, years=1)
    expected = sum(0.98**m / 1.01**m for m in range(1, 13))
    assert customer_months(a) == pytest.approx(expected)


def test_break_even_margin_repays_the_price():
    a = Assumptions(50_000, 0.03, 0.1, 5)
    assert base_value(a, break_even_margin(a, 2e6)) == pytest.approx(2e6)


def test_more_churn_needs_more_margin():
    low, high = (Assumptions(1000, churn, 0.1) for churn in (0.01, 0.05))
    assert break_even_margin(high, 1e6) > break_even_margin(low, 1e6)


@pytest.mark.parametrize(
    "values", [(0, 0.1, 0.1), (10, 1.0, 0.1), (10, -0.1, 0.1), (10, 0.1, -1), (10, 0.1, 0.1, 0)]
)
def test_impossible_assumptions_are_rejected(values):
    with pytest.raises(ValueError):
        Assumptions(*values)


def test_price_must_be_positive():
    with pytest.raises(ValueError, match="price"):
        break_even_margin(Assumptions(10, 0.1, 0.1), 0)

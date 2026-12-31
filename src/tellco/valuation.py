"""What must be true for a purchase price to pay off?

The TellCo data has no money in it, so nothing here is estimated from data. Every figure is an
assumption the user supplies, and the result is only as good as those assumptions.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Assumptions:
    customers: int
    monthly_churn: float  # share of customers lost each month
    annual_discount_rate: float
    years: int = 5

    def __post_init__(self) -> None:
        if self.customers <= 0 or self.years <= 0:
            raise ValueError("Customers and years must be above zero")
        if not 0 <= self.monthly_churn < 1:
            raise ValueError("Monthly churn must be at least 0 and below 1")
        if self.annual_discount_rate <= -1:
            raise ValueError("The discount rate must be above -100%")


def customer_months(a: Assumptions) -> float:
    """Months of margin one of today's customers is worth, after churn and discounting."""
    monthly_rate = (1 + a.annual_discount_rate) ** (1 / 12) - 1
    keep = (1 - a.monthly_churn) / (1 + monthly_rate)
    return sum(keep**month for month in range(1, a.years * 12 + 1))


def base_value(a: Assumptions, monthly_margin: float) -> float:
    """Value today of the current customers. New customers and fixed costs are not included."""
    return a.customers * monthly_margin * customer_months(a)


def break_even_margin(a: Assumptions, price: float) -> float:
    """Monthly margin each customer must bring in to repay the price."""
    if price <= 0:
        raise ValueError("The price must be above zero")
    return price / (a.customers * customer_months(a))

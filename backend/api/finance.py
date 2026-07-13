"""MSMED Act Section 16 — delayed-payment interest calculator.

The Micro, Small and Medium Enterprises Development Act 2006 (Section 16)
requires the buyer to pay **compound interest with monthly rests** at **three
times the RBI bank rate** on amounts unpaid beyond the appointed day (the agreed
date, or 45 days if none is agreed).

With the RBI bank rate at 6% (configurable), the applicable rate is 18% per
annum, compounded monthly (monthly rest = 0.18 / 12 = 1.5%). Interest accrues on
the principal for the period beyond the 45-day limit; partial months are
pro-rated by using a fractional month exponent (days / 30).
"""
from __future__ import annotations

BANK_RATE = 0.06  # RBI bank rate; configurable
RATE_MULTIPLE = 3  # MSMED Act S.16 → 3× bank rate
APPOINTED_DAY_LIMIT = 45  # days
MONTHS_PER_YEAR = 12
DAYS_PER_MONTH = 30.0


def annual_rate(bank_rate: float = BANK_RATE) -> float:
    """Return the applicable annual rate (3× bank rate)."""
    return RATE_MULTIPLE * bank_rate


def interest_43bh(
    principal: float,
    days_overdue: int,
    bank_rate: float = BANK_RATE,
    limit_days: int = APPOINTED_DAY_LIMIT,
) -> float:
    """Compound (monthly rest) interest owed under MSMED Act S.16.

    Args:
        principal: invoice amount (₹).
        days_overdue: days elapsed since delivery/acceptance.
        bank_rate: RBI bank rate (default 6%).
        limit_days: appointed-day limit (default 45).

    Returns:
        Interest owed (₹), rounded to 2 decimals. Zero until the 45-day limit
        is crossed.

    Example:
        >>> interest_43bh(1_000_000, 105)   # 60 effective days = 2 months
        30225.0
    """
    if principal <= 0:
        return 0.0
    effective_days = max(0, days_overdue - limit_days)
    if effective_days == 0:
        return 0.0
    monthly_rate = annual_rate(bank_rate) / MONTHS_PER_YEAR
    months = effective_days / DAYS_PER_MONTH
    interest = principal * ((1 + monthly_rate) ** months - 1)
    return round(interest, 2)

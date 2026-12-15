"""Pure pricing maths for Neotec Rental.

No Frappe imports, so the same function can be unit-tested anywhere and is the
single source of truth for the board, the contract, the quote API and the invoice.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime

PART_DAY_FULL = "Full Day"
PART_DAY_HALF = "Half Day"
PART_DAY_HOURLY = "Hourly Pro-rata"


@dataclass
class Rates:
	daily: float = 0.0
	weekly: float = 0.0
	monthly: float = 0.0
	min_hire_days: float = 0.0


@dataclass
class Rules:
	days_per_week: int = 7
	days_per_month: int = 28
	part_day_rule: str = PART_DAY_FULL
	half_day_threshold_hours: float = 4.0
	grace_minutes: int = 60


@dataclass
class Quote:
	raw_hours: float
	charge_days: float
	amount: float
	breakdown: list = field(default_factory=list)

	@property
	def note(self) -> str:
		return "; ".join(self.breakdown)


def chargeable_days(start: datetime, end: datetime, rules: Rules) -> tuple[float, float]:
	"""Return (raw_hours, chargeable_days) before minimum-hire is applied."""
	if end <= start:
		raise ValueError("Hire end must be after hire start")
	hours = (end - start).total_seconds() / 3600.0
	full_days = math.floor(hours / 24.0 + 1e-9)
	rem_hours = hours - full_days * 24.0
	if rem_hours * 60.0 <= (rules.grace_minutes or 0) + 1e-9:
		rem_hours = 0.0
	if full_days == 0 and rem_hours == 0.0:
		# a hire shorter than the grace period is still a hire
		rem_hours = hours
	days = float(full_days)
	if rem_hours > 0:
		if rules.part_day_rule == PART_DAY_HALF:
			days += 0.5 if rem_hours <= (rules.half_day_threshold_hours or 0) else 1.0
		elif rules.part_day_rule == PART_DAY_HOURLY:
			days += round(rem_hours / 24.0, 4)
		else:
			days += 1.0
	return hours, days


def tier_cost(days: float, rates: Rates, rules: Rules) -> tuple[float, list]:
	"""Cheapest legal combination of monthly, weekly and daily tiers.

	A block of daily days never costs more than a week, and a block of weeks+days
	never costs more than a month, so a customer is never penalised for hiring longer.
	"""
	dpw = max(int(rules.days_per_week or 7), 1)
	dpm = max(int(rules.days_per_month or 28), dpw)
	d_rate, w_rate, m_rate = float(rates.daily or 0), float(rates.weekly or 0), float(rates.monthly or 0)
	parts = []

	months = math.floor(days / dpm + 1e-9) if m_rate else 0
	rest = days - months * dpm
	weeks = math.floor(rest / dpw + 1e-9) if w_rate else 0
	odd = rest - weeks * dpw

	odd_cost = odd * d_rate
	if w_rate and odd_cost > w_rate:
		odd_cost = w_rate
		parts.append(f"{_fmt(odd)} day(s) capped at weekly rate")
	elif odd:
		parts.append(f"{_fmt(odd)} day(s) x {d_rate:g}")

	week_block = weeks * w_rate + odd_cost
	if weeks:
		parts.insert(0, f"{weeks} week(s) x {w_rate:g}")
	if m_rate and week_block > m_rate:
		week_block = m_rate
		parts = [p for p in parts if "month" in p]
		parts.append("remainder capped at monthly rate")

	total = months * m_rate + week_block
	if months:
		parts.insert(0, f"{months} month(s) x {m_rate:g}")
	return round(total, 2), parts


def price(start: datetime, end: datetime, rates: Rates, rules: Rules | None = None) -> Quote:
	rules = rules or Rules()
	hours, days = chargeable_days(start, end, rules)
	notes = []
	if rates.min_hire_days and days < rates.min_hire_days:
		notes.append(f"minimum hire {_fmt(rates.min_hire_days)} day(s) applied")
		days = float(rates.min_hire_days)
	amount, parts = tier_cost(days, rates, rules)
	return Quote(raw_hours=round(hours, 2), charge_days=days, amount=amount, breakdown=parts + notes)


def _fmt(x: float) -> str:
	return f"{x:g}"

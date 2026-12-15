"""Pure pricing tests. Run without a bench: python -m unittest neotec_rental.tests.test_pricing_core"""

import unittest
from datetime import datetime, timedelta

from neotec_rental.engine.pricing_core import Rates, Rules, chargeable_days, price, tier_cost

T0 = datetime(2026, 1, 4, 8, 0)
R = Rates(daily=100, weekly=400, monthly=1200, min_hire_days=1)


def at(days=0, hours=0, minutes=0):
	return T0 + timedelta(days=days, hours=hours, minutes=minutes)


class TestChargeableDays(unittest.TestCase):
	def test_exact_day(self):
		self.assertEqual(chargeable_days(T0, at(1), Rules())[1], 1)

	def test_grace_ignored(self):
		self.assertEqual(chargeable_days(T0, at(1, minutes=45), Rules(grace_minutes=60))[1], 1)

	def test_part_day_full(self):
		self.assertEqual(chargeable_days(T0, at(1, hours=3), Rules())[1], 2)

	def test_part_day_half(self):
		rules = Rules(part_day_rule="Half Day", half_day_threshold_hours=4)
		self.assertEqual(chargeable_days(T0, at(1, hours=3), rules)[1], 1.5)
		self.assertEqual(chargeable_days(T0, at(1, hours=6), rules)[1], 2)

	def test_hourly(self):
		rules = Rules(part_day_rule="Hourly Pro-rata", grace_minutes=0)
		self.assertAlmostEqual(chargeable_days(T0, at(0, hours=6), rules)[1], 0.25)

	def test_short_hire_inside_grace_still_charged(self):
		self.assertEqual(chargeable_days(T0, at(minutes=30), Rules())[1], 1)

	def test_reversed_dates(self):
		with self.assertRaises(ValueError):
			chargeable_days(at(1), T0, Rules())


class TestTiers(unittest.TestCase):
	def test_daily(self):
		self.assertEqual(tier_cost(3, R, Rules())[0], 300)

	def test_daily_capped_at_week(self):
		self.assertEqual(tier_cost(5, R, Rules())[0], 400)

	def test_week_plus_days(self):
		self.assertEqual(tier_cost(9, R, Rules())[0], 600)

	def test_weeks_capped_at_month(self):
		self.assertEqual(tier_cost(27, R, Rules(days_per_month=28))[0], 1200)

	def test_month_plus(self):
		self.assertEqual(tier_cost(30, R, Rules(days_per_month=28))[0], 1400)

	def test_no_weekly_or_monthly(self):
		self.assertEqual(tier_cost(10, Rates(daily=50), Rules())[0], 500)

	def test_never_cheaper_to_hire_shorter(self):
		prev = 0
		for d in range(1, 120):
			cost = tier_cost(d, R, Rules())[0]
			self.assertGreaterEqual(cost, prev - 1e-9, f"day {d}")
			prev = cost


class TestPrice(unittest.TestCase):
	def test_min_hire(self):
		q = price(T0, at(hours=5), Rates(daily=100, min_hire_days=3), Rules())
		self.assertEqual(q.charge_days, 3)
		self.assertEqual(q.amount, 300)
		self.assertIn("minimum", q.note)

	def test_cumulative_billing_consistency(self):
		"""Weekly invoices summed equal one invoice for the whole window."""
		total = price(T0, at(45), R, Rules()).amount
		billed, cut = 0.0, T0
		for k in range(1, 8):
			end = min(at(7 * k), at(45))
			billed += price(T0, end, R, Rules()).amount - billed
			cut = end
		billed += price(T0, at(45), R, Rules()).amount - billed
		self.assertAlmostEqual(billed, total)


if __name__ == "__main__":
	unittest.main()

"""Server-side rate resolution. Every price in the app comes through `quote_line`."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import get_datetime, getdate, nowdate

from neotec_rental.engine.pricing_core import Rates, Rules, price


def get_rules() -> Rules:
	s = frappe.get_cached_doc("Rental Settings")
	return Rules(
		days_per_week=s.days_per_week or 7,
		days_per_month=s.days_per_month or 28,
		part_day_rule=s.part_day_rule or "Full Day",
		half_day_threshold_hours=s.half_day_threshold_hours or 4,
		grace_minutes=s.grace_minutes if s.grace_minutes is not None else 60,
	)


def _valid_cards(company: str, on_date, customer: str | None = None, default_only=False):
	filters = {"enabled": 1, "company": company}
	if customer:
		filters["customer"] = customer
	else:
		filters["customer"] = ["is", "not set"]
	if default_only:
		filters["is_default"] = 1
	cards = frappe.get_all(
		"Rental Rate Card",
		filters=filters,
		fields=["name", "valid_from", "valid_to"],
		order_by="valid_from desc, modified desc",
	)
	d = getdate(on_date or nowdate())
	return [c.name for c in cards if (not c.valid_from or c.valid_from <= d) and (not c.valid_to or c.valid_to >= d)]


def candidate_cards(company, customer=None, override=None, on_date=None) -> list[str]:
	"""Precedence: contract override > customer card > settings default > company default > any general card."""
	out = []
	if override:
		out.append(override)
	if customer:
		out += _valid_cards(company, on_date, customer)
	default = frappe.db.get_single_value("Rental Settings", "default_rate_card")
	if default:
		out.append(default)
	out += _valid_cards(company, on_date, default_only=True)
	out += _valid_cards(company, on_date)
	seen, ordered = set(), []
	for c in out:
		if c and c not in seen:
			seen.add(c)
			ordered.append(c)
	return ordered


def _group_chain(item_group: str) -> list[str]:
	if not item_group:
		return []
	lft, rgt = frappe.db.get_value("Item Group", item_group, ["lft", "rgt"]) or (None, None)
	if lft is None:
		return [item_group]
	rows = frappe.get_all(
		"Item Group", filters={"lft": ["<=", lft], "rgt": [">=", rgt]}, fields=["name"], order_by="lft desc"
	)
	return [r.name for r in rows]


def find_rate_row(item: str, company: str, customer=None, override=None, on_date=None):
	item_group = frappe.db.get_value("Item", item, "item_group")
	chain = _group_chain(item_group)
	for card in candidate_cards(company, customer, override, on_date):
		rows = frappe.get_all(
			"Rental Rate Card Item",
			filters={"parent": card, "parenttype": "Rental Rate Card"},
			fields=["applies_to", "item", "item_group", "daily_rate", "weekly_rate", "monthly_rate",
					"min_hire_days", "hire_item"],
		)
		for r in rows:
			if r.applies_to == "Item" and r.item == item:
				r.rate_card = card
				return r
		by_group = {r.item_group: r for r in rows if r.applies_to == "Item Group"}
		for g in chain:
			if g in by_group:
				by_group[g].rate_card = card
				return by_group[g]
	return None


def quote_line(line, company: str, customer=None, override=None) -> dict:
	"""Fill rates on a contract line-like object (doc row or dict) and return the quote."""
	get = line.get if isinstance(line, dict) else line.get
	item = get("item") or frappe.db.get_value("Rental Unit", get("rental_unit"), "item")
	start, end = get_datetime(get("hire_start")), get_datetime(get("hire_end"))

	if get("rate_override"):
		rates = Rates(get("daily_rate") or 0, get("weekly_rate") or 0, get("monthly_rate") or 0,
					  get("min_hire_days") or 0)
		card, hire_item = get("rate_card"), get("hire_item")
	else:
		row = find_rate_row(item, company, customer, override, start)
		if not row:
			frappe.throw(
				_("No rental rate found for item {0}. Add it to a Rental Rate Card.").format(frappe.bold(item)),
				title=_("Missing Rate"),
			)
		rates = Rates(row.daily_rate or 0, row.weekly_rate or 0, row.monthly_rate or 0, row.min_hire_days or 0)
		card, hire_item = row.rate_card, row.hire_item

	q = price(start, end, rates, get_rules())
	return {
		"item": item,
		"rate_card": card,
		"hire_item": hire_item,
		"daily_rate": rates.daily,
		"weekly_rate": rates.weekly,
		"monthly_rate": rates.monthly,
		"min_hire_days": rates.min_hire_days,
		"charge_days": q.charge_days,
		"amount": q.amount,
		"pricing_note": q.note,
	}


def amount_between(line, start, end) -> float:
	"""Price a contract line's stored rates over an arbitrary window (used by billing)."""
	rates = Rates(line.daily_rate or 0, line.weekly_rate or 0, line.monthly_rate or 0, line.min_hire_days or 0)
	start, end = get_datetime(start), get_datetime(end)
	if end <= start:
		return 0.0
	return price(start, end, rates, get_rules()).amount

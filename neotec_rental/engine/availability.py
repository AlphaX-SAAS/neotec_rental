"""Overlap-safe availability. Used by contract validation, the board and the REST API alike."""

from __future__ import annotations

from datetime import timedelta

import frappe
from frappe import _
from frappe.utils import add_to_date, get_datetime, getdate, now_datetime

OPEN_LINE_STATES = ("Reserved", "On Hire")
FAR_FUTURE = "9999-12-31 23:59:59"


def _buffer_hours() -> float:
	return float(frappe.db.get_single_value("Rental Settings", "turnaround_hours") or 0)


def conflicts_for_unit(unit: str, start, end, exclude_parent: str | None = None, exclude_rows=None) -> list[dict]:
	"""Every reason `unit` cannot be hired from start to end. Empty list means free."""
	start, end = get_datetime(start), get_datetime(end)
	if end <= start:
		frappe.throw(_("Hire end must be after hire start"))
	buf = _buffer_hours()
	now = now_datetime()
	out = []

	u = frappe.db.get_value(
		"Rental Unit", unit, ["status", "off_fleet_on", "commissioned_on", "unit_name"], as_dict=True
	)
	if not u:
		frappe.throw(_("Rental Unit {0} not found").format(unit))
	if u.status == "Off Fleet" or (u.off_fleet_on and getdate(u.off_fleet_on) <= getdate(end)):
		out.append({"kind": "Off Fleet", "label": _("Unit is off fleet")})
	if u.commissioned_on and getdate(u.commissioned_on) > getdate(start):
		out.append({"kind": "Not Commissioned", "label": _("Unit not commissioned until {0}").format(u.commissioned_on)})

	# Contract lines. An overdue on-hire unit blocks everything until it physically returns.
	rows = frappe.db.sql(
		"""
		select ci.name, ci.parent, ci.hire_start, ci.hire_end, ci.line_status, c.customer_name
		from `tabRental Contract Item` ci
		join `tabRental Contract` c on c.name = ci.parent
		where c.docstatus = 1 and ci.rental_unit = %(unit)s
			and ci.line_status in %(states)s
			and ci.hire_start < %(end)s
		""",
		{"unit": unit, "states": OPEN_LINE_STATES, "end": add_to_date(end, hours=buf)},
		as_dict=True,
	)
	exclude_rows = set(exclude_rows or [])
	for r in rows:
		if (exclude_parent and r.parent == exclude_parent) or r.name in exclude_rows:
			continue
		busy_end = get_datetime(r.hire_end)
		if r.line_status == "On Hire" and busy_end < now:
			busy_end = get_datetime(FAR_FUTURE)
		if add_to_date(busy_end, hours=buf) > start:
			out.append({
				"kind": "Booked" if r.line_status == "Reserved" else "On Hire",
				"contract": r.parent, "row": r.name, "customer": r.customer_name,
				"from": str(r.hire_start), "to": str(r.hire_end),
				"overdue": busy_end.year == 9999,
				"label": _("{0} on {1} ({2})").format(r.line_status, r.parent, r.customer_name),
			})

	# Workshop holds
	for so in frappe.get_all(
		"Rental Service Order",
		filters={"rental_unit": unit, "status": ["in", ["Open", "In Progress"]]},
		fields=["name", "reported_on", "expected_ready"],
	):
		ready = get_datetime(so.expected_ready) + timedelta(days=1) if so.expected_ready else get_datetime(FAR_FUTURE)
		if get_datetime(so.reported_on) < end and ready > start:
			out.append({"kind": "Under Repair", "service_order": so.name,
						"label": _("In workshop on {0}").format(so.name)})
	return out


def assert_available(unit, start, end, exclude_parent=None, exclude_rows=None):
	c = conflicts_for_unit(unit, start, end, exclude_parent, exclude_rows)
	if c:
		alts = alternatives(unit, start, end, limit=3)
		msg = _("Unit {0} is not available from {1} to {2}:").format(frappe.bold(unit), start, end)
		msg += "<ul>" + "".join(f"<li>{frappe.utils.escape_html(x['label'])}</li>" for x in c) + "</ul>"
		if alts:
			msg += _("Free alternatives: {0}").format(", ".join(frappe.bold(a["name"]) for a in alts))
		frappe.throw(msg, title=_("Double Booking Blocked"))


def available_units(start, end, item=None, item_group=None, depot=None, company=None, limit=500) -> list[dict]:
	filters = {"status": ["!=", "Off Fleet"]}
	for k, v in (("item", item), ("item_group", item_group), ("depot", depot), ("company", company)):
		if v:
			filters[k] = v
	units = frappe.get_all(
		"Rental Unit", filters=filters,
		fields=["name", "unit_name", "item", "item_name", "item_group", "depot", "status"],
		order_by="item, name", limit=limit,
	)
	for u in units:
		u.conflicts = conflicts_for_unit(u.name, start, end)
		u.available = not u.conflicts
	return units


def alternatives(unit, start, end, limit=5) -> list[dict]:
	"""Free units of the same item first, then the same item group; same depot ranks first."""
	src = frappe.db.get_value("Rental Unit", unit, ["item", "item_group", "depot", "company"], as_dict=True)
	if not src:
		return []
	pool = available_units(start, end, item=src.item, company=src.company)
	if len([p for p in pool if p.available and p.name != unit]) < limit and src.item_group:
		pool += [p for p in available_units(start, end, item_group=src.item_group, company=src.company)
				 if p.item != src.item]
	free = [p for p in pool if p.available and p.name != unit]
	free.sort(key=lambda p: (p.item != src.item, p.depot != src.depot, p.name))
	return [{"name": p.name, "unit_name": p.unit_name, "item": p.item, "depot": p.depot} for p in free[:limit]]

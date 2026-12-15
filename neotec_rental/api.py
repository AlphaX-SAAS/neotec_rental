"""Public, whitelisted surface of Neotec Rental.

The availability board, the desk forms, telematics feeds, driver apps and customer portals
all call these same methods, so every client gets identical validation and permissions.
REST: POST /api/method/neotec_rental.api.<method>
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, get_datetime, getdate, now_datetime, nowdate

from neotec_rental.engine import availability, billing
from neotec_rental.engine.pricing import quote_line
from neotec_rental.neotec_rental.doctype.rental_contract.rental_contract import refresh_contract

RENTAL_ROLES = {"Rental Manager", "Rental Hire Desk", "Rental Yard", "Rental Workshop", "Rental Accounts",
				"System Manager"}


def has_app_permission():
	return bool(set(frappe.get_roles()) & RENTAL_ROLES)


def _require_read():
	frappe.has_permission("Rental Unit", "read", throw=True)


# ---------------------------------------------------------------------- availability
@frappe.whitelist()
def get_availability(start: str, end: str, item: str | None = None, item_group: str | None = None,
					 depot: str | None = None, company: str | None = None, only_free: int = 0):
	_require_read()
	units = availability.available_units(start, end, item, item_group, depot, company)
	return [u for u in units if u.available] if cint(only_free) else units


@frappe.whitelist()
def check_unit(rental_unit: str, start: str, end: str, exclude_contract: str | None = None):
	_require_read()
	conflicts = availability.conflicts_for_unit(rental_unit, start, end, exclude_parent=exclude_contract)
	return {"available": not conflicts, "conflicts": conflicts,
			"alternatives": availability.alternatives(rental_unit, start, end) if conflicts else []}


@frappe.whitelist()
def find_alternatives(rental_unit: str, start: str, end: str, limit: int = 5):
	_require_read()
	return availability.alternatives(rental_unit, start, end, cint(limit) or 5)


# ---------------------------------------------------------------------- pricing
@frappe.whitelist()
def quote(rental_unit: str, hire_start: str, hire_end: str, company: str | None = None,
		  customer: str | None = None, rate_card: str | None = None):
	_require_read()
	company = company or frappe.db.get_value("Rental Unit", rental_unit, "company")
	return quote_line({"rental_unit": rental_unit, "hire_start": hire_start, "hire_end": hire_end},
					  company, customer, rate_card)


# ---------------------------------------------------------------------- board
@frappe.whitelist()
def get_board_data(start_date: str | None = None, days: int = 14, company: str | None = None,
				   depot: str | None = None, item_group: str | None = None, item: str | None = None):
	_require_read()
	start = getdate(start_date or nowdate())
	days = min(max(cint(days) or 14, 1), 92)
	end = add_days(start, days)
	filters = {}
	for k, v in (("company", company), ("depot", depot), ("item_group", item_group), ("item", item)):
		if v:
			filters[k] = v
	units = frappe.get_all("Rental Unit", filters=filters,
						   fields=["name", "unit_name", "item", "item_name", "item_group", "depot", "status"],
						   order_by="item_group, item, name", limit=1000)
	names = [u.name for u in units] or [""]
	bookings = frappe.db.sql(
		"""select ci.name as row, ci.parent as contract, ci.rental_unit, ci.hire_start, ci.hire_end,
			ci.line_status, ci.actual_out, ci.actual_return, c.customer_name, c.status as contract_status
		from `tabRental Contract Item` ci join `tabRental Contract` c on c.name = ci.parent
		where c.docstatus = 1 and ci.rental_unit in %(units)s
			and ci.line_status in ('Reserved', 'On Hire', 'Returned')
			and ci.hire_start < %(end)s and coalesce(ci.actual_return, greatest(ci.hire_end, %(now)s)) > %(start)s""",
		{"units": names, "start": start, "end": end, "now": now_datetime()}, as_dict=True)
	now = now_datetime()
	for b in bookings:
		b.overdue = b.line_status == "On Hire" and get_datetime(b.hire_end) < now
	repairs = frappe.get_all(
		"Rental Service Order",
		filters={"rental_unit": ["in", names], "status": ["in", ["Open", "In Progress"]]},
		fields=["name", "rental_unit", "reported_on", "expected_ready", "status"])
	return {"start": str(start), "days": days, "units": units, "bookings": bookings, "repairs": repairs,
			"can_book": frappe.has_permission("Rental Contract", "create")}


@frappe.whitelist()
def create_reservation(rental_unit: str, hire_start: str, hire_end: str, customer: str | None = None,
					   contract: str | None = None):
	"""Add a unit to a draft contract (or start one). Returns the contract name."""
	availability.assert_available(rental_unit, hire_start, hire_end)
	if contract:
		doc = frappe.get_doc("Rental Contract", contract)
		if doc.docstatus != 0:
			add_unit(contract, rental_unit, hire_start, hire_end)
			return contract
	else:
		if not customer:
			frappe.throw(_("Choose a customer"))
		doc = frappe.new_doc("Rental Contract")
		doc.customer = customer
		doc.company = frappe.db.get_value("Rental Unit", rental_unit, "company")
		doc.depot = frappe.db.get_value("Rental Unit", rental_unit, "depot")
		doc.hire_start, doc.hire_end = hire_start, hire_end
	doc.append("items", {"rental_unit": rental_unit, "hire_start": hire_start, "hire_end": hire_end})
	doc.save()
	return doc.name


# ---------------------------------------------------------------------- live contract edits
def _contract_line(row: str):
	parent = frappe.db.get_value("Rental Contract Item", row, "parent")
	if not parent:
		frappe.throw(_("Contract line {0} not found").format(row))
	doc = frappe.get_doc("Rental Contract", parent)
	doc.check_permission("write")
	line = next(r for r in doc.items if r.name == row)
	return doc, line


def _reprice(doc, line):
	q = quote_line(line, doc.company, doc.customer, doc.rate_card)
	keep = {"daily_rate", "weekly_rate", "monthly_rate", "min_hire_days"} if line.rate_override else set()
	return {k: v for k, v in q.items() if k not in keep and k not in ("item", "hire_item", "rate_card")}


@frappe.whitelist()
def reschedule_line(row: str, hire_start: str, hire_end: str):
	"""Move a reserved line (drag on the board)."""
	doc, line = _contract_line(row)
	if doc.docstatus == 1 and line.line_status != "Reserved":
		frappe.throw(_("Only reserved lines can be moved. Use Extend Hire for units already out."))
	if get_datetime(hire_end) <= get_datetime(hire_start):
		frappe.throw(_("Hire end must be after hire start"))
	availability.assert_available(line.rental_unit, hire_start, hire_end, exclude_rows=[row])
	line.hire_start, line.hire_end = hire_start, hire_end
	if doc.docstatus == 0:
		doc.save()
	else:
		values = {"hire_start": hire_start, "hire_end": hire_end, **_reprice(doc, line)}
		frappe.db.set_value("Rental Contract Item", row, values)
		_log(doc, _("Line {0} ({1}) moved to {2} - {3}").format(line.idx, line.rental_unit, hire_start, hire_end))
		refresh_contract(doc.name)
	return doc.name


@frappe.whitelist()
def extend_hire(row: str, new_end: str):
	doc, line = _contract_line(row)
	if line.line_status not in ("Reserved", "On Hire"):
		frappe.throw(_("Line is {0}").format(line.line_status))
	new_end = get_datetime(new_end)
	if new_end <= get_datetime(line.hire_start):
		frappe.throw(_("New end must be after hire start"))
	if new_end > get_datetime(line.hire_end):
		availability.assert_available(line.rental_unit, line.hire_end, new_end, exclude_rows=[row])
	line.hire_end = new_end
	frappe.db.set_value("Rental Contract Item", row, {"hire_end": new_end, **_reprice(doc, line)})
	if new_end > now_datetime():
		doc.db_set("overdue_flagged_on", None, update_modified=False)
	_log(doc, _("Hire for {0} changed to end {1}").format(line.rental_unit, new_end))
	refresh_contract(doc.name)
	return doc.name


@frappe.whitelist()
def add_unit(contract: str, rental_unit: str, hire_start: str, hire_end: str):
	"""Add a unit to a submitted contract (extra unit or exchange replacement)."""
	doc = frappe.get_doc("Rental Contract", contract)
	doc.check_permission("write")
	if doc.docstatus != 1 or doc.status in ("Completed", "Cancelled"):
		frappe.throw(_("Units can only be added to a live submitted contract"))
	availability.assert_available(rental_unit, hire_start, hire_end)
	row = {"rental_unit": rental_unit, "hire_start": hire_start, "hire_end": hire_end, "line_status": "Reserved"}
	row["item"], row["item_name"] = frappe.db.get_value("Rental Unit", rental_unit, ["item", "item_name"])
	q = quote_line(row, doc.company, doc.customer, doc.rate_card)
	row.update(q)
	child = frappe.get_doc({"doctype": "Rental Contract Item", "name": frappe.generate_hash(length=10),
							"parent": doc.name, "parenttype": "Rental Contract",
							"parentfield": "items", "idx": len(doc.items) + 1, "docstatus": 1, **row})
	child.db_insert()
	_log(doc, _("Unit {0} added for {1} - {2}").format(rental_unit, hire_start, hire_end))
	refresh_contract(doc.name)
	return child.name


@frappe.whitelist()
def cancel_line(row: str, reason: str | None = None):
	doc, line = _contract_line(row)
	if line.line_status != "Reserved":
		frappe.throw(_("Only reserved lines can be cancelled"))
	frappe.db.set_value("Rental Contract Item", row, "line_status", "Cancelled")
	_log(doc, _("Line {0} ({1}) cancelled. {2}").format(line.idx, line.rental_unit, reason or ""))
	refresh_contract(doc.name)
	return doc.name


def _log(doc, text):
	doc.add_comment("Info", text)


# ---------------------------------------------------------------------- documents
@frappe.whitelist()
def make_invoice(contract: str, upto: str | None = None):
	frappe.has_permission("Rental Contract", "read", contract, throw=True)
	return billing.build_invoice(contract, upto=upto)


@frappe.whitelist()
def make_movement(source_name: str, movement_type: str = "Delivery"):
	"""Prepare an unsaved Rental Movement pre-filled with the eligible units."""
	from neotec_rental.neotec_rental.doctype.rental_movement.rental_movement import get_candidates

	contract = frappe.get_doc("Rental Contract", source_name)
	contract.check_permission("read")
	mv = frappe.new_doc("Rental Movement")
	mv.movement_type = movement_type
	mv.rental_contract = contract.name
	mv.customer = contract.customer
	mv.company = contract.company
	if movement_type == "Delivery":
		mv.to_location = contract.site_address_display
	elif movement_type == "Pickup":
		mv.from_location = contract.site_address_display
	for c in get_candidates(contract.name, movement_type):
		if movement_type == "Exchange":
			continue  # yard picks exchange units explicitly
		mv.append("items", {"direction": c.direction, "rental_unit": c.rental_unit, "contract_item": c.name,
							"item_name": c.item_name})
	return mv


# ---------------------------------------------------------------------- telematics
@frappe.whitelist()
def record_meter(rental_unit: str, meter_reading: float, fuel_level: float | None = None,
				 latitude: float | None = None, longitude: float | None = None):
	"""Lightweight feed for telematics: updates the unit's last reading."""
	doc = frappe.get_doc("Rental Unit", rental_unit)
	doc.check_permission("write")
	values = {"meter_reading": flt(meter_reading), "last_condition_on": now_datetime()}
	if fuel_level is not None:
		values["fuel_level"] = flt(fuel_level)
	doc.db_set(values)
	if latitude is not None and longitude is not None:
		doc.add_comment("Info", _("Telematics position {0}, {1}").format(latitude, longitude))
	return values


# ---------------------------------------------------------------------- process map
@frappe.whitelist()
def get_process_counts():
	"""Work waiting at each step of the Rental Process Map. A count is None when the user cannot read it."""
	def count(doctype, filters):
		if not frappe.has_permission(doctype, "read"):
			return None
		return frappe.db.count(doctype, filters)

	return {
		"units_available": count("Rental Unit", {"status": "Available"}),
		"units_repair": count("Rental Unit", {"status": "Under Repair"}),
		"contracts_draft": count("Rental Contract", {"docstatus": 0}),
		"contracts_reserved": count("Rental Contract", {"docstatus": 1, "status": "Reserved"}),
		"contracts_active": count("Rental Contract", {"docstatus": 1, "status": ["in", ["Active", "Partially Returned"]]}),
		"contracts_overdue": count("Rental Contract", {"docstatus": 1, "status": "Overdue"}),
		"deliveries_open": count("Rental Movement", {"docstatus": 0, "movement_type": "Delivery"}),
		"pickups_open": count("Rental Movement", {"docstatus": 0, "movement_type": "Pickup"}),
		"service_open": count("Rental Service Order", {"status": ["in", ["Open", "In Progress"]]}),
		"invoices_draft": count("Sales Invoice", {"docstatus": 0, "rental_contract": ["is", "set"]}),
		"deposits_to_refund": count("Rental Contract", {"docstatus": 1, "status": "Completed", "deposit_status": "Received"}),
	}

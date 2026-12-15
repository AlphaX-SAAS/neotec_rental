# Copyright (c) 2026, Neotec Integrated Solutions and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, get_datetime, now_datetime

from neotec_rental.engine.availability import assert_available
from neotec_rental.engine.pricing import quote_line


class RentalContract(Document):
	def validate(self):
		self.set_defaults()
		self.validate_lines()
		self.check_internal_overlap()
		self.check_availability()
		self.price_lines()
		self.set_totals()
		self.set_status()

	def on_submit(self):
		for row in self.items:
			row.db_set("line_status", "Reserved", update_modified=False)
		if flt(self.deposit_amount) and self.deposit_status == "Not Required":
			self.db_set("deposit_status", "Pending")
		self.set_status(update=True)

	def on_update_after_submit(self):
		self.set_totals()
		self.set_status(update=True)

	def on_cancel(self):
		moved = frappe.get_all(
			"Rental Movement", filters={"rental_contract": self.name, "docstatus": 1}, pluck="name", limit=1
		)
		if moved:
			frappe.throw(_("Cancel the submitted movements first, starting with {0}").format(moved[0]))
		for row in self.items:
			row.db_set("line_status", "Cancelled", update_modified=False)
		self.db_set("status", "Cancelled")

	# ------------------------------------------------------------------ helpers
	def set_defaults(self):
		if not self.company:
			self.company = frappe.db.get_single_value("Rental Settings", "default_company") or frappe.defaults.get_user_default("Company")
		if not self.currency and self.company:
			self.currency = frappe.get_cached_value("Company", self.company, "default_currency")
		if self.site_address:
			from frappe.contacts.doctype.address.address import get_address_display

			self.site_address_display = get_address_display(self.site_address)
		if self.tc_name and not self.terms:
			self.terms = frappe.db.get_value("Terms and Conditions", self.tc_name, "terms")
		for row in self.items:
			row.hire_start = row.hire_start or self.hire_start
			row.hire_end = row.hire_end or self.hire_end
			if self.docstatus == 0:
				row.line_status = "Draft"

	def validate_lines(self):
		for row in self.items:
			if not row.hire_start or not row.hire_end:
				frappe.throw(_("Row {0}: hire start and end are required").format(row.idx))
			if get_datetime(row.hire_end) <= get_datetime(row.hire_start):
				frappe.throw(_("Row {0}: hire end must be after hire start").format(row.idx))
			unit_company = frappe.db.get_value("Rental Unit", row.rental_unit, "company")
			if unit_company and unit_company != self.company:
				frappe.throw(_("Row {0}: unit {1} belongs to company {2}").format(row.idx, row.rental_unit, unit_company))

	def check_internal_overlap(self):
		active = [r for r in self.items if r.line_status not in ("Returned", "Cancelled")]
		for i, a in enumerate(active):
			for b in active[i + 1:]:
				if a.rental_unit == b.rental_unit and get_datetime(a.hire_start) < get_datetime(b.hire_end) \
						and get_datetime(b.hire_start) < get_datetime(a.hire_end):
					frappe.throw(_("Rows {0} and {1} book unit {2} for overlapping periods").format(
						a.idx, b.idx, frappe.bold(a.rental_unit)))

	def check_availability(self):
		if self.docstatus == 2:
			return
		for row in self.items:
			if row.line_status in ("Returned", "Cancelled", "On Hire"):
				continue
			assert_available(row.rental_unit, row.hire_start, row.hire_end, exclude_parent=self.name)

	def price_lines(self):
		for row in self.items:
			if row.line_status in ("Returned", "Cancelled"):
				continue
			q = quote_line(row, self.company, self.customer, self.rate_card)
			for k, v in q.items():
				if k in ("daily_rate", "weekly_rate", "monthly_rate", "min_hire_days") and row.rate_override:
					continue
				if k == "hire_item" and row.hire_item:
					continue
				row.set(k, v)

	def set_totals(self):
		self.total_hire_amount = sum(flt(r.amount) for r in self.items if r.line_status != "Cancelled")
		self.total_billed = sum(flt(r.billed_amount) for r in self.items)
		billed = [get_datetime(r.billed_upto) for r in self.items if r.billed_upto]
		self.billed_upto = max(billed) if billed else None
		self.damage_charges_total = flt(frappe.db.sql(
			"""select sum(d.charge_amount) from `tabRental Damage Line` d
			join `tabRental Movement` m on m.name = d.parent
			where m.rental_contract=%s and m.docstatus=1 and d.charge_to_customer=1""", self.name)[0][0])

	def compute_status(self) -> str:
		if self.docstatus == 0:
			return "Draft"
		if self.docstatus == 2:
			return "Cancelled"
		states = [r.line_status for r in self.items]
		live = [s for s in states if s != "Cancelled"]
		if not live:
			return "Cancelled"
		if all(s == "Returned" for s in live):
			return "Completed"
		now = now_datetime()
		if any(r.line_status == "On Hire" and get_datetime(r.hire_end) < now for r in self.items):
			return "Overdue"
		if "Returned" in live:
			return "Partially Returned"
		if "On Hire" in live:
			return "Active"
		return "Reserved"

	def set_status(self, update=False):
		status = self.compute_status()
		if update:
			values = {"status": status, "total_hire_amount": self.total_hire_amount,
					  "total_billed": self.total_billed, "billed_upto": self.billed_upto,
					  "damage_charges_total": self.damage_charges_total}
			self.db_set(values, update_modified=False)
		else:
			self.status = status


def refresh_contract(name: str):
	"""Reload, recompute totals and status after a movement or invoice touched the lines."""
	doc = frappe.get_doc("Rental Contract", name)
	doc.set_totals()
	doc.set_status(update=True)
	return doc

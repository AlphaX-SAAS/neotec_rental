# Copyright (c) 2026, Neotec Integrated Solutions and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, now_datetime


class RentalServiceOrder(Document):
	def validate(self):
		self.total_cost = flt(self.labour_cost) + flt(self.parts_cost)
		if not self.company:
			self.company = frappe.db.get_value("Rental Unit", self.rental_unit, "company")
		if self.status == "Completed" and not self.signed_off_on:
			frappe.throw(_("Use the Sign Off button to complete a service order"))
		if self.is_new() and self.status in ("Open", "In Progress"):
			other = frappe.db.get_value(
				"Rental Service Order",
				{"rental_unit": self.rental_unit, "status": ["in", ["Open", "In Progress"]]}, "name")
			if other:
				frappe.throw(_("Unit {0} already has an open service order {1}").format(self.rental_unit, other))

	def on_update(self):
		unit_status = frappe.db.get_value("Rental Unit", self.rental_unit, "status")
		if self.status in ("Open", "In Progress") and unit_status == "Available":
			frappe.db.set_value("Rental Unit", self.rental_unit, "status", "Under Repair")
		elif self.status in ("Completed", "Cancelled") and unit_status == "Under Repair":
			frappe.db.set_value("Rental Unit", self.rental_unit, "status", "Available")


@frappe.whitelist()
def sign_off(name: str, work_done: str | None = None):
	if not set(frappe.get_roles()) & {"Rental Workshop", "Rental Manager", "System Manager"}:
		frappe.throw(_("Only the workshop or a rental manager can sign off a unit"), frappe.PermissionError)
	doc = frappe.get_doc("Rental Service Order", name)
	if doc.status in ("Completed", "Cancelled"):
		frappe.throw(_("Service order is already {0}").format(doc.status))
	if work_done:
		doc.work_done = work_done
	doc.signed_off_by = frappe.session.user
	doc.signed_off_on = now_datetime()
	doc.status = "Completed"
	doc.save()
	return doc.status

# Copyright (c) 2026, Neotec Integrated Solutions and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import nowdate


class RentalUnit(Document):
	def validate(self):
		if not self.unit_name:
			self.unit_name = f"{self.item_name or self.item} {self.unit_code}"
		for field in ("serial_no", "asset"):
			value = self.get(field)
			if not value:
				continue
			other = frappe.db.get_value("Rental Unit", {field: value, "name": ["!=", self.name]}, "name")
			if other:
				frappe.throw(_("{0} {1} is already linked to unit {2}").format(_(self.meta.get_label(field)), value, other))
		if self.serial_no:
			serial_item = frappe.db.get_value("Serial No", self.serial_no, "item_code")
			if serial_item and serial_item != self.item:
				frappe.throw(_("Serial No {0} belongs to item {1}").format(self.serial_no, serial_item))
		if self.asset:
			asset_item = frappe.db.get_value("Asset", self.asset, "item_code")
			if asset_item and asset_item != self.item:
				frappe.throw(_("Asset {0} is for item {1}").format(self.asset, asset_item))
			if not self.purchase_value:
				self.purchase_value = frappe.db.get_value("Asset", self.asset, "gross_purchase_amount")

	def on_trash(self):
		if frappe.db.exists("Rental Contract Item", {"rental_unit": self.name, "docstatus": 1}):
			frappe.throw(_("Unit {0} is used on submitted contracts. Take it off fleet instead.").format(self.name))


@frappe.whitelist()
def set_off_fleet(unit: str, off: int = 1, on_date: str | None = None):
	doc = frappe.get_doc("Rental Unit", unit)
	doc.check_permission("write")
	off = int(off)
	if off and doc.status == "On Hire":
		frappe.throw(_("Unit is on hire. Book it back in first."))
	doc.db_set({"status": "Off Fleet" if off else "Available", "off_fleet_on": (on_date or nowdate()) if off else None})
	return doc.status

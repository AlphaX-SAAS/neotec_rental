# Copyright (c) 2026, Neotec Integrated Solutions and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class RentalSettings(Document):
	def validate(self):
		if (self.days_per_week or 0) < 1:
			self.days_per_week = 7
		if (self.days_per_month or 0) < (self.days_per_week or 7):
			frappe.throw(_("Days per month must be at least the days per week"))
		for field in ("default_hire_item", "damage_charge_item"):
			item = self.get(field)
			if item and frappe.db.get_value("Item", item, "is_stock_item"):
				frappe.throw(_("{0} must be a non-stock service item").format(_(self.meta.get_label(field))))
		if self.post_stock_movements and not self.on_hire_warehouse:
			frappe.throw(_("Set the On Hire Warehouse to post stock transfers"))

	def on_update(self):
		frappe.clear_cache(doctype="Rental Settings")

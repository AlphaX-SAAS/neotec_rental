# Copyright (c) 2026, Neotec Integrated Solutions and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate


class RentalRateCard(Document):
	def validate(self):
		if self.valid_from and self.valid_to and getdate(self.valid_to) < getdate(self.valid_from):
			frappe.throw(_("Valid To cannot be before Valid From"))
		if self.is_default and self.customer:
			frappe.throw(_("A customer-specific card cannot be the company default"))
		if not self.currency and self.company:
			self.currency = frappe.get_cached_value("Company", self.company, "default_currency")
		seen = set()
		for r in self.rates:
			key = (r.applies_to, r.item if r.applies_to == "Item" else r.item_group)
			if key in seen:
				frappe.throw(_("Row {0}: {1} {2} is listed twice").format(r.idx, r.applies_to, key[1]))
			seen.add(key)
			if flt(r.daily_rate) <= 0:
				frappe.throw(_("Row {0}: daily rate must be greater than zero").format(r.idx))
			if flt(r.weekly_rate) and flt(r.weekly_rate) < flt(r.daily_rate):
				frappe.throw(_("Row {0}: weekly rate is lower than the daily rate").format(r.idx))
			if flt(r.monthly_rate) and flt(r.weekly_rate) and flt(r.monthly_rate) < flt(r.weekly_rate):
				frappe.throw(_("Row {0}: monthly rate is lower than the weekly rate").format(r.idx))
		if self.is_default:
			frappe.db.sql(
				"""update `tabRental Rate Card` set is_default=0
				where company=%s and name!=%s and is_default=1""", (self.company, self.name))

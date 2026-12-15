# Copyright (c) 2026, Neotec Integrated Solutions and contributors

import frappe
from frappe import _
from frappe.utils import get_datetime, now_datetime

from neotec_rental.engine.pricing import amount_between


def execute(filters=None):
	f = frappe._dict(filters or {})
	now = now_datetime()
	cond = ["c.docstatus = 1", "ci.line_status = 'On Hire'", "ci.hire_end < %(now)s"]
	if f.company:
		cond.append("c.company = %(company)s")
	if f.customer:
		cond.append("c.customer = %(customer)s")
	if f.depot:
		cond.append("c.depot = %(depot)s")
	rows = frappe.db.sql(
		f"""select ci.name, ci.parent as contract, c.customer, c.customer_name, ci.rental_unit, ci.item_name,
			ci.hire_end, ci.actual_out, ci.daily_rate, ci.weekly_rate, ci.monthly_rate, ci.min_hire_days,
			c.site_address_display as site, c.site_contact_phone as phone
		from `tabRental Contract Item` ci join `tabRental Contract` c on c.name = ci.parent
		where {' and '.join(cond)} order by ci.hire_end""", {**f, "now": now}, as_dict=True)
	data = []
	for r in rows:
		hours = (now - get_datetime(r.hire_end)).total_seconds() / 3600
		r.min_hire_days = 0
		data.append({
			"contract": r.contract, "customer": r.customer, "customer_name": r.customer_name,
			"rental_unit": r.rental_unit, "item_name": r.item_name, "hire_end": r.hire_end,
			"overdue_days": round(hours / 24, 1),
			"overdue_value": amount_between(r, r.hire_end, now),
			"site": (r.site or "").replace("<br>", ", "), "phone": r.phone,
		})
	columns = [
		{"fieldname": "contract", "label": _("Contract"), "fieldtype": "Link", "options": "Rental Contract", "width": 140},
		{"fieldname": "customer", "label": _("Customer"), "fieldtype": "Link", "options": "Customer", "width": 120},
		{"fieldname": "customer_name", "label": _("Customer Name"), "fieldtype": "Data", "width": 160},
		{"fieldname": "rental_unit", "label": _("Unit"), "fieldtype": "Link", "options": "Rental Unit", "width": 130},
		{"fieldname": "item_name", "label": _("Equipment"), "fieldtype": "Data", "width": 160},
		{"fieldname": "hire_end", "label": _("Due Back"), "fieldtype": "Datetime", "width": 150},
		{"fieldname": "overdue_days", "label": _("Days Overdue"), "fieldtype": "Float", "width": 110},
		{"fieldname": "overdue_value", "label": _("Unbooked Overrun Value"), "fieldtype": "Currency", "width": 160},
		{"fieldname": "site", "label": _("Site"), "fieldtype": "Data", "width": 200},
		{"fieldname": "phone", "label": _("Site Phone"), "fieldtype": "Data", "width": 120},
	]
	return columns, data

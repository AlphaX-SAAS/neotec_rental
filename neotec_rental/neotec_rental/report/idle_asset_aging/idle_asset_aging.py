# Copyright (c) 2026, Neotec Integrated Solutions and contributors

import frappe
from frappe import _
from frappe.utils import date_diff, getdate, now_datetime, nowdate

BUCKETS = ((7, "0-7"), (30, "8-30"), (90, "31-90"), (10 ** 6, "90+"))


def execute(filters=None):
	f = frappe._dict(filters or {})
	filt = {"status": "Available"}
	for k in ("company", "depot", "item_group"):
		if f.get(k):
			filt[k] = f[k]
	units = frappe.get_all("Rental Unit", filters=filt,
						   fields=["name", "item_name", "item_group", "depot", "commissioned_on", "creation", "purchase_value"])
	if not units:
		return columns(), []
	names = [u.name for u in units]
	last = dict(frappe.db.sql("""select rental_unit, max(actual_return) from `tabRental Contract Item`
		where docstatus=1 and rental_unit in %s and actual_return is not null group by rental_unit""", [names]))
	nxt = dict(frappe.db.sql("""select rental_unit, min(hire_start) from `tabRental Contract Item`
		where docstatus=1 and line_status='Reserved' and rental_unit in %s and hire_start > %s
		group by rental_unit""", [names, now_datetime()]))
	data = []
	today = getdate(nowdate())
	for u in units:
		since = last.get(u.name) or u.commissioned_on or u.creation
		idle = max(date_diff(today, getdate(since)), 0)
		bucket = next(lbl for lim, lbl in BUCKETS if idle <= lim)
		if f.min_days and idle < int(f.min_days):
			continue
		data.append({"unit": u.name, "item_name": u.item_name, "item_group": u.item_group, "depot": u.depot,
					 "idle_since": getdate(since), "idle_days": idle, "bucket": bucket,
					 "next_booking": nxt.get(u.name), "purchase_value": u.purchase_value,
					 "ever_hired": 1 if last.get(u.name) else 0})
	data.sort(key=lambda x: -x["idle_days"])
	chart = {"data": {"labels": [b[1] for b in BUCKETS],
					  "datasets": [{"name": _("Units"), "values": [sum(1 for d in data if d["bucket"] == b[1]) for b in BUCKETS]}]},
			 "type": "bar", "colors": ["#b45309"]}
	return columns(), data, None, chart


def columns():
	return [
		{"fieldname": "unit", "label": _("Unit"), "fieldtype": "Link", "options": "Rental Unit", "width": 150},
		{"fieldname": "item_name", "label": _("Equipment"), "fieldtype": "Data", "width": 180},
		{"fieldname": "item_group", "label": _("Category"), "fieldtype": "Link", "options": "Item Group", "width": 140},
		{"fieldname": "depot", "label": _("Depot"), "fieldtype": "Link", "options": "Warehouse", "width": 140},
		{"fieldname": "idle_since", "label": _("Idle Since"), "fieldtype": "Date", "width": 100},
		{"fieldname": "idle_days", "label": _("Idle Days"), "fieldtype": "Int", "width": 90},
		{"fieldname": "bucket", "label": _("Age Band"), "fieldtype": "Data", "width": 90},
		{"fieldname": "next_booking", "label": _("Next Booking"), "fieldtype": "Datetime", "width": 150},
		{"fieldname": "ever_hired", "label": _("Ever Hired"), "fieldtype": "Check", "width": 90},
		{"fieldname": "purchase_value", "label": _("Fleet Cost"), "fieldtype": "Currency", "width": 120},
	]

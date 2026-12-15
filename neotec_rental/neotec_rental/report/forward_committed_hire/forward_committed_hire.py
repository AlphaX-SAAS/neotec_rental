# Copyright (c) 2026, Neotec Integrated Solutions and contributors
# Committed hire value still to be earned, spread across calendar months by days.

import frappe
from frappe import _
from frappe.utils import add_months, flt, get_datetime, get_first_day, getdate, now_datetime

GROUPS = {"Customer": "c.customer", "Category": "u.item_group", "Depot": "c.depot"}


def execute(filters=None):
	f = frappe._dict(filters or {})
	months = min(max(int(f.months or 6), 1), 24)
	now = now_datetime()
	grp = GROUPS.get(f.group_by or "Customer", "c.customer")
	cond = ["c.docstatus = 1", "ci.line_status in ('Reserved','On Hire')", "ci.hire_end > %(now)s"]
	if f.company:
		cond.append("c.company = %(company)s")
	rows = frappe.db.sql(
		f"""select {grp} as grp, ci.hire_start, ci.hire_end, ci.amount, ci.billed_amount
		from `tabRental Contract Item` ci join `tabRental Contract` c on c.name = ci.parent
		left join `tabRental Unit` u on u.name = ci.rental_unit
		where {' and '.join(cond)}""", {**f, "now": now}, as_dict=True)

	start_month = get_first_day(getdate(now))
	edges = [get_datetime(add_months(start_month, i)) for i in range(months + 1)]
	keys = [f"m{i}" for i in range(months)]
	out = {}
	for r in rows:
		s, e = get_datetime(r.hire_start), get_datetime(r.hire_end)
		span = (e - s).total_seconds()
		if span <= 0:
			continue
		remaining = max(flt(r.amount) - flt(r.billed_amount), 0)
		future_start = max(s, now)
		future_span = (e - future_start).total_seconds()
		if future_span <= 0 or remaining <= 0:
			continue
		d = out.setdefault(r.grp or _("Not Set"), {"grp": r.grp or _("Not Set"), "lines": 0, "total": 0, **{k: 0 for k in keys}})
		d["lines"] += 1
		for i, k in enumerate(keys):
			a, b = max(future_start, edges[i]), min(e, edges[i + 1])
			if b > a:
				v = remaining * (b - a).total_seconds() / future_span
				d[k] += v
				d["total"] += v
	data = sorted(out.values(), key=lambda x: -x["total"])
	label = {"Customer": ("Link", "Customer"), "Category": ("Link", "Item Group"), "Depot": ("Link", "Warehouse")}[f.group_by or "Customer"]
	columns = [{"fieldname": "grp", "label": _(f.group_by or "Customer"), "fieldtype": label[0], "options": label[1], "width": 200},
			   {"fieldname": "lines", "label": _("Lines"), "fieldtype": "Int", "width": 70}]
	for i, k in enumerate(keys):
		columns.append({"fieldname": k, "label": edges[i].strftime("%b %Y"), "fieldtype": "Currency", "width": 115})
	columns.append({"fieldname": "total", "label": _("Total Committed"), "fieldtype": "Currency", "width": 140})
	chart = {"data": {"labels": [c["label"] for c in columns[2:-1]],
					  "datasets": [{"name": _("Committed"), "values": [round(sum(d[k] for d in data), 2) for k in keys]}]},
			 "type": "bar", "colors": ["#2563eb"]} if data else None
	return columns, data, None, chart

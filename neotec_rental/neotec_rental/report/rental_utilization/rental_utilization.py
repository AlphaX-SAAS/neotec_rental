# Copyright (c) 2026, Neotec Integrated Solutions and contributors
# Utilization = on-hire days / available days. Workshop and off-fleet days are removed from the
# denominator in the main figure and shown separately, so the number is honest rather than flattered.

import frappe
from frappe import _
from frappe.utils import add_days, date_diff, flt, getdate, nowdate

GROUPS = {"Unit": "rental_unit", "Category": "item_group", "Depot": "depot", "Item": "item"}


def execute(filters=None):
	f = frappe._dict(filters or {})
	f.from_date = getdate(f.from_date or add_days(nowdate(), -30))
	f.to_date = getdate(f.to_date or nowdate())
	key = GROUPS.get(f.group_by or "Unit", "rental_unit")

	cond, values = ["snapshot_date between %(from_date)s and %(to_date)s"], dict(f)
	for fld in ("company", "depot", "item_group", "item"):
		if f.get(fld):
			cond.append(f"{fld} = %({fld})s")
	rows = frappe.db.sql(
		f"""select {key} as grp,
			sum(state='On Hire') as on_hire, sum(state='Available') as idle,
			sum(state='Under Repair') as repair, sum(state='Off Fleet') as off_fleet,
			count(*) as total, count(distinct rental_unit) as units
		from `tabRental Utilization Snapshot` where {' and '.join(cond)}
		group by {key} order by {key}""", values, as_dict=True)

	data = []
	for r in rows:
		available = flt(r.on_hire) + flt(r.idle)
		in_fleet = available + flt(r.repair)
		data.append({
			"grp": r.grp, "units": r.units, "on_hire": r.on_hire, "idle": r.idle, "repair": r.repair,
			"off_fleet": r.off_fleet, "available": available,
			"utilization": flt(r.on_hire) * 100 / available if available else 0,
			"utilization_incl": flt(r.on_hire) * 100 / in_fleet if in_fleet else 0,
		})

	expected_days = date_diff(f.to_date, f.from_date) + 1
	have_days = frappe.db.sql("""select count(distinct snapshot_date) from `tabRental Utilization Snapshot`
		where snapshot_date between %s and %s""", (f.from_date, f.to_date))[0][0]
	message = None
	if have_days < expected_days:
		message = _("Snapshot covers {0} of {1} days. Rebuild it from Rental Settings for a complete picture.").format(
			have_days, expected_days)

	link = {"Unit": ("Link", "Rental Unit"), "Category": ("Link", "Item Group"), "Depot": ("Link", "Warehouse"),
			"Item": ("Link", "Item")}[f.group_by or "Unit"]
	columns = [
		{"fieldname": "grp", "label": _(f.group_by or "Unit"), "fieldtype": link[0], "options": link[1], "width": 200},
		{"fieldname": "units", "label": _("Units"), "fieldtype": "Int", "width": 70},
		{"fieldname": "on_hire", "label": _("On-hire Days"), "fieldtype": "Int", "width": 110},
		{"fieldname": "idle", "label": _("Idle Days"), "fieldtype": "Int", "width": 100},
		{"fieldname": "available", "label": _("Available Days"), "fieldtype": "Int", "width": 120},
		{"fieldname": "repair", "label": _("Workshop Days"), "fieldtype": "Int", "width": 120},
		{"fieldname": "off_fleet", "label": _("Off-fleet Days"), "fieldtype": "Int", "width": 120},
		{"fieldname": "utilization", "label": _("Utilization %"), "fieldtype": "Percent", "width": 120},
		{"fieldname": "utilization_incl", "label": _("Incl. Workshop %"), "fieldtype": "Percent", "width": 130},
	]
	chart = {
		"data": {"labels": [d["grp"] for d in data[:30]],
				 "datasets": [{"name": _("Utilization %"), "values": [round(d["utilization"], 1) for d in data[:30]]}]},
		"type": "bar", "colors": ["#0e7490"],
	} if data else None
	total_on = sum(flt(d["on_hire"]) for d in data)
	total_av = sum(flt(d["available"]) for d in data)
	summary = [
		{"value": round(total_on * 100 / total_av, 1) if total_av else 0, "label": _("Fleet Utilization %"),
		 "datatype": "Percent", "indicator": "Blue"},
		{"value": total_on, "label": _("On-hire Days"), "datatype": "Int"},
		{"value": sum(flt(d["repair"]) for d in data), "label": _("Workshop Days"), "datatype": "Int", "indicator": "Red"},
	]
	return columns, data, message, chart, summary

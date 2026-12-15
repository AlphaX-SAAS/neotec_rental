# Copyright (c) 2026, Neotec Integrated Solutions and contributors

import frappe
from frappe import _
from frappe.utils import add_days, flt, getdate, nowdate


def execute(filters=None):
	f = frappe._dict(filters or {})
	f.from_date = getdate(f.from_date or add_days(nowdate(), -90))
	f.to_date = getdate(f.to_date or nowdate())
	by_cat = f.group_by == "Category"
	grp = "u.item_group" if by_cat else "sii.rental_unit"

	cond = ["si.docstatus = 1", "si.posting_date between %(from_date)s and %(to_date)s", "ifnull(sii.rental_unit,'') != ''"]
	if f.company:
		cond.append("si.company = %(company)s")
	if f.item_group:
		cond.append("u.item_group = %(item_group)s")
	rev = frappe.db.sql(
		f"""select {grp} as grp,
			sum(case when ifnull(sii.rental_damage_line,'')='' then sii.base_net_amount else 0 end) as hire,
			sum(case when ifnull(sii.rental_damage_line,'')!='' then sii.base_net_amount else 0 end) as damage,
			count(distinct sii.rental_unit) as units
		from `tabSales Invoice Item` sii
		join `tabSales Invoice` si on si.name = sii.parent
		left join `tabRental Unit` u on u.name = sii.rental_unit
		where {' and '.join(cond)} group by {grp}""", f, as_dict=True)

	days = {r.grp: r for r in frappe.db.sql(
		f"""select {'item_group' if by_cat else 'rental_unit'} as grp, sum(state='On Hire') as on_hire,
			sum(state in ('On Hire','Available')) as available
		from `tabRental Utilization Snapshot` where snapshot_date between %(from_date)s and %(to_date)s
		group by grp""", f, as_dict=True)}
	value_rows = frappe.db.sql(
		f"""select {'item_group' if by_cat else 'name'} as grp, sum(purchase_value) as pv, count(*) as fleet
		from `tabRental Unit` group by grp""", as_dict=True)
	values = {r.grp: r for r in value_rows}

	data = []
	for r in rev:
		d = days.get(r.grp) or frappe._dict()
		v = values.get(r.grp) or frappe._dict()
		total = flt(r.hire) + flt(r.damage)
		units = flt(v.fleet) or flt(r.units) or 1
		data.append({
			"grp": r.grp, "hire": r.hire, "damage": r.damage, "total": total,
			"per_unit": total / units,
			"on_hire": d.get("on_hire") or 0,
			"per_hire_day": flt(r.hire) / flt(d.on_hire) if d.get("on_hire") else 0,
			"purchase_value": v.get("pv") or 0,
			"return_pct": total * 100 / flt(v.pv) if v.get("pv") else 0,
		})
	data.sort(key=lambda x: -x["total"])
	columns = [
		{"fieldname": "grp", "label": _("Category") if by_cat else _("Unit"), "fieldtype": "Link",
		 "options": "Item Group" if by_cat else "Rental Unit", "width": 200},
		{"fieldname": "hire", "label": _("Hire Revenue"), "fieldtype": "Currency", "width": 130},
		{"fieldname": "damage", "label": _("Damage Recovery"), "fieldtype": "Currency", "width": 130},
		{"fieldname": "total", "label": _("Total Revenue"), "fieldtype": "Currency", "width": 130},
		{"fieldname": "per_unit", "label": _("Revenue per Unit"), "fieldtype": "Currency", "width": 130},
		{"fieldname": "on_hire", "label": _("On-hire Days"), "fieldtype": "Int", "width": 100},
		{"fieldname": "per_hire_day", "label": _("Yield per Hire Day"), "fieldtype": "Currency", "width": 130},
		{"fieldname": "purchase_value", "label": _("Fleet Cost"), "fieldtype": "Currency", "width": 120},
		{"fieldname": "return_pct", "label": _("Revenue / Cost %"), "fieldtype": "Percent", "width": 120},
	]
	return columns, data

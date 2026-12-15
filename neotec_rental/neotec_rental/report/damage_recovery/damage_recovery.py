# Copyright (c) 2026, Neotec Integrated Solutions and contributors

import frappe
from frappe import _
from frappe.utils import add_days, flt, getdate, nowdate


def execute(filters=None):
	f = frappe._dict(filters or {})
	f.from_date = getdate(f.from_date or add_days(nowdate(), -90))
	f.to_date = getdate(f.to_date or nowdate())
	cond = ["m.docstatus = 1", "date(m.movement_datetime) between %(from_date)s and %(to_date)s"]
	if f.company:
		cond.append("m.company = %(company)s")
	if f.customer:
		cond.append("m.customer = %(customer)s")
	rows = frappe.db.sql(
		f"""select d.name, m.name as movement, m.rental_contract, m.customer, date(m.movement_datetime) as date,
			d.rental_unit, d.description, d.estimated_cost, d.charge_to_customer, d.charge_amount, d.sales_invoice,
			(select sum(so.total_cost) from `tabRental Service Order` so
				where so.source_movement = m.name and so.rental_unit = d.rental_unit and so.status != 'Cancelled') as repair_cost,
			(select si.docstatus from `tabSales Invoice` si where si.name = d.sales_invoice) as si_status
		from `tabRental Damage Line` d join `tabRental Movement` m on m.name = d.parent
		where {' and '.join(cond)} order by m.movement_datetime desc""", f, as_dict=True)
	data = []
	for r in rows:
		cost = flt(r.repair_cost) or flt(r.estimated_cost)
		billed = flt(r.charge_amount) if r.si_status == 1 else 0
		status = _("Not Charged") if not r.charge_to_customer else (_("Invoiced") if billed else _("To Invoice"))
		data.append({**r, "repair_cost": cost, "billed": billed, "status": status,
					 "recovery": billed * 100 / cost if cost else 0})
	if f.only_open:
		data = [d for d in data if d["status"] == _("To Invoice")]
	columns = [
		{"fieldname": "date", "label": _("Date"), "fieldtype": "Date", "width": 95},
		{"fieldname": "movement", "label": _("Movement"), "fieldtype": "Link", "options": "Rental Movement", "width": 140},
		{"fieldname": "rental_contract", "label": _("Contract"), "fieldtype": "Link", "options": "Rental Contract", "width": 140},
		{"fieldname": "customer", "label": _("Customer"), "fieldtype": "Link", "options": "Customer", "width": 130},
		{"fieldname": "rental_unit", "label": _("Unit"), "fieldtype": "Link", "options": "Rental Unit", "width": 120},
		{"fieldname": "description", "label": _("Damage"), "fieldtype": "Data", "width": 200},
		{"fieldname": "repair_cost", "label": _("Repair Cost"), "fieldtype": "Currency", "width": 110},
		{"fieldname": "charge_amount", "label": _("Charge"), "fieldtype": "Currency", "width": 110},
		{"fieldname": "billed", "label": _("Invoiced"), "fieldtype": "Currency", "width": 110},
		{"fieldname": "recovery", "label": _("Recovery %"), "fieldtype": "Percent", "width": 100},
		{"fieldname": "status", "label": _("Status"), "fieldtype": "Data", "width": 100},
		{"fieldname": "sales_invoice", "label": _("Invoice"), "fieldtype": "Link", "options": "Sales Invoice", "width": 140},
	]
	return columns, data

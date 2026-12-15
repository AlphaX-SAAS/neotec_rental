"""Daily per-unit state snapshot. Deterministic from source documents, so any date can be rebuilt."""

from __future__ import annotations

import frappe
from frappe.utils import add_days, getdate, nowdate


def unit_state_for_day(day, units, hires, repairs) -> dict:
	"""Pure: decide each unit's state for one day. Priority: Off Fleet > On Hire > Under Repair > Available."""
	day = getdate(day)
	out = {}
	for u in units:
		state, contract = "Available", None
		if (u.get("commissioned_on") and getdate(u["commissioned_on"]) > day) or \
				(u.get("off_fleet_on") and getdate(u["off_fleet_on"]) <= day):
			state = "Off Fleet"
		else:
			for h in hires.get(u["name"], []):
				if getdate(h["actual_out"]) <= day and (not h.get("actual_return") or getdate(h["actual_return"]) >= day):
					state, contract = "On Hire", h["parent"]
					break
			if state == "Available":
				for r in repairs.get(u["name"], []):
					if getdate(r["reported_on"]) <= day and (not r.get("signed_off_on") or getdate(r["signed_off_on"]) >= day):
						state = "Under Repair"
						break
		out[u["name"]] = (state, contract)
	return out


def build_snapshot(from_date, to_date=None):
	from_date, to_date = getdate(from_date), getdate(to_date or from_date)
	units = frappe.get_all("Rental Unit", fields=["name", "item", "item_group", "depot", "company",
												  "commissioned_on", "off_fleet_on"])
	hires, repairs = {}, {}
	for h in frappe.db.sql(
		"""select ci.rental_unit, ci.parent, ci.actual_out, ci.actual_return
		from `tabRental Contract Item` ci join `tabRental Contract` c on c.name = ci.parent
		where c.docstatus = 1 and ci.actual_out is not null and date(ci.actual_out) <= %(to)s
			and (ci.actual_return is null or date(ci.actual_return) >= %(from)s)""",
		{"from": from_date, "to": to_date}, as_dict=True):
		hires.setdefault(h.rental_unit, []).append(h)
	for r in frappe.db.sql(
		"""select rental_unit, reported_on, signed_off_on from `tabRental Service Order`
		where status != 'Cancelled' and date(reported_on) <= %(to)s
			and (signed_off_on is null or date(signed_off_on) >= %(from)s)""",
		{"from": from_date, "to": to_date}, as_dict=True):
		repairs.setdefault(r.rental_unit, []).append(r)

	day, total = from_date, 0
	fields = ["name", "snapshot_date", "rental_unit", "state", "item", "item_group", "depot", "company",
			  "rental_contract", "owner", "modified_by", "creation", "modified", "docstatus"]
	now = frappe.utils.now()
	while day <= to_date:
		frappe.db.delete("Rental Utilization Snapshot", {"snapshot_date": day})
		states = unit_state_for_day(day, units, hires, repairs)
		rows = []
		for u in units:
			state, contract = states[u.name]
			rows.append((frappe.generate_hash(length=12), day, u.name, state, u.item, u.item_group, u.depot,
						 u.company, contract, "Administrator", "Administrator", now, now, 0))
		if rows:
			frappe.db.bulk_insert("Rental Utilization Snapshot", fields, rows)
		total += len(rows)
		day = add_days(day, 1)
	frappe.db.commit()
	return total


@frappe.whitelist()
def rebuild(from_date: str, to_date: str | None = None):
	frappe.only_for(("Rental Manager", "System Manager"))
	to_date = to_date or nowdate()
	if (getdate(to_date) - getdate(from_date)).days > 31:
		frappe.enqueue(build_snapshot, queue="long", timeout=3600, from_date=from_date, to_date=to_date)
		return {"queued": True}
	return {"rows": build_snapshot(from_date, to_date)}

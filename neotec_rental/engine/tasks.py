"""Scheduled jobs."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import add_days, add_to_date, get_datetime, now_datetime, nowdate

from neotec_rental.engine.billing import build_invoice
from neotec_rental.engine.utilization import build_snapshot
from neotec_rental.neotec_rental.doctype.rental_contract.rental_contract import refresh_contract


def sweep_overdue_returns():
	"""Flag contracts whose on-hire units passed their hire end (plus grace) and assign the owner once."""
	grace = int(frappe.db.get_single_value("Rental Settings", "grace_minutes") or 0)
	cutoff = add_to_date(now_datetime(), minutes=-grace)
	notify = frappe.db.get_single_value("Rental Settings", "notify_overdue")
	contracts = frappe.db.sql_list(
		"""select distinct ci.parent from `tabRental Contract Item` ci
		join `tabRental Contract` c on c.name = ci.parent
		where c.docstatus = 1 and ci.line_status = 'On Hire' and ci.hire_end < %s""", cutoff)
	for name in contracts:
		doc = refresh_contract(name)
		if doc.overdue_flagged_on:
			continue
		doc.db_set("overdue_flagged_on", now_datetime(), update_modified=False)
		if notify:
			_assign(doc)
	frappe.db.commit()


def _assign(doc):
	from frappe.desk.form.assign_to import add

	try:
		add({
			"doctype": doc.doctype, "name": doc.name, "assign_to": [doc.owner],
			"description": _("Rental contract {0} for {1} is overdue for return").format(doc.name, doc.customer_name),
			"priority": "High", "date": nowdate(),
		})
	except Exception:
		frappe.log_error(title=f"Neotec Rental: overdue assignment failed for {doc.name}")


def run_periodic_invoicing():
	if not frappe.db.get_single_value("Rental Settings", "auto_periodic_invoicing"):
		return
	auto_submit = bool(frappe.db.get_single_value("Rental Settings", "auto_submit_invoices"))
	now = now_datetime()
	for c in frappe.get_all(
		"Rental Contract",
		filters={"docstatus": 1, "billing_frequency": ["in", ["Weekly", "Monthly"]],
				 "status": ["in", ["Active", "Overdue", "Partially Returned"]]},
		fields=["name", "billing_frequency", "billed_upto", "creation"],
	):
		period_days = 7 if c.billing_frequency == "Weekly" else 30
		anchor = c.billed_upto or _first_out(c.name)
		if not anchor or get_datetime(add_days(anchor, period_days)) > now:
			continue
		try:
			build_invoice(c.name, upto=now, submit=auto_submit, ignore_permissions=True)
			frappe.db.commit()
		except Exception:
			frappe.db.rollback()
			frappe.log_error(title=f"Neotec Rental: periodic invoice failed for {c.name}")


def _first_out(contract):
	return frappe.db.get_value("Rental Contract Item", {"parent": contract, "actual_out": ["is", "set"]},
							   "min(actual_out)")


def refresh_utilization_snapshot():
	days = int(frappe.db.get_single_value("Rental Settings", "snapshot_days_back") or 3)
	build_snapshot(add_days(nowdate(), -days), nowdate())

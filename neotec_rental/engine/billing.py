"""Hire invoicing.

Billing is cumulative: for each line we price the whole window from hire start to the
billing cut-off with the line's stored rates, then invoice only the difference from what
has already been billed. Tiered rates stay correct across many periodic invoices, and an
invoice can never disagree with the contract quote for the same window.
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import flt, get_datetime, now_datetime, nowdate

from neotec_rental.engine.pricing import amount_between
from neotec_rental.neotec_rental.doctype.rental_contract.rental_contract import refresh_contract

LINE = "Rental Contract Item"


def billing_window(contract, line, upto, explicit_upto: bool):
	"""Return (start, end) to bill cumulatively for a line, or None to skip it."""
	start = get_datetime(line.actual_out or line.hire_start)
	freq = contract.billing_frequency
	if line.line_status == "Returned":
		return start, get_datetime(line.actual_return)
	if line.line_status == "On Hire":
		if freq == "Upfront":
			return start, max(get_datetime(line.hire_end), upto)
		if freq in ("Weekly", "Monthly") or explicit_upto:
			return start, upto
		return None
	if line.line_status == "Reserved" and freq == "Upfront":
		return get_datetime(line.hire_start), get_datetime(line.hire_end)
	return None


def build_invoice(contract_name: str, upto=None, submit=False, ignore_permissions=False) -> str:
	contract = frappe.get_doc("Rental Contract", contract_name)
	if contract.docstatus != 1:
		frappe.throw(_("Contract must be submitted before invoicing"))
	if not ignore_permissions:
		frappe.has_permission("Sales Invoice", "create", throw=True)
	draft = frappe.db.get_value("Sales Invoice", {"rental_contract": contract.name, "docstatus": 0}, "name")
	if draft:
		frappe.throw(_("Draft invoice {0} already exists for this contract. Submit or delete it first.").format(
			frappe.get_desk_link("Sales Invoice", draft)))

	explicit = bool(upto)
	upto = get_datetime(upto) if upto else now_datetime()
	default_item = frappe.db.get_single_value("Rental Settings", "default_hire_item")

	si = frappe.new_doc("Sales Invoice")
	si.update({
		"customer": contract.customer, "company": contract.company, "currency": contract.currency,
		"posting_date": nowdate(), "set_posting_time": 1, "rental_contract": contract.name,
		"ignore_pricing_rule": 1,
		"remarks": _("Equipment hire under {0}").format(contract.name),
	})

	for line in contract.items:
		if line.line_status in ("Draft", "Cancelled"):
			continue
		window = billing_window(contract, line, upto, explicit)
		if not window:
			continue
		start, end = window
		cumulative = amount_between(line, start, end)
		delta = flt(cumulative - flt(line.billed_amount), 2)
		if delta <= 0.0:
			continue
		item = line.hire_item or default_item
		if not item:
			frappe.throw(_("Set a Default Hire Charge Item in Rental Settings or a Hire Charge Item on the rate card"))
		period_from = get_datetime(line.billed_upto) if line.billed_upto else start
		si.append("items", {
			"item_code": item, "qty": 1, "rate": delta, "price_list_rate": delta,
			"description": _("Hire of {0} ({1}) from {2} to {3}").format(
				line.rental_unit, line.item_name or line.item, frappe.format(period_from, "Datetime"),
				frappe.format(end, "Datetime")),
			"rental_unit": line.rental_unit, "rental_contract_item": line.name,
			"rental_from": period_from, "rental_to": end,
		})

	damage_item = frappe.db.get_single_value("Rental Settings", "damage_charge_item")
	for d in unbilled_damages(contract.name):
		item = d.charge_item or damage_item
		if not item:
			frappe.throw(_("Set a Damage Charge Item in Rental Settings"))
		si.append("items", {
			"item_code": item, "qty": 1, "rate": d.charge_amount, "price_list_rate": d.charge_amount,
			"description": _("Damage to {0}: {1}").format(d.rental_unit, d.description),
			"rental_unit": d.rental_unit, "rental_damage_line": d.name,
		})

	if not si.items:
		frappe.throw(_("Nothing to invoice up to {0}").format(frappe.format(upto, "Datetime")), title=_("No Charges"))

	si.set_missing_values()
	for row in si.items:  # keep our computed price even if a price list exists
		row.price_list_rate = row.rate
		row.discount_percentage = 0
	_apply_default_taxes(si)
	si.flags.ignore_permissions = ignore_permissions
	si.insert()
	if submit:
		si.submit()
	return si.name


def unbilled_damages(contract_name):
	return frappe.db.sql(
		"""
		select d.name, d.rental_unit, d.description, d.charge_amount, d.charge_item
		from `tabRental Damage Line` d
		join `tabRental Movement` m on m.name = d.parent
		where m.rental_contract = %s and m.docstatus = 1 and d.charge_to_customer = 1
			and d.charge_amount > 0 and ifnull(d.sales_invoice, '') = ''
		""",
		contract_name, as_dict=True,
	)


def _apply_default_taxes(si):
	if si.get("taxes"):
		return
	try:
		from erpnext.controllers.accounts_controller import get_default_taxes_and_charges

		res = get_default_taxes_and_charges("Sales Taxes and Charges Template", company=si.company)
	except Exception:
		return
	if res and res.get("taxes_and_charges"):
		si.taxes_and_charges = res["taxes_and_charges"]
		for t in res.get("taxes") or []:
			si.append("taxes", t)


# ---------------------------------------------------------------------- Sales Invoice hooks
def _rental_rows(doc):
	return [r for r in doc.items if r.get("rental_contract_item") or r.get("rental_damage_line")]


def on_sales_invoice_submit(doc, method=None):
	if not doc.get("rental_contract") or not _rental_rows(doc):
		return
	for r in _rental_rows(doc):
		if r.get("rental_contract_item"):
			cur = frappe.db.get_value(LINE, r.rental_contract_item, ["billed_amount", "billed_upto"], as_dict=True)
			if not cur:
				continue
			values = {"billed_amount": flt(cur.billed_amount) + flt(r.amount)}
			if not doc.is_return and r.rental_to and (not cur.billed_upto or get_datetime(r.rental_to) > get_datetime(cur.billed_upto)):
				values["billed_upto"] = r.rental_to
			frappe.db.set_value(LINE, r.rental_contract_item, values, update_modified=False)
		if r.get("rental_damage_line"):
			frappe.db.set_value("Rental Damage Line", r.rental_damage_line, "sales_invoice",
								None if doc.is_return else doc.name, update_modified=False)
	refresh_contract(doc.rental_contract)


def on_sales_invoice_cancel(doc, method=None):
	if not doc.get("rental_contract") or not _rental_rows(doc):
		return
	for r in _rental_rows(doc):
		if r.get("rental_contract_item"):
			billed = flt(frappe.db.get_value(LINE, r.rental_contract_item, "billed_amount")) - flt(r.amount)
			last = frappe.db.sql(
				"""select max(sii.rental_to) from `tabSales Invoice Item` sii
				join `tabSales Invoice` si on si.name = sii.parent
				where sii.rental_contract_item=%s and si.docstatus=1 and si.is_return=0 and si.name!=%s""",
				(r.rental_contract_item, doc.name))[0][0]
			frappe.db.set_value(LINE, r.rental_contract_item, {"billed_amount": max(billed, 0), "billed_upto": last},
								update_modified=False)
		if r.get("rental_damage_line"):
			frappe.db.set_value("Rental Damage Line", r.rental_damage_line, "sales_invoice",
								doc.return_against if doc.is_return else None, update_modified=False)
	refresh_contract(doc.rental_contract)


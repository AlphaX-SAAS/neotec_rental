"""Security deposits as unallocated customer Payment Entries linked to the contract."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import flt, nowdate


def _payment_entry(contract, payment_type: str, mode_of_payment: str, amount: float, reference_no=None):
	from erpnext.accounts.doctype.sales_invoice.sales_invoice import get_bank_cash_account
	from erpnext.accounts.party import get_party_account

	bank = get_bank_cash_account(mode_of_payment, contract.company).get("account")
	if not bank:
		frappe.throw(_("Set a default account for mode of payment {0} in {1}").format(mode_of_payment, contract.company))
	party_account = get_party_account("Customer", contract.customer, contract.company)

	pe = frappe.new_doc("Payment Entry")
	pe.update({
		"payment_type": payment_type, "company": contract.company, "posting_date": nowdate(),
		"mode_of_payment": mode_of_payment, "party_type": "Customer", "party": contract.customer,
		"paid_amount": amount, "received_amount": amount,
		"paid_from": party_account if payment_type == "Receive" else bank,
		"paid_to": bank if payment_type == "Receive" else party_account,
		"reference_no": reference_no or contract.name, "reference_date": nowdate(),
		"rental_contract": contract.name,
		"remarks": _("Security deposit {0} for rental contract {1}").format(
			_("received") if payment_type == "Receive" else _("refunded"), contract.name),
	})
	pe.insert()  # Payment Entry.validate fills account currencies, exchange rates and totals
	return pe.name


@frappe.whitelist()
def collect_deposit(contract: str, mode_of_payment: str, amount: float | None = None, reference_no: str | None = None):
	doc = frappe.get_doc("Rental Contract", contract)
	doc.check_permission("read")
	frappe.has_permission("Payment Entry", "create", throw=True)
	amount = flt(amount) or flt(doc.deposit_amount)
	if amount <= 0:
		frappe.throw(_("Enter a deposit amount"))
	if doc.deposit_status == "Received":
		frappe.throw(_("Deposit already received on {0}").format(doc.deposit_payment_entry))
	return _payment_entry(doc, "Receive", mode_of_payment, amount, reference_no)


@frappe.whitelist()
def refund_deposit(contract: str, mode_of_payment: str, amount: float | None = None):
	doc = frappe.get_doc("Rental Contract", contract)
	doc.check_permission("read")
	frappe.has_permission("Payment Entry", "create", throw=True)
	if doc.deposit_status != "Received":
		frappe.throw(_("No received deposit to refund"))
	paid = flt(frappe.db.get_value("Payment Entry", doc.deposit_payment_entry, "paid_amount"))
	return _payment_entry(doc, "Pay", mode_of_payment, flt(amount) or paid)


def on_payment_entry_submit(doc, method=None):
	if not doc.get("rental_contract") or doc.party_type != "Customer":
		return
	if doc.payment_type == "Receive":
		frappe.db.set_value("Rental Contract", doc.rental_contract,
							{"deposit_status": "Received", "deposit_payment_entry": doc.name}, update_modified=False)
	elif doc.payment_type == "Pay":
		frappe.db.set_value("Rental Contract", doc.rental_contract, "deposit_status", "Refunded", update_modified=False)


def on_payment_entry_cancel(doc, method=None):
	if not doc.get("rental_contract") or doc.party_type != "Customer":
		return
	if doc.payment_type == "Receive":
		frappe.db.set_value("Rental Contract", doc.rental_contract,
							{"deposit_status": "Pending", "deposit_payment_entry": None}, update_modified=False)
	elif doc.payment_type == "Pay":
		frappe.db.set_value("Rental Contract", doc.rental_contract, "deposit_status", "Received", update_modified=False)

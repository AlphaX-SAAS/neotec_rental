"""Optional stock side: serialized units physically move between depot and the On Hire warehouse."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import get_datetime


def stock_enabled() -> bool:
	return bool(frappe.db.get_single_value("Rental Settings", "post_stock_movements"))


def post_transfer(movement, legs: list[dict]) -> str | None:
	"""legs: [{unit, s_warehouse, t_warehouse}]. Only serialized units with stock are moved."""
	if not stock_enabled() or not legs:
		return None
	rows = []
	for leg in legs:
		u = frappe.db.get_value("Rental Unit", leg["unit"], ["item", "serial_no"], as_dict=True)
		if not u.serial_no or not frappe.db.get_value("Item", u.item, "is_stock_item"):
			continue
		if not leg.get("s_warehouse") or not leg.get("t_warehouse") or leg["s_warehouse"] == leg["t_warehouse"]:
			continue
		stock_uom = frappe.db.get_value("Item", u.item, "stock_uom")
		rows.append({
			"item_code": u.item, "qty": 1, "uom": stock_uom, "stock_uom": stock_uom, "conversion_factor": 1,
			"s_warehouse": leg["s_warehouse"], "t_warehouse": leg["t_warehouse"],
			"serial_no": u.serial_no, "use_serial_batch_fields": 1,
		})
	if not rows:
		return None
	dt = get_datetime(movement.movement_datetime)
	se = frappe.new_doc("Stock Entry")
	se.update({
		"stock_entry_type": "Material Transfer", "purpose": "Material Transfer", "company": movement.company,
		"set_posting_time": 1, "posting_date": dt.date(), "posting_time": dt.time(),
		"remarks": _("Rental movement {0}").format(movement.name),
	})
	for r in rows:
		se.append("items", r)
	se.flags.ignore_permissions = True
	se.insert()
	se.submit()
	return se.name


def cancel_transfer(stock_entry: str | None):
	if not stock_entry:
		return
	se = frappe.get_doc("Stock Entry", stock_entry)
	if se.docstatus == 1:
		se.flags.ignore_permissions = True
		se.cancel()

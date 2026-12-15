"""Idempotent seeders. Safe to run on every migrate."""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

MODULE = "Neotec Rental"

ROLES = ["Rental Manager", "Rental Hire Desk", "Rental Yard", "Rental Workshop", "Rental Accounts"]

ROLE_PROFILES = {
	"Neotec Rental - Hire Desk": ["Rental Hire Desk", "Sales User"],
	"Neotec Rental - Yard and Logistics": ["Rental Yard", "Stock User"],
	"Neotec Rental - Workshop": ["Rental Workshop"],
	"Neotec Rental - Manager": ["Rental Manager", "Rental Hire Desk", "Rental Yard", "Rental Workshop",
								"Sales User", "Stock User"],
	"Neotec Rental - Accounts": ["Rental Accounts", "Accounts User"],
}

CUSTOM_FIELDS = {
	"Sales Invoice": [
		dict(fieldname="rental_contract", label="Rental Contract", fieldtype="Link", options="Rental Contract",
			 insert_after="customer_name", read_only=1, in_standard_filter=1, module=MODULE),
	],
	"Sales Invoice Item": [
		dict(fieldname="rental_section", label="Rental", fieldtype="Section Break", insert_after="description",
			 collapsible=1, depends_on="rental_unit", module=MODULE),
		dict(fieldname="rental_unit", label="Rental Unit", fieldtype="Link", options="Rental Unit",
			 insert_after="rental_section", read_only=1, module=MODULE),
		dict(fieldname="rental_from", label="Hire From", fieldtype="Datetime", insert_after="rental_unit",
			 read_only=1, module=MODULE),
		dict(fieldname="rental_column", fieldtype="Column Break", insert_after="rental_from", module=MODULE),
		dict(fieldname="rental_to", label="Hire To", fieldtype="Datetime", insert_after="rental_column",
			 read_only=1, module=MODULE),
		dict(fieldname="rental_contract_item", label="Rental Contract Line", fieldtype="Data",
			 insert_after="rental_to", read_only=1, hidden=1, module=MODULE),
		dict(fieldname="rental_damage_line", label="Rental Damage Line", fieldtype="Data",
			 insert_after="rental_contract_item", read_only=1, hidden=1, module=MODULE),
	],
	"Payment Entry": [
		dict(fieldname="rental_contract", label="Rental Contract", fieldtype="Link", options="Rental Contract",
			 insert_after="party_name", read_only=1, module=MODULE),
	],
}


def after_install():
	seed()


def after_migrate():
	seed()


def seed():
	make_roles()
	make_role_profiles()
	create_custom_fields(CUSTOM_FIELDS, update=True)
	make_service_items()
	make_settings()
	frappe.db.commit()


def make_roles():
	for role in ROLES:
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 1}).insert(ignore_permissions=True)


def make_role_profiles():
	for name, roles in ROLE_PROFILES.items():
		roles = [r for r in roles if frappe.db.exists("Role", r)]
		if frappe.db.exists("Role Profile", name):
			doc = frappe.get_doc("Role Profile", name)
			have = {r.role for r in doc.roles}
			missing = [r for r in roles if r not in have]
			if not missing:
				continue
			for r in missing:
				doc.append("roles", {"role": r})
			doc.save(ignore_permissions=True)
		else:
			doc = frappe.get_doc({"doctype": "Role Profile", "role_profile": name,
								  "roles": [{"role": r} for r in roles]})
			doc.insert(ignore_permissions=True)


def make_service_items():
	group = "Services" if frappe.db.exists("Item Group", "Services") else frappe.db.get_value(
		"Item Group", {"is_group": 0}, "name")
	uom = "Nos" if frappe.db.exists("UOM", "Nos") else frappe.db.get_value("UOM", {}, "name")
	if not group or not uom:
		return
	for code, name in (("RENTAL-HIRE", "Equipment Hire Charge"), ("RENTAL-DAMAGE", "Equipment Damage Charge")):
		if frappe.db.exists("Item", code):
			continue
		frappe.get_doc({
			"doctype": "Item", "item_code": code, "item_name": name, "item_group": group, "stock_uom": uom,
			"is_stock_item": 0, "is_sales_item": 1, "is_purchase_item": 0, "include_item_in_manufacturing": 0,
			"description": name,
		}).insert(ignore_permissions=True)


def make_settings():
	s = frappe.get_single("Rental Settings")
	changed = False
	defaults = {"days_per_week": 7, "days_per_month": 28, "part_day_rule": "Full Day", "grace_minutes": 60,
				"half_day_threshold_hours": 4, "snapshot_days_back": 3, "auto_service_on_damage": 1,
				"notify_overdue": 1}
	for k, v in defaults.items():
		if s.get(k) in (None, "", 0) and k not in ("auto_service_on_damage", "notify_overdue"):
			s.set(k, v)
			changed = True
	if not s.default_hire_item and frappe.db.exists("Item", "RENTAL-HIRE"):
		s.default_hire_item, changed = "RENTAL-HIRE", True
	if not s.damage_charge_item and frappe.db.exists("Item", "RENTAL-DAMAGE"):
		s.damage_charge_item, changed = "RENTAL-DAMAGE", True
	if not s.default_company:
		company = frappe.db.get_single_value("Global Defaults", "default_company")
		if company:
			s.default_company, changed = company, True
	if changed:
		s.flags.ignore_mandatory = True
		s.save(ignore_permissions=True)


def before_uninstall():
	for dt, fields in CUSTOM_FIELDS.items():
		for f in fields:
			name = frappe.db.get_value("Custom Field", {"dt": dt, "fieldname": f["fieldname"]})
			if name:
				frappe.delete_doc("Custom Field", name, ignore_permissions=True)

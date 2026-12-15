# Copyright (c) 2026, Neotec Integrated Solutions and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, get_datetime

from neotec_rental.engine import stock
from neotec_rental.engine.availability import assert_available
from neotec_rental.neotec_rental.doctype.rental_contract.rental_contract import refresh_contract

DIRECTIONS = {"Delivery": {"Out"}, "Pickup": {"In"}, "Exchange": {"Out", "In"},
			  "Site Transfer": {"Out"}, "Depot Transfer": {"Out"}}
BAD_CONDITIONS = ("Damaged", "Not Working")


class RentalMovement(Document):
	# ------------------------------------------------------------------ validate
	def validate(self):
		self.contract = None
		if self.movement_type != "Depot Transfer":
			self.contract = frappe.get_doc("Rental Contract", self.rental_contract)
			if self.contract.docstatus != 1:
				frappe.throw(_("Contract {0} must be submitted").format(self.rental_contract))
			if self.contract.status in ("Completed", "Cancelled") and self.movement_type != "Pickup":
				frappe.throw(_("Contract {0} is {1}").format(self.rental_contract, self.contract.status))
			self.company = self.contract.company
			self.customer = self.contract.customer
			if not self.to_location and self.movement_type == "Delivery":
				self.to_location = self.contract.site_address_display
		elif not self.company:
			self.company = frappe.db.get_single_value("Rental Settings", "default_company")

		self.validate_rows()
		self.validate_damages()
		if self.docstatus == 0:
			self.status = "Planned" if self.planned_from else "Draft"

	def validate_rows(self):
		allowed = DIRECTIONS[self.movement_type]
		seen = set()
		for row in self.items:
			if len(allowed) == 1:
				row.direction = next(iter(allowed))
			if row.direction not in allowed:
				frappe.throw(_("Row {0}: direction {1} is not allowed on a {2}").format(
					row.idx, row.direction, self.movement_type))
			if row.rental_unit in seen:
				frappe.throw(_("Row {0}: unit {1} is listed twice").format(row.idx, row.rental_unit))
			seen.add(row.rental_unit)
			getattr(self, "_check_" + self.movement_type.lower().replace(" ", "_"))(row)
		if self.movement_type == "Exchange":
			dirs = {r.direction for r in self.items}
			if dirs != {"Out", "In"}:
				frappe.throw(_("An exchange needs at least one unit going out and one coming back"))

	def _line(self, unit, states):
		for line in self.contract.items:
			if line.rental_unit == unit and line.line_status in states:
				return line
		return None

	def _check_out(self, row):
		line = self._line(row.rental_unit, ("Reserved",))
		if not line:
			frappe.throw(_("Row {0}: unit {1} has no reserved line on {2}. Add it to the contract first.").format(
				row.idx, row.rental_unit, self.rental_contract))
		row.contract_item = line.name
		status = frappe.db.get_value("Rental Unit", row.rental_unit, "status")
		if status != "Available":
			frappe.throw(_("Row {0}: unit {1} is {2}").format(row.idx, row.rental_unit, status))
		out_at = get_datetime(self.movement_datetime)
		if out_at < get_datetime(line.hire_start):
			# early dispatch: the extra window must also be free
			assert_available(row.rental_unit, out_at, line.hire_end, exclude_rows=[line.name])

	def _check_in(self, row):
		line = self._line(row.rental_unit, ("On Hire",))
		if not line:
			frappe.throw(_("Row {0}: unit {1} is not on hire under {2}").format(
				row.idx, row.rental_unit, self.rental_contract))
		if get_datetime(self.movement_datetime) < get_datetime(line.actual_out):
			frappe.throw(_("Row {0}: return time is before the unit went out").format(row.idx))
		row.contract_item = line.name

	def _check_delivery(self, row):
		self._check_out(row)

	def _check_pickup(self, row):
		self._check_in(row)

	def _check_exchange(self, row):
		self._check_out(row) if row.direction == "Out" else self._check_in(row)

	def _check_site_transfer(self, row):
		line = self._line(row.rental_unit, ("On Hire",))
		if not line:
			frappe.throw(_("Row {0}: unit {1} is not on hire under {2}").format(
				row.idx, row.rental_unit, self.rental_contract))
		row.contract_item = line.name
		if not self.to_location:
			frappe.throw(_("Enter the new site in To Location"))

	def _check_depot_transfer(self, row):
		status = frappe.db.get_value("Rental Unit", row.rental_unit, "status")
		if status == "On Hire":
			frappe.throw(_("Row {0}: unit {1} is on hire").format(row.idx, row.rental_unit))
		if not row.to_depot:
			frappe.throw(_("Row {0}: To Depot is required").format(row.idx))

	def validate_damages(self):
		units = {r.rental_unit for r in self.items}
		damage_item = frappe.db.get_single_value("Rental Settings", "damage_charge_item")
		for d in self.damages:
			if d.rental_unit not in units:
				frappe.throw(_("Damage row {0}: unit {1} is not on this movement").format(d.idx, d.rental_unit))
			if d.charge_to_customer:
				d.charge_amount = flt(d.charge_amount) or flt(d.estimated_cost)
				d.charge_item = d.charge_item or damage_item

	# ------------------------------------------------------------------ submit
	def on_submit(self):
		self.contract = frappe.get_doc("Rental Contract", self.rental_contract) if self.rental_contract else None
		legs = []
		for row in self.items:
			legs += self.apply_row(row) or []
		self.write_condition()
		se = stock.post_transfer(self, legs)
		if se:
			self.db_set("stock_entry", se)
		self.db_set("status", "Completed")
		if self.rental_contract:
			refresh_contract(self.rental_contract)

	def apply_row(self, row):
		at = self.movement_datetime
		unit = frappe.get_doc("Rental Unit", row.rental_unit)
		on_hire_wh = frappe.db.get_single_value("Rental Settings", "on_hire_warehouse")
		Line = "Rental Contract Item"

		if self.movement_type == "Depot Transfer":
			legs = [{"unit": unit.name, "s_warehouse": unit.depot, "t_warehouse": row.to_depot}]
			unit.db_set("depot", row.to_depot)
			return legs

		if self.movement_type == "Site Transfer":
			unit.db_set("current_site", self.to_location)
			return []

		if row.direction == "Out":
			frappe.db.set_value(Line, row.contract_item, {
				"line_status": "On Hire", "actual_out": at, "out_movement": self.name})
			unit.db_set({"status": "On Hire", "current_contract": self.rental_contract,
						 "current_customer": self.customer,
						 "current_site": self.to_location or self.contract.site_address_display})
			return [{"unit": unit.name, "s_warehouse": unit.depot, "t_warehouse": on_hire_wh}]

		# In
		frappe.db.set_value(Line, row.contract_item, {
			"line_status": "Returned", "actual_return": at, "return_movement": self.name})
		damaged = row.condition in BAD_CONDITIONS or any(d.rental_unit == row.rental_unit for d in self.damages)
		unit.db_set({"status": "Available", "current_contract": None, "current_customer": None, "current_site": None})
		if damaged and frappe.db.get_single_value("Rental Settings", "auto_service_on_damage"):
			self.raise_service_order(row)
		return [{"unit": unit.name, "s_warehouse": on_hire_wh, "t_warehouse": unit.depot}]

	def raise_service_order(self, row):
		faults = [d.description for d in self.damages if d.rental_unit == row.rental_unit]
		if row.notes:
			faults.append(row.notes)
		if frappe.db.exists("Rental Service Order", {"rental_unit": row.rental_unit,
													 "status": ["in", ["Open", "In Progress"]]}):
			frappe.db.set_value("Rental Unit", row.rental_unit, "status", "Under Repair")
			return
		so = frappe.get_doc({
			"doctype": "Rental Service Order", "rental_unit": row.rental_unit, "company": self.company,
			"reported_on": self.movement_datetime, "source_movement": self.name,
			"rental_contract": self.rental_contract,
			"fault_description": "\n".join(faults) or _("Returned in condition: {0}").format(row.condition),
		})
		so.flags.ignore_permissions = True
		so.insert()
		frappe.msgprint(_("Unit {0} held in the workshop on {1}").format(row.rental_unit, so.name), alert=True)

	def write_condition(self):
		for row in self.items:
			values = {"last_condition_on": self.movement_datetime}
			if flt(row.meter_reading):
				current = flt(frappe.db.get_value("Rental Unit", row.rental_unit, "meter_reading"))
				if flt(row.meter_reading) < current:
					frappe.msgprint(_("Row {0}: meter reading {1} is lower than the last recorded {2}").format(
						row.idx, row.meter_reading, current), indicator="orange")
				values["meter_reading"] = row.meter_reading
			if row.fuel_level is not None and row.fuel_level != "":
				values["fuel_level"] = row.fuel_level
			frappe.db.set_value("Rental Unit", row.rental_unit, values)

	# ------------------------------------------------------------------ cancel
	def on_cancel(self):
		for d in self.damages:
			if d.sales_invoice and frappe.db.get_value("Sales Invoice", d.sales_invoice, "docstatus") == 1:
				frappe.throw(_("Damage row {0} is invoiced on {1}. Cancel the invoice first.").format(
					d.idx, d.sales_invoice))
		self.contract = frappe.get_doc("Rental Contract", self.rental_contract) if self.rental_contract else None
		for row in self.items:
			self.revert_row(row)
		stock.cancel_transfer(self.stock_entry)
		self.db_set("status", "Cancelled")
		if self.rental_contract:
			refresh_contract(self.rental_contract)

	def revert_row(self, row):
		Line = "Rental Contract Item"
		if self.movement_type in ("Depot Transfer", "Site Transfer"):
			return
		line = frappe.db.get_value(Line, row.contract_item,
								   ["out_movement", "return_movement", "line_status"], as_dict=True)
		if row.direction == "Out":
			if line.return_movement:
				frappe.throw(_("Unit {0} has already been returned on {1}. Cancel that first.").format(
					row.rental_unit, line.return_movement))
			if line.out_movement != self.name:
				return
			frappe.db.set_value(Line, row.contract_item, {"line_status": "Reserved", "actual_out": None,
														  "out_movement": None})
			frappe.db.set_value("Rental Unit", row.rental_unit, {
				"status": "Available", "current_contract": None, "current_customer": None, "current_site": None})
		else:
			if line.return_movement != self.name:
				return
			frappe.db.set_value(Line, row.contract_item, {"line_status": "On Hire", "actual_return": None,
														  "return_movement": None})
			for so in frappe.get_all("Rental Service Order", filters={
					"source_movement": self.name, "rental_unit": row.rental_unit, "status": "Open"}, pluck="name"):
				frappe.db.set_value("Rental Service Order", so, "status", "Cancelled")
			frappe.db.set_value("Rental Unit", row.rental_unit, {
				"status": "On Hire", "current_contract": self.rental_contract, "current_customer": self.customer,
				"current_site": self.contract.site_address_display if self.contract else None})


@frappe.whitelist()
def get_candidates(rental_contract: str, movement_type: str):
	"""Units the yard can pick for a movement against a contract."""
	frappe.has_permission("Rental Contract", "read", rental_contract, throw=True)
	want = {"Delivery": ("Reserved",), "Pickup": ("On Hire",), "Site Transfer": ("On Hire",),
			"Exchange": ("Reserved", "On Hire")}.get(movement_type, ())
	rows = frappe.get_all(
		"Rental Contract Item",
		filters={"parent": rental_contract, "parenttype": "Rental Contract", "line_status": ["in", want]},
		fields=["name", "rental_unit", "item_name", "line_status", "hire_start", "hire_end"],
		order_by="idx",
	)
	for r in rows:
		r.direction = "Out" if r.line_status == "Reserved" else "In"
		if movement_type == "Site Transfer":
			r.direction = "Out"
	return rows

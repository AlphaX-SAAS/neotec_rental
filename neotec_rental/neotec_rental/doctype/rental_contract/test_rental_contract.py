# Copyright (c) 2026, Neotec Integrated Solutions and contributors
# Integration tests: bench --site <site> run-tests --app neotec_rental

import frappe
from frappe.utils import add_days, add_to_date, now_datetime

try:
	from frappe.tests import IntegrationTestCase as TestCase
except ImportError:  # v15
	from frappe.tests.utils import FrappeTestCase as TestCase


def _company():
	return frappe.db.get_value("Company", {}, "name")


def _item(code, stock=0):
	if not frappe.db.exists("Item", code):
		frappe.get_doc({"doctype": "Item", "item_code": code, "item_name": code, "item_group": frappe.db.get_value("Item Group", {"is_group": 0}, "name"),
						"stock_uom": "Nos", "is_stock_item": stock}).insert()
	return code


def _unit(code, item):
	if not frappe.db.exists("Rental Unit", code):
		frappe.get_doc({"doctype": "Rental Unit", "unit_code": code, "item": item, "company": _company()}).insert()
	return code


def _customer():
	name = "_NR Test Customer"
	if not frappe.db.exists("Customer", name):
		frappe.get_doc({"doctype": "Customer", "customer_name": name, "customer_group": "All Customer Groups",
						"territory": "All Territories"}).insert()
	return name


class TestRentalContract(TestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		from neotec_rental.install import seed

		seed()
		cls.item = _item("_NR-EXCAVATOR")
		cls.u1 = _unit("_NR-EX-01", cls.item)
		cls.u2 = _unit("_NR-EX-02", cls.item)
		company = _company()
		if not frappe.db.exists("Rental Rate Card", "_NR Standard"):
			frappe.get_doc({"doctype": "Rental Rate Card", "rate_card_name": "_NR Standard", "company": company,
							"currency": frappe.get_cached_value("Company", company, "default_currency"),
							"is_default": 1, "rates": [{"applies_to": "Item", "item": cls.item, "daily_rate": 100,
														"weekly_rate": 400, "monthly_rate": 1200, "min_hire_days": 1}]}).insert()

	def make(self, unit, start, end, submit=True):
		doc = frappe.get_doc({"doctype": "Rental Contract", "customer": _customer(), "company": _company(),
							  "items": [{"rental_unit": unit, "hire_start": start, "hire_end": end}]})
		doc.insert()
		if submit:
			doc.submit()
		return doc

	def test_pricing_on_save(self):
		s = add_days(now_datetime(), 30)
		doc = self.make(self.u1, s, add_days(s, 9), submit=False)
		self.assertEqual(doc.items[0].amount, 600)
		self.assertEqual(doc.items[0].charge_days, 9)

	def test_double_booking_blocked(self):
		s = add_days(now_datetime(), 60)
		self.make(self.u2, s, add_days(s, 5))
		with self.assertRaises(frappe.ValidationError):
			self.make(self.u2, add_days(s, 2), add_days(s, 8), submit=False)

	def test_back_to_back_allowed(self):
		s = add_days(now_datetime(), 90)
		self.make(self.u1, s, add_days(s, 3))
		self.make(self.u1, add_days(s, 3), add_days(s, 6))

	def test_delivery_and_return(self):
		s = add_to_date(now_datetime(), hours=-1)
		c = self.make(self.u2, s, add_days(s, 2)) if not frappe.db.exists(
			"Rental Contract Item", {"rental_unit": self.u2, "line_status": ["in", ["Reserved", "On Hire"]],
									 "hire_start": ["<", add_days(s, 2)], "hire_end": [">", s]}) else None
		if not c:
			return
		out = frappe.get_doc({"doctype": "Rental Movement", "movement_type": "Delivery", "rental_contract": c.name,
							  "movement_datetime": s, "items": [{"rental_unit": self.u2}]}).insert()
		out.submit()
		self.assertEqual(frappe.db.get_value("Rental Unit", self.u2, "status"), "On Hire")
		back = frappe.get_doc({"doctype": "Rental Movement", "movement_type": "Pickup", "rental_contract": c.name,
							   "movement_datetime": now_datetime(),
							   "items": [{"rental_unit": self.u2, "condition": "Damaged"}],
							   "damages": [{"rental_unit": self.u2, "description": "Cracked glass", "estimated_cost": 250}]}).insert()
		back.submit()
		self.assertEqual(frappe.db.get_value("Rental Unit", self.u2, "status"), "Under Repair")
		self.assertEqual(frappe.db.get_value("Rental Contract", c.name, "status"), "Completed")

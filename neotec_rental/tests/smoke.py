"""End-to-end smoke scenario on a live site with ERPNext set up.

bench --site <site> execute neotec_rental.tests.smoke.run

Creates its own data (suffix per run) and rolls everything back at the end unless keep=1.
"""

import frappe
from frappe.utils import add_days, add_to_date, flt, getdate, now_datetime

LOG = []


def ok(msg):
	LOG.append("PASS " + msg)
	print("PASS", msg)


def expect_fail(fn, what):
	try:
		fn()
	except frappe.ValidationError:
		frappe.clear_messages()
		ok(what)
		return
	raise AssertionError("expected failure: " + what)


def run(keep=0):
	frappe.set_user("Administrator")
	try:
		_scenario()
	finally:
		if not int(keep):
			frappe.db.rollback()
	print(f"\n{len(LOG)} checks passed")
	return LOG


def _scenario():
	from neotec_rental import api
	from neotec_rental.engine import billing, tasks, utilization
	from neotec_rental.install import seed

	sfx = frappe.generate_hash(length=4).upper()
	seed()
	company = frappe.db.get_value("Company", {}, "name")
	currency = frappe.get_cached_value("Company", company, "default_currency")
	frappe.db.set_single_value("Rental Settings", "default_company", company)
	ok("seeders ran twice (install + here) without error")

	group = frappe.db.get_value("Item Group", {"is_group": 0}, "name")
	item = frappe.get_doc({"doctype": "Item", "item_code": f"EXC-5T-{sfx}", "item_name": "Excavator 5T",
						   "item_group": group, "stock_uom": "Nos", "is_stock_item": 0}).insert().name
	depot = frappe.db.get_value("Warehouse", {"company": company, "is_group": 0}, "name")
	units = []
	for i in range(1, 4):
		units.append(frappe.get_doc({"doctype": "Rental Unit", "unit_code": f"EX{sfx}-{i}", "item": item,
									 "company": company, "depot": depot, "purchase_value": 50000}).insert().name)
	frappe.get_doc({"doctype": "Rental Rate Card", "rate_card_name": f"Std {sfx}", "company": company,
					"currency": currency, "is_default": 1,
					"rates": [{"applies_to": "Item Group", "item_group": group, "daily_rate": 100, "weekly_rate": 400,
							   "monthly_rate": 1200, "min_hire_days": 1}]}).insert()
	cust = frappe.get_doc({"doctype": "Customer", "customer_name": f"Rental Smoke {sfx}",
						   "customer_group": frappe.db.get_value("Customer Group", {"is_group": 0}, "name"),
						   "territory": frappe.db.get_value("Territory", {"is_group": 0}, "name")}).insert().name
	ok("master data")

	base = add_days(now_datetime().replace(hour=8, minute=0, second=0, microsecond=0), -20)

	def contract(unit, s, e, submit=True, **kw):
		d = frappe.get_doc({"doctype": "Rental Contract", "customer": cust, "company": company, **kw,
							"items": [{"rental_unit": unit, "hire_start": s, "hire_end": e}]}).insert()
		if submit:
			d.submit()
		return d

	# pricing + availability
	a = contract(units[0], base, add_days(base, 9), deposit_amount=1000)
	assert flt(a.items[0].amount) == 600 and a.items[0].charge_days == 9, a.items[0].as_dict()
	assert frappe.db.get_value("Rental Contract", a.name, "status") == "Reserved"
	ok("9-day hire priced 600 (week 400 + 2 days) and Reserved")
	expect_fail(lambda: contract(units[0], add_days(base, 3), add_days(base, 5), submit=False),
				"overlapping booking blocked in validate")
	chk = api.check_unit(units[0], add_days(base, 3), add_days(base, 5))
	assert not chk["available"] and chk["alternatives"], chk
	ok("check_unit returns conflict and alternatives " + ", ".join(x["name"] for x in chk["alternatives"]))
	q = api.quote(units[1], base, add_days(base, 30))
	assert q["amount"] == 1400, q  # 28-day month 1200 + 2 days 200
	ok(f"30-day quote {q['amount']} ({q['pricing_note']})")
	board = api.get_board_data(str(getdate(base)), 30, company=company)
	assert any(b.contract == a.name for b in board["bookings"])
	ok("board data includes the booking")

	# delivery
	mv = frappe.get_doc(api.make_movement(a.name, "Delivery"))
	mv.movement_datetime = base
	mv.items[0].meter_reading = 1200
	mv.items[0].fuel_level = 90
	mv.insert().submit()
	assert frappe.db.get_value("Rental Unit", units[0], "status") == "On Hire"
	assert flt(frappe.db.get_value("Rental Unit", units[0], "meter_reading")) == 1200
	assert frappe.db.get_value("Rental Contract", a.name, "status") == "Overdue"  # hire ended in the past
	ok("delivery: unit On Hire, meter written back, past-dated contract correctly Overdue")

	# extend
	api.extend_hire(a.items[0].name, add_days(base, 12))
	assert flt(frappe.db.get_value("Rental Contract Item", a.items[0].name, "amount")) == 800
	ok("extend to 12 days reprices to 800")

	# interim invoice
	si1 = billing.build_invoice(a.name, upto=add_days(base, 7))
	si1 = frappe.get_doc("Sales Invoice", si1)
	assert flt(si1.items[0].rate) == 400, si1.items[0].rate
	expect_fail(lambda: billing.build_invoice(a.name), "second draft invoice blocked")
	si1.submit()
	assert flt(frappe.db.get_value("Rental Contract Item", a.items[0].name, "billed_amount")) == 400
	ok("interim invoice for 7 days = 400, billed state updated on submit")

	# deposit
	mop = frappe.db.get_value("Mode of Payment Account", {"company": company, "default_account": ["is", "set"]}, "parent")
	if mop:
		from neotec_rental.engine.deposits import collect_deposit

		pe = frappe.get_doc("Payment Entry", collect_deposit(a.name, mop))
		pe.submit()
		assert frappe.db.get_value("Rental Contract", a.name, "deposit_status") == "Received"
		ok(f"deposit collected via {mop}")
	else:
		LOG.append("SKIP deposit: no Mode of Payment account on test company")

	# return with damage
	back = frappe.get_doc(api.make_movement(a.name, "Pickup"))
	back.movement_datetime = add_days(base, 12)
	back.items[0].condition = "Damaged"
	back.items[0].meter_reading = 1240
	back.append("damages", {"rental_unit": units[0], "description": "Cracked cab glass", "estimated_cost": 250})
	back.insert().submit()
	assert frappe.db.get_value("Rental Unit", units[0], "status") == "Under Repair"
	so = frappe.db.get_value("Rental Service Order", {"source_movement": back.name}, "name")
	assert so
	assert frappe.db.get_value("Rental Contract", a.name, "status") == "Completed"
	ok(f"pickup: damage held unit in workshop ({so}), contract Completed")
	expect_fail(lambda: contract(units[0], add_days(base, 13), add_days(base, 14), submit=False),
				"unit in workshop cannot be booked")

	# final invoice
	si2 = frappe.get_doc("Sales Invoice", billing.build_invoice(a.name))
	rates = sorted(flt(i.rate) for i in si2.items)
	assert rates == [250, 400], rates
	si2.submit()
	assert flt(frappe.db.get_value("Rental Contract", a.name, "total_billed")) == 800
	assert frappe.db.get_value("Rental Damage Line", back.damages[0].name, "sales_invoice") == si2.name
	ok("final invoice: remaining hire 400 + damage 250; total billed 800 = contract price")
	si2.cancel()
	assert flt(frappe.db.get_value("Rental Contract Item", a.items[0].name, "billed_amount")) == 400
	assert not frappe.db.get_value("Rental Damage Line", back.damages[0].name, "sales_invoice")
	ok("invoice cancel rolls billed state back")

	from neotec_rental.neotec_rental.doctype.rental_service_order.rental_service_order import sign_off

	sign_off(so, "Glass replaced")
	assert frappe.db.get_value("Rental Unit", units[0], "status") == "Available"
	ok("workshop sign-off releases unit")

	# board-style reservation, move, add unit, cancel line
	c2 = api.create_reservation(units[1], add_days(base, 40), add_days(base, 45), customer=cust)
	d2 = frappe.get_doc("Rental Contract", c2)
	d2.submit()
	api.reschedule_line(d2.items[0].name, add_days(base, 41), add_days(base, 46))
	assert getdate(frappe.db.get_value("Rental Contract Item", d2.items[0].name, "hire_start")) == getdate(add_days(base, 41))
	row = api.add_unit(c2, units[2], add_days(base, 41), add_days(base, 43))
	api.cancel_line(row, "customer changed mind")
	assert frappe.db.get_value("Rental Contract Item", row, "line_status") == "Cancelled"
	ok("create_reservation, reschedule_line, add_unit, cancel_line")

	# overdue sweep and movement cancel reversal
	c3 = contract(units[2], add_days(base, 1), add_days(base, 3))
	mv3 = frappe.get_doc(api.make_movement(c3.name, "Delivery"))
	mv3.movement_datetime = add_days(base, 1)
	mv3.insert().submit()
	tasks.sweep_overdue_returns()
	assert frappe.db.get_value("Rental Contract", c3.name, "status") == "Overdue"
	expect_fail(lambda: contract(units[2], add_days(base, 60), add_days(base, 61), submit=False),
				"overdue unit blocks future bookings until returned")
	mv3.reload()
	mv3.cancel()
	assert frappe.db.get_value("Rental Unit", units[2], "status") == "Available"
	assert frappe.db.get_value("Rental Contract", c3.name, "status") == "Reserved"
	ok("overdue sweep flags contract; cancelling delivery reverses it")

	# utilization + reports
	rows = utilization.build_snapshot(getdate(base), getdate(now_datetime()))
	assert rows > 0
	from neotec_rental.neotec_rental.report.rental_utilization.rental_utilization import execute as util

	cols, data, *_ = util({"company": company, "from_date": getdate(base), "to_date": add_days(getdate(base), 12),
						   "group_by": "Unit"})
	u1 = next(d for d in data if d["grp"] == units[0])
	assert u1["on_hire"] >= 12, u1
	ok(f"snapshot {rows} rows; {units[0]} utilization {u1['utilization']:.0f}%")
	import importlib

	for r in ("rental_revenue_per_unit", "idle_asset_aging", "overdue_returns", "damage_recovery",
			  "forward_committed_hire"):
		mod = importlib.import_module(f"neotec_rental.neotec_rental.report.{r}.{r}")
		mod.execute({"company": company, "from_date": getdate(base), "to_date": getdate(now_datetime())})
	ok("all six reports execute")

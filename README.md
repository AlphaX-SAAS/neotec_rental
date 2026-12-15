# Neotec Rental

Equipment hire management for Frappe / ERPNext **v15 and v16**, by Neotec Integrated Solutions.

Neotec Rental runs the hire side of the business inside ERPNext: what is free and when, what it costs, what went out and came back, what got broken, and how hard each unit works. ERPNext keeps the invoices, stock and accounts.

Support: **support@neotec.ai**

---

## What it does

| Area | What you get |
|---|---|
| **Availability** | Overlap-safe engine (`neotec_rental.api.get_availability`, `check_unit`). Double-booking is blocked in server validation, not only in the UI. Optional turnaround buffer between hires. An overdue unit that has not come back blocks every later booking until it returns. |
| **Process map** | `/app/rental-process-map`: a swim-lane flow chart of the hire cycle (Customer, Hire Desk, Yard, Workshop, Accounts). Each step links to its documents, shows live counts of waiting work, and explains the rule the system enforces there. |
| **Board** | `/app/rental-board`: units by category against a day grid. Drag across empty days to reserve with a live price quote. Drag a reserved bar to move it. Workshop holds show as hatched bars. KSA weekend (Fri/Sat) is shaded. |
| **Pricing** | `Rental Rate Card` with daily, weekly and monthly tiers, minimum hire, item or item-group rows, customer-specific cards and per-contract overrides. One resolver (`engine/pricing.py` and `engine/pricing_core.py`) prices the board, the contract and the invoice, so the three can never disagree. Tiers are capped, so a longer hire never costs less than a shorter one. |
| **Contracts** | Submittable `Rental Contract` with hired-unit lines, site address and contact, deposit, terms, billing frequency (End of Hire, Upfront, Weekly, Monthly). Live edits after submit: add a unit, extend or shorten, move a reserved line, cancel a reserved line. Each edit is re-checked and re-priced. |
| **Movements** | `Rental Movement` for Delivery, Pickup, Exchange, Site Transfer and Depot Transfer. Each has driver, vehicle, planned window, geolocation (from the device), customer signature and a per-unit condition checklist: meter, fuel, accessories, condition, photos. Readings are written back to the unit. |
| **Damage and workshop** | Damage lines carry estimated cost and a customer charge. A damaged or not-working return creates a `Rental Service Order`, and the unit is held out of the pool until the workshop signs it off. |
| **Billing** | Cumulative billing: each invoice prices hire start to cut-off and bills only the difference from what was already billed. Periodic invoices therefore always add up to the contract price. Damage charges go on the invoice as their own lines, with the default sales tax template (for example 15% VAT). Billed state updates on invoice submit and cancel, and credit notes are handled. |
| **Deposits** | Collect and refund through linked Payment Entries. Deposit status follows the payment's submit and cancel. |
| **Stock (optional)** | For serialized stock units, a Material Transfer from depot to an On Hire warehouse on dispatch, and back on return. Turned off by default. |
| **Scheduler** | Every hour: sweeps overdue returns and assigns each overdue contract to its owner once. Every day: periodic invoicing (opt-in, can auto-submit). Every night: rebuilds the utilization snapshot. |
| **Reports** | Rental Utilization, Rental Revenue per Unit, Idle Asset Aging, Overdue Returns, Damage Recovery, Forward Committed Hire. There is also a workspace with number cards. |
| **Roles** | Rental Hire Desk, Rental Yard, Rental Workshop, Rental Manager and Rental Accounts, with matching Role Profiles. To limit a branch controller to their own fleet, use standard User Permissions on Company, Warehouse (depot) or Branch. |
| **Bilingual** | Arabic translations (`translations/ar.csv` and `locale/ar.po`). Contract and delivery-note print formats are in English and Arabic. |

### Honest utilization
Utilization is **on-hire days divided by available days**. Workshop days and off-fleet days are taken out of the main figure and shown in their own columns. A second column includes workshop days, for comparison. The report reads a materialized daily snapshot (`Rental Utilization Snapshot`), not the ledgers. The snapshot is rebuilt from the source documents, so you can rebuild any date range at any time from **Rental Settings → Rebuild Utilization Snapshot**.

---

## Install

```bash
bench get-app https://github.com/<org>/neotec_rental --branch main
bench --site <site> install-app neotec_rental
bench --site <site> migrate
```

On Frappe Cloud, add the repo to the bench group and deploy. `after_install` and `after_migrate` run idempotent seeders that create:

- the five roles and five Role Profiles
- custom fields on Sales Invoice, Sales Invoice Item and Payment Entry
- the service items `RENTAL-HIRE` and `RENTAL-DAMAGE` (non-stock)
- default Rental Settings

## First-day setup

1. **Rental Settings**: check the company, hire item and damage item. Choose the part-day rule, grace minutes and days-per-month (28 by default, which is four weeks).
2. **Rental Rate Card**: create one default card for the company, with rows by Item Group (category) or by Item. Add customer cards for negotiated rates.
3. **Rental Unit**: one record per physical machine. Link it to an Item, and optionally to a Serial No or an Asset. Set the depot.
4. **Users**: give each user a Neotec Rental role profile. Add User Permissions on Warehouse or Company where needed.
5. Open **Availability Board** and drag to reserve.

## Daily flow

Reserve (board or contract) → Submit contract → Collect Deposit → **Delivery** movement (checklist and signature) → Extend or Exchange as needed → **Pickup** movement (checklist and damage) → workshop sign-off if damaged → **Hire Invoice** → refund deposit.

## API

Every method below is whitelisted and goes through the same validation and permission checks as the desk. Call it with `POST /api/method/<path>`.

| Method | Purpose |
|---|---|
| `neotec_rental.api.get_availability` | `start, end, item?, item_group?, depot?, company?, only_free?` |
| `neotec_rental.api.check_unit` | `rental_unit, start, end, exclude_contract?`. Returns conflicts and free alternatives. |
| `neotec_rental.api.find_alternatives` | `rental_unit, start, end, limit?` |
| `neotec_rental.api.quote` | `rental_unit, hire_start, hire_end, customer?, rate_card?` |
| `neotec_rental.api.create_reservation` | `rental_unit, hire_start, hire_end, customer? or contract?` |
| `neotec_rental.api.reschedule_line` | `row, hire_start, hire_end` |
| `neotec_rental.api.extend_hire` | `row, new_end` |
| `neotec_rental.api.add_unit` | `contract, rental_unit, hire_start, hire_end` |
| `neotec_rental.api.cancel_line` | `row, reason?` |
| `neotec_rental.api.make_invoice` | `contract, upto?`. Returns a draft Sales Invoice. |
| `neotec_rental.api.make_movement` | `source_name, movement_type` |
| `neotec_rental.api.record_meter` | `rental_unit, meter_reading, fuel_level?, latitude?, longitude?`, for telematics |
| `neotec_rental.api.get_board_data` | the data behind the board |

## Development

```bash
python3 verify_tree.py                                   # structural guard
python3 -m unittest neotec_rental.tests.test_pricing_core  # pure pricing tests, no bench needed
bench --site <site> run-tests --app neotec_rental          # integration tests
bench --site <site> execute neotec_rental.tests.smoke.run  # 22-step end-to-end scenario, rolls back
```

Verified on Frappe 15.130 / ERPNext 15.129 with MariaDB 10.11: install, migrate, and all 22 smoke steps pass.

All business logic lives in versioned Python controllers and in `neotec_rental/engine/`. There are no Server Scripts.

## Licence

Proprietary. © 2026 Neotec Integrated Solutions. See `license.txt`.

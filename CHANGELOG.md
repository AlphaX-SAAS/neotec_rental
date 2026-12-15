# Changelog

## 1.1.1 - 2026-12-15
- Fix: Process Map and Availability Board rendered unstyled on sites whose asset bundle had not been rebuilt. Each page now carries its own styles, and the global CSS include is removed.
- Process Map redraws its connectors whenever the page is shown, and lane icons now use icons that exist in the standard set.

## 1.1.0 - 2026-12-15
- New **Rental Process Map** page (`/app/rental-process-map`): swim-lane flow chart of the whole hire cycle across Customer, Hire Desk, Yard and Logistics, Workshop and Accounts
  - Every step opens the real documents (pre-filtered list, or + to create one)
  - Live counts of work waiting at each step (`neotec_rental.api.get_process_counts`), respecting read permission
  - Decision points with Yes/No paths, rule tooltips (RR-01 to RR-10) and a "what each stage produces" strip
  - The current user's lane is highlighted
- Workspace: Process Map is now the start-here shortcut, with a five-step hire pathway

## 1.0.0 - 2026-12-15
First release.

- Rental Unit, Rental Rate Card, Rental Contract, Rental Movement, Rental Service Order, Rental Settings, Rental Utilization Snapshot
- Overlap-safe availability engine with turnaround buffer and overdue blocking
- Drag-to-reserve availability board with live quotes and drag-to-move
- Tiered daily/weekly/monthly pricing with minimum hire, part-day rules and customer/contract overrides
- Cumulative hire invoicing (End of Hire, Upfront, Weekly, Monthly) with damage lines and default taxes
- Security deposits through Payment Entry
- Optional serialized stock transfers to an On Hire warehouse
- Hourly overdue sweep, daily periodic invoicing, nightly utilization snapshot
- Six reports, workspace, number cards, bilingual EN/AR print formats and translations
- Role profiles for Hire Desk, Yard and Logistics, Workshop, Manager and Accounts

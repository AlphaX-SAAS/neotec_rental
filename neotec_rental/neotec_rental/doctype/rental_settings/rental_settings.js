// Copyright (c) 2026, Neotec Integrated Solutions and contributors
// For license information, please see license.txt

frappe.ui.form.on("Rental Settings", {
	refresh(frm) {
		frm.add_custom_button(__("Rebuild Utilization Snapshot"), () => {
			frappe.prompt([
				{ fieldname: "from_date", label: __("From"), fieldtype: "Date", reqd: 1, default: frappe.datetime.add_days(frappe.datetime.get_today(), -30) },
				{ fieldname: "to_date", label: __("To"), fieldtype: "Date", reqd: 1, default: frappe.datetime.get_today() },
			], (v) => frappe.xcall("neotec_rental.engine.utilization.rebuild", v).then((r) =>
				frappe.show_alert({ message: r.queued ? __("Rebuild queued") : __("{0} snapshot rows written", [r.rows]), indicator: "green" })),
			__("Rebuild Snapshot"), __("Rebuild"));
		});
	},
});

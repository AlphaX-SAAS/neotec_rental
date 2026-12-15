// Copyright (c) 2026, Neotec Integrated Solutions and contributors
// For license information, please see license.txt

frappe.ui.form.on("Rental Service Order", {
	refresh(frm) {
		const can = frappe.user.has_role(["Rental Workshop", "Rental Manager", "System Manager"]);
		if (!frm.is_new() && can && ["Open", "In Progress"].includes(frm.doc.status)) {
			frm.add_custom_button(__("Sign Off and Release Unit"), () => {
				frappe.prompt(
					[{ fieldname: "work_done", label: __("Work Done"), fieldtype: "Small Text", default: frm.doc.work_done, reqd: 1 }],
					(v) => frappe.xcall("neotec_rental.neotec_rental.doctype.rental_service_order.rental_service_order.sign_off",
						{ name: frm.doc.name, work_done: v.work_done }).then(() => frm.reload_doc()),
					__("Sign Off"), __("Release to Fleet")
				);
			}).addClass("btn-primary");
		}
	},
	labour_cost: (frm) => frm.set_value("total_cost", flt(frm.doc.labour_cost) + flt(frm.doc.parts_cost)),
	parts_cost: (frm) => frm.set_value("total_cost", flt(frm.doc.labour_cost) + flt(frm.doc.parts_cost)),
});

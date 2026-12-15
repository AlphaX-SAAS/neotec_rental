// Copyright (c) 2026, Neotec Integrated Solutions and contributors
// For license information, please see license.txt

frappe.ui.form.on("Rental Unit", {
	setup(frm) {
		frm.set_query("serial_no", () => ({ filters: { item_code: frm.doc.item } }));
		frm.set_query("asset", () => ({ filters: { item_code: frm.doc.item, docstatus: 1 } }));
		frm.set_query("depot", () => ({ filters: { company: frm.doc.company, is_group: 0 } }));
	},
	refresh(frm) {
		if (frm.is_new()) return;
		const colour = { Available: "green", "On Hire": "orange", "Under Repair": "red", "Off Fleet": "gray" }[frm.doc.status];
		frm.page.set_indicator(__(frm.doc.status), colour);
		frm.add_custom_button(__("Availability Board"), () =>
			frappe.set_route("rental-board", { item: frm.doc.item }));
		frm.add_custom_button(__("Check Dates"), () => {
			frappe.prompt([
				{ fieldname: "start", label: __("From"), fieldtype: "Datetime", reqd: 1 },
				{ fieldname: "end", label: __("To"), fieldtype: "Datetime", reqd: 1 },
			], (v) => frappe.xcall("neotec_rental.api.check_unit", { rental_unit: frm.doc.name, ...v }).then((m) => {
				frappe.msgprint({
					title: m.available ? __("Free") : __("Not Available"),
					indicator: m.available ? "green" : "red",
					message: m.available ? __("Unit is free for these dates") :
						m.conflicts.map((c) => frappe.utils.escape_html(c.label)).join("<br>") +
						(m.alternatives.length ? `<br><br>${__("Free alternatives")}: ` + m.alternatives.map((a) => `<b>${a.name}</b>`).join(", ") : ""),
				});
			}), __("Check Availability"));
		});
		if (frm.doc.status === "On Hire") return;
		const off = frm.doc.status !== "Off Fleet";
		frm.add_custom_button(off ? __("Take Off Fleet") : __("Return to Fleet"), () =>
			frappe.confirm(off ? __("Take this unit off fleet? It will no longer be bookable.") : __("Return this unit to the available fleet?"),
				() => frappe.xcall("neotec_rental.neotec_rental.doctype.rental_unit.rental_unit.set_off_fleet",
					{ unit: frm.doc.name, off: off ? 1 : 0 }).then(() => frm.reload_doc())), __("Actions"));
		frm.add_custom_button(__("Service Order"), () => frappe.new_doc("Rental Service Order", { rental_unit: frm.doc.name }), __("Actions"));
	},
});

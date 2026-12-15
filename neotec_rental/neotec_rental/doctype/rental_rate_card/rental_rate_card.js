// Copyright (c) 2026, Neotec Integrated Solutions and contributors
// For license information, please see license.txt

frappe.ui.form.on("Rental Rate Card", {
	company(frm) {
		if (frm.doc.company && !frm.doc.currency)
			frappe.db.get_value("Company", frm.doc.company, "default_currency").then((r) => frm.set_value("currency", r.message.default_currency));
	},
});

frappe.ui.form.on("Rental Rate Card Item", {
	daily_rate(frm, cdt, cdn) {
		const r = locals[cdt][cdn];
		if (r.daily_rate && !r.weekly_rate) frappe.model.set_value(cdt, cdn, "weekly_rate", flt(r.daily_rate) * 5);
		if (r.daily_rate && !r.monthly_rate) frappe.model.set_value(cdt, cdn, "monthly_rate", flt(r.daily_rate) * 15);
	},
});

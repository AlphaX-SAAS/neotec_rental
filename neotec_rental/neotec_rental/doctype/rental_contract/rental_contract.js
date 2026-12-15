// Copyright (c) 2026, Neotec Integrated Solutions and contributors
// For license information, please see license.txt

const NR_API = "neotec_rental.api.";

frappe.ui.form.on("Rental Contract", {
	setup(frm) {
		frm.set_query("rate_card", () => ({ filters: { enabled: 1, company: frm.doc.company } }));
		frm.set_query("depot", () => ({ filters: { company: frm.doc.company, is_group: 0 } }));
		frm.set_query("site_address", () => ({
			query: "frappe.contacts.doctype.address.address.address_query",
			filters: { link_doctype: "Customer", link_name: frm.doc.customer },
		}));
		frm.set_query("site_contact", () => ({
			query: "frappe.contacts.doctype.contact.contact.contact_query",
			filters: { link_doctype: "Customer", link_name: frm.doc.customer },
		}));
		frm.set_query("rental_unit", "items", () => ({
			filters: { company: frm.doc.company, status: ["!=", "Off Fleet"] },
		}));
	},

	refresh(frm) {
		frm.set_indicator_formatter("rental_unit", (row) =>
			({ Reserved: "blue", "On Hire": "orange", Returned: "green", Cancelled: "red" })[row.line_status] || "gray"
		);
		if (frm.doc.docstatus === 0) {
			frm.add_custom_button(__("Check Availability"), () => nr_check_all(frm));
			frm.add_custom_button(__("Availability Board"), () => frappe.set_route("rental-board"));
		}
		if (frm.doc.docstatus !== 1) return;
		const live = !["Completed", "Cancelled"].includes(frm.doc.status);
		const lines = frm.doc.items || [];
		const has = (s) => lines.some((r) => r.line_status === s);

		if (live && has("Reserved")) frm.add_custom_button(__("Delivery"), () => nr_movement(frm, "Delivery"), __("Movement"));
		if (live && has("On Hire")) {
			frm.add_custom_button(__("Pickup"), () => nr_movement(frm, "Pickup"), __("Movement"));
			frm.add_custom_button(__("Site Transfer"), () => nr_movement(frm, "Site Transfer"), __("Movement"));
		}
		if (live && has("On Hire")) frm.add_custom_button(__("Exchange"), () => nr_movement(frm, "Exchange"), __("Movement"));

		if (live) {
			frm.add_custom_button(__("Add Unit"), () => nr_add_unit(frm), __("Hire"));
			frm.add_custom_button(__("Extend / Change End"), () => nr_extend(frm), __("Hire"));
			if (has("Reserved")) frm.add_custom_button(__("Cancel Reserved Line"), () => nr_cancel_line(frm), __("Hire"));
		}
		if (frappe.model.can_create("Sales Invoice")) {
			frm.add_custom_button(__("Hire Invoice"), () => nr_invoice(frm), __("Create"));
		}
		if (frappe.model.can_create("Payment Entry") && frm.doc.deposit_amount) {
			if (["Pending", "Not Required"].includes(frm.doc.deposit_status))
				frm.add_custom_button(__("Collect Deposit"), () => nr_deposit(frm, "collect"), __("Create"));
			if (frm.doc.deposit_status === "Received")
				frm.add_custom_button(__("Refund Deposit"), () => nr_deposit(frm, "refund"), __("Create"));
		}
		frm.page.set_inner_btn_group_as_primary(__("Movement"));
	},

	customer(frm) {
		frm.set_value("site_address", null);
		frm.set_value("site_contact", null);
	},

	hire_start(frm) {
		(frm.doc.items || []).forEach((r) => !r.hire_start && frappe.model.set_value(r.doctype, r.name, "hire_start", frm.doc.hire_start));
	},

	hire_end(frm) {
		(frm.doc.items || []).forEach((r) => !r.hire_end && frappe.model.set_value(r.doctype, r.name, "hire_end", frm.doc.hire_end));
	},
});

frappe.ui.form.on("Rental Contract Item", {
	items_add(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (frm.doc.hire_start) row.hire_start = frm.doc.hire_start;
		if (frm.doc.hire_end) row.hire_end = frm.doc.hire_end;
		frm.refresh_field("items");
	},
	rental_unit: (frm, cdt, cdn) => nr_quote_row(frm, cdt, cdn),
	hire_start: (frm, cdt, cdn) => nr_quote_row(frm, cdt, cdn),
	hire_end: (frm, cdt, cdn) => nr_quote_row(frm, cdt, cdn),
});

function nr_quote_row(frm, cdt, cdn) {
	const r = locals[cdt][cdn];
	if (frm.doc.docstatus !== 0 || !r.rental_unit || !r.hire_start || !r.hire_end || r.rate_override) return;
	frappe.call({
		method: NR_API + "check_unit",
		args: { rental_unit: r.rental_unit, start: r.hire_start, end: r.hire_end, exclude_contract: frm.doc.name },
		callback: ({ message: m }) => {
			if (!m.available) {
				const alts = (m.alternatives || []).map((a) => `<b>${a.name}</b>`).join(", ");
				frappe.msgprint({
					title: __("Not Available"), indicator: "red",
					message: m.conflicts.map((c) => frappe.utils.escape_html(c.label)).join("<br>") +
						(alts ? `<br><br>${__("Free alternatives")}: ${alts}` : ""),
				});
			}
		},
	});
	frappe.call({
		method: NR_API + "quote",
		args: { rental_unit: r.rental_unit, hire_start: r.hire_start, hire_end: r.hire_end,
			company: frm.doc.company, customer: frm.doc.customer, rate_card: frm.doc.rate_card },
		callback: ({ message: q }) => {
			if (!q) return;
			["rate_card", "daily_rate", "weekly_rate", "monthly_rate", "min_hire_days", "charge_days", "amount", "pricing_note"]
				.forEach((k) => frappe.model.set_value(cdt, cdn, k, q[k]));
		},
	});
}

function nr_check_all(frm) {
	const rows = (frm.doc.items || []).filter((r) => r.rental_unit && r.hire_start && r.hire_end);
	if (!rows.length) return frappe.msgprint(__("Add units with dates first"));
	Promise.all(rows.map((r) => frappe.xcall(NR_API + "check_unit",
		{ rental_unit: r.rental_unit, start: r.hire_start, end: r.hire_end, exclude_contract: frm.doc.name })))
		.then((res) => {
			const html = res.map((m, i) => `<tr><td>${rows[i].idx}</td><td>${rows[i].rental_unit}</td><td>${
				m.available ? `<span class="indicator-pill green">${__("Free")}</span>`
					: `<span class="indicator-pill red">${__("Blocked")}</span> ` +
					m.conflicts.map((c) => frappe.utils.escape_html(c.label)).join("; ")}</td></tr>`).join("");
			frappe.msgprint({ title: __("Availability"), wide: true,
				message: `<table class="table table-bordered"><thead><tr><th>#</th><th>${__("Unit")}</th><th>${__("Result")}</th></tr></thead><tbody>${html}</tbody></table>` });
		});
}

function nr_movement(frm, type) {
	frappe.call({ method: NR_API + "make_movement", args: { source_name: frm.doc.name, movement_type: type },
		freeze: true,
		callback: ({ message }) => {
			const doc = frappe.model.sync(message)[0];
			frappe.set_route("Form", doc.doctype, doc.name);
		},
	});
}

function nr_line_options(frm, states) {
	return (frm.doc.items || []).filter((r) => states.includes(r.line_status))
		.map((r) => ({ label: `${r.idx}. ${r.rental_unit} (${r.line_status}, ${__("ends")} ${frappe.datetime.str_to_user(r.hire_end)})`, value: r.name }));
}

function nr_extend(frm) {
	const d = new frappe.ui.Dialog({
		title: __("Extend or Change Hire End"),
		fields: [
			{ fieldname: "row", label: __("Line"), fieldtype: "Select", reqd: 1, options: nr_line_options(frm, ["Reserved", "On Hire"]) },
			{ fieldname: "new_end", label: __("New Hire End"), fieldtype: "Datetime", reqd: 1 },
		],
		primary_action_label: __("Update"),
		primary_action: (v) => frappe.xcall(NR_API + "extend_hire", v).then(() => { d.hide(); frm.reload_doc(); }),
	});
	d.show();
}

function nr_add_unit(frm) {
	const d = new frappe.ui.Dialog({
		title: __("Add Unit to Contract"),
		fields: [
			{ fieldname: "rental_unit", label: __("Rental Unit"), fieldtype: "Link", options: "Rental Unit", reqd: 1,
				get_query: () => ({ filters: { company: frm.doc.company, status: "Available" } }) },
			{ fieldname: "hire_start", label: __("Hire Start"), fieldtype: "Datetime", reqd: 1, default: frappe.datetime.now_datetime() },
			{ fieldname: "hire_end", label: __("Hire End"), fieldtype: "Datetime", reqd: 1, default: frm.doc.hire_end },
		],
		primary_action_label: __("Add"),
		primary_action: (v) => frappe.xcall(NR_API + "add_unit", { contract: frm.doc.name, ...v })
			.then(() => { d.hide(); frm.reload_doc(); }),
	});
	d.show();
}

function nr_cancel_line(frm) {
	const d = new frappe.ui.Dialog({
		title: __("Cancel Reserved Line"),
		fields: [
			{ fieldname: "row", label: __("Line"), fieldtype: "Select", reqd: 1, options: nr_line_options(frm, ["Reserved"]) },
			{ fieldname: "reason", label: __("Reason"), fieldtype: "Small Text" },
		],
		primary_action_label: __("Cancel Line"),
		primary_action: (v) => frappe.xcall(NR_API + "cancel_line", v).then(() => { d.hide(); frm.reload_doc(); }),
	});
	d.show();
}

function nr_invoice(frm) {
	const d = new frappe.ui.Dialog({
		title: __("Create Hire Invoice"),
		fields: [
			{ fieldtype: "HTML", options: `<p class="text-muted">${__("Billing frequency")}: <b>${__(frm.doc.billing_frequency)}</b>. ${
				__("Returned units are billed in full. Leave the cut-off empty to follow the billing frequency, or set it to bill units still out up to that moment.")}</p>` },
			{ fieldname: "upto", label: __("Bill Up To"), fieldtype: "Datetime" },
		],
		primary_action_label: __("Create Draft Invoice"),
		primary_action: (v) => frappe.xcall(NR_API + "make_invoice", { contract: frm.doc.name, upto: v.upto || null })
			.then((name) => { d.hide(); frappe.set_route("Form", "Sales Invoice", name); }),
	});
	d.show();
}

function nr_deposit(frm, mode) {
	const d = new frappe.ui.Dialog({
		title: mode === "collect" ? __("Collect Deposit") : __("Refund Deposit"),
		fields: [
			{ fieldname: "mode_of_payment", label: __("Mode of Payment"), fieldtype: "Link", options: "Mode of Payment", reqd: 1 },
			{ fieldname: "amount", label: __("Amount"), fieldtype: "Currency", default: frm.doc.deposit_amount },
			...(mode === "collect" ? [{ fieldname: "reference_no", label: __("Reference No"), fieldtype: "Data" }] : []),
		],
		primary_action_label: __("Create Payment Entry"),
		primary_action: (v) => frappe.xcall(`neotec_rental.engine.deposits.${mode}_deposit`, { contract: frm.doc.name, ...v })
			.then((name) => { d.hide(); frappe.set_route("Form", "Payment Entry", name); }),
	});
	d.show();
}

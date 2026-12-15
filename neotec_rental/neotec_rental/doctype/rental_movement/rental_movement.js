// Copyright (c) 2026, Neotec Integrated Solutions and contributors
// For license information, please see license.txt

frappe.ui.form.on("Rental Movement", {
	setup(frm) {
		frm.set_query("rental_contract", () => ({
			filters: { docstatus: 1, status: ["not in", ["Completed", "Cancelled"]] },
		}));
		frm.set_query("rental_unit", "items", (doc, cdt, cdn) => {
			const row = locals[cdt][cdn];
			if (doc.movement_type === "Depot Transfer") return { filters: { status: ["!=", "On Hire"], company: doc.company } };
			if (row.direction === "In") return { filters: { current_contract: doc.rental_contract } };
			return { filters: { status: "Available", company: doc.company } };
		});
		frm.set_query("rental_unit", "damages", (doc) => ({
			filters: { name: ["in", (doc.items || []).map((r) => r.rental_unit)] },
		}));
	},

	refresh(frm) {
		if (frm.doc.docstatus === 0) {
			if (frm.doc.rental_contract && frm.doc.movement_type !== "Depot Transfer")
				frm.add_custom_button(__("Get Units"), () => nr_get_units(frm));
			frm.add_custom_button(__("Capture Location"), () => nr_capture_location(frm));
		}
		if (frm.doc.stock_entry) {
			frm.add_custom_button(__("Stock Entry"), () => frappe.set_route("Form", "Stock Entry", frm.doc.stock_entry), __("View"));
		}
	},

	movement_type(frm) {
		const dir = { Delivery: "Out", Pickup: "In", "Site Transfer": "Out", "Depot Transfer": "Out" }[frm.doc.movement_type];
		if (dir) (frm.doc.items || []).forEach((r) => frappe.model.set_value(r.doctype, r.name, "direction", dir));
	},

	latitude: (frm) => nr_sync_geo(frm),
	longitude: (frm) => nr_sync_geo(frm),
});

frappe.ui.form.on("Rental Movement Item", {
	items_add(frm, cdt, cdn) {
		const dir = { Delivery: "Out", Pickup: "In", "Site Transfer": "Out", "Depot Transfer": "Out" }[frm.doc.movement_type];
		if (dir) frappe.model.set_value(cdt, cdn, "direction", dir);
	},
	condition(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (["Damaged", "Not Working"].includes(row.condition) && !(frm.doc.damages || []).some((d) => d.rental_unit === row.rental_unit)) {
			const d = frm.add_child("damages", { rental_unit: row.rental_unit, charge_to_customer: 1 });
			frm.refresh_field("damages");
			frappe.show_alert({ message: __("Damage row added for {0}. Describe the damage.", [row.rental_unit]), indicator: "orange" });
		}
	},
});

function nr_get_units(frm) {
	frappe.xcall("neotec_rental.neotec_rental.doctype.rental_movement.rental_movement.get_candidates",
		{ rental_contract: frm.doc.rental_contract, movement_type: frm.doc.movement_type })
		.then((rows) => {
			if (!rows.length) return frappe.msgprint(__("No units on this contract are eligible for a {0}", [__(frm.doc.movement_type)]));
			const have = new Set((frm.doc.items || []).map((r) => r.rental_unit));
			rows.filter((r) => !have.has(r.rental_unit)).forEach((r) =>
				frm.add_child("items", { direction: r.direction, rental_unit: r.rental_unit, contract_item: r.name, item_name: r.item_name }));
			frm.refresh_field("items");
		});
}

function nr_capture_location(frm) {
	if (!navigator.geolocation) return frappe.msgprint(__("This browser cannot read the device location"));
	navigator.geolocation.getCurrentPosition(
		(pos) => {
			frm.set_value("latitude", pos.coords.latitude);
			frm.set_value("longitude", pos.coords.longitude);
		},
		(err) => frappe.msgprint(__("Location not available: {0}", [err.message])),
		{ enableHighAccuracy: true, timeout: 15000 }
	);
}

function nr_sync_geo(frm) {
	if (!frm.doc.latitude || !frm.doc.longitude) return;
	frm.set_value("geo", JSON.stringify({
		type: "FeatureCollection",
		features: [{ type: "Feature", properties: {}, geometry: { type: "Point", coordinates: [frm.doc.longitude, frm.doc.latitude] } }],
	}));
}

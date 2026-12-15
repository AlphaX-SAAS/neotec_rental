frappe.listview_settings["Rental Unit"] = {
	add_fields: ["status"],
	get_indicator(doc) {
		const c = { Available: "green", "On Hire": "orange", "Under Repair": "red", "Off Fleet": "gray" }[doc.status];
		return [__(doc.status), c, "status,=," + doc.status];
	},
};

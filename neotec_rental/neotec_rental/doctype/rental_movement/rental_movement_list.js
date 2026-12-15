frappe.listview_settings["Rental Movement"] = {
	add_fields: ["status", "movement_type"],
	get_indicator(doc) {
		const c = { Draft: "red", Planned: "blue", Completed: "green", Cancelled: "gray" }[doc.status];
		return [__(doc.status), c, "status,=," + doc.status];
	},
};

frappe.listview_settings["Rental Contract"] = {
	add_fields: ["status"],
	has_indicator_for_draft: 1,
	get_indicator(doc) {
		const c = { Draft: "red", Reserved: "blue", Active: "orange", "Partially Returned": "yellow",
			Overdue: "red", Completed: "green", Cancelled: "gray" }[doc.status];
		return [__(doc.status), c, "status,=," + doc.status];
	},
};

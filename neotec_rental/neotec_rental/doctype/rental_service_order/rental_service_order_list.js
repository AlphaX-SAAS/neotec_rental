frappe.listview_settings["Rental Service Order"] = {
	get_indicator(doc) {
		const c = { Open: "red", "In Progress": "orange", Completed: "green", Cancelled: "gray" }[doc.status];
		return [__(doc.status), c, "status,=," + doc.status];
	},
};

frappe.query_reports["Idle Asset Aging"] = {
	filters: [
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", default: frappe.defaults.get_user_default("Company") },
		{ fieldname: "depot", label: __("Depot"), fieldtype: "Link", options: "Warehouse" },
		{ fieldname: "item_group", label: __("Category"), fieldtype: "Link", options: "Item Group" },
		{ fieldname: "min_days", label: __("Idle At Least (Days)"), fieldtype: "Int" },
	],
};

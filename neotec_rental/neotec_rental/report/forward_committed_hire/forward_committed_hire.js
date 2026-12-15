frappe.query_reports["Forward Committed Hire"] = {
	filters: [
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", default: frappe.defaults.get_user_default("Company") },
		{ fieldname: "group_by", label: __("Group By"), fieldtype: "Select", options: "Customer\nCategory\nDepot", default: "Customer" },
		{ fieldname: "months", label: __("Months Ahead"), fieldtype: "Int", default: 6 },
	],
};

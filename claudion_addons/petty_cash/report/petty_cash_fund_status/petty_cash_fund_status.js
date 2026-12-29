// Copyright (c) 2026, ERPGulf and contributors
frappe.query_reports["Petty Cash Fund Status"] = {
	filters: [
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company",
			default: frappe.defaults.get_user_default("Company") },
		{ fieldname: "as_on", label: __("As On"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1 },
		{ fieldname: "status", label: __("Status"), fieldtype: "Select", options: "\nActive\nSuspended\nClosed", default: "Active" },
	],
};

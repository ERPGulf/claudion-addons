// Copyright (c) 2026, ERPGulf and contributors
frappe.query_reports["Petty Cash Unmatched Deposits"] = {
	filters: [
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company",
			default: frappe.defaults.get_user_default("Company") },
	],
};

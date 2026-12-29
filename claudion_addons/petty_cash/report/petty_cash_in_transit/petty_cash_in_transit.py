# Copyright (c) 2026, ERPGulf and contributors
# For license information, please see license.txt

"""Cash on its way between funds: transfers raised but not yet approved, and whether the
receiving custodian has acknowledged them."""

import frappe
from frappe import _


def execute(filters=None):
	filters = frappe._dict(filters or {})
	conditions = {"entry_type": "Cash Transfer", "docstatus": 0}
	if filters.company:
		conditions["company"] = filters.company
	data = frappe.get_all("Petty Cash Entry", filters=conditions,
		fields=["name", "posting_date", "fund", "to_fund", "amount", "acknowledged_by", "acknowledged_on", "owner"],
		order_by="posting_date")
	for row in data:
		row.status = _("Acknowledged, waiting for approval") if row.acknowledged_by else _("Waiting for the receiving custodian")
	return [
		{"fieldname": "name", "label": _("Entry"), "fieldtype": "Link", "options": "Petty Cash Entry", "width": 150},
		{"fieldname": "posting_date", "label": _("Date"), "fieldtype": "Date", "width": 100},
		{"fieldname": "fund", "label": _("From Fund"), "fieldtype": "Link", "options": "Petty Cash Fund", "width": 180},
		{"fieldname": "to_fund", "label": _("To Fund"), "fieldtype": "Link", "options": "Petty Cash Fund", "width": 180},
		{"fieldname": "amount", "label": _("Amount"), "fieldtype": "Currency", "width": 120},
		{"fieldname": "status", "label": _("Status"), "fieldtype": "Data", "width": 260},
		{"fieldname": "acknowledged_by", "label": _("Acknowledged By"), "fieldtype": "Data", "width": 180},
		{"fieldname": "owner", "label": _("Raised By"), "fieldtype": "Data", "width": 180},
	], data

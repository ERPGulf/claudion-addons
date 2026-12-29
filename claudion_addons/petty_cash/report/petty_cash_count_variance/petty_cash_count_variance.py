# Copyright (c) 2026, ERPGulf and contributors
# For license information, please see license.txt

"""Every submitted cash count in the period: book balance, cash counted and the difference."""

import frappe
from frappe import _


def execute(filters=None):
	filters = frappe._dict(filters or {})
	conditions = {"docstatus": 1, "count_date": ["between", [filters.from_date, filters.to_date]]}
	for key in ("company", "fund"):
		if filters.get(key):
			conditions[key] = filters[key]
	data = frappe.get_all("Petty Cash Count", filters=conditions,
		fields=["name", "count_date", "fund", "book_balance", "counted_total", "difference", "reason", "witness_name",
			"counted_by", "journal_entry"], order_by="count_date desc")
	return [
		{"fieldname": "name", "label": _("Count"), "fieldtype": "Link", "options": "Petty Cash Count", "width": 150},
		{"fieldname": "count_date", "label": _("Date"), "fieldtype": "Date", "width": 100},
		{"fieldname": "fund", "label": _("Fund"), "fieldtype": "Link", "options": "Petty Cash Fund", "width": 180},
		{"fieldname": "book_balance", "label": _("Book Balance"), "fieldtype": "Currency", "width": 130},
		{"fieldname": "counted_total", "label": _("Counted"), "fieldtype": "Currency", "width": 130},
		{"fieldname": "difference", "label": _("Difference"), "fieldtype": "Currency", "width": 120},
		{"fieldname": "reason", "label": _("Reason"), "fieldtype": "Data", "width": 240},
		{"fieldname": "witness_name", "label": _("Witness"), "fieldtype": "Data", "width": 150},
		{"fieldname": "counted_by", "label": _("Counted By"), "fieldtype": "Data", "width": 170},
		{"fieldname": "journal_entry", "label": _("Journal Entry"), "fieldtype": "Link", "options": "Journal Entry", "width": 170},
	], data

# Copyright (c) 2026, ERPGulf and contributors
# For license information, please see license.txt

"""Approved expense voucher lines in the period, by account, cost centre and project, with the VAT claimed."""

import frappe
from frappe import _


def execute(filters=None):
	filters = frappe._dict(filters or {})
	conditions, values = "", {"from_date": filters.from_date, "to_date": filters.to_date}
	for key in ("company", "fund"):
		if filters.get(key):
			conditions += f" AND e.{key} = %({key})s"
			values[key] = filters[key]
	data = frappe.db.sql(f"""
		SELECT e.posting_date, e.name, e.fund, l.expense_account, l.cost_center, l.project, l.description,
			l.supplier_name, l.invoice_no, l.amount, l.vat_amount, l.total
		FROM `tabPetty Cash Entry Line` l JOIN `tabPetty Cash Entry` e ON e.name = l.parent
		WHERE e.docstatus = 1 AND e.entry_type = 'Expense Voucher'
			AND e.posting_date BETWEEN %(from_date)s AND %(to_date)s {conditions}
		ORDER BY l.expense_account, e.posting_date
	""", values, as_dict=True)
	return [
		{"fieldname": "posting_date", "label": _("Date"), "fieldtype": "Date", "width": 100},
		{"fieldname": "name", "label": _("Entry"), "fieldtype": "Link", "options": "Petty Cash Entry", "width": 150},
		{"fieldname": "fund", "label": _("Fund"), "fieldtype": "Link", "options": "Petty Cash Fund", "width": 160},
		{"fieldname": "expense_account", "label": _("Expense Account"), "fieldtype": "Link", "options": "Account", "width": 200},
		{"fieldname": "cost_center", "label": _("Cost Center"), "fieldtype": "Link", "options": "Cost Center", "width": 140},
		{"fieldname": "project", "label": _("Project"), "fieldtype": "Link", "options": "Project", "width": 120},
		{"fieldname": "description", "label": _("Description"), "fieldtype": "Data", "width": 200},
		{"fieldname": "supplier_name", "label": _("Supplier"), "fieldtype": "Data", "width": 150},
		{"fieldname": "invoice_no", "label": _("Invoice No"), "fieldtype": "Data", "width": 110},
		{"fieldname": "amount", "label": _("Amount"), "fieldtype": "Currency", "width": 110},
		{"fieldname": "vat_amount", "label": _("VAT"), "fieldtype": "Currency", "width": 100},
		{"fieldname": "total", "label": _("Total"), "fieldtype": "Currency", "width": 110},
	], data

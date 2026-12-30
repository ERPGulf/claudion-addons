# Copyright (c) 2026, ERPGulf and contributors
# For license information, please see license.txt

"""The cash book of one fund: opening balance, every receipt and payment from the ledger, closing balance."""

import frappe
from frappe import _
from frappe.utils import flt

from claudion_addons.petty_cash.utils import fund_balance


def execute(filters=None):
	filters = frappe._dict(filters or {})
	frappe.has_permission("Petty Cash Fund", "read", filters.fund, throw=True)
	account = frappe.db.get_value("Petty Cash Fund", filters.fund, "cash_account")
	opening = fund_balance(account, frappe.utils.add_days(filters.from_date, -1))
	rows = frappe.get_all("GL Entry",
		filters={"account": account, "is_cancelled": 0, "posting_date": ["between", [filters.from_date, filters.to_date]]},
		fields=["posting_date", "voucher_type", "voucher_no", "remarks", "debit", "credit"], order_by="posting_date, creation")
	balance = opening
	data = [{"remarks": _("Opening Balance"), "balance": opening}]
	for row in rows:
		balance += flt(row.debit) - flt(row.credit)
		data.append({**row, "received": row.debit, "paid": row.credit, "balance": balance})
	data.append({"remarks": _("Closing Balance"), "received": sum(flt(r.debit) for r in rows),
		"paid": sum(flt(r.credit) for r in rows), "balance": balance})
	return [
		{"fieldname": "posting_date", "label": _("Date"), "fieldtype": "Date", "width": 100},
		{"fieldname": "voucher_type", "label": _("Voucher Type"), "fieldtype": "Data", "width": 130},
		{"fieldname": "voucher_no", "label": _("Voucher"), "fieldtype": "Dynamic Link", "options": "voucher_type", "width": 170},
		{"fieldname": "remarks", "label": _("Remarks"), "fieldtype": "Data", "width": 320},
		{"fieldname": "received", "label": _("Received"), "fieldtype": "Currency", "width": 120},
		{"fieldname": "paid", "label": _("Paid"), "fieldtype": "Currency", "width": 120},
		{"fieldname": "balance", "label": _("Balance"), "fieldtype": "Currency", "width": 130},
	], data

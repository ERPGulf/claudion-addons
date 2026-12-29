# Copyright (c) 2026, ERPGulf and contributors
# For license information, please see license.txt

"""Bank deposits from petty cash that have not been cleared in bank reconciliation."""

import frappe
from frappe import _
from frappe.utils import date_diff, today

from claudion_addons.petty_cash.alerts import unmatched_deposits


def execute(filters=None):
	filters = frappe._dict(filters or {})
	data = []
	for name, amount, bank, posting_date in unmatched_deposits():
		entry = frappe.db.get_value("Petty Cash Entry", name, ["fund", "company", "reference_no", "journal_entry"], as_dict=True)
		if filters.company and entry.company != filters.company:
			continue
		data.append({"name": name, "posting_date": posting_date, "fund": entry.fund, "bank_account": bank,
			"reference_no": entry.reference_no, "amount": amount, "days": date_diff(today(), posting_date),
			"journal_entry": entry.journal_entry})
	return [
		{"fieldname": "name", "label": _("Entry"), "fieldtype": "Link", "options": "Petty Cash Entry", "width": 150},
		{"fieldname": "posting_date", "label": _("Date"), "fieldtype": "Date", "width": 100},
		{"fieldname": "fund", "label": _("Fund"), "fieldtype": "Link", "options": "Petty Cash Fund", "width": 180},
		{"fieldname": "bank_account", "label": _("Bank Account"), "fieldtype": "Link", "options": "Account", "width": 200},
		{"fieldname": "reference_no", "label": _("Slip No"), "fieldtype": "Data", "width": 130},
		{"fieldname": "amount", "label": _("Amount"), "fieldtype": "Currency", "width": 120},
		{"fieldname": "days", "label": _("Days Waiting"), "fieldtype": "Int", "width": 110},
		{"fieldname": "journal_entry", "label": _("Journal Entry"), "fieldtype": "Link", "options": "Journal Entry", "width": 170},
	], data

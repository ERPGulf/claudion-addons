# Copyright (c) 2026, ERPGulf and contributors
# For license information, please see license.txt

"""Every fund: cash held (from the ledger), its float, and the top-up needed to restore it."""

import frappe
from frappe import _
from frappe.utils import date_diff, flt, today

from claudion_addons.petty_cash.permissions import is_restricted, own_funds
from claudion_addons.petty_cash.utils import fund_balance, last_count_date, settings


def execute(filters=None):
	filters = frappe._dict(filters or {})
	conditions = {k: filters[k] for k in ("company", "status") if filters.get(k)}
	funds = frappe.get_all("Petty Cash Fund", filters=conditions,
		fields=["name", "custodian", "custodian_name", "cash_account", "status", "imprest_limit"], order_by="name")
	if is_restricted():
		# a custodian sees his own funds here too, not everyone's
		mine = set(own_funds())
		funds = [f for f in funds if f.name in mine]
	data = []
	count_every = flt(settings().count_frequency_days)
	for f in funds:
		balance = fund_balance(f.cash_account, filters.as_on)
		counted = last_count_date(f.name)
		overdue = f.status == "Active" and bool(balance) and (not counted or date_diff(today(), counted) > count_every)
		data.append({**f, "balance": balance, "top_up": max(flt(f.imprest_limit) - balance, 0),
			"used_pct": (1 - balance / flt(f.imprest_limit)) * 100 if flt(f.imprest_limit) else 0,
			"last_count": counted, "count_due": _("Overdue") if overdue else ""})
	return columns(), data


def columns():
	return [
		{"fieldname": "name", "label": _("Fund"), "fieldtype": "Link", "options": "Petty Cash Fund", "width": 200},
		{"fieldname": "custodian_name", "label": _("Custodian"), "fieldtype": "Data", "width": 160},
		{"fieldname": "cash_account", "label": _("Cash Account"), "fieldtype": "Link", "options": "Account", "width": 220},
		{"fieldname": "status", "label": _("Status"), "fieldtype": "Data", "width": 90},
		{"fieldname": "imprest_limit", "label": _("Imprest Limit"), "fieldtype": "Currency", "width": 130},
		{"fieldname": "balance", "label": _("Cash Held"), "fieldtype": "Currency", "width": 130},
		{"fieldname": "top_up", "label": _("Top-up Needed"), "fieldtype": "Currency", "width": 130},
		{"fieldname": "used_pct", "label": _("Used %"), "fieldtype": "Percent", "width": 90},
		{"fieldname": "last_count", "label": _("Last Count"), "fieldtype": "Date", "width": 110},
		{"fieldname": "count_due", "label": _("Count"), "fieldtype": "Data", "width": 90},
	]

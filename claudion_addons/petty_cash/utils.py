"""Petty Cash: shared helpers.

A fund's book balance is simply the ledger balance of its own cash account, so nothing here
keeps a running total of its own: every figure comes from the General Ledger.
"""

import frappe
from frappe import _
from frappe.utils import flt, getdate, today

from erpnext.accounts.utils import get_balance_on


def fund_balance(fund_or_account, date=None):
	"""Ledger balance of a fund's cash account (pass the fund name or the account)."""
	account = frappe.db.get_value("Petty Cash Fund", fund_or_account, "cash_account") or fund_or_account
	return flt(get_balance_on(account=account, date=date or today()))


def spendable_balance(account, posting_date):
	"""Cash that may be paid out: the lower of the balance on the posting date and today.

	A backdated payment must not spend cash that was only received later, and it must not
	make a later day's balance negative either.
	"""
	return min(flt(get_balance_on(account=account, date=posting_date)), flt(get_balance_on(account=account, date=today())))


def is_installed():
	"""False until the migrate has created the Petty Cash documents on this site.

	The guards in controls.py run on every Journal Entry and Payment Entry. Between an update
	of the code and its migrate (or after a migrate that failed part-way) the documents are
	not there yet, and those guards must then stand aside, not stop every posting.
	"""
	return bool(frappe.db.table_exists("Petty Cash Fund"))


def fund_of_account(account):
	"""The fund that owns this cash account, or None."""
	if not account or not is_installed():
		return None
	return frappe.db.get_value("Petty Cash Fund", {"cash_account": account}, ["name", "status", "imprest_limit"], as_dict=True)


def fund_accounts():
	"""All cash accounts that belong to a fund."""
	if not is_installed():
		return set()
	return set(frappe.get_all("Petty Cash Fund", pluck="cash_account"))


def check_active(fund_name, status):
	if status != "Active":
		frappe.throw(_("Petty Cash Fund {0} is {1}. Only an Active fund can be used.").format(fund_name, status),
			title=_("Fund Not Active"))


def check_not_future(posting_date):
	if getdate(posting_date) > getdate(today()):
		frappe.throw(_("Posting Date cannot be in the future."))

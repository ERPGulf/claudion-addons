"""Petty Cash: shared helpers.

A fund's book balance is simply the ledger balance of its own cash account, so nothing here
keeps a running total of its own: every figure comes from the General Ledger.
"""

import frappe
from frappe import _
from frappe.utils import cint, date_diff, flt, getdate, today

from erpnext.accounts.utils import get_balance_on

BACKDATING_ROLE = "Petty Cash Backdating"

# Used wherever the site has saved nothing in Petty Cash Settings.
DEFAULTS = {
	"backdating_days": 3,
	"count_frequency_days": 7,
	"difference_reason_above": 50,
	"low_balance_percent": 20,
	"deposit_unmatched_days": 3,
}


def settings():
	"""Petty Cash Settings, with the built-in defaults for anything not saved."""
	out = frappe._dict(DEFAULTS, alert_role=None)
	if frappe.db.table_exists("Petty Cash Count"):
		for key, value in frappe.db.get_singles_dict("Petty Cash Settings").items():
			if value not in (None, ""):
				out[key] = flt(value) if key in DEFAULTS else value
	return out


def fund_balance(fund_or_account, date=None):
	"""Ledger balance of a fund's cash account (pass the fund name or the account)."""
	account = frappe.db.get_value("Petty Cash Fund", fund_or_account, "cash_account") or fund_or_account
	return _balance(account, date or today())


def _balance(account, date):
	# A custodian must see what his own fund holds, whether or not his role can read the
	# chart of accounts, so the ledger is read without the user's permission on Account.
	return flt(get_balance_on(account=account, date=date, ignore_account_permission=True))


def spendable_balance(account, posting_date):
	"""Cash that may be paid out: the lower of the balance on the posting date and today.

	A backdated payment must not spend cash that was only received later, and it must not
	make a later day's balance negative either.
	"""
	return min(_balance(account, posting_date), _balance(account, today()))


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


def check_backdating(posting_date):
	"""An entry may be dated only so many days back, unless the user holds the backdating role."""
	days = cint(settings().backdating_days)
	if not days or frappe.session.user == "Administrator" or BACKDATING_ROLE in frappe.get_roles():
		return
	if date_diff(today(), posting_date) > days:
		frappe.throw(_("Posting Date cannot be more than {0} days back. A user with the role {1} can post it.").format(
			days, BACKDATING_ROLE), title=_("Backdated"))


def last_count_date(fund):
	"""Date of the fund's latest submitted cash count, or None."""
	if not frappe.db.table_exists("Petty Cash Count"):
		return None
	dates = frappe.get_all("Petty Cash Count", filters={"fund": fund, "docstatus": 1}, pluck="count_date",
		order_by="count_date desc", limit=1)
	return dates[0] if dates else None


def check_not_counted(fund, posting_date):
	"""A cash count fixes the books up to its date: nothing dated on or before it may be added or undone."""
	counted = last_count_date(fund)
	if counted and getdate(posting_date) <= getdate(counted):
		frappe.throw(_("Fund {0} was counted on {1}. Nothing dated on or before a cash count can be added or cancelled; "
			"use a later date.").format(fund, frappe.format_value(counted, {"fieldtype": "Date"})), title=_("Already Counted"))


def custodian_user(fund):
	"""The login of a fund's custodian, or None when the employee has no user."""
	return frappe.db.get_value("Employee", frappe.db.get_value("Petty Cash Fund", fund, "custodian"), "user_id")


def lock_fund(fund):
	"""Hold the fund until this transaction ends, so two entries cannot both spend the same cash."""
	frappe.db.sql("select name from `tabPetty Cash Fund` where name = %s for update", fund)

"""Petty Cash: guards on standard documents (wired in hooks.py).

* Journal Entry: a fund's cash account can only be posted from a Petty Cash Entry, and that
  Journal Entry can only be cancelled by cancelling its Petty Cash Entry. The one exception
  is the Journal Entry HRMS makes when an employee returns unspent advance into the fund.
* Payment Entry: paying from a fund's cash account (an HRMS Employee Advance, an Expense
  Claim, a supplier paid in cash) needs an Active fund and enough cash. Receiving into it
  (an employee returning unspent cash) needs an Active fund. Bank <-> fund transfers must
  be Petty Cash Entries, so Internal Transfers touching a fund are refused.
"""

import frappe
from frappe import _
from frappe.utils import flt

from claudion_addons.petty_cash.utils import check_active, fund_accounts, fund_of_account, lock_fund, spendable_balance


def journal_entry_validate(doc, method=None):
	if doc.flags.from_petty_cash:
		return
	used = {row.account for row in doc.accounts} & fund_accounts()
	if not used:
		return
	if is_advance_return(doc, used):
		for account in used:
			fund = fund_of_account(account)
			check_active(fund.name, fund.status)
		return
	frappe.throw(_("{0} belongs to a petty cash fund. Post it with a Petty Cash Entry, not a Journal Entry.").format(
		", ".join(sorted(used))), title=_("Petty Cash Account"))


def is_advance_return(doc, used):
	"""An employee handing back unspent advance money.

	HRMS records this as a Journal Entry, not a Payment Entry: cash in, the advance account
	out, with the Employee Advance named on that row. It is the one Journal Entry allowed on
	a fund's cash account, and only to put cash into the fund.
	"""
	names_an_advance = any(
		row.reference_type == "Employee Advance" and row.reference_name for row in doc.accounts
	)
	cash_only_comes_in = not any(
		flt(row.credit_in_account_currency) for row in doc.accounts if row.account in used
	)
	return names_an_advance and cash_only_comes_in


def journal_entry_before_cancel(doc, method=None):
	if doc.flags.from_petty_cash:
		return
	if doc.get("petty_cash_entry"):
		frappe.throw(_("This Journal Entry was posted by {0}. Cancel that Petty Cash Entry instead.").format(doc.petty_cash_entry))
	if doc.get("petty_cash_count"):
		frappe.throw(_("This Journal Entry was posted by {0}. Cancel that Petty Cash Count instead.").format(doc.petty_cash_count))


def payment_entry_validate(doc, method=None):
	paid_from = fund_of_account(doc.paid_from)
	paid_to = fund_of_account(doc.paid_to)
	if not (paid_from or paid_to):
		return
	if doc.payment_type == "Internal Transfer":
		frappe.throw(_("Cash moving between a bank and a petty cash fund is recorded with a Petty Cash Entry "
			"(Cash Withdrawal or Bank Deposit), not a Payment Entry."), title=_("Petty Cash Account"))
	for fund in filter(None, (paid_from, paid_to)):
		check_active(fund.name, fund.status)


def payment_entry_before_submit(doc, method=None):
	fund = fund_of_account(doc.paid_from)
	if not fund:
		return
	lock_fund(fund.name)
	available = spendable_balance(doc.paid_from, doc.posting_date)
	if flt(doc.paid_amount) > available:
		frappe.throw(_("Fund {0} has only {1} available. This payment needs {2}.").format(
			fund.name, *(frappe.format_value(v, {"fieldtype": "Currency"}) for v in (available, doc.paid_amount))),
			title=_("Not Enough Cash"))

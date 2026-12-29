"""Petty Cash: guards on standard documents (wired in hooks.py).

* Journal Entry: a fund's cash account can only be posted from a Petty Cash Entry, and that
  Journal Entry can only be cancelled by cancelling its Petty Cash Entry.
* Payment Entry: paying from a fund's cash account (an HRMS Employee Advance, an Expense
  Claim, a supplier paid in cash) needs an Active fund and enough cash. Receiving into it
  (an employee returning unspent cash) needs an Active fund. Bank <-> fund transfers must
  be Petty Cash Entries, so Internal Transfers touching a fund are refused.
"""

import frappe
from frappe import _
from frappe.utils import flt

from claudion_addons.petty_cash.utils import check_active, fund_accounts, fund_of_account, spendable_balance


def journal_entry_validate(doc, method=None):
	if doc.flags.from_petty_cash:
		return
	used = {row.account for row in doc.accounts} & fund_accounts()
	if used:
		frappe.throw(_("{0} belongs to a petty cash fund. Post it with a Petty Cash Entry, not a Journal Entry.").format(
			", ".join(sorted(used))), title=_("Petty Cash Account"))


def journal_entry_before_cancel(doc, method=None):
	if doc.get("petty_cash_entry") and not doc.flags.from_petty_cash:
		frappe.throw(_("This Journal Entry was posted by {0}. Cancel that Petty Cash Entry instead.").format(doc.petty_cash_entry))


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
	available = spendable_balance(doc.paid_from, doc.posting_date)
	if flt(doc.paid_amount) > available:
		frappe.throw(_("Fund {0} has only {1} available. This payment needs {2}.").format(
			fund.name, *(frappe.format_value(v, {"fieldtype": "Currency"}) for v in (available, doc.paid_amount))),
			title=_("Not Enough Cash"))

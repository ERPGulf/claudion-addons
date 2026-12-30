# Copyright (c) 2026, ERPGulf and contributors
# For license information, please see license.txt

"""Petty Cash Count: the cash physically in the box, against the books.

The custodian (or anyone) counts and saves; a second person witnesses; someone other than
the custodian submits. A difference is posted on submit to the fund's Cash Over / Short
account, so the ledger again equals the cash in the box:

    cash short   Dr Cash Over / Short   Cr fund cash
    cash over    Dr fund cash           Cr Cash Over / Short
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from claudion_addons.petty_cash.utils import check_not_future, custodian_user, fund_balance, lock_fund, settings


class PettyCashCount(Document):
	def validate(self):
		fund = frappe.get_cached_doc("Petty Cash Fund", self.fund)
		if fund.status == "Closed":
			frappe.throw(_("Petty Cash Fund {0} is Closed.").format(self.fund))
		self.company, self.cash_account = fund.company, fund.cash_account
		self.counted_by = self.counted_by or frappe.session.user
		check_not_future(self.count_date)

		if self.witness == fund.custodian:
			frappe.throw(_("The witness must be someone other than the custodian."))
		witness = frappe.db.get_value("Employee", self.witness, ["status", "company", "employee_name", "user_id"], as_dict=True)
		if not witness or witness.status != "Active" or witness.company != self.company:
			frappe.throw(_("The witness must be an Active employee of {0}.").format(self.company))
		if witness.user_id and witness.user_id == self.counted_by:
			frappe.throw(_("The witness must be someone other than the person who counted the cash."))
		self.witness_name = witness.employee_name

		later = frappe.db.get_value("Petty Cash Count",
			{"fund": self.fund, "docstatus": 1, "count_date": [">", self.count_date], "name": ["!=", self.name]})
		if later:
			frappe.throw(_("Fund {0} already has a later count ({1}).").format(self.fund, later))

		for row in self.denominations:
			if flt(row.denomination) <= 0 or flt(row.qty) < 0:
				frappe.throw(_("Notes and Coins row {0}: enter a denomination, and a quantity that is not negative.").format(row.idx))
			row.amount = flt(row.denomination) * flt(row.qty)
		self.counted_total = sum(flt(row.amount) for row in self.denominations)
		self.book_balance = fund_balance(self.cash_account, self.count_date)
		self.difference = flt(self.counted_total - self.book_balance, 2)

		if abs(self.difference) > flt(settings().difference_reason_above) and not (self.reason or "").strip():
			frappe.throw(_("The difference is {0}. Write the reason for it.").format(
				frappe.format_value(self.difference, {"fieldtype": "Currency"})))

	def before_submit(self):
		lock_fund(self.fund)
		if frappe.session.user == custodian_user(self.fund):
			frappe.throw(_("You are the custodian of {0}, so someone else must approve this count.").format(self.fund),
				title=_("Approval Needed"))
		if self.difference and not frappe.db.get_value("Petty Cash Fund", self.fund, "over_short_account"):
			frappe.throw(_("Fund {0} has no Cash Over / Short Account, so the difference cannot be posted.").format(self.fund))

	def on_submit(self):
		if not self.difference:
			return
		fund = frappe.get_cached_doc("Petty Cash Fund", self.fund)
		amount = abs(self.difference)
		short = self.difference < 0
		je = frappe.new_doc("Journal Entry")
		je.update({
			"voucher_type": "Journal Entry",
			"company": self.company,
			"posting_date": self.count_date,
			"petty_cash_count": self.name,
			"user_remark": _("Cash count {0} of {1}: {2} {3}. {4}").format(
				self.name, self.fund, _("short") if short else _("over"), amount, self.reason or ""),
		})
		debit, credit = (fund.over_short_account, self.cash_account) if short else (self.cash_account, fund.over_short_account)
		je.append("accounts", {"account": debit, "debit_in_account_currency": amount, "cost_center": fund.default_cost_center})
		je.append("accounts", {"account": credit, "credit_in_account_currency": amount, "cost_center": fund.default_cost_center})
		je.flags.from_petty_cash = True
		je.flags.ignore_permissions = True
		je.insert()
		je.submit()
		self.db_set("journal_entry", je.name)

	def before_cancel(self):
		later = frappe.db.get_value("Petty Cash Count", {"fund": self.fund, "docstatus": 1, "count_date": [">", self.count_date]})
		if later:
			frappe.throw(_("Cancel the later count {0} first.").format(later))

	def on_cancel(self):
		if self.journal_entry and frappe.db.get_value("Journal Entry", self.journal_entry, "docstatus") == 1:
			je = frappe.get_doc("Journal Entry", self.journal_entry)
			je.flags.from_petty_cash = True
			je.flags.ignore_permissions = True
			je.cancel()


@frappe.whitelist()
def book_balance(fund, count_date):
	"""What the ledger says the fund holds on a date (shown on the form while counting)."""
	frappe.has_permission("Petty Cash Fund", "read", fund, throw=True)
	return fund_balance(fund, count_date)

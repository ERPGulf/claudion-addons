# Copyright (c) 2026, ERPGulf and contributors
# For license information, please see license.txt

"""Petty Cash Entry: every movement of a fund's cash, posted as one Journal Entry on submit.

    Expense Voucher   Dr expense account(s) (+ input VAT)   Cr fund cash
    Cash Withdrawal   Dr fund cash                          Cr bank       (also replenishment, initial funding)
    Bank Deposit      Dr bank                               Cr fund cash
    Cash Transfer     Dr to-fund cash                       Cr fund cash

Cash handed to employees as an advance is not done here: it is an HRMS Employee Advance,
paid by a Payment Entry from the fund's cash account (see ../../controls.py).
Nothing depends on workflow state names: approved means submitted.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, now_datetime

from claudion_addons.petty_cash.utils import (
	check_active,
	check_backdating,
	check_not_counted,
	check_not_future,
	custodian_user,
	fund_balance,
	lock_fund,
	spendable_balance,
)

PAYS_OUT = ("Expense Voucher", "Bank Deposit", "Cash Transfer")


class PettyCashEntry(Document):
	@property
	def fund_balance(self):
		return fund_balance(self.cash_account) if self.cash_account else 0

	# ---------------------------------------------------------------- validate

	def validate(self):
		self.fund_doc = frappe.get_cached_doc("Petty Cash Fund", self.fund)
		check_active(self.fund, self.fund_doc.status)
		self.company = self.fund_doc.company
		self.cash_account = self.fund_doc.cash_account
		check_not_future(self.posting_date)
		check_backdating(self.posting_date)
		check_not_counted(self.fund, self.posting_date)
		self.clear_fields_of_other_types()

		{
			"Expense Voucher": self.validate_expense_voucher,
			"Cash Withdrawal": self.validate_withdrawal,
			"Bank Deposit": self.validate_deposit,
			"Cash Transfer": self.validate_transfer,
		}[self.entry_type]()

		if flt(self.amount) <= 0:
			frappe.throw(_("Amount must be greater than zero."))

	def clear_fields_of_other_types(self):
		if self.entry_type != "Expense Voucher":
			self.lines = []
		if self.entry_type not in ("Cash Withdrawal", "Bank Deposit"):
			self.bank_account = self.reference_no = self.reference_date = None
		if self.entry_type != "Bank Deposit":
			self.slip = None
		if self.entry_type != "Cash Transfer":
			self.to_fund = self.acknowledged_by = self.acknowledged_on = None

	def validate_expense_voucher(self):
		fund = self.fund_doc
		if not self.lines:
			frappe.throw(_("Add at least one expense line."))
		allowed = {r.account for r in fund.expense_accounts}
		for row in self.lines:
			acc = frappe.get_cached_value("Account", row.expense_account, ["root_type", "is_group", "company"], as_dict=True)
			if not acc or acc.root_type != "Expense" or acc.is_group or acc.company != self.company:
				frappe.throw(_("Row {0}: {1} is not a non-group Expense account of {2}.").format(row.idx, row.expense_account, self.company))
			if allowed and row.expense_account not in allowed:
				frappe.throw(_("Row {0}: fund {1} may not pay into {2}. Allowed: {3}.").format(
					row.idx, self.fund, row.expense_account, ", ".join(sorted(allowed))))
			row.cost_center = row.cost_center or fund.default_cost_center
			if not row.cost_center:
				frappe.throw(_("Row {0}: Cost Center is required.").format(row.idx))
			if frappe.get_cached_value("Cost Center", row.cost_center, "company") != self.company:
				frappe.throw(_("Row {0}: Cost Center {1} belongs to another company.").format(row.idx, row.cost_center))
			if flt(row.amount) <= 0 or flt(row.vat_amount) < 0:
				frappe.throw(_("Row {0}: Amount must be greater than zero and VAT cannot be negative.").format(row.idx))
			if flt(row.vat_amount):
				if not (row.invoice_no and row.supplier_vat_no and row.supplier_name):
					frappe.throw(_("Row {0}: to claim VAT, enter the supplier name, its VAT number and the tax invoice number. "
						"Otherwise put the full amount in Amount and leave VAT empty.").format(row.idx))
				if not fund.vat_account:
					frappe.throw(_("Fund {0} has no Input VAT Account, so VAT cannot be claimed.").format(self.fund))
			row.total = flt(row.amount) + flt(row.vat_amount)
			if flt(fund.receipt_required_above) and row.total > flt(fund.receipt_required_above) and not row.receipt:
				frappe.throw(_("Row {0}: attach the receipt (needed above {1}).").format(
					row.idx, frappe.format_value(fund.receipt_required_above, {"fieldtype": "Currency"})))
			self.check_duplicate_invoice(row)

		self.amount = sum(flt(r.total) for r in self.lines)
		if flt(fund.voucher_limit) and self.amount > flt(fund.voucher_limit):
			frappe.throw(_("This voucher ({0}) is above the fund's limit of {1}. Pay it through a Purchase Invoice.").format(
				frappe.format_value(self.amount, {"fieldtype": "Currency"}),
				frappe.format_value(fund.voucher_limit, {"fieldtype": "Currency"})))

	def check_duplicate_invoice(self, row):
		if not (row.supplier_name and row.invoice_no):
			return
		dup = frappe.db.sql("""
			SELECT e.name FROM `tabPetty Cash Entry Line` l JOIN `tabPetty Cash Entry` e ON e.name = l.parent
			WHERE e.docstatus < 2 AND e.company = %s AND e.name != %s
			  AND l.supplier_name = %s AND l.invoice_no = %s AND l.amount = %s LIMIT 1
		""", (self.company, self.name or "", row.supplier_name, row.invoice_no, flt(row.amount)))
		if dup:
			frappe.throw(_("Row {0}: invoice {1} of {2} for this amount is already in {3}.").format(
				row.idx, row.invoice_no, row.supplier_name, dup[0][0]), title=_("Duplicate Invoice"))

	def validate_bank(self):
		acc = frappe.get_cached_value("Account", self.bank_account, ["account_type", "is_group", "company"], as_dict=True)
		if not acc or acc.account_type != "Bank" or acc.is_group or acc.company != self.company:
			frappe.throw(_("Bank Account must be a Bank-type, non-group account of {0}.").format(self.company))
		allowed = {r.bank_account for r in self.fund_doc.bank_accounts}
		if allowed and self.bank_account not in allowed:
			frappe.throw(_("Fund {0} may only use these banks: {1}.").format(self.fund, ", ".join(sorted(allowed))))

	def validate_withdrawal(self):
		self.validate_bank()
		if not (self.reference_no and self.reference_date):
			frappe.throw(_("Enter the cheque or withdrawal reference and its date."))
		after = fund_balance(self.cash_account) + flt(self.amount)
		if after > flt(self.fund_doc.imprest_limit):
			frappe.throw(_("This would bring the fund to {0}, above its imprest limit of {1}. The most you can withdraw now is {2}.").format(
				*(frappe.format_value(v, {"fieldtype": "Currency"}) for v in (
					after, self.fund_doc.imprest_limit, max(flt(self.fund_doc.imprest_limit) - fund_balance(self.cash_account), 0)))),
				title=_("Above Imprest Limit"))

	def validate_deposit(self):
		self.validate_bank()
		if not (self.reference_no and self.slip):
			frappe.throw(_("Enter the deposit slip number and attach a copy of the slip."))

	def validate_transfer(self):
		if self.to_fund == self.fund:
			frappe.throw(_("Choose a different fund to transfer to."))
		to = frappe.get_cached_doc("Petty Cash Fund", self.to_fund)
		check_active(self.to_fund, to.status)
		if to.company != self.company:
			frappe.throw(_("Both funds must belong to the same company."))
		if fund_balance(to.cash_account) + flt(self.amount) > flt(to.imprest_limit):
			frappe.throw(_("This would take fund {0} above its imprest limit.").format(self.to_fund))
		check_not_counted(self.to_fund, self.posting_date)
		# An acknowledgement is for one amount to one fund: changing either asks for it again.
		if self.acknowledged_by and not self.is_new() and (
			self.has_value_changed("amount") or self.has_value_changed("to_fund") or self.has_value_changed("fund")
		):
			self.acknowledged_by = self.acknowledged_on = None

	# ------------------------------------------------------------------ submit

	def before_submit(self):
		lock_fund(self.fund)
		self.check_self_approval()
		self.check_approval_band()
		if self.entry_type == "Cash Transfer" and not self.acknowledged_by:
			frappe.throw(_("The custodian of {0} must acknowledge this transfer before it can be approved.").format(
				self.to_fund), title=_("Not Acknowledged"))
		if self.entry_type in PAYS_OUT:
			available = spendable_balance(self.cash_account, self.posting_date)
			if flt(self.amount) > available:
				frappe.throw(_("Fund {0} has only {1} available. This entry needs {2}.").format(
					self.fund, *(frappe.format_value(v, {"fieldtype": "Currency"}) for v in (available, self.amount))),
					title=_("Not Enough Cash"))

	def check_self_approval(self):
		"""The custodian may submit (approve) entries of his own fund only up to the fund's limit."""
		if frappe.session.user == "Administrator":
			return
		custodian_user = frappe.db.get_value("Employee", self.fund_doc.custodian, "user_id")
		if custodian_user and custodian_user == frappe.session.user and flt(self.amount) > flt(self.fund_doc.self_approval_limit):
			frappe.throw(_("You are the custodian of {0}, so someone else must approve this entry.").format(self.fund),
				title=_("Approval Needed"))

	def check_approval_band(self):
		"""Where the fund sets approval bands, the approver must hold the role of the entry's band."""
		bands = sorted(self.fund_doc.approval_bands, key=lambda b: flt(b.upto_amount) or float("inf"))
		if not bands or frappe.session.user == "Administrator":
			return
		band = next((b for b in bands if not flt(b.upto_amount) or flt(self.amount) <= flt(b.upto_amount)), bands[-1])
		if band.approver_role not in frappe.get_roles():
			frappe.throw(_("An entry of {0} on fund {1} must be approved by a user with the role {2}.").format(
				frappe.format_value(self.amount, {"fieldtype": "Currency"}), self.fund, frappe.bold(band.approver_role)),
				title=_("Approval Needed"))

	def on_submit(self):
		je = frappe.new_doc("Journal Entry")
		je.update({
			"voucher_type": "Cash Entry" if self.entry_type == "Expense Voucher" else "Contra Entry",
			"company": self.company,
			"posting_date": self.posting_date,
			"petty_cash_entry": self.name,
			"user_remark": self.remarks or _("{0} {1} ({2})").format(self.entry_type, self.name, self.fund),
		})
		if self.reference_no:
			je.cheque_no, je.cheque_date = self.reference_no, self.reference_date or self.posting_date
		for row in self.gl_rows():
			je.append("accounts", row)
		je.flags.from_petty_cash = True
		je.flags.ignore_permissions = True
		je.insert()
		je.submit()
		self.db_set("journal_entry", je.name)

	def gl_rows(self):
		cash, amt = self.cash_account, flt(self.amount)
		cc = self.fund_doc.default_cost_center
		if self.entry_type == "Expense Voucher":
			rows = []
			for line in self.lines:
				rows.append({"account": line.expense_account, "debit_in_account_currency": flt(line.amount),
					"cost_center": line.cost_center, "project": line.project,
					"user_remark": " / ".join(filter(None, [line.description, line.supplier_name, line.invoice_no]))})
				if flt(line.vat_amount):
					rows.append({"account": self.fund_doc.vat_account, "debit_in_account_currency": flt(line.vat_amount),
						"cost_center": line.cost_center})
			rows.append({"account": cash, "credit_in_account_currency": amt, "cost_center": cc})
			return rows
		if self.entry_type == "Cash Withdrawal":
			return [{"account": cash, "debit_in_account_currency": amt, "cost_center": cc},
				{"account": self.bank_account, "credit_in_account_currency": amt, "cost_center": cc}]
		if self.entry_type == "Bank Deposit":
			return [{"account": self.bank_account, "debit_in_account_currency": amt, "cost_center": cc},
				{"account": cash, "credit_in_account_currency": amt, "cost_center": cc}]
		to_cash = frappe.db.get_value("Petty Cash Fund", self.to_fund, "cash_account")
		return [{"account": to_cash, "debit_in_account_currency": amt, "cost_center": cc},
			{"account": cash, "credit_in_account_currency": amt, "cost_center": cc}]

	def before_cancel(self):
		"""Cancelling cash that came into a fund takes it back out: the fund must still have it."""
		check_not_counted(self.fund, self.posting_date)
		if self.entry_type == "Cash Transfer":
			check_not_counted(self.to_fund, self.posting_date)
		receiving = {"Cash Withdrawal": self.fund, "Cash Transfer": self.to_fund}.get(self.entry_type)
		if receiving:
			account = frappe.db.get_value("Petty Cash Fund", receiving, "cash_account")
			if flt(self.amount) > fund_balance(account):
				frappe.throw(_("Fund {0} no longer holds {1}, so this entry cannot be cancelled.").format(
					receiving, frappe.format_value(self.amount, {"fieldtype": "Currency"})))

	def on_cancel(self):
		if self.journal_entry and frappe.db.get_value("Journal Entry", self.journal_entry, "docstatus") == 1:
			je = frappe.get_doc("Journal Entry", self.journal_entry)
			je.flags.from_petty_cash = True
			je.flags.ignore_permissions = True
			je.cancel()


@frappe.whitelist()
def acknowledge(entry):
	"""The custodian of the receiving fund confirms he has the cash of a transfer (still a draft)."""
	doc = frappe.get_doc("Petty Cash Entry", entry)
	doc.check_permission("read")
	if doc.docstatus != 0 or doc.entry_type != "Cash Transfer":
		frappe.throw(_("Only a Cash Transfer that is not yet approved can be acknowledged."))
	receiver = custodian_user(doc.to_fund)
	me = frappe.session.user
	# A custodian with no login cannot click anything: an Accounts Manager then confirms for him.
	allowed = (me == receiver) if receiver else ("Accounts Manager" in frappe.get_roles(me))
	if not allowed:
		frappe.throw(_("Only the custodian of {0} can acknowledge this transfer.").format(doc.to_fund),
			title=_("Not Allowed"))
	doc.db_set({"acknowledged_by": me, "acknowledged_on": now_datetime()})
	return me

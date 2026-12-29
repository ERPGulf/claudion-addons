# Copyright (c) 2026, ERPGulf and contributors
# For license information, please see license.txt

"""Petty Cash Fund: one custodian, one cash account, one float.

The fund holds the rules (limits, allowed banks and expense accounts). Its balance is the
ledger balance of its cash account; the fund itself stores no amounts.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from claudion_addons.petty_cash.utils import fund_balance


class PettyCashFund(Document):
	def onload(self):
		if not self.is_new():
			self.set_onload("balance", fund_balance(self.cash_account))

	def validate(self):
		self.validate_custodian()
		self.validate_cash_account()
		self.validate_accounts()
		self.validate_limits()
		self.validate_closing()

	def validate_custodian(self):
		emp = frappe.db.get_value("Employee", self.custodian, ["status", "company"], as_dict=True)
		if not emp or emp.status != "Active":
			frappe.throw(_("Custodian {0} is not an Active employee.").format(self.custodian))
		if emp.company != self.company:
			frappe.throw(_("Custodian {0} belongs to company {1}, not {2}.").format(self.custodian, emp.company, self.company))

	def validate_cash_account(self):
		acc = _account(self.cash_account)
		if acc.account_type != "Cash" or acc.is_group or acc.company != self.company:
			frappe.throw(_("Cash Account must be a Cash-type, non-group account of company {0}.").format(self.company))
		other = frappe.db.get_value("Petty Cash Fund", {"cash_account": self.cash_account, "name": ["!=", self.name]})
		if other:
			frappe.throw(_("Cash account {0} already belongs to fund {1}. Each fund needs its own cash account.").format(
				self.cash_account, other))
		if self.vat_account:
			vat = _account(self.vat_account)
			if vat.is_group or vat.company != self.company or vat.account_type != "Tax":
				frappe.throw(_("Input VAT Account must be a Tax-type, non-group account of company {0}.").format(self.company))

	def validate_accounts(self):
		defaults = 0
		for row in self.bank_accounts:
			acc = _account(row.bank_account)
			if acc.account_type != "Bank" or acc.is_group or acc.company != self.company:
				frappe.throw(_("Bank Accounts row {0}: {1} is not a Bank-type, non-group account of {2}.").format(
					row.idx, row.bank_account, self.company))
			defaults += row.is_default
		if defaults > 1:
			frappe.throw(_("Only one bank account can be the default."))
		for row in self.expense_accounts:
			acc = _account(row.account)
			if acc.root_type != "Expense" or acc.is_group or acc.company != self.company:
				frappe.throw(_("Expense Accounts row {0}: {1} is not a non-group Expense account of {2}.").format(
					row.idx, row.account, self.company))
		if self.default_cost_center and frappe.db.get_value("Cost Center", self.default_cost_center, "company") != self.company:
			frappe.throw(_("Default Cost Center belongs to another company."))

	def validate_limits(self):
		if flt(self.imprest_limit) <= 0:
			frappe.throw(_("Imprest Limit must be greater than zero."))
		for field in ("voucher_limit", "self_approval_limit", "receipt_required_above"):
			if flt(self.get(field)) < 0:
				frappe.throw(_("{0} cannot be negative.").format(self.meta.get_label(field)))

	def validate_closing(self):
		if self.status == "Closed" and not self.is_new():
			balance = fund_balance(self.cash_account)
			if flt(balance):
				frappe.throw(_("The fund still holds {0}. Deposit it back to the bank before closing the fund.").format(
					frappe.format_value(balance, {"fieldtype": "Currency"})))


def _account(name):
	return frappe.get_cached_value("Account", name, ["account_type", "root_type", "is_group", "company"], as_dict=True) or frappe._dict()

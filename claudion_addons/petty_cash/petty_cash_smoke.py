"""Phase-1 smoke test for Petty Cash, on a TEST site only. Creates its own test records
(one cash account, one fund, entries) and reports each check. Not for committing.

    bench --site <site> execute claudion_addons.petty_cash.petty_cash_smoke.run
"""

import frappe
from frappe.model.workflow import apply_workflow
from frappe.utils import flt

from claudion_addons.petty_cash.utils import fund_balance

FUND = "Smoke Test Fund"
results = []


def ok(name, passed, info=""):
	results.append((name, passed, info))
	print(("PASS  " if passed else "FAIL  ") + name + (f"  ({info})" if info else ""))


def refused(name, fn, expect=""):
	try:
		fn()
	except Exception as e:
		frappe.db.rollback(save_point="smoke")
		msg = frappe.utils.strip_html(str(e))[:140]
		ok(name, (expect.lower() in msg.lower()) if expect else True, "refused: " + msg)
		return
	frappe.db.rollback(save_point="smoke")
	ok(name, False, "was NOT refused")


def first(doctype, filters, field="name"):
	return frappe.db.get_value(doctype, filters, field)


def approve(doc):
	apply_workflow(doc, "Submit for Approval")
	doc.reload()
	return apply_workflow(doc, "Approve")


def run():
	frappe.set_user("Administrator")
	company = frappe.defaults.get_global_default("company") or frappe.get_all("Company", pluck="name")[0]
	abbr = frappe.get_cached_value("Company", company, "abbr")
	group = first("Account", {"company": company, "account_type": "Cash", "is_group": 1}) \
		or first("Account", {"company": company, "account_name": ["like", "%Cash In Hand%"], "is_group": 1})
	bank = first("Account", {"company": company, "account_type": "Bank", "is_group": 0})
	expense = first("Account", {"company": company, "root_type": "Expense", "is_group": 0, "account_type": ["in", ["", "Expense Account", None]]})
	vat = first("Account", {"company": company, "account_type": "Tax", "is_group": 0})
	cc = first("Cost Center", {"company": company, "is_group": 0})
	emp = first("Employee", {"company": company, "status": "Active"})
	print(f"company={company} group={group} bank={bank} expense={expense} vat={vat} cc={cc} custodian={emp}")
	if not all([group, bank, expense, cc, emp]):
		print("Missing master data above; stopping.")
		return

	cash = f"Petty Cash - Smoke - {abbr}"
	if not frappe.db.exists("Account", cash):
		frappe.get_doc({"doctype": "Account", "account_name": "Petty Cash - Smoke", "parent_account": group,
			"company": company, "account_type": "Cash", "is_group": 0}).insert()
	if not frappe.db.exists("Petty Cash Fund", FUND):
		frappe.get_doc({"doctype": "Petty Cash Fund", "fund_name": FUND, "company": company, "custodian": emp,
			"cash_account": cash, "imprest_limit": 5000, "voucher_limit": 1000, "receipt_required_above": 50,
			"default_cost_center": cc, "vat_account": vat,
			"bank_accounts": [{"bank_account": bank, "is_default": 1}]}).insert()
	ok("fund created", True, f"{FUND}, balance {fund_balance(cash)}")
	frappe.db.commit()

	# 1. fund it up to the float
	room = 5000 - fund_balance(cash)
	if room > 0:
		w = frappe.get_doc({"doctype": "Petty Cash Entry", "entry_type": "Cash Withdrawal", "fund": FUND,
			"bank_account": bank, "amount": room}).insert()
		w = approve(w)
		ok("withdrawal posted", w.docstatus == 1 and bool(w.journal_entry), f"{w.name} -> {w.journal_entry}")
	ok("balance = float", flt(fund_balance(cash)) == 5000, f"balance {fund_balance(cash)}")
	frappe.db.commit()

	# 2. expense voucher 400 + VAT 60
	before = fund_balance(cash)
	e = frappe.get_doc({"doctype": "Petty Cash Entry", "entry_type": "Expense Voucher", "fund": FUND, "lines": [{
		"expense_account": expense, "cost_center": cc, "amount": 400, "vat_amount": 60 if vat else 0,
		"supplier_name": "Smoke Supplier", "invoice_no": frappe.generate_hash(length=6),
		"supplier_vat_no": "300000000000003", "receipt": "/files/smoke.pdf", "description": "smoke test"}]}).insert()
	e = approve(e)
	ok("expense posted", e.docstatus == 1 and bool(e.journal_entry), f"{e.name} -> {e.journal_entry}, amount {e.amount}")
	ok("balance reduced", flt(before - fund_balance(cash)) == flt(e.amount), f"{before} -> {fund_balance(cash)}")
	frappe.db.commit()

	frappe.db.savepoint("smoke")
	# 3. guards
	refused("withdrawal above imprest limit", lambda: frappe.get_doc({"doctype": "Petty Cash Entry",
		"entry_type": "Cash Withdrawal", "fund": FUND, "bank_account": bank, "amount": 1000}).insert(), "imprest")
	refused("voucher above voucher limit", lambda: frappe.get_doc({"doctype": "Petty Cash Entry",
		"entry_type": "Expense Voucher", "fund": FUND, "lines": [{"expense_account": expense, "cost_center": cc,
		"amount": 1200, "receipt": "/files/smoke.pdf"}]}).insert(), "limit")
	refused("receipt required", lambda: frappe.get_doc({"doctype": "Petty Cash Entry",
		"entry_type": "Expense Voucher", "fund": FUND, "lines": [{"expense_account": expense, "cost_center": cc,
		"amount": 100}]}).insert(), "receipt")
	refused("manual JE on fund account", lambda: frappe.get_doc({"doctype": "Journal Entry", "company": company,
		"posting_date": frappe.utils.today(), "accounts": [
			{"account": cash, "debit_in_account_currency": 10, "cost_center": cc},
			{"account": bank, "credit_in_account_currency": 10, "cost_center": cc}]}).insert(), "petty cash")
	refused("cancel entry's JE directly", lambda: frappe.get_doc("Journal Entry", e.journal_entry).cancel(), "cancel")
	refused("future posting date", lambda: frappe.get_doc({"doctype": "Petty Cash Entry",
		"entry_type": "Bank Deposit", "fund": FUND, "bank_account": bank, "amount": 10,
		"posting_date": frappe.utils.add_days(frappe.utils.today(), 3)}).insert(), "future")

	# 4. deposit more than the fund holds -> refused at approval
	d = frappe.get_doc({"doctype": "Petty Cash Entry", "entry_type": "Bank Deposit", "fund": FUND,
		"bank_account": bank, "amount": fund_balance(cash) + 100}).insert()
	frappe.db.savepoint("smoke")
	refused("deposit more than held", lambda: approve(d), "available")
	frappe.db.rollback()

	print("\n%d of %d checks passed" % (sum(1 for r in results if r[1]), len(results)))

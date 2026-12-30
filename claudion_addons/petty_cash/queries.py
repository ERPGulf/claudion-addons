"""Petty Cash: pickers that show only what a fund may use (the server checks again on save)."""

import frappe


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def fund_bank_accounts(doctype, txt, searchfield, start, page_len, filters):
	"""The fund's allowed banks; when the fund lists none, every Bank account of its company."""
	fund = frappe.get_cached_doc("Petty Cash Fund", filters.get("fund"))
	allowed = [r.bank_account for r in fund.bank_accounts]
	conditions = {"company": fund.company, "account_type": "Bank", "is_group": 0}
	if allowed:
		conditions["name"] = ["in", allowed]
	return frappe.get_all("Account", filters=conditions, or_filters={"name": ["like", f"%{txt}%"], "account_name": ["like", f"%{txt}%"]},
		fields=["name", "account_name"], start=start, page_length=page_len, as_list=True)


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def fund_expense_accounts(doctype, txt, searchfield, start, page_len, filters):
	"""The fund's allowed expense accounts; when it lists none, every Expense account of its company."""
	fund = frappe.get_cached_doc("Petty Cash Fund", filters.get("fund"))
	allowed = [r.account for r in fund.expense_accounts]
	conditions = {"company": fund.company, "root_type": "Expense", "is_group": 0}
	if allowed:
		conditions["name"] = ["in", allowed]
	return frappe.get_all("Account", filters=conditions, or_filters={"name": ["like", f"%{txt}%"], "account_name": ["like", f"%{txt}%"]},
		fields=["name", "account_name"], start=start, page_length=page_len, as_list=True)


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def employees(doctype, txt, searchfield, start, page_len, filters):
	"""Active employees of a company, for the Custodian and Witness pickers.

	Accounts users and custodians often have no permission on Employee, so the standard picker
	shows them nothing. This lists number and name only, to users who may open petty cash.
	"""
	if not frappe.has_permission("Petty Cash Fund", "read"):
		return []
	conditions = {"company": filters.get("company"), "status": "Active"}
	if filters.get("exclude"):
		conditions["name"] = ["!=", filters.get("exclude")]
	return frappe.get_all("Employee", filters=conditions, or_filters={"name": ["like", f"%{txt}%"], "employee_name": ["like", f"%{txt}%"]},
		fields=["name", "employee_name"], order_by="employee_name", start=start, page_length=page_len, as_list=True)


@frappe.whitelist()
def employee_name(employee: str):
	"""Name of an employee, to show beside the Custodian or Witness as soon as one is picked."""
	if not frappe.has_permission("Petty Cash Fund", "read"):
		return None
	return frappe.db.get_value("Employee", employee, "employee_name")

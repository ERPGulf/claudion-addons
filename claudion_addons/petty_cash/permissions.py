"""Petty Cash: a custodian sees and uses only his own funds (wired in hooks.py).

This applies to a user who holds the Petty Cash Custodian role and none of the accounting
roles. Accounts users, managers, auditors and system managers are not restricted here;
their access is whatever the site's Role Permission Manager gives them.
"""

import frappe

from claudion_addons.petty_cash.setup import CUSTODIAN_ROLE

UNRESTRICTED_ROLES = {"System Manager", "Accounts Manager", "Accounts User", "Auditor"}


def is_restricted(user=None):
	roles = set(frappe.get_roles(user or frappe.session.user))
	return CUSTODIAN_ROLE in roles and not (roles & UNRESTRICTED_ROLES)


def own_funds(user=None):
	employees = frappe.get_all("Employee", filters={"user_id": user or frappe.session.user}, pluck="name")
	if not employees:
		return []
	return frappe.get_all("Petty Cash Fund", filters={"custodian": ["in", employees]}, pluck="name")


def _in(funds):
	return "(" + ", ".join(frappe.db.escape(f) for f in funds) + ")"


def fund_query(user=None):
	if not is_restricted(user):
		return ""
	funds = own_funds(user)
	return f"`tabPetty Cash Fund`.name in {_in(funds)}" if funds else "1=0"


def entry_query(user=None):
	"""Own fund's entries, and transfers coming into it (which its custodian acknowledges)."""
	if not is_restricted(user):
		return ""
	funds = own_funds(user)
	if not funds:
		return "1=0"
	return f"(`tabPetty Cash Entry`.fund in {_in(funds)} or `tabPetty Cash Entry`.to_fund in {_in(funds)})"


def count_query(user=None):
	if not is_restricted(user):
		return ""
	funds = own_funds(user)
	return f"`tabPetty Cash Count`.fund in {_in(funds)}" if funds else "1=0"


def has_permission(doc, ptype=None, user=None):
	"""Deny a restricted custodian anything outside his own funds.

	On Frappe 16 this hook can only deny: returning True leaves the decision to the site's
	role permissions, and anything false is a refusal.
	"""
	if not is_restricted(user):
		return True
	funds = own_funds(user)
	if doc.doctype == "Petty Cash Fund":
		mine = doc.name in funds
	elif doc.doctype == "Petty Cash Entry":
		mine = (not doc.fund) or doc.fund in funds or (doc.to_fund in funds and ptype in ("read", "print", "email"))
	else:
		mine = (not doc.fund) or doc.fund in funds
	return bool(mine)

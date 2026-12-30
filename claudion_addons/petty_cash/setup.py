"""Set-up for Petty Cash.

Created on a site:

* a read-only link on Journal Entry back to its Petty Cash Entry (checked on every migrate);
* the role "Petty Cash Custodian" (checked on every migrate);
* a default approval workflow on Petty Cash Entry, created ONCE and never touched again.
  Approval levels, roles and amount bands differ from client to client, so from then on
  the workflow belongs to the site: edit it there. It is deliberately not a fixture.
"""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

DOCTYPE = "Petty Cash Entry"
WORKFLOW_NAME = "Petty Cash Entry Approval"
CUSTODIAN_ROLE = "Petty Cash Custodian"
BACKDATING_ROLE = "Petty Cash Backdating"

CUSTOM_FIELDS = {
	"Journal Entry": [
		{
			"fieldname": "petty_cash_entry",
			"fieldtype": "Link",
			"label": "Petty Cash Entry",
			"options": DOCTYPE,
			"read_only": 1,
			"no_copy": 1,
			"print_hide": 1,
			"insert_after": "voucher_type",
		},
		{
			"fieldname": "petty_cash_count",
			"fieldtype": "Link",
			"label": "Petty Cash Count",
			"options": "Petty Cash Count",
			"read_only": 1,
			"no_copy": 1,
			"print_hide": 1,
			"insert_after": "petty_cash_entry",
		},
	],
}


def after_install():
	setup()
	create_default_workflow()


def setup():
	"""Fields and roles. Safe to run any number of times."""
	for role in (CUSTODIAN_ROLE, BACKDATING_ROLE):
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 1}).insert(ignore_permissions=True)
	# The link to a count can only be made once the migrate has created that document.
	fields = [f for f in CUSTOM_FIELDS["Journal Entry"] if frappe.db.exists("DocType", f["options"])]
	create_custom_fields({"Journal Entry": fields}, update=True)


def give_custodian_read_access():
	"""Let the custodian role pick accounts, cost centres and projects on its entries.

	A user who holds only the custodian role cannot otherwise choose an expense account or
	open a form that shows one. This adds a read-only permission for that role, and is done
	only on a site that actually has a Petty Cash Fund (see PettyCashFund.after_insert), so
	sites not using petty cash keep their permissions exactly as they are.
	"""
	from frappe.core.doctype.doctype.doctype import validate_permissions_for_doctype
	from frappe.permissions import setup_custom_perms

	for doctype in ("Account", "Cost Center", "Project"):
		if frappe.db.exists("Custom DocPerm", {"parent": doctype, "role": CUSTODIAN_ROLE}) or frappe.db.exists(
			"DocPerm", {"parent": doctype, "role": CUSTODIAN_ROLE}
		):
			continue
		# written directly, not with add_permission: the first fund is usually created by an
		# Accounts Manager, who may not edit permission rules himself
		setup_custom_perms(doctype)
		frappe.get_doc({
			"doctype": "Custom DocPerm", "parent": doctype, "parenttype": "DocType", "parentfield": "permissions",
			"role": CUSTODIAN_ROLE, "permlevel": 0, "read": 1, "select": 1,
		}).insert(ignore_permissions=True)
		validate_permissions_for_doctype(doctype)


def create_default_workflow():
	"""Custodian prepares, Accounts User checks, Accounts Manager approves. Created once only."""
	if frappe.db.exists("Workflow", {"document_type": DOCTYPE}):
		return

	states = [
		# state, docstatus, role that may edit in this state, style
		("Draft", 0, CUSTODIAN_ROLE, ""),
		("Draft", 0, "Accounts User", ""),
		("Pending Approval", 0, "Accounts Manager", "Warning"),
		("Approved", 1, "Accounts Manager", "Success"),
		("Rejected", 0, CUSTODIAN_ROLE, "Danger"),
		("Rejected", 0, "Accounts User", "Danger"),
		("Cancelled", 2, "Accounts Manager", "Inverse"),
	]
	transitions = [
		# from, action, to, role
		("Draft", "Submit for Approval", "Pending Approval", CUSTODIAN_ROLE),
		("Draft", "Submit for Approval", "Pending Approval", "Accounts User"),
		("Pending Approval", "Approve", "Approved", "Accounts Manager"),
		("Pending Approval", "Reject", "Rejected", "Accounts Manager"),
		("Rejected", "Revise", "Draft", CUSTODIAN_ROLE),
		("Rejected", "Revise", "Draft", "Accounts User"),
		("Approved", "Cancel", "Cancelled", "Accounts Manager"),
	]

	for state, _docstatus, _role, style in states:
		if not frappe.db.exists("Workflow State", state):
			frappe.get_doc({"doctype": "Workflow State", "workflow_state_name": state, "style": style}).insert(ignore_permissions=True)
	for action in {t[1] for t in transitions}:
		if not frappe.db.exists("Workflow Action Master", action):
			frappe.get_doc({"doctype": "Workflow Action Master", "workflow_action_name": action}).insert(ignore_permissions=True)

	frappe.get_doc({
		"doctype": "Workflow",
		"workflow_name": WORKFLOW_NAME,
		"document_type": DOCTYPE,
		"is_active": 1,
		"send_email_alert": 0,
		"workflow_state_field": "workflow_state",
		"states": [{"state": s, "doc_status": str(d), "allow_edit": r} for s, d, r, _st in states],
		"transitions": [
			# Whoever raised an entry may send it for approval and revise it, but may not
			# approve it himself.
			{"state": a, "action": b, "next_state": c, "allowed": r, "allow_self_approval": 0 if b == "Approve" else 1}
			for a, b, c, r in transitions
		],
	}).insert(ignore_permissions=True)

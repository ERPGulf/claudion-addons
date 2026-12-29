import frappe

from claudion_addons.petty_cash.setup import CUSTODIAN_ROLE


def execute():
	"""Before the documents are synced: their permissions name this role, so it must exist."""
	create_role()


def create_role():
	if not frappe.db.exists("Role", CUSTODIAN_ROLE):
		frappe.get_doc({"doctype": "Role", "role_name": CUSTODIAN_ROLE, "desk_access": 1}).insert(ignore_permissions=True)

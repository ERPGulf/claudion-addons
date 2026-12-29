import os

import frappe
from frappe.modules.import_file import import_file_by_path

from claudion_addons.petty_cash.setup import create_default_workflow, setup

APP = "claudion_addons"
MODULE = "Petty Cash"
MODULE_KEY = "petty_cash"
MODULE_MAP_CACHE_KEYS = ("app_modules", "installed_app_modules", "module_app", "module_installed_app")

# Child tables first, then the documents that use them.
DOCTYPES = (
	"petty_cash_fund_bank",
	"petty_cash_fund_account",
	"petty_cash_entry_line",
	"petty_cash_fund",
	"petty_cash_entry",
)


def execute():
	"""Sites that already had the app: give them the Petty Cash documents, role, field and
	starting workflow once. Registers the module itself, for the same reason as the Supplier
	Payment Request patch (the migrate may still hold the module list from before the update)."""
	register_module()
	setup()  # the role must exist before the documents' permissions are loaded

	folder = os.path.join(frappe.get_app_path(APP), MODULE_KEY, "doctype")
	for doctype in DOCTYPES:
		import_file_by_path(os.path.join(folder, doctype, f"{doctype}.json"), force=True)
	frappe.clear_cache(doctype="Petty Cash Entry")

	create_default_workflow()


def register_module():
	if not frappe.db.exists("Module Def", MODULE):
		frappe.get_doc({"doctype": "Module Def", "module_name": MODULE, "app_name": APP}).insert(ignore_permissions=True)

	frappe.cache.delete_value(MODULE_MAP_CACHE_KEYS)
	client_cache = getattr(frappe, "client_cache", None)
	if client_cache:
		for key in MODULE_MAP_CACHE_KEYS:
			client_cache.delete_value(key)

	if frappe.local.module_app is None:
		frappe.local.module_app = {}
	if frappe.local.app_modules is None:
		frappe.local.app_modules = {}
	frappe.local.module_app[MODULE_KEY] = APP
	modules = frappe.local.app_modules.setdefault(APP, [])
	if MODULE_KEY not in modules:
		modules.append(MODULE_KEY)

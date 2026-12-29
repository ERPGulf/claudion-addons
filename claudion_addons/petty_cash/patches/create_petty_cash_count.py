import glob
import json
import os

import frappe
from frappe.modules.import_file import import_file_by_path

from claudion_addons.petty_cash.patches.create_petty_cash import register_module
from claudion_addons.petty_cash.setup import give_custodian_read_access, setup

APP = "claudion_addons"


def execute():
	"""Cash Count, Settings, approval bands, reports and print formats, for sites that already
	had the app.

	Loads every Petty Cash document straight from its file, child tables first, for the same
	reason as create_petty_cash: on some servers the migrate works from the module list it
	had before the update and skips what a new module adds.
	"""
	register_module()
	setup()

	folder = os.path.join(frappe.get_app_path(APP), "petty_cash")
	doctypes = sorted(glob.glob(os.path.join(folder, "doctype", "*", "*.json")), key=lambda p: (not _is_child(p), p))
	others = sorted(glob.glob(os.path.join(folder, "report", "*", "*.json"))) + sorted(
		glob.glob(os.path.join(folder, "print_format", "*", "*.json"))
	)
	for path in doctypes + others:
		import_file_by_path(path, force=True)

	frappe.clear_cache()
	setup()  # now that Petty Cash Count exists, its link on Journal Entry can be made

	# Funds created before this version: see give_custodian_read_access.
	if frappe.db.count("Petty Cash Fund"):
		give_custodian_read_access()


def _is_child(path):
	with open(path) as f:
		return bool(json.load(f).get("istable"))

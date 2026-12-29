# Copyright (c) 2026, ERPGulf and contributors
# For license information, please see license.txt

"""For internal audit: entries and counts that were cancelled, and entries posted with a date
earlier than the day they were approved."""

import frappe
from frappe import _
from frappe.utils import date_diff, getdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	period = ["between", [filters.from_date, filters.to_date]]
	extra = {key: filters[key] for key in ("company", "fund") if filters.get(key)}
	data = []

	for e in frappe.get_all("Petty Cash Entry", filters={"docstatus": 2, "posting_date": period, **extra},
		fields=["name", "posting_date", "fund", "entry_type", "amount", "modified_by", "modified"]):
		data.append({"document_type": "Petty Cash Entry", "document": e.name, "posting_date": e.posting_date, "fund": e.fund,
			"event": _("Cancelled"), "detail": e.entry_type, "amount": e.amount, "user": e.modified_by, "at": e.modified})

	for c in frappe.get_all("Petty Cash Count", filters={"docstatus": 2, "count_date": period, **extra},
		fields=["name", "count_date", "fund", "difference", "modified_by", "modified"]):
		data.append({"document_type": "Petty Cash Count", "document": c.name, "posting_date": c.count_date, "fund": c.fund,
			"event": _("Cancelled"), "detail": _("Cash count"), "amount": c.difference, "user": c.modified_by, "at": c.modified})

	for e in frappe.get_all("Petty Cash Entry", filters={"docstatus": 1, "posting_date": period, **extra},
		fields=["name", "posting_date", "fund", "entry_type", "amount", "modified_by", "modified"]):
		days = date_diff(getdate(e.modified), e.posting_date)
		if days > 0:
			data.append({"document_type": "Petty Cash Entry", "document": e.name, "posting_date": e.posting_date, "fund": e.fund,
				"event": _("Backdated {0} days").format(days), "detail": e.entry_type, "amount": e.amount,
				"user": e.modified_by, "at": e.modified})

	data.sort(key=lambda row: row["at"], reverse=True)
	return [
		{"fieldname": "at", "label": _("When"), "fieldtype": "Datetime", "width": 170},
		{"fieldname": "event", "label": _("Event"), "fieldtype": "Data", "width": 150},
		{"fieldname": "document_type", "label": _("Document Type"), "fieldtype": "Data", "width": 140},
		{"fieldname": "document", "label": _("Document"), "fieldtype": "Dynamic Link", "options": "document_type", "width": 160},
		{"fieldname": "posting_date", "label": _("Posting Date"), "fieldtype": "Date", "width": 110},
		{"fieldname": "fund", "label": _("Fund"), "fieldtype": "Link", "options": "Petty Cash Fund", "width": 170},
		{"fieldname": "detail", "label": _("Detail"), "fieldtype": "Data", "width": 150},
		{"fieldname": "amount", "label": _("Amount"), "fieldtype": "Currency", "width": 120},
		{"fieldname": "user", "label": _("By"), "fieldtype": "Data", "width": 190},
	], data

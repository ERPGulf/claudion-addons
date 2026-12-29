"""Petty Cash: one daily email of what needs attention (scheduled in hooks.py).

Nothing is sent unless Petty Cash Settings names a role to send it to, and nothing is sent
on a day with nothing to report.
"""

import frappe
from frappe import _
from frappe.utils import add_days, date_diff, flt, today

from claudion_addons.petty_cash.utils import fund_balance, is_installed, last_count_date, settings


def attention_items():
	"""What needs attention today, as a list of (heading, [lines])."""
	conf = settings()
	low, uncounted = [], []
	for fund in frappe.get_all("Petty Cash Fund", filters={"status": "Active"}, fields=["name", "cash_account", "imprest_limit"]):
		balance = fund_balance(fund.cash_account)
		if flt(fund.imprest_limit) and balance < flt(fund.imprest_limit) * flt(conf.low_balance_percent) / 100:
			low.append(_("{0}: {1} held of {2}").format(fund.name, balance, fund.imprest_limit))
		counted = last_count_date(fund.name)
		has_moved = frappe.db.exists("GL Entry", {"account": fund.cash_account, "is_cancelled": 0})
		if has_moved and (not counted or date_diff(today(), counted) > flt(conf.count_frequency_days)):
			uncounted.append(_("{0}: last counted {1}").format(fund.name, counted or _("never")))

	transit = [
		_("{0}: {1} from {2} to {3}").format(e.name, e.amount, e.fund, e.to_fund)
		for e in frappe.get_all("Petty Cash Entry",
			filters={"entry_type": "Cash Transfer", "docstatus": 0, "acknowledged_by": ["is", "not set"]},
			fields=["name", "amount", "fund", "to_fund"])
	]
	deposits = [_("{0}: {1} to {2} on {3}").format(*row) for row in unmatched_deposits(conf.deposit_unmatched_days)]

	sections = [
		(_("Funds low on cash"), low),
		(_("Funds overdue for a cash count"), uncounted),
		(_("Transfers waiting for the receiving custodian"), transit),
		(_("Bank deposits not yet cleared in bank reconciliation"), deposits),
	]
	return [(heading, lines) for heading, lines in sections if lines]


def unmatched_deposits(older_than_days=0):
	"""Submitted Bank Deposits whose Journal Entry has no clearance date yet: (entry, amount, bank, date)."""
	return frappe.db.sql("""
		SELECT e.name, e.amount, e.bank_account, e.posting_date
		FROM `tabPetty Cash Entry` e JOIN `tabJournal Entry` j ON j.name = e.journal_entry
		WHERE e.entry_type = 'Bank Deposit' AND e.docstatus = 1 AND j.clearance_date IS NULL AND e.posting_date <= %s
		ORDER BY e.posting_date
	""", add_days(today(), -int(flt(older_than_days))))


def send_daily_alert():
	if not is_installed() or not frappe.db.table_exists("Petty Cash Count"):
		return
	role = settings().alert_role
	if not role:
		return
	items = attention_items()
	if not items:
		return
	users = frappe.get_all("Has Role", filters={"role": role, "parenttype": "User"}, pluck="parent")
	recipients = frappe.get_all("User", filters={"name": ["in", users], "enabled": 1, "user_type": "System User"}, pluck="email")
	recipients = [r for r in recipients if r and "@" in r]
	if not recipients:
		return
	html = "".join(
		"<h4>{}</h4><ul>{}</ul>".format(frappe.utils.escape_html(heading),
			"".join(f"<li>{frappe.utils.escape_html(str(line))}</li>" for line in lines))
		for heading, lines in items
	)
	try:
		frappe.sendmail(recipients=recipients, subject=_("Petty cash: items needing attention"), message=html)
	except frappe.OutgoingEmailError:
		# The site has no outgoing email account: there is nothing to send with.
		pass

// Copyright (c) 2026, ERPGulf and contributors
// Petty Cash Fund: account pickers limited to the right kind; balance and quick actions.

frappe.ui.form.on("Petty Cash Fund", {
	setup(frm) {
		const of_company = (extra) => () => ({ filters: { company: frm.doc.company, is_group: 0, ...extra } });
		frm.set_query("cash_account", of_company({ account_type: "Cash" }));
		frm.set_query("vat_account", of_company({ account_type: "Tax" }));
		frm.set_query("over_short_account", of_company({}));
		frm.set_query("default_cost_center", of_company({}));
		frm.set_query("bank_account", "bank_accounts", of_company({ account_type: "Bank" }));
		frm.set_query("account", "expense_accounts", of_company({ root_type: "Expense" }));
		frm.set_query("custodian", () => ({
			query: "claudion_addons.petty_cash.queries.employees",
			filters: { company: frm.doc.company },
		}));
	},

	custodian(frm) {
		if (!frm.doc.custodian) return frm.set_value("custodian_name", "");
		frappe.call("claudion_addons.petty_cash.queries.employee_name", { employee: frm.doc.custodian })
			.then((r) => frm.set_value("custodian_name", r.message || ""));
	},

	refresh(frm) {
		if (frm.is_new()) return;
		const balance = (frm.doc.__onload || {}).balance || 0;
		const room = Math.max(flt(frm.doc.imprest_limit) - balance, 0);
		const counted = (frm.doc.__onload || {}).last_count_date;
		frm.dashboard.set_headline(
			__("Cash held: {0} of {1}. Top-up needed to restore the float: {2}.", [
				format_currency(balance), format_currency(frm.doc.imprest_limit), format_currency(room),
			]) + " " + (counted ? __("Last counted: {0}.", [frappe.datetime.str_to_user(counted)]) : __("Never counted."))
		);
		if (frm.doc.status !== "Closed") {
			frm.add_custom_button(__("Cash Count"), () => frappe.new_doc("Petty Cash Count", { fund: frm.doc.name }));
		}
		if (frm.doc.status !== "Active") return;
		for (const type of ["Expense Voucher", "Cash Withdrawal", "Bank Deposit", "Cash Transfer"]) {
			frm.add_custom_button(__(type), () => {
				frappe.new_doc("Petty Cash Entry", {
					fund: frm.doc.name,
					entry_type: type,
					amount: type === "Cash Withdrawal" ? room : undefined,
				});
			}, __("New Entry"));
		}
		frm.add_custom_button(__("Cash Book"), () => {
			frappe.set_route("query-report", "General Ledger", {
				company: frm.doc.company, account: [frm.doc.cash_account],
				from_date: frappe.datetime.add_months(frappe.datetime.get_today(), -1),
				to_date: frappe.datetime.get_today(),
			});
		});
	},
});

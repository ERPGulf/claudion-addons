// Copyright (c) 2026, ERPGulf and contributors
// Petty Cash Entry: pickers show only what the fund may use; the server checks again on save.

frappe.ui.form.on("Petty Cash Entry", {
	setup(frm) {
		frm.set_query("fund", () => ({ filters: { status: "Active" } }));
		frm.set_query("to_fund", () => ({
			filters: { status: "Active", company: frm.doc.company, name: ["!=", frm.doc.fund] },
		}));
		frm.set_query("bank_account", () => ({
			query: "claudion_addons.petty_cash.queries.fund_bank_accounts",
			filters: { fund: frm.doc.fund },
		}));
		frm.set_query("expense_account", "lines", () => ({
			query: "claudion_addons.petty_cash.queries.fund_expense_accounts",
			filters: { fund: frm.doc.fund },
		}));
		frm.set_query("cost_center", "lines", () => ({ filters: { company: frm.doc.company, is_group: 0 } }));
		frm.set_query("project", "lines", () => ({ filters: { company: frm.doc.company } }));
	},

	refresh(frm) {
		// The receiving custodian confirms he has the cash, before a transfer can be approved.
		// Whether this user may do so is decided on the server.
		if (frm.doc.docstatus === 0 && !frm.is_new() && frm.doc.entry_type === "Cash Transfer" && !frm.doc.acknowledged_by) {
			frm.add_custom_button(__("Acknowledge Receipt"), () => {
				frappe.call({
					method: "claudion_addons.petty_cash.doctype.petty_cash_entry.petty_cash_entry.acknowledge",
					args: { entry: frm.doc.name },
					callback: () => frm.reload_doc(),
				});
			}).addClass("btn-primary");
		}
	},

	async fund(frm) {
		if (!frm.doc.fund) return;
		// default bank of the fund, for withdrawals and deposits
		const fund = await frappe.db.get_doc("Petty Cash Fund", frm.doc.fund);
		const bank = (fund.bank_accounts || []).find((r) => r.is_default) || (fund.bank_accounts || [])[0];
		if (bank && !frm.doc.bank_account) frm.set_value("bank_account", bank.bank_account);
		frm.__default_cost_center = fund.default_cost_center;
	},

	entry_type(frm) {
		if (frm.doc.entry_type === "Expense Voucher") set_total(frm);
	},
});

frappe.ui.form.on("Petty Cash Entry Line", {
	lines_add(frm, cdt, cdn) {
		if (frm.__default_cost_center) frappe.model.set_value(cdt, cdn, "cost_center", frm.__default_cost_center);
	},
	amount: line_total,
	vat_amount: line_total,
	lines_remove: set_total,
});

function line_total(frm, cdt, cdn) {
	const row = locals[cdt][cdn];
	frappe.model.set_value(cdt, cdn, "total", flt(row.amount) + flt(row.vat_amount));
	set_total(frm);
}

function set_total(frm) {
	frm.set_value("amount", (frm.doc.lines || []).reduce((sum, r) => sum + flt(r.amount) + flt(r.vat_amount), 0));
}

// Copyright (c) 2026, ERPGulf and contributors
// Petty Cash Count: notes and coins are listed ready to fill in; totals and the book balance follow.

const PCC_DENOMINATIONS = [500, 200, 100, 50, 20, 10, 5, 1, 0.5, 0.25, 0.1, 0.05];

frappe.ui.form.on("Petty Cash Count", {
	setup(frm) {
		frm.set_query("fund", () => ({ filters: { status: ["!=", "Closed"] } }));
		frm.set_query("witness", () => ({
			query: "claudion_addons.petty_cash.queries.employees",
			filters: { company: frm.doc.company },
		}));
	},

	witness(frm) {
		if (!frm.doc.witness) return frm.set_value("witness_name", "");
		frappe.call("claudion_addons.petty_cash.queries.employee_name", { employee: frm.doc.witness })
			.then((r) => frm.set_value("witness_name", r.message || ""));
	},

	onload(frm) {
		// A new count starts with every note and coin listed (replacing the empty first row).
		if (frm.is_new() && !(frm.doc.denominations || []).some((row) => flt(row.denomination))) {
			frm.clear_table("denominations");
			PCC_DENOMINATIONS.forEach((value) => frm.add_child("denominations", { denomination: value, qty: 0, amount: 0 }));
			frm.refresh_field("denominations");
		}
	},

	fund: pcc_book_balance,
	count_date: pcc_book_balance,
});

frappe.ui.form.on("Petty Cash Count Denomination", {
	denomination: pcc_row,
	qty: pcc_row,
	denominations_remove: pcc_totals,
});

function pcc_row(frm, cdt, cdn) {
	const row = locals[cdt][cdn];
	frappe.model.set_value(cdt, cdn, "amount", flt(row.denomination) * flt(row.qty));
	pcc_totals(frm);
}

function pcc_totals(frm) {
	const counted = (frm.doc.denominations || []).reduce((sum, r) => sum + flt(r.denomination) * flt(r.qty), 0);
	frm.set_value("counted_total", counted);
	frm.set_value("difference", flt(counted - flt(frm.doc.book_balance), 2));
}

function pcc_book_balance(frm) {
	if (!frm.doc.fund || !frm.doc.count_date) return;
	frappe.call({
		method: "claudion_addons.petty_cash.doctype.petty_cash_count.petty_cash_count.book_balance",
		args: { fund: frm.doc.fund, count_date: frm.doc.count_date },
		callback(r) {
			frm.set_value("book_balance", flt(r.message));
			pcc_totals(frm);
		},
	});
}

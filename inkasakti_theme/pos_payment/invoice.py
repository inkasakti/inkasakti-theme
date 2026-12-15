"""Hook Sales Invoice untuk faktur terminal /posapp: biaya metode bayar (before_validate) dan wajib foto bukti (before_submit).

Server selalu menghitung ulang dari Inkasakti POS Settings yang berlaku saat ini, jadi angka dari terminal hanya pratinjau.
"""

import frappe
from frappe.utils import cint, flt

from inkasakti_theme.pos_payment import settings
from inkasakti_theme.pos_payment.fees import FeeLine, Rule, compute_fees, describe, porsi_of
from inkasakti_theme.pos_payment.proof import FIELD as PROOF, store_proofs

MARK = "custom_ik_biaya_metode"
EXCESS_MESSAGE = "Pembayaran non-tunai melebihi tagihan. Kembalian hanya bisa dari uang tunai."
PROOF_MESSAGE = "Foto bukti transfer untuk {0} wajib diambil sebelum menyelesaikan transaksi."


def is_terminal_invoice(invoice) -> bool:
	return bool(cint(invoice.get("is_pos")) and invoice.get("custom_ep_opening_entry") and not cint(invoice.get("is_return")))


def _cost_center(invoice):
	return frappe.db.get_value("POS Profile", invoice.get("pos_profile"), "cost_center") or frappe.get_cached_value(
		"Company", invoice.get("company"), "cost_center"
	)


def _is_offline(invoice) -> bool:
	return bool(invoice.get("ep_offline_id"))


def _knew_rules(invoice) -> bool:
	"""The terminal had the rules when it rang the sale up (it always sends custom_ik_porsi then)."""
	return any(row.get("custom_ik_porsi") not in (None, "") for row in invoice.get("payments") or [])


def _fix_percentage_discount(invoice):
	"""ERPNext takes an 'additional discount %' of a grand total that already holds the fee rows, which would
	also discount the fee. Freeze the discount at its amount on the goods-only total instead."""
	if flt(invoice.get("additional_discount_percentage")):
		invoice.additional_discount_percentage = 0
		invoice.discount_amount = flt(invoice.get("discount_amount"))


def _offline_lines(invoice, ps):
	"""Offline sale: the customer already paid what the terminal showed, so book exactly that fee."""
	lines = []
	for row in invoice.get("payments") or []:
		biaya = flt(row.get("custom_ik_biaya"))
		if biaya > 0 and row.get("custom_ik_porsi") not in (None, ""):
			rule = ps.rules.get(row.get("mode_of_payment")) or Rule(row.get("mode_of_payment"), False, 0, 0)
			lines.append(FeeLine(row.get("mode_of_payment"), flt(row.get("custom_ik_porsi")), biaya, describe(rule)))
	return lines


def before_validate(invoice, method=None):
	if not is_terminal_invoice(invoice):
		return
	store_proofs(invoice)
	offline = _is_offline(invoice)
	ps = settings.load()
	lines_offline = _offline_lines(invoice, ps) if offline else None
	invoice.set("taxes", [t for t in invoice.get("taxes") or [] if not t.get(MARK)])
	for row in invoice.get("payments") or []:
		row.custom_ik_porsi = porsi_of(row)
		row.custom_ik_biaya = 0
		row.amount = row.custom_ik_porsi
	invoice.calculate_taxes_and_totals()
	_fix_percentage_discount(invoice)

	if offline:
		lines = lines_offline
	else:
		precision = cint(invoice.precision("grand_total"))
		lines = compute_fees(flt(invoice.get("grand_total")), invoice.get("payments") or [], ps.rules, precision)
	if not lines:
		return
	if not ps.akun_biaya:
		frappe.throw("Isi Akun Biaya di Inkasakti POS Settings.")
	cost_center = _cost_center(invoice)
	fees = {line.mode_of_payment: line for line in lines}
	for line in lines:
		invoice.append("taxes", {
			"charge_type": "Actual",
			"account_head": ps.akun_biaya,
			"description": line.description,
			"tax_amount": line.biaya,
			"cost_center": cost_center,
			MARK: line.mode_of_payment,
		})
	for row in invoice.get("payments") or []:
		line = fees.get(row.get("mode_of_payment"))
		if line and row.custom_ik_porsi > 0:
			row.custom_ik_biaya = line.biaya
			row.amount = row.custom_ik_porsi + line.biaya


def _refuse_non_cash_excess(invoice):
	"""ERPNext tidak mencatat kembalian untuk uang lebih dari transfer, QRIS, atau kartu."""
	cash = settings.cash_modes()
	non_cash = flt(invoice.get("loyalty_amount")) + sum(
		flt(row.get("amount")) for row in invoice.get("payments") or [] if row.get("mode_of_payment") not in cash
	)
	if flt(non_cash - max(flt(invoice.get("grand_total")), flt(invoice.get("rounded_total"))), 2) > 0:
		frappe.throw(EXCESS_MESSAGE)


def before_submit(invoice, method=None):
	if not is_terminal_invoice(invoice):
		return
	if not _is_offline(invoice):  # penjualan offline sudah dibayar: harus tetap bisa masuk
		_refuse_non_cash_excess(invoice)
	ps = settings.load()
	if not ps.foto_aktif:
		return
	if _is_offline(invoice) and not _knew_rules(invoice):
		return  # queued before the terminal had the rules: no photo could have been asked for
	for row in invoice.get("payments") or []:
		rule = ps.rules.get(row.get("mode_of_payment"))
		if rule and rule.wajib_foto and flt(row.get("amount")) > 0 and not row.get(PROOF):
			frappe.throw(PROOF_MESSAGE.format(row.get("mode_of_payment")))

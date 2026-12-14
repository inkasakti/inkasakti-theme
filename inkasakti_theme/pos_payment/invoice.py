"""Hook Sales Invoice untuk faktur terminal /posapp: biaya metode bayar (before_validate) dan wajib foto bukti (before_submit).

Server selalu menghitung ulang dari Inkasakti POS Settings yang berlaku saat ini, jadi angka dari terminal hanya pratinjau.
"""

import frappe
from frappe.utils import cint, flt

from inkasakti_theme.pos_payment import settings
from inkasakti_theme.pos_payment.fees import compute_fees, porsi_of
from inkasakti_theme.pos_payment.proof import FIELD as PROOF, store_proofs

MARK = "custom_ik_biaya_metode"
PROOF_MESSAGE = "Foto bukti transfer untuk {0} wajib diambil sebelum menyelesaikan transaksi."


def is_terminal_invoice(invoice) -> bool:
	return bool(cint(invoice.get("is_pos")) and invoice.get("custom_ep_opening_entry") and not cint(invoice.get("is_return")))


def _cost_center(invoice):
	return frappe.db.get_value("POS Profile", invoice.get("pos_profile"), "cost_center") or frappe.get_cached_value(
		"Company", invoice.get("company"), "cost_center"
	)


def before_validate(invoice, method=None):
	if not is_terminal_invoice(invoice):
		return
	store_proofs(invoice)
	invoice.set("taxes", [t for t in invoice.get("taxes") or [] if not t.get(MARK)])
	for row in invoice.get("payments") or []:
		row.custom_ik_porsi = porsi_of(row)
		row.custom_ik_biaya = 0
		row.amount = row.custom_ik_porsi
	invoice.calculate_taxes_and_totals()

	ps = settings.load()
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


def before_submit(invoice, method=None):
	if not is_terminal_invoice(invoice):
		return
	ps = settings.load()
	if not ps.foto_aktif:
		return
	for row in invoice.get("payments") or []:
		rule = ps.rules.get(row.get("mode_of_payment"))
		if rule and rule.wajib_foto and flt(row.get("amount")) > 0 and not row.get(PROOF):
			frappe.throw(PROOF_MESSAGE.format(row.get("mode_of_payment")))

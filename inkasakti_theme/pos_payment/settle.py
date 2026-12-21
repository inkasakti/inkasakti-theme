"""Pelunasan piutang dari halaman STRUK di /posapp: satu Payment Entry per metode bayar, dicatat ke shift yang terbuka.

Biaya metode bayar dan foto bukti memakai aturan yang sama dengan checkout (Inkasakti POS Settings).
Kasir tidak punya izin Payment Entry; yang diperiksa di sini adalah izin invoice, shift, dan metode bayar di POS Profile.
"""

import frappe
from frappe.utils import cint, flt, today

from inkasakti_theme.delivery.rules import PENDING_VERIFY_STATUSES
from inkasakti_theme.pos_payment import settings
from inkasakti_theme.pos_payment.fees import compute_fees
from inkasakti_theme.pos_payment.invoice import MARK, PROOF_MESSAGE, _cost_center
from inkasakti_theme.pos_payment.proof import FIELD as PROOF, is_data_url, store_proof


def outstanding_of(invoice) -> float:
	"""Sisa yang bisa dilunasi; 0 untuk draf, batal, dan retur."""
	if cint(invoice.get("docstatus")) != 1 or cint(invoice.get("is_return")):
		return 0.0
	return max(flt(invoice.get("outstanding_amount")), 0.0)


def total_belanja_of(invoice) -> float:
	"""Total tanpa baris biaya metode: dasar batas minimal_total, sama seperti saat checkout."""
	return flt(invoice.get("grand_total")) - sum(flt(t.get("tax_amount")) for t in invoice.get("taxes") or [] if t.get(MARK))


def find_open_shift():
	"""Shift EP yang sedang dibuka pengguna ini, atau None."""
	return frappe.db.get_value(
		"EP Opening Entry",
		{"user": frappe.session.user, "docstatus": 1, "ep_closing_entry": ["in", ["", None]]},
		["name", "company", "pos_profile"],
		as_dict=True,
		order_by="period_start_date desc",
	)


def _open_shift():
	shift = find_open_shift()
	if not shift:
		frappe.throw("Buka shift dulu sebelum menerima pelunasan.")
	return shift


def _modes(shift) -> list:
	return [row.get("mode_of_payment") for row in frappe.get_cached_doc("POS Profile", shift.get("pos_profile")).get("payments") or []]


def _cashiers() -> list:
	field = frappe.get_meta("Sales Invoice").get_field("custom_kasir_bertugas")
	return [name for name in (field.options or "").split("\n") if name] if field else []


def _check_direct_payment(doctype, name):
	# Dialog yang sudah terbuka bisa mendahului setoran sopir.
	stop = "Inkasakti Ekspedisi Stop"
	if frappe.db.exists("DocType", stop) and frappe.db.exists(stop, {
		"reference_doctype": doctype, "reference_name": name,
		"status_verifikasi_bayar": ["in", PENDING_VERIFY_STATUSES],
	}):
		frappe.throw("Nota ini menunggu verifikasi setoran pengiriman.")


def _check(invoice, shift):
	invoice.check_permission("read")
	if outstanding_of(invoice) <= 0:
		frappe.throw(f"{invoice.get('name')} tidak punya sisa piutang.")
	if invoice.get("company") != shift.get("company"):
		frappe.throw("Invoice ini milik perusahaan lain.")
	if invoice.get("currency") != frappe.get_cached_value("Company", invoice.get("company"), "default_currency"):
		frappe.throw("Pelunasan mata uang asing dicatat lewat Payment Entry di ERP.")


@frappe.whitelist(methods=["GET"])
def get_settlement(name: str) -> dict:
	"""Isi dialog Lunasi Piutang."""
	shift = _open_shift()
	invoice = frappe.get_doc("Sales Invoice", name)
	_check(invoice, shift)
	_check_direct_payment("Sales Invoice", name)
	return {
		"outstanding": outstanding_of(invoice),
		"total_belanja": total_belanja_of(invoice),
		"precision": cint(invoice.precision("grand_total")),
		"modes": _modes(shift),
		"cashiers": _cashiers(),
		"cash": settings.cash_modes(),
		**settings.as_client(settings.load()),
	}


def _clean_rows(payments, modes) -> list:
	rows = []
	for payment in payments or []:
		mode, amount = payment.get("mode_of_payment"), flt(payment.get("amount"), 2)
		if amount < 0:
			frappe.throw("Nominal pelunasan tidak boleh minus.")
		if not amount:
			continue
		if mode not in modes or any(row.mode_of_payment == mode for row in rows):
			frappe.throw(f"Metode bayar {mode} tidak berlaku di POS Profile ini.")
		rows.append(frappe._dict(mode_of_payment=mode, amount=amount, proof=payment.get(PROOF)))
	if not rows:
		frappe.throw("Isi nominal pelunasan.")
	return rows


def _take_change(rows, outstanding) -> float:
	"""Uang lebih hanya boleh dari baris tunai: yang dicatat sebesar piutangnya, sisanya kembalian."""
	change = flt(sum(row.amount for row in rows) - outstanding, 2)
	if change <= 0:
		return 0.0
	for row in rows:
		if row.amount > change and frappe.db.get_value("Mode of Payment", row.mode_of_payment, "type") == "Cash":
			row.amount = flt(row.amount - change, 2)
			return change
	frappe.throw("Nominal melebihi sisa piutang. Kembalian hanya bisa dari pembayaran tunai.")


@frappe.whitelist(methods=["POST"])
def settle(name: str, payments: list, outstanding: float, kasir_bertugas: str | None = None) -> dict:
	"""`outstanding` adalah sisa yang dilihat kasir: kiriman kedua setelah koneksi putus ditolak karena sisanya sudah berubah."""
	shift = _open_shift()
	invoice = frappe.get_doc("Sales Invoice", name, for_update=True)
	_check(invoice, shift)
	_check_direct_payment("Sales Invoice", name)
	sisa = outstanding_of(invoice)
	if abs(sisa - flt(outstanding)) >= 0.01:
		frappe.throw("Sisa piutang sudah berubah. Tutup dialog ini lalu periksa struknya lagi.")
	cashiers = _cashiers()
	if cashiers and kasir_bertugas not in cashiers:
		frappe.throw("Pilih kasir bertugas.")

	rows = _clean_rows(payments, _modes(shift))
	change = _take_change(rows, sisa)
	ps = settings.load()
	for row in rows:
		rule = ps.rules.get(row.mode_of_payment)
		if rule and rule.wajib_foto and not is_data_url(row.proof):
			frappe.throw(PROOF_MESSAGE.format(row.mode_of_payment))
	fees = {
		line.mode_of_payment: line
		for line in compute_fees(total_belanja_of(invoice), rows, ps.rules, cint(invoice.precision("grand_total")))
	}
	if fees and not ps.akun_biaya:
		frappe.throw("Isi Akun Biaya di Inkasakti POS Settings.")

	entries = [_receive(invoice, shift, row, fees.get(row.mode_of_payment), ps.akun_biaya, kasir_bertugas) for row in rows]
	return {"payment_entries": entries, "change": change}


def _payment_fields(amount, cost_center, fee, akun_biaya, proof_url=None, ekspedisi_stop=None):
	biaya = fee.biaya if fee else 0
	return {
		"paid_amount": amount + biaya,
		"received_amount": amount + biaya,
		# Potongan minus = kredit ke akun biaya, sama seperti baris biaya di Sales Invoice.
		"deductions": [{"account": akun_biaya, "cost_center": cost_center, "amount": -biaya, "description": fee.description}] if biaya else [],
		"custom_ik_biaya": biaya,
		**({PROOF: proof_url} if proof_url else {}),
		**({"custom_ik_ekspedisi_stop": ekspedisi_stop} if ekspedisi_stop else {}),
	}


def _receive(invoice, shift, row, fee, akun_biaya, kasir_bertugas, *, proof_url=None, ekspedisi_stop=None) -> str:
	account = frappe.db.get_value(
		"Mode of Payment Account", {"parent": row.mode_of_payment, "company": invoice.get("company")}, "default_account"
	)
	if not account:
		frappe.throw(f"Akun untuk metode bayar {row.mode_of_payment} belum diisi.")
	paid_from, paid_to = (
		frappe.db.get_value("Account", acc, ["account_currency", "account_type"], as_dict=True) for acc in (invoice.get("debit_to"), account)
	)
	cost_center = _cost_center(invoice)
	entry = frappe.get_doc({
		"doctype": "Payment Entry",
		"payment_type": "Receive",
		"company": invoice.get("company"),
		"posting_date": today(),
		"mode_of_payment": row.mode_of_payment,
		"party_type": "Customer",
		"party": invoice.get("customer"),
		# Mata uang dan jenis akun diisi di sini: bila kosong, ERPNext mencarinya dengan izin Payment Entry milik user.
		"paid_from": invoice.get("debit_to"),
		"paid_from_account_currency": paid_from.account_currency,
		"paid_from_account_type": paid_from.account_type,
		"paid_to": account,
		"paid_to_account_currency": paid_to.account_currency,
		"paid_to_account_type": paid_to.account_type,
		**_payment_fields(row.amount, cost_center, fee, akun_biaya, proof_url, ekspedisi_stop),
		"reference_no": invoice.get("name"),  # wajib untuk akun bank
		"reference_date": today(),
		"cost_center": cost_center,
		"references": [{"reference_doctype": "Sales Invoice", "reference_name": invoice.get("name"), "allocated_amount": row.amount}],
		"custom_ep_opening_entry": shift.get("name"),
		"custom_kasir_bertugas": kasir_bertugas,
	})
	entry.flags.ignore_permissions = True
	entry.insert()
	if is_data_url(row.proof):
		entry.set(PROOF, store_proof(row.proof, row.mode_of_payment, "Payment Entry", entry.name))
	entry.submit()
	return entry.name

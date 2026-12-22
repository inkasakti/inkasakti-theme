"""Perakitan dokumen ERP untuk pesanan custom: draft Quotation, Sales Order + DP, dan pembatalan.

DP adalah kewajiban (akun Uang Muka Pelanggan), bukan pendapatan. Harga selalu dihitung ulang di server.
Kasir tidak punya izin Quotation/Sales Order/Payment Entry: seperti pos_payment/settle.py, izin diperiksa
di sini (shift, metode bayar, pelanggan, pemilik draft), lalu dokumen disimpan dengan ignore_permissions.
"""

import json
import math

import frappe
from frappe import _
from frappe.utils import add_days, flt, getdate, nowdate

from inkasakti_theme.custom_order import rules, settings
from inkasakti_theme.delivery.rules import ACTIVE_TRIP_STATUSES
from inkasakti_theme.pos_payment.fees import round_half_even

MANAJER = ("Sales Manager", "System Manager")


def _rupiah(value):
	return f"{int(value):,}".replace(",", ".")


def validate_perjanjian(doc, method=None):
	"""Pesanan custom di atas batas wajib bertanda perjanjian tertulis."""
	if doc.get("custom_ik_jenis_pesanan") != "Custom" or doc.get("custom_ik_perjanjian_tertulis"):
		return
	batas = settings.load().batas_perjanjian
	if (doc.get("grand_total") or 0) > batas:
		frappe.throw(_("Pesanan custom di atas Rp{0} wajib memiliki perjanjian tertulis.").format(_rupiah(batas)))


# --- pembangun dokumen (dict untuk frappe.get_doc) ---


def build_lines(computed, qtys):
	"""Baris item dari hasil compute(); seluruh custom_ik_* diturunkan dari spesifikasi yang sudah dihargai server."""
	lines = []
	for c, qty in zip(computed, qtys, strict=True):
		spec = {**c["spesifikasi"], "qty": qty}
		lines.append({
			"item_code": c["item_code"],
			"qty": qty,
			"price_list_rate": c["unit_total"],
			"rate": c["unit_total"],
			"custom_ik_kain": (spec.get("warna_item_code") or spec["bahan"]) if spec["kategori"] in ("Sofa", "Dipan", "Tambahan") else "",  # Link ke Item
			"custom_ik_warna": spec.get("warna", ""),
			"custom_ik_ukuran": spec.get("ukuran") or (f"{spec['lebar']:g} cm" if spec["kategori"] == "Dipan" else ""),
			"custom_ik_konfigurasi": spec["konfigurasi"],
			"custom_ik_tambahan": spec["tambahan"],
			"custom_ik_spesifikasi": json.dumps(spec),
		})
	return lines


def build_quotation(customer, lines, company, transaction_date, valid_till):
	return {
		"doctype": "Quotation",
		"quotation_to": "Customer",
		"party_name": customer,
		"company": company,
		"transaction_date": transaction_date,
		"valid_till": valid_till,
		"order_type": "Sales",
		"custom_ik_jenis_pesanan": "Custom",
		"items": lines,
	}


def build_sales_order(customer, lines, company, transaction_date, delivery_date, perjanjian, taxes_and_charges=None, discount_percentage=0, apply_discount_on="Grand Total", client_key=None):
	"""Harga baris dari server, jadi aturan harga ERPNext dimatikan; kupon tetap milik invoice ready stock."""
	return {
		"doctype": "Sales Order",
		"customer": customer,
		"company": company,
		"transaction_date": transaction_date,
		"delivery_date": delivery_date,
		"order_type": "Sales",
		"custom_ik_jenis_pesanan": "Custom",
		"custom_ik_perjanjian_tertulis": int(perjanjian in (1, "1")),
		"ignore_pricing_rule": 1,
		"custom_ik_client_key": client_key,
		"taxes_and_charges": taxes_and_charges or None,
		"additional_discount_percentage": discount_percentage or 0,
		"apply_discount_on": apply_discount_on,
		"items": [{**line, "delivery_date": delivery_date} for line in lines],
	}


def _payment(sales_order, payment_type, amount, mode_of_payment, paid_from, paid_to, cost_center):
	today = nowdate()
	# Mata uang dan jenis akun diisi di sini (seperti pos_payment/settle._receive): bila kosong, ERPNext mencarinya
	# dengan izin Payment Entry milik user, padahal kasir tidak punya izin itu.
	info = {
		side: frappe.db.get_value("Account", account, ["account_currency", "account_type"], as_dict=True) or {}
		for side, account in (("paid_from", paid_from), ("paid_to", paid_to))
	}
	return {
		"doctype": "Payment Entry",
		"payment_type": payment_type,
		"paid_from": paid_from,
		"paid_from_account_currency": info["paid_from"].get("account_currency"),
		"paid_from_account_type": info["paid_from"].get("account_type"),
		"paid_to": paid_to,
		"paid_to_account_currency": info["paid_to"].get("account_currency"),
		"paid_to_account_type": info["paid_to"].get("account_type"),
		"cost_center": cost_center,
		"party_type": "Customer",
		"party": sales_order.get("customer"),
		"company": sales_order.get("company"),
		"posting_date": today,
		"mode_of_payment": mode_of_payment,
		"paid_amount": amount,
		"received_amount": amount,
		"source_exchange_rate": 1,
		"target_exchange_rate": 1,
		"reference_no": sales_order.get("name"),  # wajib untuk akun bank
		"reference_date": today,
	}


def build_dp_payment_entry(sales_order, amount, mode_of_payment, paid_to, akun_dp, kasir_bertugas, opening_entry, cost_center=None):
	return {
		**_payment(sales_order, "Receive", amount, mode_of_payment, akun_dp, paid_to, cost_center),
		"references": [{"reference_doctype": "Sales Order", "reference_name": sales_order.get("name"), "allocated_amount": amount}],
		"custom_kasir_bertugas": kasir_bertugas,
		"custom_ep_opening_entry": opening_entry,
	}


def build_refund_payment_entry(sales_order, amount, mode_of_payment, paid_from, akun_dp, cost_center=None):
	"""Refund DP: membayar keluar uang muka, tanpa referensi dokumen."""
	return {**_payment(sales_order, "Pay", amount, mode_of_payment, paid_from, akun_dp, cost_center), "references": []}


def build_fee_journal_entry(sales_order, fee, akun_dp, akun_fee, company, posting_date, cost_center=None):
	name = sales_order.get("name")
	return {
		"doctype": "Journal Entry",
		"voucher_type": "Journal Entry",
		"company": company,
		"posting_date": posting_date,
		"user_remark": f"Cancellation fee pesanan custom {name}",
		"accounts": [
			# ERPNext v16 menolak baris debit yang menautkan Sales Order, jadi SO hanya disebut di user_remark.
			{"account": akun_dp, "party_type": "Customer", "party": sales_order.get("customer"), "debit_in_account_currency": fee},
			{"account": akun_fee, "credit_in_account_currency": fee, "cost_center": cost_center},
		],
	}


# --- validasi masukan dari klien ---


def _json(value):
	if isinstance(value, str):
		try:
			return json.loads(value)
		except ValueError:
			frappe.throw(_("Data pesanan custom tidak valid."))
	return value


def _cfg():
	cfg = settings.load()
	if cfg.dp_persen <= 0:
		frappe.throw(_("Persen DP belum diisi di Inkasakti Custom Settings."))
	return cfg


def _akun_dp(cfg):
	if not cfg.akun_dp:  # tanpa akun ini DP jatuh ke akun piutang default (aset), bukan kewajiban
		frappe.throw(_("Akun DP belum diisi di Inkasakti Custom Settings."))
	return cfg.akun_dp


def _customer(customer):
	if not isinstance(customer, str) or not customer or not frappe.db.exists("Customer", customer):
		frappe.throw(_("Pelanggan tidak ditemukan."))
	if not frappe.has_permission("Customer", "read", customer):
		frappe.throw(_("Anda tidak berhak memakai pelanggan {0}.").format(customer), frappe.PermissionError)
	return customer


def _sudo(doc):
	doc.flags.ignore_permissions = True
	return doc


def _lines(lines):
	"""Hitung ulang setiap baris di server; rate dari klien tidak dipakai."""
	from inkasakti_theme.custom_order.api import compute  # api mengimpor modul ini

	lines = _json(lines)
	if not isinstance(lines, list) or not lines:
		frappe.throw(_("Isi minimal satu baris custom."))
	computed, qtys = [], []
	for line in lines:
		if not isinstance(line, dict):
			frappe.throw(_("Baris custom tidak valid."))
		spec = _json(line.get("spec"))
		if not isinstance(spec, dict) or not isinstance(spec.get("kategori"), str):
			frappe.throw(_("Spesifikasi custom tidak valid."))
		qty = line.get("qty")
		if isinstance(qty, bool) or not isinstance(qty, int) or qty < 1:
			frappe.throw(_("Jumlah harus bilangan bulat minimal 1."))
		computed.append(compute({**spec, "qty": qty}))
		qtys.append(qty)
	return build_lines(computed, qtys)


def _company(shift):
	if shift:
		company = shift.company
	else:
		import erpnext

		company = erpnext.get_default_company()
	if not company:
		frappe.throw(_("Company default belum diatur."))
	return company


def _bank_cash(mode_of_payment, company):
	# Bukan erpnext get_bank_cash_account: sejak 16.63 ia menuntut izin Mode of Payment, padahal kasir tidak punya.
	account = frappe.db.get_value("Mode of Payment Account", {"parent": mode_of_payment, "company": company}, "default_account")
	if not account:
		frappe.throw(_("Akun untuk metode bayar {0} belum diisi.").format(mode_of_payment))
	return account


def _may_see_all():
	return settings.user_has_any_role(MANAJER)


def _draft_access():
	"""Draft boleh dikelola kasir yang sedang shift atau pengguna yang boleh membuat Quotation. Kembalikan shift (atau None)."""
	from inkasakti_theme.pos_payment.settle import find_open_shift

	shift = find_open_shift()
	if not shift and not frappe.has_permission("Quotation", "create"):
		frappe.throw(_("Buka shift dulu untuk mengelola draft pesanan custom."), frappe.PermissionError)
	return shift


def _draft(quotation):
	q = frappe.get_doc("Quotation", quotation)
	if q.get("docstatus") != 0 or q.get("custom_ik_jenis_pesanan") != "Custom":
		frappe.throw(_("{0} bukan draft pesanan custom.").format(quotation))
	if not _may_see_all() and q.get("owner") != frappe.session.user:
		frappe.throw(_("Draft {0} milik pengguna lain.").format(quotation), frappe.PermissionError)
	return q


def _discount(payload, profile):
	"""Diskon order dari keranjang; batasnya sama dengan jalur invoice POS (allow_discount_change di POS Profile)."""
	pct = payload.get("discount_percentage", 0)
	if isinstance(pct, bool) or not isinstance(pct, (int, float)) or not math.isfinite(pct) or not 0 <= pct <= 100:
		frappe.throw(_("Diskon harus angka antara 0 dan 100."))
	if pct and not profile.get("allow_discount_change"):
		frappe.throw(_("POS Profile ini tidak mengizinkan diskon."), frappe.PermissionError)
	on = payload.get("apply_discount_on") or "Grand Total"
	if on not in ("Grand Total", "Net Total"):
		frappe.throw(_("Data pesanan custom tidak valid."))
	return pct, on


def _cost_center(company, pos_profile=None):
	return (pos_profile and frappe.db.get_value("POS Profile", pos_profile, "cost_center")) or frappe.get_cached_value("Company", company, "cost_center")


def _client_key(payload):
	key = payload.get("client_key")
	if not isinstance(key, str) or not key or len(key) > 140:
		frappe.throw(_("Data pesanan custom tidak valid."))
	return key


def _existing_order(client_key, customer):
	"""Pesanan yang sudah dibuat dengan kunci ini (kirim ulang setelah respons hilang); None bila belum ada."""
	names = frappe.get_all(
		"Sales Order", filters={"custom_ik_client_key": client_key, "customer": customer, "docstatus": 1}, pluck="name", limit=1
	)
	if not names:
		return None
	pes = frappe.get_all(
		"Payment Entry Reference",
		filters={"reference_doctype": "Sales Order", "reference_name": names[0], "docstatus": 1},
		pluck="parent",
		parent_doctype="Payment Entry",
		limit=1,
	)
	return {"sales_order": names[0], "payment_entry": pes[0] if pes else None}


def dp_closed(so):
	return so.get("status") in ("Closed", "Completed", "Cancelled") or flt(so.get("per_billed")) >= 100


def dp_balance(so):
	total = round_half_even(so.get("rounded_total") or so.get("grand_total") or 0, 0)
	dp_paid = round_half_even(so.get("advance_paid") or 0, 0)
	return total, dp_paid, max(total - dp_paid, 0.0)


def _payable_balance(so, shift):
	if so.get("docstatus") != 1 or so.get("custom_ik_jenis_pesanan") != "Custom":
		frappe.throw(_("Hanya Sales Order custom yang sudah disubmit yang bisa dibayar."))
	if so.get("company") != shift.company:
		frappe.throw(_("Pesanan ini milik perusahaan lain."))
	if dp_closed(so):
		frappe.throw(_("Pesanan custom sudah ditutup, selesai, dibatalkan, atau ditagih penuh."))
	total, dp_paid, remaining = dp_balance(so)
	if remaining <= 0:
		frappe.throw(_("Pesanan custom ini sudah lunas."))
	return total, dp_paid, remaining


def _valid_number(value):
	return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)


def _dp_amount(shift, mode, kasir_bertugas, amount):
	from inkasakti_theme.pos_payment import settle

	if not isinstance(mode, str) or not mode:
		frappe.throw(_("Pilih metode pembayaran DP."))
	if mode not in settle._modes(shift):
		frappe.throw(_("Metode bayar {0} tidak berlaku di POS Profile ini.").format(mode))
	cashiers = settle._cashiers()
	if cashiers and kasir_bertugas not in cashiers:
		frappe.throw(_("Pilih kasir bertugas."))
	if not _valid_number(amount):
		frappe.throw(_("Nominal DP harus angka lebih dari 0."))
	amount = round_half_even(amount, 0)  # rupiah bulat: refund + fee pembatalan harus tepat sama dengan DP
	if amount <= 0:
		frappe.throw(_("Nominal DP harus angka lebih dari 0."))
	return amount


def _submit_dp(so, shift, cfg, amount, mode, kasir_bertugas, *, proof_url=None, fee=None, akun_biaya=None, ekspedisi_stop=None):
	from inkasakti_theme.pos_payment.settle import _payment_fields

	company = so.get("company")
	data = build_dp_payment_entry(
		so, amount, mode, _bank_cash(mode, company), cfg.akun_dp, kasir_bertugas, shift.name,
		_cost_center(company, shift.pos_profile),
	)
	if ekspedisi_stop or fee or proof_url:
		data.update(_payment_fields(amount, data["cost_center"], fee, akun_biaya, proof_url, ekspedisi_stop))
	# ERPNext menuntut izin read Sales Order saat validasi Payment Entry; kasir hanya diberi pesanan ini.
	frappe.share.add_docshare("Sales Order", so.name, frappe.session.user, flags={"ignore_share_permission": True})
	pe = frappe.get_doc(data)
	_sudo(pe).insert()
	pe.submit()
	return pe


def _check_dp(amount, total, cfg):
	if amount > total:
		frappe.throw(_("DP tidak boleh melebihi total pesanan Rp{0}.").format(_rupiah(total)))
	# dibulatkan ke atas ke rupiah, sama dengan dpMinimum di terminal
	minimum = min(math.ceil(round_half_even(total * cfg.dp_persen / 100, 2)), total)
	if amount < minimum and not settings.user_has_any_role(cfg.peran_dp_kurang):
		frappe.throw(_("DP minimal {0}% dari total, yaitu Rp{1}.").format(f"{cfg.dp_persen:g}", _rupiah(minimum)))


# --- endpoint (dibungkus whitelist di api.py) ---


def save_draft(lines, customer, quotation=None):
	shift = _draft_access()
	cfg = _cfg()
	customer = _customer(customer)
	lines = _lines(lines)
	today = nowdate()
	valid_till = add_days(today, cfg.masa_berlaku_draft_hari)
	if quotation:
		q = _draft(quotation)
		q.update({"party_name": customer, "valid_till": valid_till})
		q.set("items", lines)
		_sudo(q).save()
	else:
		q = _sudo(frappe.get_doc(build_quotation(customer, lines, _company(shift), today, valid_till)))
		q.insert()
	return q.name


def list_drafts():
	_draft_access()
	filters = {"docstatus": 0, "custom_ik_jenis_pesanan": "Custom"}
	if not _may_see_all():
		filters["owner"] = frappe.session.user
	rows = frappe.get_all(
		"Quotation", filters=filters, fields=["name", "party_name", "grand_total", "transaction_date", "valid_till"], order_by="modified desc"
	)
	return [
		{"name": r.name, "customer": r.party_name, "grand_total": r.grand_total, "transaction_date": r.transaction_date, "valid_till": r.valid_till}
		for r in rows
	]


def load_draft(quotation):
	_draft_access()
	q = _draft(quotation)
	return {
		"customer": q.get("party_name"),
		"lines": [{"spec": _json(row.get("custom_ik_spesifikasi")) or {}, "qty": int(row.get("qty"))} for row in q.get("items") or []],
	}


def create_order(payload):
	payload = _json(payload)
	if not isinstance(payload, dict):
		frappe.throw(_("Data pesanan custom tidak valid."))
	from inkasakti_theme.pos_payment import settle

	shift = settle._open_shift()  # company dan opening entry dari shift, bukan dari klien
	cfg = _cfg()
	_akun_dp(cfg)
	customer = _customer(payload.get("customer"))
	client_key = _client_key(payload)
	done = _existing_order(client_key, customer)
	if done:
		return done
	dp = payload.get("dp")
	if not isinstance(dp, dict):
		frappe.throw(_("Pilih metode pembayaran DP."))
	mode = dp.get("mode_of_payment")
	amount = _dp_amount(shift, mode, payload.get("kasir_bertugas"), dp.get("amount"))
	profile = frappe.get_cached_doc("POS Profile", shift.pos_profile)
	discount, apply_on = _discount(payload, profile)
	lines = _lines(payload.get("lines"))
	company = shift.company
	today = nowdate()
	try:
		if payload.get("quotation"):
			# Quotation disamakan dengan baris final lalu disubmit dulu, agar SO bisa menautinya dan statusnya jadi Ordered.
			q = _draft(payload["quotation"])
			if q.get("party_name") != customer:
				frappe.throw(_("Draft {0} milik pelanggan lain.").format(q.name))
			if q.get("valid_till") and getdate(q.get("valid_till")) < getdate(today):
				frappe.throw(_("Draft {0} sudah kedaluwarsa. Simpan ulang draft lalu buat pesanan lagi.").format(q.name))
			if [r.get("item_code") for r in q.get("items") or []] != [l["item_code"] for l in lines]:
				frappe.throw(_("Draft sudah berubah. Simpan ulang draft dari halaman Custom."))
			q.set("items", [dict(line) for line in lines])
			_sudo(q).save()
			q.submit()
			for line, row in zip(lines, q.get("items"), strict=True):
				line.update(prevdoc_docname=q.name, quotation_item=row.name)
		so = _sudo(frappe.get_doc(build_sales_order(
			customer, lines, company, today, add_days(today, cfg.estimasi_selesai_hari), payload.get("perjanjian"),
			profile.get("taxes_and_charges"), discount, apply_on, client_key,
		)))
		so.insert()
		_check_dp(amount, so.get("rounded_total") or so.grand_total, cfg)  # terminal membulatkan total ke rupiah
		so.submit()
		pe = _submit_dp(so, shift, cfg, amount, mode, payload.get("kasir_bertugas"))
	except Exception:
		frappe.db.rollback()
		raise
	return {"sales_order": so.name, "payment_entry": pe.name}


def get_dp_payment_context(sales_order: str) -> dict:
	from inkasakti_theme.pos_payment import settle

	shift = settle._open_shift()
	so = frappe.get_doc("Sales Order", sales_order)
	total, dp_paid, remaining = _payable_balance(so, shift)
	settle._check_direct_payment("Sales Order", sales_order)
	return {
		"sales_order": so.name, "customer": so.get("customer"), "customer_name": so.get("customer_name") or so.get("customer"),
		"total": total, "dp_paid": dp_paid, "remaining": remaining,
		"modes": settle._modes(shift), "cashiers": settle._cashiers(),
	}


def pay_custom_dp(
	sales_order: str, amount: float, mode_of_payment: str, kasir_bertugas: str | None = None, expected_remaining: float | None = None,
) -> dict:
	from inkasakti_theme.pos_payment import settle

	shift = settle._open_shift()
	cfg = _cfg()
	_akun_dp(cfg)
	so = frappe.get_doc("Sales Order", sales_order, for_update=True)
	_total, dp_paid, remaining = _payable_balance(so, shift)
	settle._check_direct_payment("Sales Order", sales_order)
	if expected_remaining is not None:
		if not _valid_number(expected_remaining) or abs(remaining - round_half_even(expected_remaining, 0)) >= 1:
			frappe.throw(_("Sisa pembayaran sudah berubah. Muat ulang halaman lalu coba lagi."))
	amount = _dp_amount(shift, mode_of_payment, kasir_bertugas, amount)
	if amount > remaining:
		frappe.throw(_("Nominal DP tidak boleh melebihi sisa pembayaran."))
	try:
		pe = _submit_dp(so, shift, cfg, amount, mode_of_payment, kasir_bertugas)
	except Exception:
		frappe.db.rollback()
		raise
	return {"payment_entry": pe.name, "sales_order": so.name, "dp_paid": dp_paid + amount, "remaining": remaining - amount}


def _check_delivery_before_cancel(sales_order):
	stop = "Inkasakti Ekspedisi Stop"
	if not frappe.db.exists("DocType", stop):
		return
	stops = frappe.get_all(
		stop, filters={"reference_doctype": "Sales Order", "reference_name": sales_order},
		fields=["parent", "status_kirim"], parent_doctype="Inkasakti Ekspedisi",
	)
	if stops and (any(row["status_kirim"] == "Terkirim" for row in stops) or frappe.db.exists(
		"Inkasakti Ekspedisi", {"name": ["in", [row["parent"] for row in stops]], "status": ["in", ACTIVE_TRIP_STATUSES]},
	)):
		frappe.throw(_("Pesanan sudah terkirim atau masih dalam ekspedisi aktif."))


def cancel_custom_order(sales_order, penyebab, mode_of_payment):
	so = frappe.get_doc("Sales Order", sales_order, for_update=True)  # kunci baris: dua klik bersamaan tidak refund dua kali
	if not frappe.has_permission("Sales Order", "cancel", so):
		frappe.throw(_("Anda tidak berhak membatalkan Sales Order {0}.").format(so.name), frappe.PermissionError)
	if so.get("docstatus") != 1 or so.get("custom_ik_jenis_pesanan") != "Custom":
		frappe.throw(_("Hanya Sales Order custom yang sudah disubmit yang bisa dibatalkan di sini."))
	if so.get("custom_ik_batal_diproses"):
		frappe.throw(_("Pembatalan Sales Order {0} sudah diproses.").format(so.name))
	if (so.get("per_billed") or 0) > 0 or (so.get("per_delivered") or 0) > 0 or so.get("status") in ("Closed", "Completed"):
		frappe.throw(_("Sales Order {0} sudah ditagih, dikirim, atau ditutup, jadi tidak bisa dibatalkan di sini.").format(so.name))
	_check_delivery_before_cancel(so.name)
	cfg = settings.load()
	_akun_dp(cfg)
	persen = {"Pelanggan": cfg.refund_pelanggan_persen, "Perusahaan": cfg.refund_perusahaan_persen}.get(penyebab)
	if persen is not None and not 0 < persen <= 100:  # Settings yang belum disimpan = 0%: seluruh DP akan jadi pendapatan
		frappe.throw(_("Persen refund belum diisi dengan benar di Inkasakti Custom Settings."))
	refs = frappe.get_all(
		"Payment Entry Reference",
		filters={"reference_doctype": "Sales Order", "reference_name": so.name, "docstatus": 1},
		fields=["allocated_amount"],
		parent_doctype="Payment Entry",
	)
	dp = round_half_even(sum(float(r.get("allocated_amount") or 0) for r in refs), 0)
	try:
		refund, fee = rules.cancellation_split(dp, penyebab, cfg.refund_pelanggan_persen, cfg.refund_perusahaan_persen)
	except rules.RuleError as e:
		frappe.throw(str(e))
	if fee > 0 and not cfg.akun_cancellation_fee:
		frappe.throw(_("Akun cancellation fee belum diisi di Inkasakti Custom Settings."))
	if refund > 0 and (not isinstance(mode_of_payment, str) or not mode_of_payment):
		frappe.throw(_("Pilih metode pembayaran refund."))
	out = {"refund_payment_entry": None, "journal_entry": None, "refund": refund, "fee": fee}
	try:
		if refund > 0:
			pe = _sudo(frappe.get_doc(build_refund_payment_entry(so, refund, mode_of_payment, _bank_cash(mode_of_payment, so.company), cfg.akun_dp, _cost_center(so.company))))
			pe.insert()
			pe.submit()
			out["refund_payment_entry"] = pe.name
		if fee > 0:
			cost_center = frappe.get_cached_value("Company", so.company, "cost_center")
			je = _sudo(frappe.get_doc(build_fee_journal_entry(so, fee, cfg.akun_dp, cfg.akun_cancellation_fee, so.company, nowdate(), cost_center)))
			je.insert()
			je.submit()
			out["journal_entry"] = je.name
		so.update_status("Closed")
		# field read-only; ditulis setelah update_status agar cek tanggal modifikasi SO tidak gagal
		frappe.db.set_value("Sales Order", so.name, {"custom_ik_alasan_batal": penyebab, "custom_ik_batal_diproses": 1})
	except Exception:
		frappe.db.rollback()
		raise
	return out

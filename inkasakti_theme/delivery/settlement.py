"""Setoran pengiriman diverifikasi di POS sebelum dicatat sebagai Payment Entry."""

from urllib.parse import urlencode

import frappe
from frappe.utils import cint, flt, now_datetime

from inkasakti_theme.custom_order import orders
from inkasakti_theme.delivery import rules, settings
from inkasakti_theme.delivery.api import _balance
from inkasakti_theme.delivery.pwa import STOP, TRIP, get_private_image
from inkasakti_theme.pos_payment import settings as payment_settings, settle
from inkasakti_theme.pos_payment.fees import FeeLine
from inkasakti_theme.pos_payment.invoice import MARK, PROOF_MESSAGE

STATUSES = {
	"pending": rules.PENDING_VERIFY_STATUSES,
	"verified": ("Terverifikasi",),
	"rejected": ("Ditolak",),
}
STATUSES["all"] = STATUSES["pending"] + STATUSES["verified"] + STATUSES["rejected"]


def _company_stops(company, statuses, fields, trip_fields=()):
	stops = frappe.get_all(
		STOP, filters={"status_verifikasi_bayar": ["in", statuses]},
		fields=["parent", "reference_doctype", "reference_name", "status_verifikasi_bayar", *fields],
		parent_doctype=TRIP, order_by="modified desc, name asc",
	)
	if not stops:
		return []
	trips = {r["name"]: r for r in frappe.get_all(
		TRIP, filters={"company": company, "name": ["in", list({r["parent"] for r in stops})]},
		fields=["name", *trip_fields],
	)}
	return [(stop, trips[stop["parent"]]) for stop in stops if stop["parent"] in trips]


def _payment_preview(rows, company):
	for kind, fields in (("Sales Order", ["advance_paid", "status", "per_billed"]), ("Sales Invoice", ["outstanding_amount", "is_return"])):
		selected = [r for r in rows if r["reference_doctype"] == kind and r["status_verifikasi_bayar"] in rules.PENDING_VERIFY_STATUSES]
		if not selected:
			continue
		names = [row["reference_name"] for row in selected]
		docs = {r["name"]: r for r in frappe.get_all(
			kind, filters={"name": ["in", names], "company": company},
			fields=["name", "grand_total", "rounded_total", "docstatus", *fields],
		)}
		if kind == "Sales Invoice":
			_attach_taxes(docs)
		for row in selected:
			doc = docs.get(row["reference_name"])
			if doc:
				total, _, row["sisa_tagihan"] = _balance(kind, doc)
				row["total_belanja"] = settle.total_belanja_of(doc) if kind == "Sales Invoice" else total


def _attach_taxes(invoices):
	# Batas minimal biaya memakai total belanja tanpa biaya DP lama, seperti saat verifikasi.
	if not invoices:
		return
	for tax in frappe.get_all(
		"Sales Taxes and Charges", filters={"parenttype": "Sales Invoice", "parent": ["in", list(invoices)]},
		fields=["parent", "tax_amount", MARK], parent_doctype="Sales Invoice",
	):
		invoices[tax["parent"]].setdefault("taxes", []).append(tax)


@frappe.whitelist(methods=["GET"])
def list_pending_settlements(status: str = "pending", search: str = "", limit_start: int = 0, limit_page_length: int = 20) -> dict:
	shift = settle.find_open_shift()
	verifier = settings.is_verifikator()
	if frappe.session.user == "Guest" or not (verifier or shift):
		frappe.throw("Anda tidak berhak melihat setoran pengiriman.", frappe.PermissionError)
	if status not in STATUSES:
		frappe.throw("Status setoran tidak valid.")
	company = orders._company(shift)
	summary = dict(pending_count=0, cash_count=0, cash_total=0, transfer_count=0, transfer_total=0, review_count=0)
	if not verifier:
		return {
			"rows": [], "total_count": 0, "summary": summary, "can_verify": False,
			"modes": [], "cashiers": [], "cash": [], "payment_rules": [],
			"currency": frappe.get_cached_value("Company", company, "default_currency") or "IDR",
		}
	statuses = STATUSES["pending"] if status == "pending" else STATUSES["all"]
	stops = _company_stops(
		company, statuses,
		["name", "customer", "customer_name", "total_nota", "sisa_tagihan", "metode_bayar_lapangan",
		 "mode_of_payment", "nominal_lapangan", "biaya_metode", "foto_bukti_bayar", "catatan_verifikasi", "payment_entry"],
		["tanggal", "driver_nama", "plat_nomor"],
	)
	rows = []
	query = (search or "").strip().casefold()
	for stop, trip in stops:
		state = stop["status_verifikasi_bayar"]
		if state in rules.PENDING_VERIFY_STATUSES:
			summary["pending_count"] += 1
			summary["review_count"] += int(state == "Perlu Tinjau")
			method = stop.get("metode_bayar_lapangan")
			if method in ("Cash", "Transfer"):
				summary[f"{method.lower()}_count"] += 1
				summary[f"{method.lower()}_total"] += flt(stop.get("nominal_lapangan"))
		if state not in STATUSES[status]:
			continue
		row = {**trip, **stop, "ekspedisi": stop["parent"], "stop_name": stop["name"]}
		if query and not any(query in (row.get(k) or "").casefold() for k in (
			"ekspedisi", "driver_nama", "plat_nomor", "reference_name", "customer", "customer_name",
		)):
			continue
		row["proof_image_url"] = (
			"/api/method/inkasakti_theme.delivery.settlement.get_proof_image?" + urlencode({"stop_name": stop["name"]})
			if stop.get("foto_bukti_bayar") else ""
		)
		rows.append(row)
	start = max(cint(limit_start), 0)
	length = min(max(cint(limit_page_length) or 20, 1), 100)
	page = rows[start:start + length]
	_payment_preview(page, company)
	return {
		"rows": page, "total_count": len(rows), "summary": summary,
		"can_verify": verifier, "modes": settle._modes(shift) if shift else [], "cashiers": settle._cashiers(),
		"cash": payment_settings.cash_modes(), "payment_rules": payment_settings.as_client(payment_settings.load())["rules"],
		"currency": frappe.get_cached_value("Company", company, "default_currency") or "IDR",
	}


@frappe.whitelist(methods=["GET"])
def get_proof_image(stop_name: str):
	if frappe.session.user == "Guest" or not (settings.is_verifikator() or settings.is_tim()):
		frappe.throw("Anda tidak berhak melihat bukti pembayaran.", frappe.PermissionError)
	url = frappe.db.get_value(STOP, stop_name, "foto_bukti_bayar")
	if not url:
		frappe.throw("Foto bukti pembayaran tidak ditemukan.")
	return get_private_image(url)


def _require_verifier():
	if frappe.session.user == "Guest" or not settings.is_verifikator():
		frappe.throw("Anda tidak berhak memverifikasi setoran pengiriman.", frappe.PermissionError)


def _lock_stop(stop_name):
	# Kunci induk dahulu, mengikuti urutan saat ekspedisi menyimpan tabel anak.
	parent = frappe.db.get_value(STOP, stop_name, "parent")
	if not parent:
		frappe.throw("Tujuan pengiriman tidak ditemukan.")
	trip = frappe.db.get_value(TRIP, parent, ["company", "driver_user", "helper_user"], as_dict=True, for_update=True)
	stop = frappe.get_doc(STOP, stop_name, for_update=True)
	if not trip or stop.get("parent") != parent:
		frappe.throw("Ekspedisi sudah berubah. Muat ulang daftar setoran.")
	if stop.get("payment_entry") or stop.get("status_verifikasi_bayar") not in rules.PENDING_VERIFY_STATUSES:
		frappe.throw("Setoran ini sudah diproses.")
	return stop, trip


def _record_decision(stop, status, note, **values):
	combined = "\n".join(filter(None, [stop.get("catatan_verifikasi"), (note or "").strip()]))
	frappe.db.set_value(STOP, stop.name, {
		"status_verifikasi_bayar": status, "catatan_verifikasi": combined,
		"diverifikasi_oleh": frappe.session.user, "diverifikasi_pada": now_datetime(), **values,
	})


@frappe.whitelist(methods=["POST"])
def verify_settlement(
	stop_name: str, mode_of_payment: str, amount: float, kasir_bertugas: str | None = None, catatan: str = "",
) -> dict:
	_require_verifier()
	shift = settle._open_shift()
	stop, trip = _lock_stop(stop_name)
	if trip.get("company") != shift.get("company"):
		frappe.throw("Ekspedisi ini milik perusahaan lain.")
	if frappe.session.user in (trip.get("driver_user"), trip.get("helper_user")) and "System Manager" not in frappe.get_roles():
		frappe.throw("Sopir atau helper tidak boleh memverifikasi setoran sendiri.", frappe.PermissionError)
	if not orders._valid_number(amount) or amount <= 0:
		frappe.throw("Nominal setoran harus lebih dari nol.")
	kind = stop.get("reference_doctype")
	if kind not in ("Sales Invoice", "Sales Order"):
		frappe.throw("Jenis nota pengiriman tidak valid.")
	doc = frappe.get_doc(kind, stop.get("reference_name"), for_update=True)
	if kind == "Sales Invoice":
		settle._check(doc, shift)
		remaining = settle.outstanding_of(doc)
		total = settle.total_belanja_of(doc)
		precision = cint(doc.precision("grand_total"))
		cashiers = settle._cashiers()
		if cashiers and kasir_bertugas not in cashiers:
			frappe.throw("Pilih kasir bertugas.")
		row, = settle._clean_rows([{"mode_of_payment": mode_of_payment, "amount": amount}], settle._modes(shift))
	else:
		total, _, remaining = orders._payable_balance(doc, shift)
		if flt(doc.get("per_billed")) != 0:
			frappe.throw("Pesanan sudah ditagih. Lunasi melalui Sales Invoice.")
		cfg = orders._cfg()
		orders._akun_dp(cfg)
		precision = 0
		amount = orders._dp_amount(shift, mode_of_payment, kasir_bertugas, amount)
		row = frappe._dict(mode_of_payment=mode_of_payment, amount=amount)
	change = settle._take_change([row], remaining)
	ps = payment_settings.load()
	proof_url = stop.get("foto_bukti_bayar")
	rule = ps.rules.get(mode_of_payment)
	if proof_url and (not proof_url.startswith("/private/files/") or not frappe.db.exists("File", {"file_url": proof_url, "is_private": 1})):
		frappe.throw("Foto bukti pembayaran tidak ditemukan.")
	if rule and rule.wajib_foto and not proof_url:
		frappe.throw(PROOF_MESSAGE.format(mode_of_payment))
	biaya, description = rules.compute_delivery_fee(total, row.amount, mode_of_payment, ps.rules, precision)
	if biaya and not ps.akun_biaya:
		frappe.throw("Isi Akun Biaya di Inkasakti POS Settings.")
	fee = FeeLine(mode_of_payment, row.amount, biaya, description)
	if kind == "Sales Invoice":
		entry = settle._receive(doc, shift, row, fee, ps.akun_biaya, kasir_bertugas, proof_url=proof_url, ekspedisi_stop=stop_name)
	else:
		entry = orders._submit_dp(
			doc, shift, cfg, row.amount, mode_of_payment, kasir_bertugas,
			proof_url=proof_url, fee=fee, akun_biaya=ps.akun_biaya, ekspedisi_stop=stop_name,
		).name
	_record_decision(stop, "Terverifikasi", catatan, payment_entry=entry, biaya_metode=biaya, mode_of_payment=mode_of_payment)
	return {"payment_entry": entry, "stop_name": stop_name, "biaya": biaya, "change": change}


@frappe.whitelist(methods=["POST"])
def reject_settlement(stop_name: str, alasan: str) -> dict:
	_require_verifier()
	alasan = (alasan or "").strip()
	if not alasan:
		frappe.throw("Isi alasan penolakan.")
	stop, trip = _lock_stop(stop_name)
	if trip.get("company") != orders._company(settle.find_open_shift()):
		frappe.throw("Ekspedisi ini milik perusahaan lain.")
	if frappe.session.user in (trip.get("driver_user"), trip.get("helper_user")) and "System Manager" not in frappe.get_roles():
		frappe.throw("Sopir atau helper tidak boleh menolak setoran sendiri.", frappe.PermissionError)
	_record_decision(stop, "Ditolak", alasan)
	return {"stop_name": stop_name, "status_verifikasi_bayar": "Ditolak"}


def on_payment_entry_cancel(doc, method=None) -> None:
	name = doc.get("custom_ik_ekspedisi_stop")
	if not name:
		return
	stop = frappe.db.get_value(
		STOP, name, ["payment_entry", "metode_bayar_lapangan", "catatan_verifikasi"], as_dict=True, for_update=True,
	)
	if not stop or stop.get("payment_entry") != doc.name:
		return
	status = "Tunai di Sopir" if stop.get("metode_bayar_lapangan") == "Cash" else "Menunggu Verifikasi"
	note = f"Payment Entry {doc.name} dibatalkan oleh {frappe.session.user}."
	frappe.db.set_value(STOP, name, {
		"status_verifikasi_bayar": status, "payment_entry": None, "diverifikasi_oleh": None, "diverifikasi_pada": None,
		"catatan_verifikasi": "\n".join(filter(None, (stop.get("catatan_verifikasi"), note))),
	})

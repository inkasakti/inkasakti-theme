"""Pekerjaan tukang (tahap, kendala, laporan) dan keputusan penerima hasil (ACC)."""

import frappe
from frappe import _
from frappe.utils import cint, flt, now_datetime

from inkasakti_theme.pesanan import kesiapan, rules, settings
from inkasakti_theme.pesanan.inti import KARTU, LAPORAN, PENERIMAAN, catat, klaim, kunci_kartu, muat, simpan
from inkasakti_theme.pesanan.produksi import cari_tugas, daftar_laporan, detail, detail_tukang, hitung_penerimaan
from inkasakti_theme.pos_payment.proof import store_proof


def _milik_sendiri(doc, penugasan):
	"""Tugas milik tukang yang masuk; admin dan tester boleh mewakili."""
	me = settings.tukang_saya()
	tugas = cari_tugas(doc, penugasan, aktif=False)
	if tugas.tukang != me and not settings.is_istimewa():
		raise frappe.PermissionError
	return tugas


def _kunci_tugas(pesanan, penugasan):
	if not settings.tukang_saya() and not settings.is_istimewa():
		frappe.throw(_("Akun ini belum terhubung ke profil tukang aktif."), frappe.PermissionError)
	doc = kunci_kartu(pesanan)
	_milik_sendiri(doc, penugasan)
	return doc, cari_tugas(doc, penugasan)


def _ulang(lama, penugasan):
	return detail_tukang(lama.pesanan, _milik_sendiri(muat(KARTU, lama.pesanan), penugasan).tukang)


def _ringkas(chosen):
	return ", ".join(f"{qty} {row.satuan} {row.uraian or ''}".strip() for row, qty in chosen)


@frappe.whitelist(methods=["GET"])
def list_reports(status: str = "Menunggu") -> list[dict]:
	settings.require_manajer()
	rows = daftar_laporan({"status": status} if status else {}, None if status == "Menunggu" else 100)
	if not rows:
		return []
	cards = {c["name"]: c for c in frappe.get_all(KARTU, filters={"name": ["in", list({r["pesanan"] for r in rows})]},
		fields=["name", "model", "kategori"])}
	for row in rows:
		row.update(model=cards[row["pesanan"]]["model"], kategori=cards[row["pesanan"]]["kategori"])
	return rows


# --- tukang ---


@frappe.whitelist(methods=["POST"])
def set_stage(pesanan: str, penugasan: str, tahap: str, client_key: str) -> dict:
	log, lama = klaim("Tahap", client_key)
	if lama:
		return _ulang(lama, penugasan)
	doc, tugas = _kunci_tugas(pesanan, penugasan)
	pilihan = settings.load().daftar_tahap_kerja
	if rules.pilihan(tahap, pilihan, "Tahap") == pilihan[0]:
		frappe.throw(_("Pilih tahap pekerjaan yang sudah dimulai."))
	tugas.tahap = tahap
	tugas.mulai_pada = tugas.mulai_pada or now_datetime()
	rules.hitung_kartu(doc)
	simpan(doc)
	catat(log, doc, f"{tugas.tukang_nama}: {tahap}", pesanan)
	return detail_tukang(pesanan, tugas.tukang)


@frappe.whitelist(methods=["POST"])
def report_issue(pesanan: str, penugasan: str, kendala_jenis: str, kendala: str, client_key: str) -> dict:
	log, lama = klaim("Lapor kendala", client_key)
	if lama:
		return _ulang(lama, penugasan)
	doc, tugas = _kunci_tugas(pesanan, penugasan)
	tugas.kendala_jenis = rules.pilihan(kendala_jenis, rules.KENDALA_JENIS, "Jenis kendala")
	tugas.kendala = rules.teks(kendala, "Kendala", wajib=True, maks=1000)
	tugas.kendala_pada = now_datetime()
	simpan(doc)
	catat(log, doc, f"{tugas.tukang_nama}: {kendala_jenis}. {tugas.kendala}", pesanan)
	return detail_tukang(pesanan, tugas.tukang)


@frappe.whitelist(methods=["POST"])
def resolve_issue(pesanan: str, penugasan: str, client_key: str, catatan: str = "") -> dict:
	manager = settings.is_manajer()
	log, lama = klaim("Kendala selesai", client_key)
	if lama:
		return detail(lama.pesanan) if manager else _ulang(lama, penugasan)
	if manager:
		doc = kunci_kartu(pesanan)
		tugas = cari_tugas(doc, penugasan)
	else:
		doc, tugas = _kunci_tugas(pesanan, penugasan)
	if not tugas.kendala:
		frappe.throw(_("Tidak ada kendala terbuka pada tugas ini."))
	note = f"{tugas.tukang_nama}: {tugas.kendala} {rules.teks(catatan, 'Catatan', maks=500)}".strip()
	tugas.kendala_jenis, tugas.kendala, tugas.kendala_pada = "", "", None
	simpan(doc)
	catat(log, doc, note, pesanan)
	return detail(pesanan) if manager else detail_tukang(pesanan, tugas.tukang)


@frappe.whitelist(methods=["POST"])
def report_result(
	pesanan: str, penugasan: str, hasil: list | str, client_key: str, catatan: str = "", foto_data_url: str | None = None,
) -> dict:
	log, lama = klaim("Lapor hasil", client_key)
	if lama:
		return _ulang(lama, penugasan)
	if settings.load().wajib_foto_hasil and not foto_data_url:
		frappe.throw(_("Foto hasil wajib dilampirkan."))
	doc, tugas = _kunci_tugas(pesanan, penugasan)
	rows = {row.kode: row for row in doc.baris if row.penugasan == penugasan}
	chosen = rules.pilih_hasil(rules.daftar(hasil, "Hasil"), rows, rules.sisa_baris)
	report = frappe.get_doc({
		"doctype": LAPORAN, "company": doc.company, "pesanan": doc.name, "penugasan": penugasan, "tukang": tugas.tukang,
		"tukang_nama": tugas.tukang_nama, "status": "Menunggu", "catatan": rules.teks(catatan, "Catatan", maks=1000),
		"dilaporkan_oleh": frappe.session.user, "dilaporkan_pada": now_datetime(),
		"hasil": [{"baris": row.kode, "jenis": row.jenis, "uraian": row.uraian, "satuan": row.satuan, "qty": qty,
			"qty_diterima": 0, "qty_dikembalikan": 0} for row, qty in chosen],
	}).insert(ignore_permissions=True)
	if foto_data_url:
		report.foto = store_proof(foto_data_url, "hasil", LAPORAN, report.name)
		simpan(report)
	for row, qty in chosen:
		row.qty_dilaporkan = cint(row.qty_dilaporkan) + qty
	tugas.mulai_pada = tugas.mulai_pada or now_datetime()
	rules.hitung_kartu(doc)
	simpan(doc)
	catat(log, report, f"{tugas.tukang_nama}: {_ringkas(chosen)}", doc.name)
	return detail_tukang(doc.name, tugas.tukang)


# --- penerima hasil ---


def _kunci_laporan(laporan):
	pesanan = laporan and frappe.db.get_value(LAPORAN, laporan, "pesanan")
	if not pesanan:
		frappe.throw(_("Laporan tidak ditemukan."), frappe.DoesNotExistError)
	return kunci_kartu(pesanan), muat(LAPORAN, laporan, lock=True)


def _kunci_menunggu(laporan):
	doc, report = _kunci_laporan(laporan)
	if report.status != "Menunggu":
		frappe.throw(_("Laporan ini sudah diputuskan."))
	return doc, report


def _simpan_keputusan(doc, report):
	report.status = rules.status_laporan(report.hasil)
	simpan(report)
	rules.hitung_kartu(doc)
	simpan(doc)
	kesiapan.sync(doc.sales_order)


@frappe.whitelist(methods=["POST"])
def accept_result(laporan: str, client_key: str, hasil: list | str | None = None, catatan: str = "") -> dict:
	settings.require_penerima_hasil()
	log, lama = klaim("Terima hasil", client_key)
	if lama:
		return detail(lama.pesanan)
	doc, report = _kunci_menunggu(laporan)
	pending = {row.baris: row for row in report.hasil}
	requested = [{"baris": k, "qty": rules.sisa_laporan(r)} for k, r in pending.items()] if hasil is None else rules.daftar(hasil, "Hasil")
	chosen = rules.pilih_hasil(requested, pending, rules.sisa_laporan)
	rows = {row.kode: row for row in doc.baris}
	receipt = frappe.get_doc({
		"doctype": PENERIMAAN, "company": doc.company, "laporan": report.name, "pesanan": doc.name, "penugasan": report.penugasan,
		"tukang": report.tukang, "tukang_nama": report.tukang_nama, "model": doc.model, "sales_order": doc.sales_order, "status": "Diterima",
		"catatan": rules.teks(catatan, "Catatan", maks=1000), "diterima_oleh": frappe.session.user, "diterima_pada": now_datetime(),
		"hasil": [{"baris": row.baris, "jenis": row.jenis, "uraian": row.uraian, "satuan": row.satuan, "qty": qty,
			"tarif": flt(rows[row.baris].tarif)} for row, qty in chosen],
	})
	hitung_penerimaan(receipt)
	receipt.insert(ignore_permissions=True)
	for row, qty in chosen:
		row.qty_diterima = cint(row.qty_diterima) + qty
		rows[row.baris].qty_dilaporkan -= qty
		rows[row.baris].qty_diterima = cint(rows[row.baris].qty_diterima) + qty
	_simpan_keputusan(doc, report)
	catat(log, receipt, f"{report.tukang_nama}: {_ringkas(chosen)}", doc.name)
	return detail(doc.name)


@frappe.whitelist(methods=["POST"])
def return_report(laporan: str, alasan: str, client_key: str) -> dict:
	settings.require_penerima_hasil()
	log, lama = klaim("Kembalikan laporan", client_key)
	if lama:
		return detail(lama.pesanan)
	doc, report = _kunci_menunggu(laporan)
	report.alasan = rules.teks(alasan, "Alasan", wajib=True, maks=500)
	rows = {row.kode: row for row in doc.baris}
	returned = [(row, rules.sisa_laporan(row)) for row in report.hasil if rules.sisa_laporan(row)]
	for row, qty in returned:
		row.qty_dikembalikan = cint(row.qty_dikembalikan) + qty
		rows[row.baris].qty_dilaporkan -= qty
	_simpan_keputusan(doc, report)
	catat(log, report, f"{report.tukang_nama}: {_ringkas(returned)}. {report.alasan}", doc.name)
	return detail(doc.name)


@frappe.whitelist(methods=["POST"])
def cancel_receipt(penerimaan: str, alasan: str, client_key: str) -> dict:
	settings.require_penerima_hasil()
	log, lama = klaim("Batalkan penerimaan", client_key)
	if lama:
		return detail(lama.pesanan)
	doc, report = _kunci_laporan(frappe.db.get_value(PENERIMAAN, penerimaan, "laporan"))
	receipt = muat(PENERIMAAN, penerimaan, lock=True)
	if receipt.status != "Diterima":
		frappe.throw(_("Penerimaan ini sudah masuk rekap atau dibatalkan."))
	alasan = rules.teks(alasan, "Alasan", wajib=True, maks=500)
	receipt.status = "Dibatalkan"
	receipt.catatan = f"{receipt.catatan or ''}\nDibatalkan: {alasan}".strip()
	simpan(receipt)
	rows, reported = {row.kode: row for row in doc.baris}, {row.baris: row for row in report.hasil}
	for row in receipt.hasil:
		reported[row.baris].qty_diterima -= row.qty
		rows[row.baris].qty_diterima -= row.qty
		rows[row.baris].qty_dilaporkan = cint(rows[row.baris].qty_dilaporkan) + row.qty
	_simpan_keputusan(doc, report)
	catat(log, receipt, f"{receipt.tukang_nama}: {alasan}", doc.name)
	return detail(doc.name)

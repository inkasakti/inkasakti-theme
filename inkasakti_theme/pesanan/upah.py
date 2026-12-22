"""Rekap berkala, dana dari Accounting, dan pembayaran aktual per tukang.

Pengajuan dana, dana diterima, dan pembayaran dicatat terpisah. Modul ini tidak membuat jurnal:
akun upah dan kas belum ditetapkan, jadi Accounting mengisi nomor buktinya di `referensi`.
"""

from collections import defaultdict
from datetime import date

import frappe
from frappe import _
from frappe.utils import cint, convert_utc_to_system_timezone, flt, getdate, now_datetime

from inkasakti_theme.pesanan import rules, settings
from inkasakti_theme.pesanan.inti import HASIL, MUTASI, PENERIMAAN, REKAP, SLIP, anak, catat, company, klaim, muat, simpan
from inkasakti_theme.pesanan.produksi import daftar_penerimaan

BATAL = "Dibatalkan"
REKAP_FIELDS = ["name", "tanggal", "total", "dana_diterima", "dibayar", "status_dana", "status_bayar", "diajukan_oleh", "diajukan_pada"]
SLIP_FIELDS = ["name", "rekap", "tukang", "tukang_nama", "total", "dibayar", "status_bayar"]
SLIP_BARIS_FIELDS = ["penerimaan", "pesanan", "sales_order", "model", "jenis", "uraian", "satuan", "qty", "tarif", "jumlah"]
MUTASI_FIELDS = ["name", "jenis", "slip", "jumlah", "pada", "oleh", "penerima", "metode", "referensi", "catatan"]


def _tanggal(tanggal) -> date:
	hari = settings.load().hari_pembayaran
	if not tanggal:
		return rules.tanggal_rekap(rules.sekarang_wit().date(), hari)
	day = getdate(tanggal)
	if day != rules.tanggal_rekap(day, hari):
		frappe.throw(f"Tanggal rekap harus hari {hari}.")
	return day


def _filter_layak(tanggal, tarif_kosong=0) -> dict:
	# Hasil lama yang belum direkap ikut pembayaran berikutnya, sehingga tidak ada upah yang tertinggal.
	cfg = settings.load()
	batas = rules.batas_rekap_utc(tanggal, cfg.jam_tutup_rekap, cfg.perlakuan_laporan_terlambat)
	return {"company": company(), "status": "Diterima", "tarif_kosong": tarif_kosong,
		"diterima_pada": ["<", convert_utc_to_system_timezone(batas).replace(tzinfo=None)]}


def _baris_slip(receipt, hasil) -> list[dict]:
	return [{
		"penerimaan": receipt["name"], "pesanan": receipt["pesanan"], "sales_order": receipt.get("sales_order"), "model": receipt.get("model"),
		**{key: row[key] for key in ("jenis", "uraian", "satuan", "qty", "tarif", "jumlah")},
	} for row in hasil]


def _ringkasan(row) -> dict:
	batal = row["status_dana"] == BATAL
	return {
		**row, "sisa_dana": 0 if batal else flt(row["total"]) - flt(row["dana_diterima"]),
		"dana_dipegang": flt(row["dana_diterima"]) - flt(row["dibayar"]), "sisa_bayar": 0 if batal else flt(row["total"]) - flt(row["dibayar"]),
	}


def _slip(rows, mutasi) -> list[dict]:
	baris = anak(SLIP + " Baris", SLIP, [row["name"] for row in rows], SLIP_BARIS_FIELDS)
	return [{
		**row, "sisa": 0 if row["status_bayar"] == BATAL else flt(row["total"]) - flt(row["dibayar"]),
		"baris": baris[row["name"]], "pembayaran": [m for m in mutasi if m["slip"] == row["name"]],
	} for row in rows]


def _detail(rekap) -> dict:
	doc = muat(REKAP, rekap)
	mutasi = frappe.get_all(MUTASI, filters={"rekap": rekap}, fields=MUTASI_FIELDS, order_by="pada asc, name asc")
	return {
		**_ringkasan({key: doc.get(key) for key in REKAP_FIELDS}),
		"slip": _slip(frappe.get_all(SLIP, filters={"rekap": rekap}, fields=SLIP_FIELDS, order_by="tukang_nama asc, name asc"), mutasi),
		"dana": [m for m in mutasi if m["jenis"] == "Dana"],
	}


# --- baca ---


@frappe.whitelist(methods=["GET"])
def preview_recap(tanggal: str | None = None) -> dict:
	settings.require_manajer()
	tanggal = _tanggal(tanggal)
	groups = {}
	for row in daftar_penerimaan(_filter_layak(tanggal)):
		group = groups.setdefault(row["tukang"], {"tukang": row["tukang"], "tukang_nama": row["tukang_nama"], "total": 0, "baris": []})
		group["total"] += flt(row["total"])
		group["baris"] += _baris_slip(row, row["hasil"])
	return {
		"tanggal": tanggal, "total": sum(g["total"] for g in groups.values()),
		"tukang": sorted(groups.values(), key=lambda g: g["tukang_nama"] or ""), "tarif_kosong": daftar_penerimaan(_filter_layak(tanggal, 1)),
	}


@frappe.whitelist(methods=["GET"])
def list_recaps(limit_start: int = 0, limit_page_length: int = 20) -> list[dict]:
	settings.require_rekap()
	return [_ringkasan(row) for row in frappe.get_all(REKAP, filters={"company": company()}, fields=REKAP_FIELDS,
		order_by="tanggal desc, creation desc", limit_start=max(cint(limit_start), 0), limit_page_length=min(max(cint(limit_page_length), 1), 100))]


@frappe.whitelist(methods=["GET"])
def get_recap(rekap: str) -> dict:
	settings.require_rekap()
	return _detail(rekap)


@frappe.whitelist(methods=["GET"])
def my_earnings() -> dict:
	me = settings.tukang_saya()
	if not me:
		if settings.is_istimewa():
			return {"belum_direkap": [], "total_belum_direkap": 0, "slip": []}
		frappe.throw(_("Akun ini belum terhubung ke profil tukang aktif."), frappe.PermissionError)
	pending = daftar_penerimaan({"tukang": me, "status": "Diterima"})
	rows = frappe.get_all(SLIP, filters={"tukang": me, "company": company(), "status_bayar": ["!=", BATAL]}, fields=SLIP_FIELDS, order_by="creation desc")
	mutasi, dates = [], {}
	if rows:
		mutasi = frappe.get_all(MUTASI, filters={"slip": ["in", [r["name"] for r in rows]]}, fields=MUTASI_FIELDS, order_by="pada asc, name asc")
		dates = {r["name"]: r["tanggal"] for r in frappe.get_all(REKAP, filters={"name": ["in", [r["rekap"] for r in rows]]}, fields=["name", "tanggal"])}
	return {
		"belum_direkap": pending, "total_belum_direkap": sum(flt(r["total"]) for r in pending),
		"slip": [{**slip, "tanggal": dates[slip["rekap"]]} for slip in _slip(rows, mutasi)],
	}


# --- mutasi ---


@frappe.whitelist(methods=["POST"])
def create_recap(tanggal: str, client_key: str) -> dict:
	settings.require_manajer()
	log, lama = klaim("Buat rekap", client_key)
	if lama:
		return {**_detail(lama.reference_name), "tarif_kosong": daftar_penerimaan(_filter_layak(getdate(tanggal), 1))}
	hari = _tanggal(tanggal)
	if not tanggal or hari > rules.sekarang_wit().date():
		frappe.throw(_("Rekap dibuat pada hari pembayaran tersebut atau sesudahnya."))
	# Rekap bersamaan menunggu di sini, lalu membaca status terbaru dan tidak menemukan hasil yang sama.
	receipts = frappe.db.get_values(PENERIMAAN, _filter_layak(hari), ["name", "pesanan", "sales_order", "model", "tukang", "tukang_nama", "total"],
		as_dict=True, order_by="name asc", for_update=True)
	if not receipts:
		frappe.throw(_("Tidak ada hasil diterima yang siap direkap."))
	hasil = anak(HASIL, PENERIMAAN, [r.name for r in receipts], ["baris", "jenis", "uraian", "satuan", "qty", "tarif", "jumlah"], lock=True)
	groups = defaultdict(list)
	for receipt in receipts:
		groups[receipt.tukang].append(receipt)
	rekap = frappe.get_doc({
		"doctype": REKAP, "company": company(), "tanggal": hari, "status_dana": "Draf", "status_bayar": "Belum Dibayar",
		"total": 0, "dana_diterima": 0, "dibayar": 0, "dibuat_oleh": frappe.session.user,
	}).insert(ignore_permissions=True)
	for tukang, mine in groups.items():
		rows = []
		for receipt in mine:
			for row, source in zip(_baris_slip(receipt, hasil[receipt.name]), hasil[receipt.name], strict=True):
				rows.append({**row, "kunci_alokasi": f"{receipt.name}:{source.baris}"})  # indeks unik: satu hasil, satu slip
		slip = frappe.get_doc({
			"doctype": SLIP, "company": company(), "rekap": rekap.name, "tukang": tukang, "tukang_nama": mine[0].tukang_nama,
			"status_bayar": "Belum Dibayar", "total": round(sum(flt(r["jumlah"]) for r in rows), 2), "dibayar": 0, "baris": rows,
		}).insert(ignore_permissions=True)
		rekap.total = round(rekap.total + slip.total, 2)
		for receipt in mine:
			frappe.db.set_value(PENERIMAAN, receipt.name, {"status": "Masuk Rekap", "slip": slip.name})
	simpan(rekap)
	catat(log, rekap, f"{rules.HARI[hari.weekday()]} {hari}: {len(groups)} tukang, total {rekap.total:.0f}")
	return {**_detail(rekap.name), "tarif_kosong": daftar_penerimaan(_filter_layak(hari, 1))}


@frappe.whitelist(methods=["POST"])
def cancel_recap(rekap: str, alasan: str, client_key: str) -> dict:
	settings.require_manajer()
	log, lama = klaim("Batalkan rekap", client_key)
	if lama:
		return _detail(lama.reference_name)
	doc = muat(REKAP, rekap, lock=True)
	if doc.status_dana not in ("Draf", "Diajukan") or flt(doc.dana_diterima) or flt(doc.dibayar):
		frappe.throw(_("Rekap yang sudah menerima dana atau dibatalkan tidak dapat dibatalkan."))
	doc.alasan_batal = rules.teks(alasan, "Alasan", wajib=True, maks=500)
	doc.status_dana = doc.status_bayar = BATAL
	simpan(doc)
	for found in frappe.db.get_values(SLIP, {"rekap": rekap}, ["name"], as_dict=True, order_by="name asc", for_update=True):
		slip = muat(SLIP, found.name, lock=True)
		slip.status_bayar = BATAL
		for row in slip.baris:
			row.kunci_alokasi = None
		simpan(slip)
		frappe.db.set_value(PENERIMAAN, {"slip": slip.name}, {"status": "Diterima", "slip": None})
	catat(log, doc, doc.alasan_batal)
	return _detail(rekap)


@frappe.whitelist(methods=["POST"])
def request_funds(rekap: str, client_key: str) -> dict:
	settings.require_manajer()
	log, lama = klaim("Ajukan dana", client_key)
	if lama:
		return _detail(lama.reference_name)
	doc = muat(REKAP, rekap, lock=True)
	if doc.status_dana != "Draf":
		frappe.throw(_("Dana rekap ini sudah diajukan atau rekap dibatalkan."))
	doc.status_dana, doc.diajukan_oleh, doc.diajukan_pada = "Diajukan", frappe.session.user, now_datetime()
	simpan(doc)
	catat(log, doc, f"{flt(doc.total):.0f}")
	return _detail(rekap)


def _mutasi(jenis, rekap, jumlah, penerima, metode, referensi, catatan, slip=None):
	return frappe.get_doc({
		"doctype": MUTASI, "company": rekap.company, "jenis": jenis, "rekap": rekap.name, "slip": slip, "jumlah": jumlah,
		"penerima": rules.teks(penerima, "Penerima", wajib=True), "metode": rules.teks(metode, "Metode"),
		"referensi": rules.teks(referensi, "Referensi"), "catatan": rules.teks(catatan, "Catatan", maks=1000),
		"oleh": frappe.session.user, "pada": now_datetime(),
	}).insert(ignore_permissions=True)


@frappe.whitelist(methods=["POST"])
def record_funds(
	rekap: str, jumlah: float, client_key: str, penerima: str | None = None, metode: str = "", referensi: str = "", catatan: str = "",
) -> dict:
	settings.require_accounting()
	log, lama = klaim("Serahkan dana", client_key)
	if lama:
		return _detail(lama.reference_name)
	doc = muat(REKAP, rekap, lock=True)
	if doc.status_dana not in ("Diajukan", "Diterima Sebagian"):
		frappe.throw(_("Rekap ini tidak sedang menunggu dana."))
	jumlah, sisa = rules.uang(jumlah, "Dana"), round(flt(doc.total) - flt(doc.dana_diterima), 2)
	if jumlah > sisa:
		frappe.throw(f"Dana melebihi sisa pengajuan {sisa:.0f}.")
	penerima = settings.valid_pic(penerima) if penerima else doc.diajukan_oleh
	if metode:
		rules.pilihan(metode, settings.load().daftar_metode_bayar, "Metode bayar")
	_mutasi("Dana", doc, jumlah, penerima, metode, referensi, catatan)
	doc.dana_diterima = round(flt(doc.dana_diterima) + jumlah, 2)
	doc.status_dana = "Diterima" if jumlah == sisa else "Diterima Sebagian"
	simpan(doc)
	catat(log, doc, f"{jumlah:.0f} kepada {penerima}")
	return _detail(rekap)


@frappe.whitelist(methods=["POST"])
def pay_tukang(
	slip: str, jumlah: float, client_key: str, metode: str = "", penerima: str = "", referensi: str = "", catatan: str = "",
) -> dict:
	settings.require_manajer()
	log, lama = klaim("Bayar tukang", client_key)
	if lama:
		return _detail(lama.reference_name)
	rekap = frappe.db.get_value(SLIP, slip, "rekap")
	if not rekap:
		frappe.throw(_("Slip tidak ditemukan."), frappe.DoesNotExistError)
	doc = muat(REKAP, rekap, lock=True)
	row = muat(SLIP, slip, lock=True)
	pilihan = settings.load().daftar_metode_bayar
	metode = rules.pilihan(metode or pilihan[0], pilihan, "Metode bayar")
	jumlah = rules.uang(jumlah, "Pembayaran")
	sisa, dana = round(flt(row.total) - flt(row.dibayar), 2), round(flt(doc.dana_diterima) - flt(doc.dibayar), 2)
	if row.status_bayar == BATAL or jumlah > sisa:
		frappe.throw(f"Pembayaran melebihi sisa upah {row.tukang_nama}.")
	if jumlah > dana:
		frappe.throw(f"Dana yang dipegang tinggal {dana:.0f}.")
	_mutasi("Pembayaran", doc, jumlah, penerima or row.tukang_nama, metode, referensi, catatan, slip)
	row.dibayar = round(flt(row.dibayar) + jumlah, 2)
	row.status_bayar = rules.status_bayar(row.total, row.dibayar)
	simpan(row)
	doc.dibayar = round(flt(doc.dibayar) + jumlah, 2)
	doc.status_bayar = rules.status_bayar(doc.total, doc.dibayar)
	simpan(doc)
	if row.status_bayar == "Lunas":
		frappe.db.set_value(PENERIMAAN, {"slip": slip}, "status", "Dibayar")
	catat(log, doc, f"{row.tukang_nama}: {jumlah:.0f} {metode}")
	return _detail(rekap)

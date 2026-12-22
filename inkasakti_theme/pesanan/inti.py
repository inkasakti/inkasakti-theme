"""Kunci permintaan, penguncian baris, dan jejak audit yang dipakai seluruh mutasi Pesanan.

Urutan kunci basis data: log, tukang, Sales Order, kartu, laporan, rekap, slip, penerimaan.
Pertahankan urutan ini agar dua permintaan bersamaan tidak saling menunggu.
"""

import re

import frappe
from frappe import _
from frappe.utils import now_datetime

from inkasakti_theme.custom_order.orders import _company as default_company
from inkasakti_theme.pesanan.settings import TUKANG  # noqa: F401 - satu tempat untuk nama DocType

KARTU = "Inkasakti Pesanan Produksi"
PENUGASAN = "Inkasakti Penugasan"
BARIS = PENUGASAN + " Baris"
HASIL = "Inkasakti Hasil Baris"
LAPORAN = "Inkasakti Laporan Produksi"
PENERIMAAN = "Inkasakti Penerimaan Hasil"
REKAP = "Inkasakti Rekap Upah"
SLIP = "Inkasakti Slip Upah"
MUTASI = "Inkasakti Mutasi Upah"
LOG = "Inkasakti Pesanan Log"


def company() -> str:
	return default_company(None)


def _tercatat(aksi, client_key):
	row = frappe.db.get_value(LOG, client_key, ["aksi", "oleh", "reference_doctype", "reference_name", "pesanan"], as_dict=True)
	if not row:
		return None
	if row.aksi != aksi or row.oleh != frappe.session.user:
		frappe.throw(_("client_key sudah dipakai untuk permintaan lain."))
	return row


def klaim(aksi: str, client_key: str):
	"""Kembalikan (log, None) untuk permintaan baru, atau (None, catatan) bila kunci ini sudah berhasil dicatat.

	Log disimpan sebelum mutasi dalam transaksi yang sama. Permintaan kembar menunggu di primary key
	sampai yang pertama commit, lalu membaca hasilnya. Mutasi yang gagal ikut membatalkan log.
	"""
	if not isinstance(client_key, str) or not re.fullmatch(r"[A-Za-z0-9_-]{8,140}", client_key):
		frappe.throw(_("client_key wajib berisi 8 sampai 140 huruf, angka, tanda hubung, atau garis bawah."))
	lama = _tercatat(aksi, client_key)
	if lama:
		return None, lama
	log = frappe.get_doc({"doctype": LOG, "client_key": client_key, "aksi": aksi, "oleh": frappe.session.user, "pada": now_datetime()})
	try:
		log.insert(ignore_permissions=True)
	except frappe.DuplicateEntryError:
		frappe.db.rollback()  # belum ada mutasi; mulai snapshot baru agar log pemenang terbaca
		frappe.clear_messages()
		lama = _tercatat(aksi, client_key)
		if not lama:
			raise
		return None, lama
	return log, None


def catat(log, doc, detail="", pesanan=None) -> None:
	log.update({"reference_doctype": doc.doctype, "reference_name": doc.name, "pesanan": pesanan, "detail": detail})
	log.save(ignore_permissions=True)


def simpan(doc):
	return doc.save(ignore_permissions=True)


def muat(doctype, name, *, lock=False):
	doc = frappe.get_doc(doctype, name, for_update=lock)
	if doc.company != company():
		raise frappe.PermissionError
	return doc


def kunci_kartu(pesanan):
	"""Kunci Sales Order asal dahulu: kesiapan kirim dan aturan satu tukang sofa berlaku lintas kartu."""
	sales_order = frappe.db.get_value(KARTU, pesanan, "sales_order")
	if sales_order:
		frappe.db.get_value("Sales Order", sales_order, "name", for_update=True)
	return muat(KARTU, pesanan, lock=True)


def anak(doctype, parenttype, parents, fields, *, lock=False) -> dict:
	"""Baris tabel anak dikelompokkan per induk. `lock` membaca data terbaru, bukan snapshot transaksi."""
	grouped = {name: [] for name in parents}
	if grouped:
		for row in frappe.db.get_values(
			doctype, {"parent": ["in", list(grouped)], "parenttype": parenttype}, ["parent", *fields],
			as_dict=True, order_by="idx asc", for_update=lock,
		):
			grouped[row.parent].append(row)
	return grouped

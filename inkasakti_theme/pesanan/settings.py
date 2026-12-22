"""Pengaturan, peran, dan hak akses aplikasi Pesanan. Semua akses di sini milik aplikasi; tidak ada role ERP yang diberikan."""

from dataclasses import dataclass

import frappe
from frappe.utils import cint, getdate

from inkasakti_theme.pesanan import rules

DOCTYPE = "Inkasakti Pesanan Settings"
TUKANG = "Inkasakti Tukang"
ROLE_MANAJER = "Manajer Pesanan"
ROLE_TUKANG = "Tukang Borongan"
ROLE_ACCOUNTING = "Accounting Pesanan"
ROLE_TESTER = "Tester Pesanan"
PERAN_BAWAAN = {
	"peran_manajer_pesanan": (ROLE_MANAJER,),
	"peran_tukang": (ROLE_TUKANG,),
	"peran_accounting": (ROLE_ACCOUNTING, "Accounts Manager"),
}
BAWAAN = {
	"hari_pembayaran": "Sabtu",
	"perlakuan_laporan_terlambat": rules.TERLAMBAT[0],
	"daftar_metode_bayar": "Tunai\nTransfer",
	"satu_tukang_per_sofa": 1,
	"wajib_foto_referensi": 0,
	"wajib_foto_hasil": 0,
	"daftar_tahap_kerja": "Belum Mulai\nPotong\nJahit\nPerakitan",
	"satuan_default_sofa_promo": "Set",
	"satuan_default_sofa_custom": "Dudukan",
	"satuan_default_dipan": "Unit",
}


def _pilih(field, options, label):
	return lambda value: rules.pilihan(value or BAWAAN[field], options, label)


def _daftar(field, label, minimal=1):
	return lambda value: rules.teks_baris(value, label, BAWAAN[field], minimal)


def _centang(field):
	return lambda value: int(bool(cint(BAWAAN[field] if value is None else value)))


SATUAN_BAWAAN = ("Set", "Dudukan", "Unit")
# Field operasional yang boleh diubah manajer. Penerima hasil, peran, dan tester sengaja tidak ada di sini.
PEMBERSIH = {
	"hari_pembayaran": _pilih("hari_pembayaran", rules.HARI, "Hari pembayaran"),
	"jam_tutup_rekap": rules.jam,
	"perlakuan_laporan_terlambat": _pilih("perlakuan_laporan_terlambat", rules.TERLAMBAT, "Perlakuan laporan terlambat"),
	"daftar_metode_bayar": _daftar("daftar_metode_bayar", "Metode bayar"),
	"satu_tukang_per_sofa": _centang("satu_tukang_per_sofa"),
	"wajib_foto_referensi": _centang("wajib_foto_referensi"),
	"wajib_foto_hasil": _centang("wajib_foto_hasil"),
	"daftar_tahap_kerja": _daftar("daftar_tahap_kerja", "Tahap kerja", 2),
	"satuan_default_sofa_promo": _pilih("satuan_default_sofa_promo", SATUAN_BAWAAN, "Satuan bawaan sofa ready stock"),
	"satuan_default_sofa_custom": _pilih("satuan_default_sofa_custom", SATUAN_BAWAAN, "Satuan bawaan sofa custom"),
	"satuan_default_dipan": _pilih("satuan_default_dipan", SATUAN_BAWAAN, "Satuan bawaan dipan"),
	"gudang_bahan": lambda value: rules.teks(value, "Gudang bahan") or None,
	"gudang_barang_jadi": lambda value: rules.teks(value, "Gudang barang jadi") or None,
	"tanggal_mulai_antrean": lambda value: str(getdate(value)) if value else None,
}


def bersihkan(values: dict) -> dict:
	"""Validasi yang sama untuk formulir Desk dan /pesanan."""
	for field in values:
		if field not in PEMBERSIH:
			frappe.throw(f"Pengaturan {field} hanya dapat diubah System Manager di Desk.", frappe.PermissionError)
	return {field: PEMBERSIH[field](value) for field, value in values.items()}


@dataclass(frozen=True)
class PesananSettings:
	penerima_hasil: str
	hari_pembayaran: str
	jam_tutup_rekap: str
	perlakuan_laporan_terlambat: str
	daftar_tahap_kerja: tuple[str, ...]
	daftar_metode_bayar: tuple[str, ...]
	satu_tukang_per_sofa: bool
	wajib_foto_referensi: bool
	wajib_foto_hasil: bool
	satuan_default_sofa_promo: str
	satuan_default_sofa_custom: str
	satuan_default_dipan: str
	gudang_bahan: str
	gudang_barang_jadi: str
	tanggal_mulai_antrean: str | None
	peran_manajer: tuple[str, ...]
	peran_tukang: tuple[str, ...]
	peran_accounting: tuple[str, ...]
	tester: tuple[str, ...]


def load() -> PesananSettings:
	try:
		doc = frappe.get_cached_doc(DOCTYPE)
	except frappe.DoesNotExistError:  # DocType belum dimigrasi: pakai bawaan, tanpa penerima hasil dan tester
		doc = {}

	def nilai(field):
		return doc.get(field) or BAWAAN[field]

	def centang(field):
		return bool(PEMBERSIH[field](doc.get(field)))

	def isi(field, key):
		return tuple(row.get(key) for row in doc.get(field) or [] if row.get(key))

	def peran(field):
		return isi(field, "role") or PERAN_BAWAAN[field]

	start = doc.get("tanggal_mulai_antrean")
	return PesananSettings(
		penerima_hasil=doc.get("penerima_hasil") or "",
		hari_pembayaran=nilai("hari_pembayaran"),
		jam_tutup_rekap=(rules.jam(doc.get("jam_tutup_rekap")) or "").removesuffix(":00"),
		perlakuan_laporan_terlambat=nilai("perlakuan_laporan_terlambat"),
		daftar_tahap_kerja=tuple(rules.pisah(nilai("daftar_tahap_kerja"))),
		daftar_metode_bayar=tuple(rules.pisah(nilai("daftar_metode_bayar"))),
		satu_tukang_per_sofa=centang("satu_tukang_per_sofa"),
		wajib_foto_referensi=centang("wajib_foto_referensi"),
		wajib_foto_hasil=centang("wajib_foto_hasil"),
		satuan_default_sofa_promo=nilai("satuan_default_sofa_promo"),
		satuan_default_sofa_custom=nilai("satuan_default_sofa_custom"),
		satuan_default_dipan=nilai("satuan_default_dipan"),
		gudang_bahan=doc.get("gudang_bahan") or "",
		gudang_barang_jadi=doc.get("gudang_barang_jadi") or "",
		tanggal_mulai_antrean=str(start) if start else None,
		peran_manajer=peran("peran_manajer_pesanan"),
		peran_tukang=peran("peran_tukang"),
		peran_accounting=peran("peran_accounting"),
		tester=isi("pengguna_tester_aplikasi", "user"),
	)


def as_client() -> dict:
	cfg = load()
	return {
		**{field: getattr(cfg, field) for field in ("penerima_hasil", *PEMBERSIH)},
		"daftar_tahap_kerja": list(cfg.daftar_tahap_kerja), "daftar_metode_bayar": list(cfg.daftar_metode_bayar),
		"desk_settings_url": "/app/inkasakti-pesanan-settings",
	}


def _roles(user=None):
	user = user or frappe.session.user
	return set() if user == "Guest" else set(frappe.get_roles(user))


def is_istimewa(user=None) -> bool:
	user = user or frappe.session.user
	return user == "Administrator" or ROLE_TESTER in _roles(user) or (user != "Guest" and user in load().tester)


def is_manajer(user=None) -> bool:
	return is_istimewa(user) or not _roles(user).isdisjoint(load().peran_manajer)


def is_accounting(user=None) -> bool:
	return is_istimewa(user) or not _roles(user).isdisjoint(load().peran_accounting)


def is_penerima_hasil(user=None) -> bool:
	"""ACC terikat pada satu orang di pengaturan, dan orang itu harus tetap memegang peran manajer."""
	user = user or frappe.session.user
	if is_istimewa(user):
		return True
	cfg = load()
	return cfg.penerima_hasil == user and not _roles(user).isdisjoint(cfg.peran_manajer)


def bisa_tukang(user) -> bool:
	return not _roles(user).isdisjoint(load().peran_tukang)


def tukang_saya() -> str | None:
	user = frappe.session.user
	if not bisa_tukang(user):
		return None
	return frappe.db.get_value(TUKANG, {"user": user, "aktif": 1}, "name")


def _tolak(message):
	frappe.throw(message, frappe.PermissionError)


def require_manajer() -> None:
	if not is_manajer():
		_tolak("Hanya Manajer Pesanan yang dapat membuka bagian ini.")


def require_penerima_hasil() -> None:
	if not is_penerima_hasil():
		_tolak("Hanya penerima hasil yang ditunjuk di Inkasakti Pesanan Settings yang dapat memutuskan laporan.")


def require_accounting() -> None:
	if not is_accounting():
		_tolak("Hanya Accounting yang dapat mencatat penyerahan dana.")


def require_rekap() -> None:
	if not (is_manajer() or is_accounting()):
		_tolak("Anda tidak berhak melihat rekap upah.")


def require_pic(doc) -> None:
	require_manajer()
	if doc.pic != frappe.session.user and not is_istimewa():
		_tolak(f"Kartu {doc.name} dipegang PIC lain. Alihkan PIC terlebih dahulu.")


def manajer_aktif() -> list[dict]:
	"""Pengguna aktif yang benar-benar memegang role; Administrator dan tester tidak ikut otomatis."""
	users = frappe.get_all("Has Role", filters={"role": ["in", load().peran_manajer], "parenttype": "User"}, pluck="parent", parent_doctype="User")
	if not users:
		return []
	return [{"user": row["name"], "full_name": row.get("full_name") or row["name"]} for row in frappe.get_all(
		"User", filters={"name": ["in", users], "enabled": 1}, fields=["name", "full_name"], order_by="full_name asc")]


def valid_pic(user) -> str:
	if user not in {row["user"] for row in manajer_aktif()}:
		frappe.throw(f"Pilih PIC aktif dengan role {' atau '.join(load().peran_manajer)}.")
	return user

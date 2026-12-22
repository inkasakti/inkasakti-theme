"""Aturan jumlah, status, dan periode pembayaran tanpa akses basis data."""

import json
import math
import re
from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone

import frappe
from frappe import _

WIT = timezone(timedelta(hours=9))  # Asia/Jayapura, tanpa DST

JENIS = ("Ready Stock", "Custom")
KATEGORI = ("Sofa", "Dipan")
SATUAN = ("Set", "Dudukan", "Unit", "Buah")
BAHAN_STATUS = ("Belum Dicek", "Siap", "Kurang")
KENDALA_JENIS = ("Bahan", "Alat", "Spesifikasi", "Lainnya")
HARI = ("Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu")
TERLAMBAT = ("Masuk Periode Berikutnya", "Tetap Masuk Rekap Berjalan")
SELESAI, BATAL = "Hasil Diverifikasi", "Dibatalkan"

def pilihan(value, options, label):
	if value not in options:
		frappe.throw(f"{label} tidak valid. Pilih: {', '.join(options)}.")
	return value


def teks(value, label, *, wajib=False, maks=140):
	if value is None:
		value = ""
	if not isinstance(value, str) or len(value.strip()) > maks:
		frappe.throw(f"{label} tidak valid (maksimal {maks} karakter).")
	if wajib and not value.strip():
		frappe.throw(f"Isi {label.lower()}.")
	return value.strip()


def _angka(value, label):
	try:
		number = float("nan") if isinstance(value, bool) else float(value)
	except (TypeError, ValueError):
		number = float("nan")
	if not math.isfinite(number):
		frappe.throw(f"{label} tidak valid.")
	return number


def bulat(value, label="Jumlah", minimal=1) -> int:
	number = _angka(value, label)
	if number != int(number) or number < minimal:
		frappe.throw(f"{label} harus bilangan bulat minimal {minimal}.")
	return int(number)


def uang(value, label="Nominal", *, wajib=True) -> float:
	number = round(_angka(value, label), 2)
	if number < 0 or (wajib and not number):
		frappe.throw(f"{label} harus lebih dari nol.")
	return number


def daftar(value, label) -> list[dict]:
	if isinstance(value, str):
		try:
			value = json.loads(value)
		except ValueError:
			value = 0
	if value is None:
		return []
	if not isinstance(value, list) or not all(isinstance(row, dict) for row in value):
		frappe.throw(f"{label} tidak valid.")
	return value


def pisah(text) -> list[str]:
	"""Butir unik dari teks yang dipisah baris atau koma."""
	return list(dict.fromkeys(part.strip() for part in re.split(r"[\n,]", text or "") if part.strip()))


def teks_baris(value, label, bawaan, minimal=1) -> str:
	"""Rapikan daftar (list, JSON, atau teks) menjadi satu butir per baris. Kosong berarti bawaan."""
	if isinstance(value, str) and value.lstrip().startswith("["):
		try:
			value = json.loads(value)
		except ValueError:
			value = 0
	if isinstance(value, list) and all(isinstance(part, str) for part in value):
		value = "\n".join(value)
	if not isinstance(value, str | None):
		frappe.throw(f"{label} tidak valid.")
	parts = [teks(part, label) for part in pisah(value)] or pisah(bawaan)
	if len(parts) < minimal:
		frappe.throw(f"{label} harus berisi minimal {minimal} pilihan.")
	return "\n".join(parts)


def jam(value, label="Jam tutup rekap") -> str | None:
	"""Nilai kolom Time atau isian seperti "17.00 WIT" menjadi "HH:MM:SS"."""
	text = "" if value is None else str(value).strip()
	if not text:
		return None
	match = re.fullmatch(r"(\d{1,2})[:.](\d{2})(?:[:.](\d{2})(?:\.\d+)?)?(?:\s*WIT)?", text, re.I)
	hour, minute, second = (int(part or 0) for part in match.groups()) if match else (24, 0, 0)
	if hour > 23 or minute > 59 or second > 59:
		frappe.throw(f"{label} tidak valid. Contoh: 17:00.")
	return f"{hour:02}:{minute:02}:{second:02}"


# --- periode pembayaran ---


def sekarang_wit() -> datetime:
	return datetime.now(WIT)


def tanggal_rekap(hari: date, hari_pembayaran: str = "Sabtu") -> date:
	"""Hari pembayaran terdekat, dimulai dari `hari` itu sendiri."""
	return hari + timedelta(days=(HARI.index(hari_pembayaran) - hari.weekday()) % 7)


def tanggal_rekap_terakhir(hari: date, nama_hari: str = "Sabtu") -> date:
	"""Hari pembayaran terakhir yang sudah tiba, termasuk `hari` itu sendiri."""
	return hari - timedelta(days=(hari.weekday() - HARI.index(nama_hari)) % 7)


sabtu_pekan = tanggal_rekap


def batas_rekap_utc(tanggal: date, jam_tutup: str | None = None, terlambat: str = TERLAMBAT[0]) -> datetime:
	"""Hasil yang di-ACC sebelum batas ini ikut rekap. Tanpa jam tutup, batasnya akhir hari pembayaran WIT."""
	if jam_tutup and terlambat == TERLAMBAT[0]:
		batas = datetime.combine(tanggal, time.fromisoformat(jam_tutup), WIT)
	else:
		batas = datetime.combine(tanggal + timedelta(days=1), time(), WIT)
	return batas.astimezone(timezone.utc)


# --- jumlah per baris ---


def sisa_baris(row) -> int:
	return row.qty - (row.qty_dilaporkan or 0) - (row.qty_diterima or 0)


def sisa_laporan(row) -> int:
	return row.qty - (row.qty_diterima or 0) - (row.qty_dikembalikan or 0)


def pilih_hasil(hasil, tersedia: dict, sisa) -> list[tuple]:
	"""Cocokkan [{baris, qty}] dengan baris yang tersedia dan tolak jumlah melebihi sisa."""
	chosen, seen = [], set()
	for item in hasil:
		kode = item.get("baris")
		row = tersedia.get(kode) if isinstance(kode, str) else None
		if row is None or kode in seen:
			frappe.throw(_("Baris hasil tidak dikenal atau diisi dua kali."))
		seen.add(kode)
		qty = bulat(item.get("qty"), "Jumlah hasil", 0)
		if qty > sisa(row):
			frappe.throw(f"Jumlah {row.uraian or row.jenis} melebihi sisa {sisa(row)} {row.satuan}.")
		if qty:
			chosen.append((row, qty))
	if not chosen:
		frappe.throw(_("Isi minimal satu jumlah hasil."))
	return chosen


def status_laporan(rows) -> str:
	if any(sisa_laporan(row) for row in rows):
		return "Menunggu"
	if not any(row.qty_dikembalikan for row in rows):
		return "Diterima"
	return "Diterima Sebagian" if any(row.qty_diterima for row in rows) else "Dikembalikan"


def hitung_kartu(doc) -> None:
	"""Turunkan status penugasan, jumlah, dan status kartu dari baris hasil."""
	per_tugas = defaultdict(list)
	for row in doc.baris:
		per_tugas[row.penugasan].append(row)
	dikerjakan = terbuka = False
	for tugas in doc.penugasan:
		rows = per_tugas[tugas.kode]
		if tugas.status == "Ditarik":
			# Tugas yang ditarik hanya menyimpan jumlah yang sudah diterima atau masih diperiksa.
			for row in rows:
				row.qty = (row.qty_dilaporkan or 0) + (row.qty_diterima or 0)
			continue
		tugas.status = "Aktif" if any(row.qty > (row.qty_diterima or 0) for row in rows) else "Selesai"
		terbuka |= tugas.status == "Aktif"
		dikerjakan |= bool(tugas.mulai_pada)  # bukan nama tahap: admin dapat mengganti daftarnya
	pokok = [row for row in doc.baris if row.jenis == "Pokok"]
	doc.qty_ditugaskan = sum(row.qty for row in pokok)
	doc.qty_dilaporkan = sum(row.qty_dilaporkan or 0 for row in pokok)
	doc.qty_diterima = sum(row.qty_diterima or 0 for row in pokok)
	if doc.status == BATAL:
		return
	if any(row.qty_dilaporkan for row in doc.baris):
		doc.status = "Dilaporkan Selesai"
	elif terbuka:
		doc.status = "Dikerjakan" if dikerjakan or any(row.qty_diterima for row in doc.baris) else "Ditugaskan"
	else:
		doc.status = SELESAI if doc.qty_diterima >= doc.qty else "Antrean"


def status_upah(statuses) -> str:
	statuses = {s for s in statuses if s != "Dibatalkan"}
	if not statuses:
		return "Belum Ada"
	if statuses == {"Dibayar"}:
		return "Dibayar"
	return "Sebagian" if "Dibayar" in statuses else "Belum Dibayar"


def status_bayar(total, dibayar) -> str:
	if dibayar <= 0:
		return "Belum Dibayar"
	return "Lunas" if dibayar >= total else "Sebagian"

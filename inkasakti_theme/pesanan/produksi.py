"""Kartu produksi, tukang, dan penugasan."""

from urllib.parse import urlencode

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, now_datetime

from inkasakti_theme.pesanan import kesiapan, rules, settings, sources
from inkasakti_theme.pesanan.inti import (
	BARIS,
	HASIL,
	KARTU,
	LAPORAN,
	LOG,
	PENERIMAAN,
	PENUGASAN,
	TUKANG,
	anak,
	catat,
	company,
	klaim,
	kunci_kartu,
	muat,
	simpan,
)
from inkasakti_theme.pos_payment.proof import store_proof

KARTU_FIELDS = ["name", "jenis", "kategori", "status", "pic", "item_code", "model", "kain", "warna", "spesifikasi", "customer",
	"sales_order", "sales_order_item", "satuan", "qty", "qty_ditugaskan", "qty_dilaporkan", "qty_diterima", "tanggal_target",
	"bahan_status", "bahan_catatan", "foto"]
TUGAS_FIELDS = ["kode", "tukang", "tukang_nama", "status", "tahap", "ditugaskan_pada", "mulai_pada", "kendala", "kendala_jenis", "kendala_pada"]
BARIS_FIELDS = ["kode", "penugasan", "jenis", "uraian", "satuan", "qty", "qty_dilaporkan", "qty_diterima", "tarif"]
LAPORAN_FIELDS = ["name", "pesanan", "penugasan", "tukang", "tukang_nama", "status", "catatan", "alasan", "foto", "dilaporkan_pada"]
PENERIMAAN_FIELDS = ["name", "laporan", "pesanan", "tukang", "tukang_nama", "model", "sales_order", "status", "total", "tarif_kosong",
	"slip", "catatan", "diterima_oleh", "diterima_pada"]
RAHASIA_TUKANG = ("customer", "pic", "pic_nama", "status_upah")


# --- bentuk data untuk klien ---


def _foto_url(kind, row):
	if not row.get("foto"):
		return ""
	return "/api/method/inkasakti_theme.pesanan.api.get_photo?" + urlencode({"doctype": kind, "name": row.get("name")})


def _kartu(row, penugasan, baris, *, tukang=None, status_upah="Belum Ada") -> dict:
	card = {key: row.get(key) for key in KARTU_FIELDS if key != "foto"}
	card.update(
		qty_sisa=row.qty - cint(row.qty_dilaporkan) - cint(row.qty_diterima),
		qty_belum_ditugaskan=row.qty - cint(row.qty_ditugaskan),
		foto_url=_foto_url("pesanan", row), pic_nama=frappe.utils.get_fullname(row.pic), status_upah=status_upah, penugasan=[],
	)
	for tugas in penugasan:
		if tukang and tugas.tukang != tukang:
			continue
		item = {key: tugas.get(key) for key in TUGAS_FIELDS if key != "kode"}
		item["penugasan"] = tugas.kode
		item["baris"] = [{
			"baris": b.kode, "qty_sisa": rules.sisa_baris(b),
			**{key: b.get(key) for key in BARIS_FIELDS if key not in ("kode", "penugasan")},
		} for b in baris if b.penugasan == tugas.kode]
		card["penugasan"].append(item)
	card["ada_kendala"] = any(t["kendala"] for t in card["penugasan"] if t["status"] == "Aktif")
	if tukang:
		for key in RAHASIA_TUKANG:
			del card[key]
	return card


def _kartu_banyak(rows, *, tukang=None) -> list[dict]:
	names = [row["name"] for row in rows]
	if not names:
		return []
	penugasan = anak(PENUGASAN, KARTU, names, TUGAS_FIELDS)
	baris = anak(BARIS, KARTU, names, BARIS_FIELDS)
	statuses = {name: [] for name in names}
	if not tukang:
		for row in frappe.get_all(PENERIMAAN, filters={"pesanan": ["in", names]}, fields=["pesanan", "status"]):
			statuses[row["pesanan"]].append(row["status"])
	return [_kartu(row, penugasan[row["name"]], baris[row["name"]], tukang=tukang,
		status_upah=rules.status_upah(statuses[row["name"]])) for row in rows]


def daftar_laporan(filters, limit=None) -> list[dict]:
	rows = frappe.get_all(LAPORAN, filters={"company": company(), **filters}, fields=LAPORAN_FIELDS, order_by="creation desc", limit=limit)
	hasil = anak(HASIL, LAPORAN, [r["name"] for r in rows], ["baris", "jenis", "uraian", "satuan", "qty", "qty_diterima", "qty_dikembalikan"])
	for row in rows:
		row["foto_url"] = _foto_url("laporan", row)
		del row["foto"]
		row["hasil"] = hasil[row["name"]]
	return rows


def daftar_penerimaan(filters) -> list[dict]:
	rows = frappe.get_all(PENERIMAAN, filters={"company": company(), **filters}, fields=PENERIMAAN_FIELDS, order_by="diterima_pada asc, name asc")
	hasil = anak(HASIL, PENERIMAAN, [r["name"] for r in rows], ["baris", "jenis", "uraian", "satuan", "qty", "tarif", "jumlah"])
	for row in rows:
		row["hasil"] = hasil[row["name"]]
	return rows


def detail(pesanan) -> dict:
	doc = muat(KARTU, pesanan)
	penerimaan = daftar_penerimaan({"pesanan": pesanan})
	return {
		**_kartu(doc, doc.penugasan, doc.baris, status_upah=rules.status_upah(r["status"] for r in penerimaan)),
		"laporan": daftar_laporan({"pesanan": pesanan}), "penerimaan": penerimaan,
		"riwayat": frappe.get_all(LOG, filters={"pesanan": pesanan}, fields=["aksi", "detail", "oleh", "pada"], order_by="pada desc, creation desc"),
	}


def detail_tukang(pesanan, tukang) -> dict:
	doc = muat(KARTU, pesanan)
	return {**_kartu(doc, doc.penugasan, doc.baris, tukang=tukang), "laporan": daftar_laporan({"pesanan": pesanan, "tukang": tukang})}


# --- baca ---


@frappe.whitelist(methods=["GET"])
def list_board(
	search: str = "", jenis: str = "", kategori: str = "", tukang: str = "", pic: str = "", selesai_limit: int = 50,
) -> list[dict]:
	settings.require_manajer()
	filters = {"company": company(), **{k: v for k, v in (("jenis", jenis), ("kategori", kategori), ("pic", pic)) if v}}
	if tukang:
		names = frappe.get_all(PENUGASAN, filters={"tukang": tukang, "parenttype": KARTU, "status": ["!=", "Ditarik"]},
			pluck="parent", parent_doctype=KARTU)
		if not names:
			return []
		filters["name"] = ["in", names]
	search = (search or "").strip()
	cari = {k: ["like", f"%{search}%"] for k in ("name", "model", "kain", "warna", "customer", "sales_order")} if search else None
	rows = frappe.get_all(KARTU, filters={**filters, "status": ["not in", [rules.SELESAI, rules.BATAL]]}, or_filters=cari,
		fields=KARTU_FIELDS, order_by="tanggal_target asc, creation asc")
	limit = min(max(cint(selesai_limit), 0), 500)
	if limit:
		rows += frappe.get_all(KARTU, filters={**filters, "status": rules.SELESAI}, or_filters=cari,
			fields=KARTU_FIELDS, order_by="modified desc", limit=limit)
	return _kartu_banyak(rows)


@frappe.whitelist(methods=["GET"])
def get_order(pesanan: str) -> dict:
	settings.require_manajer()
	return detail(pesanan)


@frappe.whitelist(methods=["GET"])
def my_tasks(include_done: int = 0) -> list[dict]:
	me = settings.tukang_saya()
	if not me:
		if settings.is_istimewa():
			return []
		frappe.throw(_("Akun ini belum terhubung ke profil tukang aktif."), frappe.PermissionError)
	filters = {"tukang": me, "parenttype": KARTU, "status": ["in", ["Aktif", "Selesai"] if cint(include_done) else ["Aktif"]]}
	names = frappe.get_all(PENUGASAN, filters=filters, pluck="parent", parent_doctype=KARTU)
	if not names:
		return []
	cards = _kartu_banyak(frappe.get_all(KARTU, filters={"name": ["in", names], "company": company(), "status": ["!=", rules.BATAL]},
		fields=KARTU_FIELDS, order_by="tanggal_target asc, creation asc"), tukang=me)
	reports = daftar_laporan({"tukang": me, "pesanan": ["in", names]})
	for card in cards:
		card["laporan"] = [r for r in reports if r["pesanan"] == card["name"]]
	return cards


@frappe.whitelist(methods=["GET"])
def get_photo(doctype: str, name: str):
	kind = {"laporan": LAPORAN, "pesanan": KARTU}.get(doctype)
	me, manager = settings.tukang_saya(), settings.is_manajer()
	if not kind or not (me or manager):
		raise frappe.PermissionError
	doc = muat(kind, name)
	if not manager and not (
		doc.tukang == me if kind == LAPORAN else any(t.tukang == me and t.status != "Ditarik" for t in doc.penugasan)
	):
		raise frappe.PermissionError
	file = doc.foto and frappe.db.get_value("File", {
		"file_url": doc.foto, "is_private": 1, "attached_to_doctype": kind, "attached_to_name": doc.name}, "name")
	if not file:
		frappe.throw(_("Foto tidak ditemukan."), frappe.DoesNotExistError)
	content = frappe.get_doc("File", file).get_content()
	if not isinstance(content, bytes):
		raise frappe.PermissionError
	if content.startswith(b"\xff\xd8\xff"):
		mime = "image/jpeg"
	elif content.startswith(b"\x89PNG\r\n\x1a\n"):
		mime = "image/png"
	else:
		raise frappe.PermissionError
	from werkzeug.wrappers import Response

	response = Response(content, mimetype=mime)
	response.headers["Cache-Control"] = "private, no-store"
	response.headers["X-Content-Type-Options"] = "nosniff"
	return response


# --- kartu ---


def _cek_sales_order(sales_order) -> None:
	"""Baca dengan kunci: Sales Order bisa dibatalkan atau ditutup setelah snapshot permintaan ini dimulai."""
	so = frappe.db.get_value("Sales Order", sales_order, ["docstatus", "status"], as_dict=True, for_update=True)
	if not so or cint(so.docstatus) != 1 or so.status in ("Cancelled", "Closed"):
		frappe.throw(f"Sales Order {sales_order} belum disubmit, sudah dibatalkan, atau sudah ditutup.")


def _sumber_custom(sales_order, sales_order_item, satuan, qty):
	if not (sales_order and sales_order_item):
		frappe.throw(_("Pilih baris Sales Order untuk pesanan custom."))
	if frappe.db.get_value("Sales Order", sales_order, "company", for_update=True) != company():
		raise frappe.PermissionError
	_cek_sales_order(sales_order)
	if frappe.db.exists(KARTU, {"kunci_sumber": sales_order_item}):  # indeks unik menjaga permintaan bersamaan
		frappe.throw(_("Baris pesanan ini sudah memiliki kartu produksi."))
	line = sources.production_line(sales_order, sales_order_item)
	if line.get("sales_order") != sales_order or line.get("sales_order_item") != sales_order_item:
		frappe.throw(_("Baris Sales Order tidak cocok dengan pesanan."))
	if satuan != "Dudukan" and qty != flt(line.get("qty")):
		frappe.throw(f"Jumlah harus sama dengan pesanan ({flt(line.get('qty')):g}).")
	return {
		"kategori": rules.pilihan(line.get("category"), rules.KATEGORI, "Kategori pesanan"),
		"item_code": line.get("item_code"), "model": line.get("model"), "kain": line.get("fabric"), "warna": line.get("color"),
		"spesifikasi": line.get("specification"),
		"tanggal_target": line.get("due_date"), "customer": line.get("customer"),
		"sales_order": sales_order, "sales_order_item": sales_order_item, "kunci_sumber": sales_order_item,
	}


@frappe.whitelist(methods=["POST"])
def create_order(
	jenis: str, satuan: str, qty: int, client_key: str, pic: str | None = None,
	sales_order: str | None = None, sales_order_item: str | None = None,
	kategori: str | None = None, model: str | None = None, item_code: str | None = None, kain: str | None = None,
	warna: str | None = None, spesifikasi: str | None = None, tanggal_target: str | None = None, foto_data_url: str | None = None,
) -> dict:
	settings.require_manajer()
	log, lama = klaim("Buat kartu", client_key)
	if lama:
		return detail(lama.pesanan)
	rules.pilihan(jenis, rules.JENIS, "Jenis pesanan")
	rules.pilihan(satuan, rules.SATUAN, "Satuan")
	qty = rules.bulat(qty)
	if settings.load().wajib_foto_referensi and not foto_data_url:
		frappe.throw(_("Foto referensi wajib dilampirkan."))
	if jenis == "Custom":
		data = _sumber_custom(sales_order, sales_order_item, satuan, qty)
	else:
		if sales_order or sales_order_item:
			frappe.throw(_("Ready stock adalah produksi internal tanpa Sales Order."))
		if item_code and not frappe.db.exists("Item", item_code):
			frappe.throw(_("Barang tidak ditemukan."))
		data = {
			"kategori": rules.pilihan(kategori, rules.KATEGORI, "Kategori"), "item_code": item_code or None,
			"model": rules.teks(model, "Model", wajib=True), "kain": rules.teks(kain, "Kain"), "warna": rules.teks(warna, "Warna"),
			"spesifikasi": rules.teks(spesifikasi, "Spesifikasi", maks=5000),
			"tanggal_target": getdate(tanggal_target) if tanggal_target else None,
		}
	doc = frappe.get_doc({
		"doctype": KARTU, "company": company(), "jenis": jenis, "satuan": satuan, "qty": qty, "status": "Antrean",
		"bahan_status": "Belum Dicek", "pic": settings.valid_pic(pic or frappe.session.user), **data,
	}).insert(ignore_permissions=True)
	if foto_data_url:
		doc.foto = store_proof(foto_data_url, "referensi", KARTU, doc.name)
		simpan(doc)
	kesiapan.sync(doc.sales_order)
	catat(log, doc, f"{jenis}: {qty} {satuan} {doc.model}. PIC {doc.pic}.", doc.name)
	return detail(doc.name)


def _buka(doc):
	if doc.status == rules.BATAL:
		frappe.throw(_("Kartu ini sudah dibatalkan."))


def _kartu_pic(pesanan):
	doc = kunci_kartu(pesanan)
	settings.require_pic(doc)
	_buka(doc)
	return doc


@frappe.whitelist(methods=["POST"])
def delegate_order(pesanan: str, pic: str, client_key: str, alasan: str = "") -> dict:
	settings.require_manajer()
	log, lama = klaim("Alihkan PIC", client_key)
	if lama:
		return detail(lama.pesanan)
	doc = kunci_kartu(pesanan)
	_buka(doc)
	previous, doc.pic = doc.pic, settings.valid_pic(pic)
	simpan(doc)
	catat(log, doc, f"{previous} ke {pic}. {rules.teks(alasan, 'Alasan', maks=500)}".strip(), pesanan)
	return detail(pesanan)


@frappe.whitelist(methods=["POST"])
def set_material(pesanan: str, bahan_status: str, client_key: str, catatan: str = "") -> dict:
	settings.require_manajer()
	log, lama = klaim("Cek bahan", client_key)
	if lama:
		return detail(lama.pesanan)
	doc = _kartu_pic(pesanan)
	doc.bahan_status = rules.pilihan(bahan_status, rules.BAHAN_STATUS, "Status bahan")
	doc.bahan_catatan = rules.teks(catatan, "Catatan bahan", maks=1000)
	doc.bahan_oleh, doc.bahan_pada = frappe.session.user, now_datetime()
	simpan(doc)
	catat(log, doc, f"{bahan_status}. {doc.bahan_catatan}".strip(), pesanan)
	return detail(pesanan)


@frappe.whitelist(methods=["POST"])
def cancel_order(pesanan: str, alasan: str, client_key: str) -> dict:
	settings.require_manajer()
	log, lama = klaim("Batalkan kartu", client_key)
	if lama:
		return detail(lama.pesanan)
	doc = _kartu_pic(pesanan)
	if any(row.qty_dilaporkan or row.qty_diterima for row in doc.baris):
		frappe.throw(_("Kartu dengan hasil yang dilaporkan atau diterima tidak dapat dibatalkan."))
	doc.alasan_batal = rules.teks(alasan, "Alasan", wajib=True, maks=500)
	doc.status, doc.kunci_sumber = rules.BATAL, None
	for tugas in doc.penugasan:
		tugas.status = "Ditarik"
	rules.hitung_kartu(doc)
	simpan(doc)
	kesiapan.sync(doc.sales_order)
	catat(log, doc, doc.alasan_batal, pesanan)
	return detail(pesanan)


# --- tukang dan beban ---


def _beban(names, *, lock=False) -> dict:
	"""Sisa pekerjaan yang belum dilaporkan per tukang dan satuan. Satuan berbeda tidak dijumlahkan."""
	load = {name: {} for name in names}
	if not load:
		return load
	tasks = frappe.db.get_values(PENUGASAN, {"tukang": ["in", list(load)], "status": "Aktif", "parenttype": KARTU},
		["parent", "kode", "tukang"], as_dict=True, for_update=lock)
	owner = {(t.parent, t.kode): t.tukang for t in tasks}
	for parent, rows in anak(BARIS, KARTU, {t.parent for t in tasks}, BARIS_FIELDS, lock=lock).items():
		for row in rows:
			tukang = owner.get((parent, row.penugasan))
			if tukang:
				load[tukang][row.satuan] = load[tukang].get(row.satuan, 0) + rules.sisa_baris(row)
	return load


def _tugas_aktif(names, *, lock=False) -> list[str]:
	return frappe.db.get_values(PENUGASAN, {"tukang": ["in", names], "status": "Aktif", "parenttype": KARTU},
		"tukang", pluck=True, for_update=lock) if names else []


def _daftar_tukang(filters) -> list[dict]:
	rows = frappe.get_all(TUKANG, filters=filters, fields=["name", "nama", "user", "aktif", "bisa_sofa", "bisa_dipan", "catatan"], order_by="nama asc")
	names = [row["name"] for row in rows]
	load, caps, active = _beban(names), anak(TUKANG + " Kapasitas", TUKANG, names, ["satuan", "kapasitas"]), _tugas_aktif(names)
	for row in rows:
		limits, mine = {c.satuan: c.kapasitas for c in caps[row["name"]]}, load[row["name"]]
		row["tugas_aktif"] = active.count(row["name"])
		row["beban"] = [{"satuan": s, "sisa": mine.get(s, 0), "kapasitas": limits.get(s)} for s in rules.SATUAN if s in limits or s in mine]
	return rows


@frappe.whitelist(methods=["GET"])
def list_tukang(include_inactive: int = 0) -> list[dict]:
	settings.require_manajer()
	return _daftar_tukang({} if cint(include_inactive) else {"aktif": 1})


@frappe.whitelist(methods=["POST"])
def save_tukang(
	nama: str, user: str, client_key: str, aktif: int = 1, bisa_sofa: int = 0, bisa_dipan: int = 0,
	kapasitas: list | str | None = None, catatan: str = "", name: str | None = None,
) -> dict:
	settings.require_manajer()
	log, lama = klaim("Simpan tukang", client_key)
	if lama:
		return _daftar_tukang({"name": lama.reference_name})[0]
	doc = frappe.get_doc(TUKANG, name, for_update=True) if name else frappe.get_doc({"doctype": TUKANG})
	aktif = int(bool(cint(aktif)))
	if aktif:
		if not frappe.db.get_value("User", {"name": user, "enabled": 1}, "name"):
			frappe.throw(_("Pilih akun pengguna aktif untuk tukang ini."))
		if not settings.bisa_tukang(user):
			frappe.throw(f"Minta System Manager menambahkan role {' atau '.join(settings.load().peran_tukang)} ke akun {user}.")
	elif name and _tugas_aktif([name], lock=True):
		frappe.throw(_("Tarik atau selesaikan tugas tukang ini sebelum menonaktifkannya."))
	if frappe.db.exists(TUKANG, {"user": user, "name": ["!=", name or ""]}):
		frappe.throw(_("Akun ini sudah dipakai profil tukang lain."))
	if name and doc.user != user and frappe.db.get_value(PENUGASAN, {"tukang": name, "parenttype": KARTU}, "name"):
		frappe.throw(_("Profil ini sudah punya riwayat kerja. Buat profil baru untuk akun lain."))
	caps = {}
	for row in rules.daftar(kapasitas, "Kapasitas"):
		satuan = rules.pilihan(row.get("satuan"), rules.SATUAN, "Satuan kapasitas")
		if satuan in caps:
			frappe.throw(_("Isi satu kapasitas per satuan."))
		caps[satuan] = rules.bulat(row.get("kapasitas"), "Kapasitas")
	doc.update({
		"nama": rules.teks(nama, "Nama", wajib=True), "user": user, "aktif": aktif,
		"bisa_sofa": int(bool(cint(bisa_sofa))), "bisa_dipan": int(bool(cint(bisa_dipan))), "catatan": rules.teks(catatan, "Catatan", maks=1000),
	})
	doc.set("kapasitas", [{"satuan": s, "kapasitas": n} for s, n in caps.items()])
	if name:
		simpan(doc)
	else:
		doc.insert(ignore_permissions=True)
	catat(log, doc, f"{doc.nama} ({user}), aktif {aktif}")
	return _daftar_tukang({"name": doc.name})[0]


# --- penugasan ---


def _cek_tukang(tukang, kategori):
	if not tukang.aktif or not frappe.db.get_value("User", {"name": tukang.user, "enabled": 1}, "name"):
		frappe.throw(_("Tukang atau akunnya tidak aktif."))
	if not cint(tukang.get("bisa_sofa" if kategori == "Sofa" else "bisa_dipan")):
		frappe.throw(f"{tukang.nama} tidak ditandai mengerjakan {kategori.lower()}.")


def _cek_satu_tukang_sofa(doc, tukang, qty):
	if qty != doc.qty - cint(doc.qty_ditugaskan):
		frappe.throw(_("Satu pesanan sofa dipegang satu tukang untuk seluruh jumlah."))
	names = [doc.name]
	if doc.sales_order:
		names = [row.name for row in frappe.db.get_values(KARTU, {"sales_order": doc.sales_order, "kategori": "Sofa",
			"status": ["!=", rules.BATAL]}, ["name"], as_dict=True, for_update=True)]
	for name, tasks in anak(PENUGASAN, KARTU, names, ["tukang", "status"], lock=True).items():
		if any(t.status != "Ditarik" and t.tukang != tukang for t in tasks):
			frappe.throw(f"Sofa dari pesanan ini sudah dipegang tukang berbeda ({name}).")


def _cek_kapasitas(tukang, lines):
	load = _beban([tukang.name], lock=True)[tukang.name]
	for cap in tukang.kapasitas:
		added = sum(line["qty"] for line in lines if line["satuan"] == cap.satuan)
		total = load.get(cap.satuan, 0) + added
		if added and total > cap.kapasitas:
			frappe.throw(f"Beban {tukang.nama} menjadi {total} {cap.satuan}, melebihi kapasitas {cap.kapasitas}. Konfirmasi untuk melanjutkan.")


@frappe.whitelist(methods=["POST"])
def assign_order(
	pesanan: str, tukang: str, qty: int, client_key: str, tarif: float = 0,
	ekstra: list | str | None = None, izinkan_lebih: int = 0,
) -> dict:
	settings.require_manajer()
	log, lama = klaim("Tugaskan", client_key)
	if lama:
		return detail(lama.pesanan)
	worker = frappe.get_doc(TUKANG, tukang, for_update=True)  # dua penugasan bersamaan menghitung beban bergantian
	doc = _kartu_pic(pesanan)
	if doc.sales_order:
		_cek_sales_order(doc.sales_order)
	_cek_tukang(worker, doc.kategori)
	if doc.bahan_status != "Siap":
		frappe.throw(_("Tandai bahan siap sebelum menugaskan."))
	qty, available = rules.bulat(qty), doc.qty - cint(doc.qty_ditugaskan)
	if qty > available:
		frappe.throw(f"Jumlah melebihi sisa yang belum ditugaskan ({available}).")
	cfg = settings.load()
	if doc.kategori == "Sofa":
		if cfg.satu_tukang_per_sofa:
			_cek_satu_tukang_sofa(doc, worker.name, qty)
		doc.tukang = worker.name if qty == doc.qty else None
	lines = [{"jenis": "Pokok", "uraian": doc.model, "satuan": doc.satuan, "qty": qty, "tarif": rules.uang(tarif, "Tarif", wajib=False)}]
	for row in rules.daftar(ekstra, "Ekstra"):
		lines.append({
			"jenis": "Ekstra", "uraian": rules.teks(row.get("uraian"), "Uraian ekstra", wajib=True),
			"satuan": rules.pilihan(row.get("satuan"), rules.SATUAN, "Satuan ekstra"),
			"qty": rules.bulat(row.get("qty"), "Jumlah ekstra"), "tarif": rules.uang(row.get("tarif") or 0, "Tarif ekstra", wajib=False),
		})
	if not cint(izinkan_lebih):
		_cek_kapasitas(worker, lines)
	kode = frappe.generate_hash(length=10)
	doc.append("penugasan", {
		"kode": kode, "tukang": worker.name, "tukang_nama": worker.nama, "status": "Aktif", "tahap": cfg.daftar_tahap_kerja[0],
		"ditugaskan_oleh": frappe.session.user, "ditugaskan_pada": now_datetime(),
	})
	for line in lines:
		doc.append("baris", {"kode": frappe.generate_hash(length=10), "penugasan": kode, "qty_dilaporkan": 0, "qty_diterima": 0, **line})
	rules.hitung_kartu(doc)
	simpan(doc)
	catat(log, doc, f"{worker.nama}: {qty} {doc.satuan}, ekstra {len(lines) - 1}" + (", kapasitas dilewati" if cint(izinkan_lebih) else ""), pesanan)
	return detail(pesanan)


def cari_tugas(doc, kode, *, aktif=True):
	for tugas in doc.penugasan:
		if tugas.kode == kode:
			if aktif and tugas.status != "Aktif":
				frappe.throw(_("Tugas ini sudah selesai atau ditarik."))
			return tugas
	raise frappe.PermissionError


@frappe.whitelist(methods=["POST"])
def withdraw_assignment(pesanan: str, penugasan: str, alasan: str, client_key: str) -> dict:
	settings.require_manajer()
	log, lama = klaim("Tarik tugas", client_key)
	if lama:
		return detail(lama.pesanan)
	doc = _kartu_pic(pesanan)
	tugas = cari_tugas(doc, penugasan)
	alasan = rules.teks(alasan, "Alasan", wajib=True, maks=500)
	if any(row.qty_dilaporkan for row in doc.baris if row.penugasan == penugasan):
		frappe.throw(_("Putuskan laporan yang masih menunggu sebelum menarik tugas."))
	if doc.kategori == "Sofa":
		if tugas.mulai_pada and settings.load().satu_tukang_per_sofa:
			frappe.throw(_("Sofa yang sudah dikerjakan tetap dipegang tukang yang sama sampai selesai."))
		doc.tukang = None
	tugas.status = "Ditarik"
	rules.hitung_kartu(doc)
	simpan(doc)
	kesiapan.sync(doc.sales_order)
	catat(log, doc, f"{tugas.tukang_nama}: {alasan}", pesanan)
	return detail(pesanan)


def hitung_penerimaan(receipt) -> None:
	for row in receipt.hasil:
		row.jumlah = round(row.qty * flt(row.tarif), 2)
	receipt.total = round(sum(row.jumlah for row in receipt.hasil), 2)
	receipt.tarif_kosong = int(any(not flt(row.tarif) for row in receipt.hasil))


@frappe.whitelist(methods=["POST"])
def set_rates(pesanan: str, tarif: list | str, client_key: str) -> dict:
	settings.require_manajer()
	log, lama = klaim("Atur tarif", client_key)
	if lama:
		return detail(lama.pesanan)
	doc = _kartu_pic(pesanan)
	rows, changes = {row.kode: row for row in doc.baris}, {}
	for item in rules.daftar(tarif, "Tarif"):
		row = rows.get(item.get("baris")) if isinstance(item.get("baris"), str) else None
		if row is None:
			frappe.throw(_("Baris tarif tidak dikenal."))
		changes[row.kode] = row.tarif = rules.uang(item.get("tarif"), "Tarif")
	if not changes:
		frappe.throw(_("Isi minimal satu tarif."))
	simpan(doc)
	# Tarif pada penerimaan adalah snapshot; hanya yang masih kosong dilengkapi.
	for found in frappe.db.get_values(PENERIMAAN, {"pesanan": pesanan, "status": "Diterima", "tarif_kosong": 1}, ["name"],
			as_dict=True, order_by="name asc", for_update=True):
		receipt = muat(PENERIMAAN, found.name, lock=True)
		for row in receipt.hasil:
			if not flt(row.tarif) and row.baris in changes:
				row.tarif = changes[row.baris]
		hitung_penerimaan(receipt)
		simpan(receipt)
	catat(log, doc, ", ".join(f"{rows[k].uraian}: {v:.0f}" for k, v in changes.items()), pesanan)
	return detail(pesanan)

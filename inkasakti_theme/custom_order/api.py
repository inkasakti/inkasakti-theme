"""API katalog dan hitung harga produk custom. Harga hanya dihitung di sini (server), dari Item Price."""

import json
import math

import frappe
from frappe import _

from inkasakti_theme.custom_order import bed, orders, rules, settings

GRUP_JENIS = {"Custom | Sofa": "dudukan", "Custom | Sofa Aksesori": "aksesori", "Custom | Dipan": "dipan"}
KATEGORI_GRUP = {"Sofa": ("Custom | Sofa", "Custom | Sofa Aksesori"), "Dipan": ("Custom | Dipan",)}
COLOUR_ATTRIBUTES = ("Varian Kain", "Colour")


def _kategori(kategori):
	if kategori in KATEGORI_GRUP or kategori in bed.KATEGORI or kategori == "Tambahan":
		return kategori
	frappe.throw(_("Kategori custom tidak dikenal."))


def _rows(doctype, filters, fields, **kw):
	return frappe.get_all(doctype, filters={**filters, **({"disabled": 0} if doctype == "Item" else {})}, fields=fields, **kw)


def _models(kategori):
	rows = _rows("Item", {"item_group": ["in", list(KATEGORI_GRUP[kategori])]}, ["item_code", "item_name", "image", "item_group", "variant_of"])
	return [r for r in rows if not r.get("variant_of")]


def _tambahan_items(cfg):
	if not cfg.produk_tambahan:
		return settings.default_produk_tambahan()
	codes = [code for code, _ in cfg.produk_tambahan]
	rows = _rows("Item", {"item_code": ["in", codes]}, ["item_code", "item_name", "image"])
	items = {r["item_code"]: r for r in rows}
	return [{**items[code], "kelompok": kelompok} for code, kelompok in cfg.produk_tambahan if code in items]


def _attribute_map(variants, attribute):
	"""{kode varian: nilai atribut}."""
	if not variants:
		return {}
	rows = frappe.get_all(
		"Item Variant Attribute",
		filters={"parent": ["in", list(variants)], "attribute": attribute},
		fields=["parent", "attribute_value"],
		parent_doctype="Item",
	)
	return {r["parent"]: r["attribute_value"] for r in rows}


def _variant_items(templates):
	"""{template: [baris varian aktif]} dengan stock_uom."""
	out = {}
	for r in _rows("Item", {"variant_of": ["in", list(templates)]}, ["item_code", "variant_of", "stock_uom"]) if templates else []:
		out.setdefault(r["variant_of"], []).append(r)
	return out


def _colour_map(variants):
	"""{kode varian: nama warna/varian}; 'Varian Kain' didahulukan atas 'Colour'."""
	if not variants:
		return {}
	rows = frappe.get_all(
		"Item Variant Attribute",
		filters={"parent": ["in", list(variants)], "attribute": ["in", list(COLOUR_ATTRIBUTES)]},
		fields=["parent", "attribute", "attribute_value"],
		parent_doctype="Item",
	)
	out = {r["parent"]: r["attribute_value"] for r in rows if r.get("attribute") == "Colour"}
	out.update({r["parent"]: r["attribute_value"] for r in rows if r.get("attribute") == "Varian Kain"})
	return out


def _stock_map(item_codes, warehouse=""):
	"""{kode item: actual_qty >= 0} dari Bin; gudang kosong menjumlahkan semua gudang."""
	codes = sorted(set(item_codes))
	if not codes:
		return {}
	filters = {"item_code": ["in", codes]}
	if warehouse:
		filters["warehouse"] = warehouse
	totals = {}
	for r in frappe.get_all("Bin", filters=filters, fields=["item_code", "actual_qty"]):
		totals[r["item_code"]] = totals.get(r["item_code"], 0.0) + float(r.get("actual_qty") or 0)
	return {code: max(0.0, round(qty, 4)) for code, qty in totals.items()}


def _variants(templates):
	"""{template: [kode varian]} dari varian yang aktif."""
	out = {}
	for r in _rows("Item", {"variant_of": ["in", list(templates)]}, ["item_code", "variant_of"]) if templates else []:
		out.setdefault(r["variant_of"], []).append(r["item_code"])
	return out


def _prices(lists, codes):
	"""{(kode item, price list): harga}; harga 0 dianggap tidak ada."""
	if not lists or not codes:
		return {}
	rows = frappe.get_all(
		"Item Price",
		filters={"price_list": ["in", sorted(set(lists))], "item_code": ["in", sorted(set(codes))]},
		fields=["item_code", "price_list", "price_list_rate"],
	)
	return {(r["item_code"], r["price_list"]): float(r["price_list_rate"]) for r in rows if r.get("price_list_rate")}


def _bahan(cfg):
	"""{kode bahan: baris Item} untuk bahan di tabel tingkat yang aktif, urut tabel."""
	rows = {r["item_code"]: r for r in _rows("Item", {"item_code": ["in", list(cfg.tingkat)]}, ["item_code", "item_name", "item_group", "has_variants", "stock_uom"])}
	return {code: rows[code] for code in cfg.tingkat if code in rows}


def _grup(item_code, cfg=None):
	# grup dari tabel pengaturan; fallback ke prefiks kode karena ERP menaruh kain dan kulit di satu grup "Kain & Kulit"
	if cfg and item_code in cfg.tingkat_grup:
		return cfg.tingkat_grup[item_code]
	return "Kulit" if item_code.startswith("KULIT-") else "Kain"


@frappe.whitelist()
def get_catalog(kategori):
	kategori = _kategori(kategori)
	cfg = settings.load()
	if kategori == "Springbed":
		return bed.catalog_springbed(cfg)
	if kategori == "Kasur":
		return bed.catalog_kasur(cfg)
	if kategori in bed.KATEGORI:
		frappe.throw(_("Kategori custom tidak dikenal."))
	out = {
		"kategori": kategori,
		"aktif": True,
		"models": [],
		"bahan": [],
		"laci_kulit_bahan": sorted(cfg.bahan_laci_kulit),
		"cek_stok_bahan": cfg.cek_stok_bahan,
	}
	bahan = _bahan(cfg)
	dipan = kategori == "Dipan"
	tambahan = [] if dipan else _tambahan_items(cfg)
	models = [] if kategori == "Tambahan" else _models(kategori)
	if kategori == "Sofa":
		out["tambahan_produk"] = []
		excluded = {m["item_code"] for m in tambahan}
		models = [m for m in models if m["item_code"] not in excluded]
	variants = _variants([m["item_code"] for m in models]) if dipan else {}
	variant_codes = [c for v in variants.values() for c in v]
	sizes = _attribute_map(variant_codes, "Size")
	lists = {pl[1 if dipan else 0] for pl in cfg.tingkat.values()}
	prices = _prices(lists, variant_codes if dipan else [m["item_code"] for m in models + tambahan])
	for m in tambahan:
		code = m["item_code"]
		harga = {b: prices[code, cfg.tingkat[b][0]] for b in bahan if (code, cfg.tingkat[b][0]) in prices}
		if not harga:
			continue
		product = {
			"item_code": code, "item_name": m["item_name"], "kelompok": m["kelompok"],
			"bahan_tersedia": list(harga), "harga_per_bahan": harga,
		}
		if kategori == "Sofa":
			out["tambahan_produk"].append(product)
		else:
			out["models"].append({**product, "image": m.get("image"), "jenis": "aksesori", "ukuran": [], "kolam": False})
	for m in models:
		codes = variants.get(m["item_code"], []) if dipan else [m["item_code"]]
		tersedia = [b for b in bahan if any((c, cfg.tingkat[b][1 if dipan else 0]) in prices for c in codes)]
		if not tersedia:
			continue
		jenis = GRUP_JENIS.get(m["item_group"])
		model = {
			"item_code": m["item_code"],
			"item_name": m["item_name"],
			"image": m.get("image"),
			"jenis": jenis,
			"ukuran": sorted({int(sizes[c]) for c in codes if str(sizes.get(c, "")).isdigit()}) if dipan else [],
			"bahan_tersedia": tersedia,
			"kolam": dipan and m["item_code"] not in cfg.dipan_tanpa_kolam,
		}
		if kategori == "Sofa":
			model["dudukan_tunggal"] = jenis == "dudukan" and m["item_code"] not in cfg.sofa_tanpa_dudukan_tunggal
		out["models"].append(model)
	colours = _variant_items(list(bahan))
	colour_of = _colour_map([v["item_code"] for items in colours.values() for v in items])
	stock_codes = [v["item_code"] for items in colours.values() for v in items if v["item_code"] in colour_of]
	stock_codes += [code for code, row in bahan.items() if not row.get("has_variants") and not colours.get(code)]
	stock = _stock_map(stock_codes, cfg.gudang_bahan)
	for code, row in bahan.items():
		uom = row.get("stock_uom") or "Meter"
		warna = [
			{
				"item_code": v["item_code"],
				"colour": colour_of[v["item_code"]],
				"stok": stock.get(v["item_code"], 0.0),
				"uom": v.get("stock_uom") or uom,
				"tersedia": (not cfg.cek_stok_bahan) or (stock.get(v["item_code"], 0.0) > cfg.stok_minimal_bahan),
			}
			for v in colours.get(code, []) if v["item_code"] in colour_of
		]
		warna.sort(key=lambda w: (not w["tersedia"], w["colour"].casefold()))
		if warna:
			stok_total = round(sum(w["stok"] for w in warna), 4)
			warna_tersedia = sum(1 for w in warna if w["tersedia"])
			stok_tersedia = (not cfg.cek_stok_bahan) or (warna_tersedia > 0)
		elif row.get("has_variants"):
			stok_total = 0.0
			warna_tersedia = 0
			stok_tersedia = not cfg.cek_stok_bahan
		else:
			stok_total = stock.get(code, 0.0)
			warna_tersedia = 0
			stok_tersedia = (not cfg.cek_stok_bahan) or (stok_total > cfg.stok_minimal_bahan)
		out["bahan"].append({
			"item_code": code,
			"item_name": row["item_name"],
			"grup": _grup(code, cfg),
			"uom": uom,
			"stok_total": stok_total,
			"warna_tersedia": warna_tersedia,
			"stok_tersedia": stok_tersedia,
			"warna": warna,
		})
	return out


def _int(value, label, minimum=0):
	if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
		frappe.throw(_("{0} harus bilangan bulat minimal {1}.").format(label, minimum))
	return value


def _load(spec):
	if isinstance(spec, str):
		try:
			spec = json.loads(spec)
		except ValueError:
			frappe.throw(_("Spesifikasi custom tidak valid."))
	if not isinstance(spec, dict):
		frappe.throw(_("Spesifikasi custom tidak valid."))
	return spec


def _spec(spec):
	"""Validasi spec Sofa/Dipan; kembalikan salinan ternormalisasi."""
	out = {
		"kategori": _kategori(spec.get("kategori")),
		"model": spec.get("model"),
		"bahan": spec.get("bahan"),
		"warna": spec.get("warna") or "",
		"qty": _int(spec.get("qty", 1), _("Jumlah"), 1),
		"kolam": bool(spec.get("kolam")),
		"bongkar_pasang": bool(spec.get("bongkar_pasang")),
		"tunggal": _int(spec.get("tunggal", 0), _("Dudukan tunggal")),
		"laci": _int(spec.get("laci", 0), _("Jumlah laci")),
		"lebar": spec.get("lebar"),
		"sets": spec.get("sets") or [],
	}
	if not isinstance(out["model"], str) or not isinstance(out["bahan"], str) or not isinstance(out["warna"], str):
		frappe.throw(_("Model, bahan, dan warna harus berupa teks."))
	if not isinstance(out["sets"], list) or any(
		not isinstance(s, list) or any(isinstance(n, bool) or not isinstance(n, int) for n in s) for s in out["sets"]
	):
		frappe.throw(_("Set sofa harus berupa daftar jumlah dudukan per bagian."))
	return out


def _width(value):
	if isinstance(value, bool) or not isinstance(value, (int, float, str)):
		frappe.throw(_("Lebar harus berupa angka."))
	try:
		width = float(value)
	except ValueError:
		frappe.throw(_("Lebar harus berupa angka."))
	if not math.isfinite(width) or width <= 0:
		frappe.throw(_("Lebar harus lebih dari 0."))
	return int(width) if width == int(width) else width


def compute(spec):
	"""Satu-satunya sumber harga: hitung dari Item Price. Dipakai quote dan pembuatan pesanan."""
	spec = _load(spec)
	cfg = settings.load()
	if _kategori(spec.get("kategori")) in bed.KATEGORI:
		return bed.compute(spec, cfg)
	spec = _spec(spec)
	kategori = spec["kategori"]
	models = _tambahan_items(cfg) if kategori == "Tambahan" else _models(kategori)
	model = next((m for m in models if m["item_code"] == spec["model"]), None)
	if not model:
		frappe.throw(_("Model {0} tidak ditemukan.").format(spec["model"]))
	bahan = _bahan(cfg).get(spec["bahan"])
	if not bahan:
		frappe.throw(_("Bahan {0} tidak ditemukan.").format(spec["bahan"]))
	grup = _grup(bahan["item_code"], cfg)
	variant_codes = _variants([bahan["item_code"]]).get(bahan["item_code"], [])
	colours = _colour_map(variant_codes)
	warna_item_code = ""
	if colours:
		matching = [c for c, val in colours.items() if val == spec["warna"]]
		if not matching:
			frappe.throw(_("Warna {0} tidak tersedia untuk bahan {1}.").format(spec["warna"], bahan["item_name"]))
		if len(matching) > 1:
			stock = _stock_map(matching, cfg.gudang_bahan)
			warna_item_code = max(matching, key=lambda c: stock.get(c, 0.0))
			stok = stock.get(warna_item_code, 0.0)
		else:
			warna_item_code = matching[0]
			stok = _stock_map([warna_item_code], cfg.gudang_bahan).get(warna_item_code, 0.0) if cfg.cek_stok_bahan else None
		if cfg.cek_stok_bahan and stok <= cfg.stok_minimal_bahan:
			frappe.throw(_("Stok bahan {0} warna {1} habis atau tidak mencukupi.").format(bahan["item_name"], spec["warna"]))
	elif cfg.cek_stok_bahan:
		if bahan.get("has_variants"):
			frappe.throw(_("Bahan {0} belum memiliki varian warna yang tersedia.").format(bahan["item_name"]))
		stok = _stock_map([bahan["item_code"]], cfg.gudang_bahan).get(bahan["item_code"], 0.0)
		if stok <= cfg.stok_minimal_bahan:
			frappe.throw(_("Stok bahan {0} habis atau tidak mencukupi.").format(bahan["item_name"]))
	jenis = "aksesori" if kategori == "Tambahan" else GRUP_JENIS.get(model["item_group"])
	sofa_list, dipan_list = cfg.tingkat[bahan["item_code"]]
	tidak_tersedia = _("Kombinasi {0} dengan bahan {1} tidak tersedia.").format(model["item_name"], bahan["item_name"])
	try:
		if jenis == "dipan":
			result = _dipan(spec, cfg, model, grup, dipan_list, tidak_tersedia)
		else:
			result = _sofa(spec, cfg, model, jenis, sofa_list, tidak_tersedia)
	except rules.RuleError as e:
		frappe.throw(str(e))
	quote, item_code, multiplier, konfigurasi, tambahan = result
	modal = _prices([cfg.price_list_modal], [item_code]).get((item_code, cfg.price_list_modal))
	return {
		"item_code": item_code,
		"qty": spec["qty"],
		"unit_total": quote.unit_total,
		"lines": [{"label": l.label, "amount": l.amount} for l in quote.lines],
		"base_size": quote.base_size,
		"spesifikasi": {
			**spec,
			"konfigurasi": konfigurasi,
			"tambahan": tambahan,
			**({"warna_item_code": warna_item_code} if warna_item_code else {}),
		},
		"modal": rules._rp(modal * multiplier) if modal else None,
		"nama": f"{model['item_name']} / {bahan['item_name']}" + (f" {spec['warna']}" if spec["warna"] else ""),
	}


def _extras(cfg, items):
	"""{kode item: harga} dari price list tambahan; kunci tanpa harga tidak muncul."""
	prices = _prices([cfg.price_list_tambahan], items)
	return {code: prices.get((code, cfg.price_list_tambahan)) for code in items}


def _sofa(spec, cfg, model, jenis, price_list, tidak_tersedia):
	if spec["tunggal"] and model["item_code"] in cfg.sofa_tanpa_dudukan_tunggal:
		frappe.throw(_("Model {0} tidak bisa memakai dudukan tunggal.").format(model["item_name"]))
	price = _prices([price_list], [model["item_code"]]).get((model["item_code"], price_list))
	if not price:
		frappe.throw(tidak_tersedia)
	if jenis == "aksesori":
		label = model["item_name"] if spec["kategori"] == "Tambahan" else "Aksesori"
		return rules.aksesori_quote(price, label), model["item_code"], 1, "", ""
	tunggal_fee = 0
	if spec["tunggal"]:
		tunggal_fee = _extras(cfg, [cfg.item_dudukan_tunggal])[cfg.item_dudukan_tunggal]
		if not tunggal_fee:
			frappe.throw(_("Harga dudukan tunggal belum diisi di Item Price."))
	quote = rules.sofa_quote(price, spec["sets"], spec["tunggal"], tunggal_fee)
	seats = spec["tunggal"] + sum(sum(s) for s in spec["sets"])
	parts = ["-".join(str(n) for n in s) for s in spec["sets"]] + ([f"{spec['tunggal']} tunggal"] if spec["tunggal"] else [])
	return quote, model["item_code"], seats, " + ".join(parts), ""


def _dipan(spec, cfg, model, grup, price_list, tidak_tersedia):
	width = _width(spec["lebar"])
	spec["lebar"] = width
	codes = _variants([model["item_code"]]).get(model["item_code"], [])
	size_of = {c: s for c, s in _attribute_map(codes, "Size").items() if str(s).isdigit()}
	prices = _prices([price_list], codes)
	by_size = {int(size_of[c]): prices[(c, price_list)] for c in codes if c in size_of and (c, price_list) in prices}
	if not by_size:
		frappe.throw(tidak_tersedia)
	hilang = sorted(int(s) for s in size_of.values() if int(s) not in by_size)
	if hilang:  # prorata dari ukuran lebih kecil tidak boleh terjadi
		frappe.throw(_("Harga ukuran {0} belum diisi untuk model {1} dengan bahan ini.").format(", ".join(map(str, hilang)), model["item_name"]))
	rules.check_laci_kulit(spec["laci"], grup, spec["bahan"], cfg.bahan_laci_kulit)
	if spec["kolam"] and model["item_code"] in cfg.dipan_tanpa_kolam:
		frappe.throw(_("Model {0} tidak bisa memakai kolam.").format(model["item_name"]))
	wanted = [cfg.item_laci] * bool(spec["laci"]) + [cfg.item_kolam] * spec["kolam"] + (list(cfg.bongkar_pasang.values()) if spec["bongkar_pasang"] else [])
	extras = _extras(cfg, wanted)
	for code in wanted:
		if not extras[code]:
			frappe.throw(_("Harga {0} belum diisi di Item Price.").format(code))
	quote = rules.dipan_quote(
		by_size,
		width,
		spec["laci"],
		extras.get(cfg.item_laci) or 0,
		extras[cfg.item_kolam] if spec["kolam"] else None,
		{s: extras[c] for s, c in cfg.bongkar_pasang.items()} if spec["bongkar_pasang"] else None,
	)
	base = quote.base_size
	factor = rules.size_base(width, list(by_size))[1]
	item_code = next(c for c in codes if str(size_of.get(c)) == str(base))
	konfigurasi = f"Lebar {width:g} cm (acuan {base})"
	tambahan = ", ".join(
		([f"Laci × {spec['laci']}"] if spec["laci"] else []) + (["Kolam"] if spec["kolam"] else []) + (["Bongkar pasang"] if spec["bongkar_pasang"] else [])
	)
	return quote, item_code, factor, konfigurasi, tambahan


@frappe.whitelist()
def quote(spec):
	result = compute(spec)
	if not settings.user_has_any_role(settings.load().peran_lihat_modal):
		result["modal"] = None
	return result


# Draft, Sales Order + DP, dan pembatalan: logika di orders.py.


@frappe.whitelist()
def get_checkout_settings() -> dict:
	"""Pengaturan untuk modal bayar di keranjang; server tetap yang memberlakukan aturan DP."""
	cfg = settings.load()
	return {
		"dp_persen": cfg.dp_persen,
		"batas_perjanjian": cfg.batas_perjanjian,
		"boleh_dp_kurang": settings.user_has_any_role(cfg.peran_dp_kurang),
	}


@frappe.whitelist(methods=["POST"])
def save_draft(lines: list, customer: str, quotation: str | None = None) -> str:
	return orders.save_draft(lines, customer, quotation)


@frappe.whitelist()
def get_dp_payment_context(sales_order: str) -> dict:
	return orders.get_dp_payment_context(sales_order)


# Anotasi string menjaga nilai asli agar Frappe tidak mengubah True menjadi 1.0 sebelum validasi.
@frappe.whitelist(methods=["POST"])
def pay_custom_dp(
	sales_order: str, amount: "float", mode_of_payment: str, kasir_bertugas: str | None = None, expected_remaining: "float | None" = None,
) -> dict:
	return orders.pay_custom_dp(sales_order, amount, mode_of_payment, kasir_bertugas, expected_remaining)


@frappe.whitelist()
def list_drafts() -> list:
	return orders.list_drafts()


@frappe.whitelist()
def load_draft(quotation: str) -> dict:
	return orders.load_draft(quotation)


@frappe.whitelist(methods=["POST"])
def create_order(payload: dict) -> dict:
	return orders.create_order(payload)


@frappe.whitelist(methods=["POST"])
def cancel_custom_order(sales_order: str, penyebab: str, mode_of_payment: str | None = None) -> dict:
	return orders.cancel_custom_order(sales_order, penyebab, mode_of_payment)

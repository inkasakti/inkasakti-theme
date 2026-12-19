"""Katalog dan harga Springbed, Dipan Springbed, Kasur. Harga dari Item Price; akses data lewat helper api."""

import frappe
from frappe import _

from inkasakti_theme.custom_order import rules

KATEGORI = ("Springbed", "Dipan Springbed", "Kasur")
GRUP_DIPAN = "Custom | Dipan Springbed"
KELAS = ("Biasa", "Super", "HQ")


def _api():
	from inkasakti_theme.custom_order import api  # api mengimpor modul ini

	return api


def _sizes(cfg, twin):
	return [(item, lebar) for item, lebar, t in cfg.springbed_ukuran if t == twin]


def _dipan_models():
	return _api()._rows("Item", {"item_group": GRUP_DIPAN}, ["item_code", "item_name", "variant_of"])


def _dipan_sizes(model):
	"""{ukuran: kode varian} semua varian Size model; harga tidak diperhatikan."""
	api = _api()
	codes = api._variants([model]).get(model, [])
	return {int(s): c for c, s in api._attribute_map(codes, "Size").items() if str(s).isdigit()}


def _extra_prices(cfg):
	codes = (cfg.item_laci, cfg.item_kolam, cfg.item_sandaran_kayu, cfg.item_kancing, cfg.item_single_bed_knitting)
	prices = _api()._prices([cfg.price_list_tambahan], codes)
	return {c: prices.get((c, cfg.price_list_tambahan)) for c in codes}


def catalog_springbed(cfg):
	api = _api()
	items = [i for i, _w, _t in cfg.springbed_ukuran]
	prices = api._prices(cfg.springbed_kain.values(), items)
	kain = []
	for nama, pl in cfg.springbed_kain.items():
		ukuran, twin = ([w for i, w in _sizes(cfg, t) if (i, pl) in prices] for t in (False, True))
		if ukuran or twin:
			kain.append({"nama": nama, "ukuran": sorted(ukuran), "ukuran_twin": sorted(twin)})
	dipan = []
	templates = [m for m in _dipan_models() if not m.get("variant_of")]
	sizes = {m["item_code"]: _dipan_sizes(m["item_code"]) for m in templates}
	dprices = api._prices([cfg.price_list_dipan_springbed], [c for s in sizes.values() for c in s.values()])
	for m in templates:
		priced = sorted(w for w, c in sizes[m["item_code"]].items() if (c, cfg.price_list_dipan_springbed) in dprices)
		if priced:
			dipan.append({
				"item_code": m["item_code"], "item_name": m["item_name"], "ukuran": priced,
				"single_bed_knitting": m["item_code"] == cfg.model_single_bed,
			})
	extra = _extra_prices(cfg)
	return {
		"kategori": "Springbed",
		"aktif": True,
		"ukuran": sorted(w for _i, w in _sizes(cfg, False)),
		"ukuran_twin": sorted(w for _i, w in _sizes(cfg, True)),
		"kain": kain,
		"dipan": dipan,
		"tambahan": {
			"laci": bool(extra[cfg.item_laci]),
			"kolam": bool(extra[cfg.item_kolam]),
			"sandaran_kayu": bool(extra[cfg.item_sandaran_kayu]),
			"kancing": bool(extra[cfg.item_kancing]),
			"single_bed_knitting": bool(extra[cfg.item_single_bed_knitting]),
		},
	}


def catalog_kasur(cfg):
	api = _api()
	names = {r["item_code"]: r["item_name"] for r in api._rows("Item", {"item_code": ["in", [k[0] for k in cfg.kasur]]}, ["item_code", "item_name"])}
	prices = api._prices([cfg.price_list_kasur], [k[0] for k in cfg.kasur])
	kelas = []
	for nama in KELAS:
		items = [
			{"item_code": i, "item_name": names.get(i, i), "ukuran": u, "harga": prices.get((i, cfg.price_list_kasur))}
			for i, k, u in cfg.kasur if k == nama and i in names
		]
		kelas.append({"kelas": nama, "aktif": any(i["harga"] for i in items), "items": items})
	return {"kategori": "Kasur", "aktif": True, "kelas": kelas}


def _text(value, label):
	if not isinstance(value, str) or not value:
		frappe.throw(_("{0} harus berupa teks.").format(label))
	return value


def compute(spec, cfg):
	"""Hitung harga Springbed/Dipan Springbed/Kasur; kunci spec tak dikenal diabaikan."""
	api = _api()
	qty = api._int(spec.get("qty", 1), _("Jumlah"), 1)
	try:
		quote, item_code, factor, out, nama = {"Springbed": _springbed, "Dipan Springbed": _dipan, "Kasur": _kasur}[spec["kategori"]](spec, cfg)
	except rules.RuleError as e:
		frappe.throw(str(e))
	modal = api._prices([cfg.price_list_modal], [item_code]).get((item_code, cfg.price_list_modal))
	return {
		"item_code": item_code,
		"qty": qty,
		"unit_total": quote.unit_total,
		"lines": [{"label": l.label, "amount": l.amount} for l in quote.lines],
		"base_size": quote.base_size,
		"spesifikasi": {"kategori": spec["kategori"], **out["dasar"], "qty": qty, "konfigurasi": out["konfigurasi"], "tambahan": out["tambahan"], "ukuran": out["ukuran"]},
		"modal": rules._rp(modal * factor) if modal else None,
		"nama": nama,
	}


def _springbed(spec, cfg):
	api = _api()
	kain, twin = spec.get("kain"), bool(spec.get("twin"))
	width = api._width(spec.get("lebar"))
	if kain not in cfg.springbed_kain:
		frappe.throw(_("Jenis kain {0} tidak tersedia.").format(kain))
	rows = _sizes(cfg, twin)
	if not rows:
		frappe.throw(_("Ukuran springbed belum diisi di pengaturan."))
	pl = cfg.springbed_kain[kain]
	prices = api._prices([pl], [i for i, _w in rows])
	by_size = {w: prices.get((i, pl)) for i, w in rows}
	if twin and width > max(by_size):
		raise rules.RuleError(f"Springbed Twin maksimal {max(by_size)} cm.")
	quote = rules.size_quote(by_size, width, f"Springbed {kain}" + " Twin" * twin, prorata=not twin)
	base, factor = quote.base_size, rules.size_base(width, list(by_size))[1]
	item_code = next(i for i, w in rows if w == base)
	ukuran = f"{base if factor == 1 else width:g} cm" + " Twin" * twin
	dasar = {"kain": kain, "lebar": width, "twin": twin}
	return quote, item_code, factor, {"dasar": dasar, "konfigurasi": f"Kain {kain}", "tambahan": "", "ukuran": ukuran}, f"Springbed {kain} {ukuran}"


def _dipan(spec, cfg):
	api = _api()
	model = next((m for m in _dipan_models() if m["item_code"] == spec.get("model") and not m.get("variant_of")), None)
	if not model:
		frappe.throw(_("Model {0} tidak ditemukan.").format(spec.get("model")))
	width = api._width(spec.get("lebar"))
	laci = api._int(spec.get("laci", 0), _("Jumlah laci"))
	flags = {k: bool(spec.get(k)) for k in ("kolam", "sandaran_kayu", "kancing", "single_bed_knitting")}
	springbed = spec.get("springbed") or ""
	if not isinstance(springbed, str):
		frappe.throw(_("Springbed pasangan harus berupa teks."))
	if flags["single_bed_knitting"] and model["item_code"] != cfg.model_single_bed:
		frappe.throw(_("Single Bed Knitting hanya tersedia untuk model Single Bed."))
	if any(i == springbed and t for i, _w, t in cfg.springbed_ukuran):
		frappe.throw(_("Dipan springbed tidak tersedia untuk Twin."))
	sizes = _dipan_sizes(model["item_code"])
	pl = cfg.price_list_dipan_springbed
	prices = api._prices([pl], list(sizes.values()))
	if not sizes:
		frappe.throw(_("Model {0} tidak punya ukuran.").format(model["item_name"]))
	wanted = [(cfg.item_laci, laci, f"Laci × {laci}"), (cfg.item_kolam, flags["kolam"], "Kolam"), (cfg.item_sandaran_kayu, flags["sandaran_kayu"], "Sandaran kayu"),
		(cfg.item_kancing, flags["kancing"], "Kancing"), (cfg.item_single_bed_knitting, flags["single_bed_knitting"], "Single Bed Knitting")]
	extra = _extra_prices(cfg)
	extras = []
	for code, on, label in wanted:
		if on:
			if not extra[code]:
				frappe.throw(_("Harga {0} belum diisi di Item Price.").format(code))
			extras.append((label, extra[code] * (laci if code == cfg.item_laci else 1)))
	quote = rules.size_quote({w: prices.get((c, pl)) for w, c in sizes.items()}, width, f"Dipan {model['item_name']}", extras=tuple(extras))
	factor = rules.size_base(width, list(sizes))[1]
	dasar = {"model": model["item_code"], "lebar": width, "laci": laci, **flags, "springbed": springbed}
	out = {"dasar": dasar, "konfigurasi": model["item_name"], "tambahan": ", ".join(l for l, _a in extras), "ukuran": f"{width:g} cm"}
	return quote, sizes[quote.base_size], factor, out, f"{model['item_name']} {width:g} cm"


def _kasur(spec, cfg):
	api = _api()
	row = next((k for k in cfg.kasur if k[0] == spec.get("item")), None)
	if not row:
		frappe.throw(_("Kasur {0} tidak ditemukan.").format(spec.get("item")))
	item, kelas, ukuran = row
	name = next((r["item_name"] for r in api._rows("Item", {"item_code": item}, ["item_name"])), item)
	price = api._prices([cfg.price_list_kasur], [item]).get((item, cfg.price_list_kasur))
	if not price:
		frappe.throw(_("Kasur {0} belum memiliki harga.").format(name))
	out = {"dasar": {"item": item}, "konfigurasi": kelas, "tambahan": "", "ukuran": ukuran}
	return rules.aksesori_quote(price, name), item, 1, out, f"{name} {ukuran}"

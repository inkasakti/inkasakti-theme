"""API katalog dan hitung harga custom (custom_order/api.py)."""

import importlib
import sys
import unittest

from tests import frappe_stub
from tests.helpers import load_app_module

D = frappe_stub._dict

TINGKAT = [
	D(bahan="KAIN-KIMMY", price_list_sofa="PL-KC", price_list_dipan="PL-DK"),
	D(bahan="KULIT-CLIO", price_list_sofa="PL-KC", price_list_dipan="PL-DK"),
	D(bahan="KULIT-HUMMER", price_list_sofa="PL-H", price_list_dipan="PL-DU"),
	D(bahan="KAIN-LEGACY", price_list_sofa="PL-L", price_list_dipan="PL-DK"),
]
SIZES = [160, 200]
ITEMS = [
	D(item_code="CS-SOFA-KERANG", item_name="Kerang", item_group="Custom | Sofa"),
	D(item_code="CS-AKS-BANTAL-1", item_name="Bantal 1", image="/bantal.jpg", item_group="Custom | Sofa Aksesori"),
	D(item_code="CS-AKS-MEJA-1", item_name="Meja 1", item_group="Custom | Sofa Aksesori"),
	D(item_code="CS-AKS-STOOL-1", item_name="Stool 1", item_group="Custom | Sofa Aksesori"),
	D(item_code="CS-AKS-MEJA-OFF", item_name="Nonaktif", item_group="Custom | Sofa Aksesori", disabled=1),
	D(item_code="CS-AKS-MEJA-0", item_name="Tanpa harga", item_group="Custom | Sofa Aksesori"),
	D(item_code="CS-TAMBAH-1", item_name="Tambahan 1", item_group="Custom | Tambahan"),
	D(item_code="CS-SOFA-PRINCESS", item_name="Princess", image=None, item_group="Custom | Sofa", variant_of=None),
	D(item_code="CS-SOFA-PREMIUM", item_name="Premium", image=None, item_group="Custom | Sofa", variant_of=None),
	D(item_code="CS-DIPAN-QUEEN-CROWN", item_name="Queen Crown", image=None, item_group="Custom | Dipan", variant_of=None),
	D(item_code="CS-DIPAN-MOLISS", item_name="Moliss", image=None, item_group="Custom | Dipan", variant_of=None),
	D(item_code="KAIN-KIMMY", item_name="Kimmy", item_group="Kain", variant_of=None),
	D(item_code="KULIT-CLIO", item_name="Clio", item_group="Kulit", variant_of=None),
	D(item_code="KULIT-HUMMER", item_name="Hummer", item_group="Kain & Kulit", variant_of=None),
	D(item_code="KAIN-LEGACY", item_name="Legacy", item_group="Kain", variant_of=None),
	D(item_code="KAIN-KIMMY-MERAH", item_name="Kimmy Merah", item_group="Kain", variant_of="KAIN-KIMMY"),
]
for t in ("QUEEN-CROWN", "MOLISS"):
	for s in SIZES:
		ITEMS.append(D(item_code=f"CS-DIPAN-{t}-{s}", item_name=t, item_group="Custom | Dipan", variant_of=f"CS-DIPAN-{t}"))
ATTRS = [D(parent="KAIN-KIMMY-MERAH", attribute="Colour", attribute_value="Merah")] + [
	D(parent=f"CS-DIPAN-{t}-{s}", attribute="Size", attribute_value=str(s)) for t in ("QUEEN-CROWN", "MOLISS") for s in SIZES
]
BP = {160: "CS-BONGKAR-PASANG-160", 200: "CS-BONGKAR-PASANG-200"}
PRICES = [
	("CS-SOFA-KERANG", "PL-KC", 1000000), ("CS-AKS-STOOL-1", "PL-KC", 400000),
	("CS-AKS-BANTAL-1", "PL-KC", 120000), ("CS-AKS-BANTAL-1", "PL-H", 150000),
	("CS-AKS-MEJA-1", "PL-KC", 800000), ("CS-AKS-MEJA-OFF", "PL-KC", 900000),
	("CS-AKS-MEJA-0", "PL-KC", 0), ("CS-TAMBAH-1", "PL-KC", 210000),
	("CS-SOFA-PRINCESS", "PL-KC", 1000000), ("CS-SOFA-PRINCESS", "PL-L", 1100000), ("CS-SOFA-PRINCESS", "PL-H", 0),
	("CS-SOFA-PREMIUM", "PL-KC", 1357000), ("CS-SOFA-PREMIUM", "PL-H", 1500000),
	("CS-DIPAN-QUEEN-CROWN-160", "PL-DK", 7150000), ("CS-DIPAN-QUEEN-CROWN-200", "PL-DK", 8935000),
	("CS-DIPAN-MOLISS-160", "PL-DK", 5000000),
	("CS-TAMBAH-DUDUKAN-TUNGGAL", "PL-T", 112000), ("CS-TAMBAH-LACI", "PL-T", 952000), ("CS-TAMBAH-KOLAM", "PL-T", 636000),
	("CS-BONGKAR-PASANG-160", "PL-T", 100000), ("CS-BONGKAR-PASANG-200", "PL-T", 150000),
	("CS-SOFA-PREMIUM", "PL-M", 900000), ("CS-DIPAN-QUEEN-CROWN-200", "PL-M", 5000000),
]


BINS = [
	D(item_code="KAIN-KIMMY-MERAH", warehouse="Gudang Bahan Baku - IKS", actual_qty=100),
	D(item_code="KULIT-CLIO", warehouse="Gudang Bahan Baku - IKS", actual_qty=50),
	D(item_code="KULIT-HUMMER", warehouse="Gudang Bahan Baku - IKS", actual_qty=50),
	D(item_code="KAIN-LEGACY", warehouse="Gudang Bahan Baku - IKS", actual_qty=50),
]


def _match(row, filters):
	for key, cond in filters.items():
		if isinstance(cond, list) and cond[0] == "in":
			if row.get(key) not in cond[1]:
				return False
		elif row.get(key, 0 if key == "disabled" else None) != cond:
			return False
	return True


def setup(roles=("Kasir POS",), prices=PRICES, items=ITEMS, attrs=ATTRS, bins=BINS, tingkat=TINGKAT, **settings):
	frappe = frappe_stub.install()
	load_app_module("brand")
	cfg = D(
		tingkat_bahan=tingkat,
		item_dudukan_tunggal="CS-TAMBAH-DUDUKAN-TUNGGAL", item_laci="CS-TAMBAH-LACI", item_kolam="CS-TAMBAH-KOLAM",
		bongkar_pasang=[D(ukuran=s, item=c) for s, c in BP.items()],
		dipan_tanpa_kolam="CS-DIPAN-MOLISS",
		price_list_tambahan="PL-T", price_list_modal="PL-M",
		peran_lihat_modal=[D(role="Accounts Manager")], peran_dp_kurang=[],
		**settings,
	)
	frappe.get_cached_doc = lambda dt, name=None: cfg
	frappe.get_roles = lambda user=None: list(roles)
	table = {
		"Item": items,
		"Item Variant Attribute": attrs,
		"Item Price": [D(item_code=c, price_list=pl, price_list_rate=r) for c, pl, r in prices],
		"Bin": bins,
	}

	def get_all(doctype, filters=None, fields=None, **kw):
		return [r for r in table[doctype] if _match(r, filters or {})]

	frappe.get_all = get_all
	for m in [m for m in sys.modules if m.startswith("inkasakti_theme.custom_order")]:
		del sys.modules[m]
	return importlib.import_module("inkasakti_theme.custom_order.api")


def sofa(**kw):
	return {"kategori": "Sofa", "model": "CS-SOFA-PREMIUM", "bahan": "KAIN-KIMMY", "warna": "Merah", "sets": [[2, 2, 1]], "tunggal": 2, **kw}


def dipan(**kw):
	return {"kategori": "Dipan", "model": "CS-DIPAN-QUEEN-CROWN", "bahan": "KULIT-CLIO", "warna": "", "lebar": 160, **kw}


def tambahan(**kw):
	return {"kategori": "Tambahan", "model": "CS-AKS-BANTAL-1", "bahan": "KAIN-KIMMY", "warna": "Merah", **kw}


class CatalogTests(unittest.TestCase):
	def test_sofa_models_and_tambahan(self):
		api = setup()
		cat = api.get_catalog("Sofa")
		models = {m["item_code"]: m for m in cat["models"]}
		self.assertNotIn("CS-AKS-BANTAL-1", models)
		self.assertNotIn("CS-AKS-MEJA-1", models)
		self.assertEqual(models["CS-AKS-STOOL-1"]["jenis"], "aksesori")
		self.assertEqual([code for code, m in models.items() if m["dudukan_tunggal"]], ["CS-SOFA-PREMIUM"])
		for code in ("CS-SOFA-KERANG", "CS-SOFA-PRINCESS", "CS-AKS-STOOL-1"):
			self.assertIs(models[code]["dudukan_tunggal"], False)
		products = cat["tambahan_produk"]
		self.assertEqual([p["kelompok"] for p in products], ["Bantal", "Meja"])
		self.assertEqual(products[0], {
			"item_code": "CS-AKS-BANTAL-1", "item_name": "Bantal 1", "kelompok": "Bantal",
			"bahan_tersedia": ["KAIN-KIMMY", "KULIT-CLIO", "KULIT-HUMMER"],
			"harga_per_bahan": {"KAIN-KIMMY": 120000, "KULIT-CLIO": 120000, "KULIT-HUMMER": 150000},
		})
		extra = api.get_catalog("Tambahan")
		self.assertEqual((extra["kategori"], extra["aktif"], extra["bahan"]), ("Tambahan", True, cat["bahan"]))
		self.assertEqual(extra["models"], [
			{**p, "image": image, "jenis": "aksesori", "ukuran": [], "kolam": False}
			for p, image in zip(products, ["/bantal.jpg", None], strict=True)
		])

	def test_configured_tambahan_preserves_order_and_group(self):
		api = setup(produk_tambahan=[
			D(item="CS-TAMBAH-1", kelompok="Lainnya"), D(item="CS-AKS-MEJA-OFF", kelompok="Meja"),
			D(item="CS-AKS-BANTAL-1", kelompok="Lainnya"),
		])
		models = api.get_catalog("Tambahan")["models"]
		self.assertEqual([(m["item_code"], m["kelompok"]) for m in models], [
			("CS-TAMBAH-1", "Lainnya"), ("CS-AKS-BANTAL-1", "Lainnya"),
		])
		self.assertNotIn("CS-AKS-BANTAL-1", [m["item_code"] for m in api.get_catalog("Sofa")["models"]])
		self.assertEqual(api.quote(tambahan(model="CS-TAMBAH-1"))["unit_total"], 210000)
		with self.assertRaises(frappe_stub.ValidationError):
			api.quote(tambahan(model="CS-AKS-MEJA-1"))

	def test_catalog_availability(self):
		models = {m["item_code"]: m for m in setup().get_catalog("Sofa")["models"]}
		self.assertEqual(models["CS-SOFA-PRINCESS"]["bahan_tersedia"], ["KAIN-KIMMY", "KULIT-CLIO", "KAIN-LEGACY"])
		self.assertEqual(models["CS-SOFA-PRINCESS"]["jenis"], "dudukan")

	def test_catalog_bahan_colours_and_group(self):
		cat = setup().get_catalog("Sofa")
		self.assertIs(cat["cek_stok_bahan"], True)
		bahan = {b["item_code"]: b for b in cat["bahan"]}
		self.assertEqual(list(bahan), ["KAIN-KIMMY", "KULIT-CLIO", "KULIT-HUMMER", "KAIN-LEGACY"])
		self.assertEqual(bahan["KAIN-KIMMY"]["warna"], [
			{"item_code": "KAIN-KIMMY-MERAH", "colour": "Merah", "stok": 100.0, "uom": "Meter", "tersedia": True}
		])
		self.assertEqual((bahan["KAIN-KIMMY"]["stok_total"], bahan["KAIN-KIMMY"]["warna_tersedia"], bahan["KAIN-KIMMY"]["stok_tersedia"]), (100.0, 1, True))
		self.assertEqual((bahan["KULIT-CLIO"]["grup"], bahan["KULIT-CLIO"]["warna"], bahan["KULIT-CLIO"]["stok_total"]), ("Kulit", [], 50.0))
		self.assertEqual(bahan["KULIT-HUMMER"]["grup"], "Kulit")  # grup ERP "Kain & Kulit"
		self.assertEqual(cat["laci_kulit_bahan"], ["KULIT-AUSTIN", "KULIT-HUMMER"])

	def test_catalog_real_stock_varian_kain_and_grup(self):
		items = ITEMS + [
			D(item_code="Austin", item_name="Austin", item_group="Kain & Kulit", has_variants=1, stock_uom="Meter"),
			D(item_code="AS-1", item_name="Austin - AP-01", item_group="Kain & Kulit", variant_of="Austin", stock_uom="Meter"),
			D(item_code="AS-2", item_name="Austin - AP-02", item_group="Kain & Kulit", variant_of="Austin", stock_uom="Meter"),
			D(item_code="AS-3", item_name="Austin - AP-03", item_group="Kain & Kulit", variant_of="Austin", stock_uom="Meter"),
			D(item_code="Kosong", item_name="Kosong", item_group="Kain & Kulit", has_variants=1, stock_uom="Meter"),
		]
		attrs = ATTRS + [
			D(parent="AS-1", attribute="Colour", attribute_value="Old Black"),
			D(parent="AS-1", attribute="Varian Kain", attribute_value="AP-01 BLACK"),
			D(parent="AS-2", attribute="Varian Kain", attribute_value="AP-02 GREY"),
			D(parent="AS-3", attribute="Varian Kain", attribute_value="AP-03 LIGHT"),
		]
		bins = [
			D(item_code="AS-1", warehouse="Gudang Bahan Baku - IKS", actual_qty=0),
			D(item_code="AS-2", warehouse="Gudang Bahan Baku - IKS", actual_qty=10),
			D(item_code="AS-2", warehouse="Stores - IKS", actual_qty=5),
			D(item_code="AS-3", warehouse="Gudang Bahan Baku - IKS", actual_qty=2),
		]
		tingkat = [
			D(bahan="Austin", grup="Kulit", price_list_sofa="PL-KC", price_list_dipan="PL-DK"),
			D(bahan="Kosong", grup="Kain", price_list_sofa="PL-KC", price_list_dipan="PL-DK"),
		]
		cat = setup(items=items, attrs=attrs, bins=bins, tingkat=tingkat, gudang_bahan="Gudang Bahan Baku - IKS", stok_minimal_bahan=2).get_catalog("Sofa")
		bahan = {b["item_code"]: b for b in cat["bahan"]}
		self.assertEqual(bahan["Austin"]["grup"], "Kulit")
		self.assertEqual(bahan["Austin"]["stok_total"], 12.0)
		self.assertEqual(bahan["Austin"]["warna_tersedia"], 1)
		self.assertIs(bahan["Austin"]["stok_tersedia"], True)
		self.assertEqual(bahan["Austin"]["warna"], [
			{"item_code": "AS-2", "colour": "AP-02 GREY", "stok": 10.0, "uom": "Meter", "tersedia": True},
			{"item_code": "AS-1", "colour": "AP-01 BLACK", "stok": 0.0, "uom": "Meter", "tersedia": False},
			{"item_code": "AS-3", "colour": "AP-03 LIGHT", "stok": 2.0, "uom": "Meter", "tersedia": False},
		])
		self.assertEqual((bahan["Kosong"]["stok_total"], bahan["Kosong"]["stok_tersedia"]), (0.0, False))
		# Gudang kosong menjumlahkan semua gudang.
		all_wh = setup(items=items, attrs=attrs, bins=bins, tingkat=tingkat, gudang_bahan="").get_catalog("Sofa")
		self.assertEqual({b["item_code"]: b["stok_total"] for b in all_wh["bahan"]}["Austin"], 17.0)

	def test_catalog_dipan(self):
		models = {m["item_code"]: m for m in setup().get_catalog("Dipan")["models"]}
		self.assertEqual(models["CS-DIPAN-QUEEN-CROWN"]["ukuran"], [160, 200])
		self.assertTrue(models["CS-DIPAN-QUEEN-CROWN"]["kolam"])
		self.assertFalse(models["CS-DIPAN-MOLISS"]["kolam"])

	def test_catalog_kasur_active(self):
		self.assertIs(setup().get_catalog("Kasur")["aktif"], True)

	def test_catalog_unknown_kategori(self):
		with self.assertRaises(frappe_stub.ValidationError):
			setup().get_catalog("Meja")


class QuoteTests(unittest.TestCase):
	def test_tambahan_and_legacy_sofa(self):
		api = setup()
		for code, name, amount in (("CS-AKS-BANTAL-1", "Bantal 1", 120000), ("CS-AKS-MEJA-1", "Meja 1", 800000)):
			q = api.quote(tambahan(model=code))
			self.assertEqual(q["unit_total"], amount)
			self.assertEqual(q["lines"], [{"label": name, "amount": amount}])
			self.assertEqual((q["spesifikasi"]["konfigurasi"], q["spesifikasi"]["tambahan"]), ("", ""))
			self.assertEqual(api.quote(tambahan(kategori="Sofa", model=code))["unit_total"], amount)
		for spec in (tambahan(warna="Biru"), tambahan(bahan="NOPE"), tambahan(bahan="KAIN-LEGACY", warna=""),
			tambahan(model="CS-AKS-STOOL-1"), tambahan(model="CS-AKS-MEJA-OFF")):
			with self.subTest(spec=spec), self.assertRaises(frappe_stub.ValidationError):
				api.quote(spec)

	def test_dudukan_tunggal_restrictions(self):
		api = setup()
		for code in ("CS-SOFA-KERANG", "CS-SOFA-PRINCESS"):
			with self.assertRaisesRegex(frappe_stub.ValidationError, "tidak bisa memakai dudukan tunggal"):
				api.quote(sofa(model=code))
			self.assertEqual(api.quote(sofa(model=code, tunggal=0))["unit_total"], 5000000)
		self.assertEqual(setup(sofa_tanpa_dudukan_tunggal="").quote(sofa(model="CS-SOFA-KERANG"))["unit_total"], 7224000)

	def test_configured_laci_kulit(self):
		api = setup(bahan_laci_kulit="KULIT-HUMMER\nKULIT-CLIO")
		for kategori in ("Sofa", "Dipan", "Tambahan"):
			self.assertEqual(api.get_catalog(kategori)["laci_kulit_bahan"], ["KULIT-CLIO", "KULIT-HUMMER"])
		self.assertEqual(api.quote(dipan(laci=1))["unit_total"], 8102000)

	def test_quote_sofa(self):
		q = setup().quote(sofa(warna_item_code="SPOOFED"))
		self.assertEqual(q["unit_total"], 9723000)
		self.assertEqual(q["spesifikasi"]["konfigurasi"], "2-2-1 + 2 tunggal")
		self.assertEqual(q["spesifikasi"]["warna_item_code"], "KAIN-KIMMY-MERAH")
		self.assertEqual(q["item_code"], "CS-SOFA-PREMIUM")
		self.assertEqual(q["nama"], "Premium / Kimmy Merah")

	def test_stock_enforcement_in_compute(self):
		items = ITEMS + [D(item_code="TPL-EMPTY", item_name="Empty", item_group="Kain & Kulit", has_variants=1, stock_uom="Meter")]
		tingkat = TINGKAT + [D(bahan="TPL-EMPTY", grup="Kain", price_list_sofa="PL-KC", price_list_dipan="PL-DK")]
		# Varian habis ditolak saat cek aktif, lolos saat nonaktif.
		with self.assertRaisesRegex(frappe_stub.ValidationError, "habis atau tidak mencukupi"):
			setup(bins=[D(item_code="KAIN-KIMMY-MERAH", warehouse="Gudang Bahan Baku - IKS", actual_qty=0)]).quote(sofa())
		off = setup(bins=[], cek_stok_bahan=0).quote(sofa())
		self.assertEqual(off["spesifikasi"]["warna_item_code"], "KAIN-KIMMY-MERAH")
		# Non-varian habis ditolak.
		with self.assertRaisesRegex(frappe_stub.ValidationError, "habis atau tidak mencukupi"):
			setup(bins=[]).quote(dipan())
		# Template has_variants=1 tanpa varian ditolak.
		with self.assertRaisesRegex(frappe_stub.ValidationError, "belum memiliki varian warna"):
			setup(items=items, tingkat=tingkat).quote(sofa(bahan="TPL-EMPTY", warna=""))
		# Threshold stok_minimal_bahan dipakai.
		with self.assertRaisesRegex(frappe_stub.ValidationError, "habis atau tidak mencukupi"):
			setup(bins=[D(item_code="KAIN-KIMMY-MERAH", warehouse="Gudang Bahan Baku - IKS", actual_qty=5)], stok_minimal_bahan=5).quote(sofa())
		# Duplikat nama warna memilih varian dengan stok tertinggi.
		dup_items = ITEMS + [D(item_code="KAIN-KIMMY-MERAH-2", item_name="Kimmy Merah 2", item_group="Kain", variant_of="KAIN-KIMMY")]
		dup_attrs = ATTRS + [D(parent="KAIN-KIMMY-MERAH-2", attribute="Varian Kain", attribute_value="Merah")]
		dup_bins = [
			D(item_code="KAIN-KIMMY-MERAH", warehouse="Gudang Bahan Baku - IKS", actual_qty=2),
			D(item_code="KAIN-KIMMY-MERAH-2", warehouse="Gudang Bahan Baku - IKS", actual_qty=12),
		]
		self.assertEqual(setup(items=dup_items, attrs=dup_attrs, bins=dup_bins).quote(sofa())["spesifikasi"]["warna_item_code"], "KAIN-KIMMY-MERAH-2")

	def test_quote_accepts_json_string(self):
		import json
		self.assertEqual(setup().quote(json.dumps(sofa()))["unit_total"], 9723000)

	def test_quote_unavailable_combo_rejected(self):
		with self.assertRaises(frappe_stub.ValidationError):
			setup().quote(sofa(model="CS-SOFA-PRINCESS", bahan="KULIT-HUMMER", warna=""))

	def test_quote_dipan_prorata_variant(self):
		q = setup().quote(dipan(lebar=210))
		self.assertEqual(q["item_code"], "CS-DIPAN-QUEEN-CROWN-200")
		self.assertEqual(q["unit_total"], 9381750)
		self.assertEqual(q["spesifikasi"]["konfigurasi"], "Lebar 210 cm (acuan 200)")

	def test_quote_dipan_extras(self):
		q = setup().quote(dipan(bahan="KAIN-KIMMY", warna="Merah", laci=2, kolam=True, bongkar_pasang=True))
		self.assertEqual(q["unit_total"], 7150000 + 1904000 + 636000 + 100000)
		self.assertEqual(q["spesifikasi"]["tambahan"], "Laci × 2, Kolam, Bongkar pasang")

	def test_quote_dipan_missing_size_price_rejected(self):
		api = setup()
		for lebar in (200, 161):
			with self.subTest(lebar=lebar), self.assertRaises(frappe_stub.ValidationError):
				api.quote(dipan(model="CS-DIPAN-MOLISS", lebar=lebar))

	def test_quote_kolam_moliss_rejected(self):
		with self.assertRaises(frappe_stub.ValidationError):
			setup().quote(dipan(model="CS-DIPAN-MOLISS", kolam=True))

	def test_quote_laci_kulit_rejected(self):
		with self.assertRaises(frappe_stub.ValidationError):
			setup().quote(dipan(laci=1))  # KULIT-CLIO

	def test_quote_colour_must_match(self):
		with self.assertRaises(frappe_stub.ValidationError):
			setup().quote(sofa(warna="Biru"))

	def test_quote_missing_extra_price_rejected(self):
		prices = [p for p in PRICES if p[0] != "CS-TAMBAH-LACI"]
		with self.assertRaises(frappe_stub.ValidationError):
			setup(prices=prices).quote(dipan(bahan="KAIN-KIMMY", warna="Merah", laci=1))

	def test_quote_bad_input_rejected(self):
		api = setup()
		bad = [
			sofa(kategori="Meja"), sofa(model="NOPE"), sofa(bahan="NOPE"), sofa(qty=0), sofa(qty="2"), sofa(qty=1.5),
			sofa(sets="221"), sofa(sets=[2, 2]), sofa(sets=[[2, "x"]]), sofa(sets=[[0]]), sofa(sets=[], tunggal=0),
			sofa(tunggal=-1), dipan(laci=-1), dipan(lebar=None), dipan(lebar=0), dipan(lebar=-5), dipan(lebar="abc"),
			dipan(lebar=float("inf")), sofa(kategori="Kasur"), "bukan json", [],
		]
		for spec in bad:
			with self.subTest(spec=spec), self.assertRaises(frappe_stub.ValidationError):
				api.quote(spec)


class ModalTests(unittest.TestCase):
	def test_modal_hidden_without_role(self):
		self.assertIsNone(setup().quote(sofa())["modal"])

	def test_modal_shown_with_role(self):
		api = setup(roles=("Accounts Manager",))
		self.assertEqual(api.quote(sofa())["modal"], 6300000)

	def test_compute_always_has_modal(self):
		self.assertEqual(setup().compute(sofa())["modal"], 6300000)

	def test_modal_dipan_prorata(self):
		self.assertEqual(setup().compute(dipan(lebar=210))["modal"], 5250000)

	def test_modal_none_without_price(self):
		self.assertIsNone(setup().compute(dipan())["modal"])


class CheckoutSettingsTests(unittest.TestCase):
	def _api(self, roles, peran):
		api = setup(roles=roles)
		frappe_stub.FRAPPE.get_cached_doc("Inkasakti Custom Settings").update(
			dp_persen=50, batas_perjanjian=5000000, peran_dp_kurang=[D(role=r) for r in peran]
		)
		return api

	def test_checkout_settings(self):
		out = self._api(("Kasir POS",), ("Sales Manager",)).get_checkout_settings()
		self.assertEqual(out, {"dp_persen": 50, "batas_perjanjian": 5000000, "boleh_dp_kurang": False})

	def test_checkout_settings_dp_kurang_role(self):
		out = self._api(("Sales Manager",), ("Sales Manager",)).get_checkout_settings()
		self.assertTrue(out["boleh_dp_kurang"])

"""Katalog dan harga springbed, dipan springbed, kasur (custom_order/bed.py lewat api)."""

import importlib
import sys
import unittest

from tests import frappe_stub
from tests.helpers import load_app_module
from tests.test_custom_order_api import _match

D = frappe_stub._dict

SPRINGBED = [("JS 1", 90, 0), ("JS 2", 100, 0), ("JS 3", 120, 0), ("JS 9", 200, 0), ("JS 6", 90, 1), ("JS 8", 120, 1)]
KAIN = {"Motif": "PL-MOTIF", "Latex 1.5": "PL-L15"}
KASUR = [("JD 03", "Biasa", "190×90×10"), ("JD 43", "Super", "190×90×10"), ("JD 73", "HQ", "190×90×10")]
DIPAN_SIZES = {
	"CS-DIPAN-SB-STANDAR": [90, 120, 200],
	"CS-DIPAN-SB-CONFY": [90, 100, 120],
	"CS-DIPAN-SB-SINGLE-BED-MOTIF": [90, 120],
}
ITEMS = [D(item_code=c, item_name=c, item_group="Custom | Springbed", variant_of=None) for c, _w, _t in SPRINGBED]
ITEMS += [D(item_code=c, item_name=f"Kasur {c}", item_group="Custom | Kasur", variant_of=None) for c, _k, _u in KASUR]
ATTRS = []
for tpl, sizes in DIPAN_SIZES.items():
	ITEMS.append(D(item_code=tpl, item_name=tpl.removeprefix("CS-DIPAN-SB-").title(), item_group="Custom | Dipan Springbed", variant_of=None))
	for s in sizes:
		ITEMS.append(D(item_code=f"{tpl}-{s}", item_name=tpl, item_group="Custom | Dipan Springbed", variant_of=tpl))
		ATTRS.append(D(parent=f"{tpl}-{s}", attribute="Size", attribute_value=str(s)))
PRICES = [
	("JS 1", "PL-MOTIF", 2198000), ("JS 2", "PL-MOTIF", 2400000), ("JS 3", "PL-MOTIF", 2798000), ("JS 9", "PL-MOTIF", 5155000),
	("JS 6", "PL-MOTIF", 2500000), ("JS 8", "PL-MOTIF", 3000000),
	("JS 3", "PL-L15", 4000000), ("JS 9", "PL-L15", 6000000),
	("CS-DIPAN-SB-STANDAR-90", "PL-DSB", 1000000), ("CS-DIPAN-SB-STANDAR-120", "PL-DSB", 1200000), ("CS-DIPAN-SB-STANDAR-200", "PL-DSB", 2000000),
	("CS-DIPAN-SB-CONFY-120", "PL-DSB", 1500000),
	("CS-DIPAN-SB-SINGLE-BED-MOTIF-90", "PL-DSB", 900000), ("CS-DIPAN-SB-SINGLE-BED-MOTIF-120", "PL-DSB", 1100000),
	("CS-TAMBAH-LACI", "PL-T", 952000), ("CS-TAMBAH-KOLAM", "PL-T", 636000), ("CS-TAMBAH-SANDARAN-KAYU", "PL-T", 300000),
	("CS-TAMBAH-KANCING", "PL-T", 50000), ("CS-TAMBAH-SINGLE-BED-KNITTING", "PL-T", 700000),
	("JD 03", "PL-K", 306000), ("JD 43", "PL-K", 347000),
	("JS 2", "PL-M", 1000000),
]


def setup(roles=("Kasir POS",), prices=PRICES):
	frappe = frappe_stub.install()
	load_app_module("brand")
	cfg = D(
		tingkat_bahan=[], item_laci="CS-TAMBAH-LACI", item_kolam="CS-TAMBAH-KOLAM",
		price_list_tambahan="PL-T", price_list_modal="PL-M", peran_lihat_modal=[D(role="Accounts Manager")],
		springbed_ukuran=[D(item=i, lebar=w, twin=t) for i, w, t in SPRINGBED],
		springbed_kain=[D(nama=n, price_list=p) for n, p in KAIN.items()],
		price_list_dipan_springbed="PL-DSB",
		item_sandaran_kayu="CS-TAMBAH-SANDARAN-KAYU", item_kancing="CS-TAMBAH-KANCING",
		item_single_bed_knitting="CS-TAMBAH-SINGLE-BED-KNITTING", model_single_bed="CS-DIPAN-SB-SINGLE-BED-MOTIF",
		kasur=[D(item=i, kelas=k, ukuran=u) for i, k, u in KASUR], price_list_kasur="PL-K",
	)
	frappe.get_cached_doc = lambda dt, name=None: cfg
	frappe.get_roles = lambda user=None: list(roles)
	table = {
		"Item": ITEMS,
		"Item Variant Attribute": ATTRS,
		"Item Price": [D(item_code=c, price_list=pl, price_list_rate=r) for c, pl, r in prices],
	}
	frappe.get_all = lambda doctype, filters=None, fields=None, **kw: [r for r in table[doctype] if _match(r, filters or {})]
	for m in [m for m in sys.modules if m.startswith("inkasakti_theme.custom_order")]:
		del sys.modules[m]
	return importlib.import_module("inkasakti_theme.custom_order.api")


def sb(**kw):
	return {"kategori": "Springbed", "kain": "Motif", "lebar": 120, "twin": False, "qty": 1, **kw}


def dsb(**kw):
	return {"kategori": "Dipan Springbed", "model": "CS-DIPAN-SB-STANDAR", "lebar": 120, "qty": 1, **kw}


def kasur(**kw):
	return {"kategori": "Kasur", "item": "JD 03", "qty": 1, **kw}


class SpringbedTests(unittest.TestCase):
	def test_springbed_motif_round_up(self):
		r = setup().compute(sb(lebar=95))
		self.assertEqual((r["item_code"], r["unit_total"], r["spesifikasi"]["ukuran"]), ("JS 2", 2400000, "95 cm"))
		self.assertEqual(r["nama"], "Springbed Motif 95 cm")
		self.assertEqual(r["spesifikasi"]["konfigurasi"], "Kain Motif")

	def test_springbed_latex_unpriced_rejected(self):
		with self.assertRaisesRegex(frappe_stub.ValidationError, "Latex 1.5 tidak tersedia untuk ukuran 100"):
			setup().compute(sb(kain="Latex 1.5", lebar=95))

	def test_springbed_prorata_above_200(self):
		self.assertEqual(setup().compute(sb(lebar=220))["unit_total"], 5670500)

	def test_springbed_twin_max(self):
		api = setup()
		with self.assertRaisesRegex(frappe_stub.ValidationError, "Springbed Twin maksimal 120 cm."):
			api.compute(sb(lebar=130, twin=True))
		r = api.compute(sb(lebar=100, twin=True))
		self.assertEqual((r["item_code"], r["spesifikasi"]["ukuran"]), ("JS 8", "100 cm Twin"))

	def test_springbed_bad_input(self):
		api = setup()
		for spec in (sb(kain="Nope"), sb(lebar=0), sb(lebar="x"), sb(qty=0), sb(kain=None), sb(kain=["Motif"]), sb(kain={"a": 1})):
			with self.subTest(spec=spec), self.assertRaises(frappe_stub.ValidationError):
				api.compute(spec)


class DipanSpringbedTests(unittest.TestCase):
	def test_confy_small_rejected(self):
		with self.assertRaisesRegex(frappe_stub.ValidationError, "tidak tersedia untuk ukuran 90"):
			setup().compute(dsb(model="CS-DIPAN-SB-CONFY", lebar=90))

	def test_extras(self):
		r = setup().compute(dsb(laci=2, kolam=True, sandaran_kayu=True, kancing=True))
		self.assertEqual(r["unit_total"], 1200000 + 2 * 952000 + 636000 + 300000 + 50000)
		self.assertIn("Laci × 2", r["spesifikasi"]["tambahan"])
		self.assertEqual(r["nama"], "Standar 120 cm")

	def test_single_bed_knitting_only_for_model(self):
		api = setup()
		with self.assertRaises(frappe_stub.ValidationError):
			api.compute(dsb(single_bed_knitting=True))
		r = api.compute(dsb(model="CS-DIPAN-SB-SINGLE-BED-MOTIF", single_bed_knitting=True))
		self.assertIn("Single Bed Knitting", [l["label"] for l in r["lines"]])

	def test_twin_partner_rejected(self):
		api = setup()
		with self.assertRaisesRegex(frappe_stub.ValidationError, "Dipan springbed tidak tersedia untuk Twin."):
			api.compute(dsb(springbed="JS 8"))
		self.assertEqual(api.compute(dsb(springbed="JS 3"))["unit_total"], 1200000)

	def test_missing_extra_price_rejected(self):
		prices = [p for p in PRICES if p[0] != "CS-TAMBAH-KANCING"]
		with self.assertRaisesRegex(frappe_stub.ValidationError, "Harga CS-TAMBAH-KANCING belum diisi"):
			setup(prices=prices).compute(dsb(kancing=True))


class KasurTests(unittest.TestCase):
	def test_priced_and_hq_rejected(self):
		api = setup()
		r = api.compute(kasur())
		self.assertEqual((r["unit_total"], r["spesifikasi"]["konfigurasi"], r["nama"]), (306000, "Biasa", "Kasur Biasa 190×90×10 (JD 03)"))
		self.assertEqual(r["spesifikasi"]["ukuran"], "190×90×10")
		for spec in (kasur(item="JD 73"), kasur(item="JS 1"), kasur(item=None)):
			with self.subTest(spec=spec), self.assertRaises(frappe_stub.ValidationError):
				api.compute(spec)


class CatalogTests(unittest.TestCase):
	def test_catalog_kasur_hq_inactive(self):
		cat = setup().get_catalog("Kasur")
		self.assertTrue(cat["aktif"])
		self.assertEqual([(k["kelas"], k["aktif"]) for k in cat["kelas"]], [("Biasa", True), ("Super", True), ("HQ", False)])
		self.assertEqual(cat["kelas"][2]["items"][0]["harga"], None)
		self.assertEqual(cat["kelas"][0]["items"][0]["harga"], 306000)

	def test_catalog_springbed_latex_sizes(self):
		cat = setup().get_catalog("Springbed")
		kain = {k["nama"]: k for k in cat["kain"]}
		self.assertEqual(kain["Latex 1.5"]["ukuran"], [120, 200])
		self.assertEqual(kain["Motif"]["ukuran_twin"], [90, 120])
		self.assertEqual((cat["ukuran"], cat["ukuran_twin"]), ([90, 100, 120, 200], [90, 120]))
		dipan = {d["item_code"]: d for d in cat["dipan"]}
		self.assertEqual(dipan["CS-DIPAN-SB-CONFY"]["ukuran"], [120])
		self.assertTrue(dipan["CS-DIPAN-SB-SINGLE-BED-MOTIF"]["single_bed_knitting"])
		self.assertFalse(dipan["CS-DIPAN-SB-STANDAR"]["single_bed_knitting"])
		self.assertTrue(all(cat["tambahan"].values()))

	def test_catalog_rejects_dipan_springbed(self):
		with self.assertRaises(frappe_stub.ValidationError):
			setup().get_catalog("Dipan Springbed")


class RecomputeTests(unittest.TestCase):
	def test_recompute_from_spesifikasi(self):
		api = setup()
		for spec in (sb(lebar=95), sb(lebar=220, qty=2), sb(lebar=100, twin=True), dsb(laci=1, kolam=True), kasur()):
			with self.subTest(spec=spec):
				r = api.compute(spec)
				again = api.compute(r["spesifikasi"])
				self.assertEqual((again["unit_total"], again["item_code"]), (r["unit_total"], r["item_code"]))

	def test_modal_hidden_without_role(self):
		self.assertIsNone(setup().quote(sb(lebar=95))["modal"])
		self.assertEqual(setup(roles=("Accounts Manager",)).quote(sb(lebar=95))["modal"], 1000000)

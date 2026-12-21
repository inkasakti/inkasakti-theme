"""Pemuat pengaturan custom (custom_order/settings.py) dan bentuk DocType-nya."""

import importlib
import json
import sys
import unittest

from tests import frappe_stub
from tests.helpers import ROOT, load_app_module

D = frappe_stub._dict
DOCTYPE_DIR = ROOT / "inkasakti_theme/inkasakti_theme/doctype"


def setup(doc=None, roles=("Kasir POS",)):
	frappe = frappe_stub.install()
	load_app_module("brand")
	frappe.get_cached_doc = lambda dt, name=None: doc
	frappe.get_roles = lambda user=None: list(roles)
	for m in [m for m in sys.modules if m.startswith("inkasakti_theme.custom_order")]:
		del sys.modules[m]
	return importlib.import_module("inkasakti_theme.custom_order.settings")


def doctype_json(folder):
	return json.loads((DOCTYPE_DIR / folder / f"{folder}.json").read_text(encoding="utf-8"))


class SettingsTests(unittest.TestCase):
	def test_product_defaults_only_for_missing_values(self):
		s = setup(D(sofa_tanpa_dudukan_tunggal=None, bahan_laci_kulit=None)).load()
		self.assertEqual(s.sofa_tanpa_dudukan_tunggal, {"CS-SOFA-KERANG", "CS-SOFA-PRINCESS"})
		self.assertEqual(s.bahan_laci_kulit, {"KULIT-AUSTIN", "KULIT-HUMMER"})
		self.assertEqual(s.produk_tambahan, ())
		s = setup(D(sofa_tanpa_dudukan_tunggal="", bahan_laci_kulit="")).load()
		self.assertEqual((s.sofa_tanpa_dudukan_tunggal, s.bahan_laci_kulit), (frozenset(), frozenset()))

	def test_product_settings(self):
		s = setup(D(
			sofa_tanpa_dudukan_tunggal=" A \n\nB\nA", bahan_laci_kulit=" C \r\n  \n",
			produk_tambahan=[D(item="X", kelompok="Meja"), D(item=""), D(item="Y", kelompok="")],
		)).load()
		self.assertEqual(s.sofa_tanpa_dudukan_tunggal, {"A", "B"})
		self.assertEqual(s.bahan_laci_kulit, {"C"})
		self.assertEqual(s.produk_tambahan, (("X", "Meja"), ("Y", "Lainnya")))

	def test_product_doctypes(self):
		settings = doctype_json("inkasakti_custom_settings")
		f = {x["fieldname"]: x for x in settings["fields"]}
		for field, default in (("sofa_tanpa_dudukan_tunggal", "CS-SOFA-KERANG\nCS-SOFA-PRINCESS"), ("bahan_laci_kulit", "KULIT-AUSTIN\nKULIT-HUMMER")):
			self.assertEqual((f[field]["fieldtype"], f[field]["default"]), ("Small Text", default))
		child = doctype_json("inkasakti_custom_produk_tambahan")
		self.assertEqual((child["name"], child["istable"], child["module"]), ("Inkasakti Custom Produk Tambahan", 1, "Inkasakti Theme"))
		self.assertEqual((f["produk_tambahan"]["fieldtype"], f["produk_tambahan"]["options"]), ("Table", child["name"]))
		item, group = child["fields"]
		self.assertEqual(child["field_order"], ["item", "kelompok"])
		self.assertEqual((item["fieldname"], item["fieldtype"], item["options"], item["reqd"], item["in_list_view"]), ("item", "Link", "Item", 1, 1))
		self.assertEqual((group["fieldname"], group["fieldtype"], group["options"], group["default"], group["in_list_view"]),
			("kelompok", "Select", "Bantal\nMeja\nLainnya", "Bantal", 1))

	def test_load_maps_tables(self):
		doc = D(
			tingkat_bahan=[
				D(bahan="KAIN-KIMMY", grup="Kain", price_list_sofa="Custom Sofa | Kimmy-Clio", price_list_dipan="Custom Dipan | Kimmy"),
				D(bahan="Austin", grup="Kulit", price_list_sofa="Custom Sofa | Austin", price_list_dipan="Custom Dipan | Upgrade"),
				D(bahan="Clio", grup="Salah", price_list_sofa="Custom Sofa | Kimmy-Clio", price_list_dipan="Custom Dipan | Kimmy"),
			],
			gudang_bahan=" Gudang Bahan Baku - IKS ",
			cek_stok_bahan=0,
			stok_minimal_bahan="2.5",
			bongkar_pasang=[D(ukuran=160, item="CS-BONGKAR-PASANG-160")],
			dipan_tanpa_kolam="CS-DIPAN-MOLISS\n",
			peran_lihat_modal=[D(role="Accounts Manager")],
			peran_dp_kurang=[],
			dp_persen="50", batas_perjanjian="5000000", estimasi_selesai_hari="14",
		)
		s = setup(doc).load()
		self.assertEqual(s.tingkat["Austin"], ("Custom Sofa | Austin", "Custom Dipan | Upgrade"))
		self.assertEqual(s.tingkat_grup, {"KAIN-KIMMY": "Kain", "Austin": "Kulit"})
		self.assertEqual((s.gudang_bahan, s.cek_stok_bahan, s.stok_minimal_bahan), ("Gudang Bahan Baku - IKS", False, 2.5))
		self.assertEqual(s.bongkar_pasang[160], "CS-BONGKAR-PASANG-160")
		self.assertEqual(s.dipan_tanpa_kolam, {"CS-DIPAN-MOLISS"})
		self.assertEqual(s.peran_lihat_modal, ("Accounts Manager",))
		self.assertEqual(s.peran_dp_kurang, ())
		self.assertEqual((s.dp_persen, s.batas_perjanjian, s.estimasi_selesai_hari), (50.0, 5000000.0, 14))

	def test_stock_settings_defaults_and_doctypes(self):
		s = setup(D()).load()
		self.assertEqual((s.tingkat_grup, s.gudang_bahan, s.cek_stok_bahan, s.stok_minimal_bahan), ({}, "", True, 0.0))
		self.assertIs(setup(D(cek_stok_bahan="")).load().cek_stok_bahan, False)
		self.assertIs(setup(D(cek_stok_bahan="0")).load().cek_stok_bahan, False)
		self.assertIs(setup(D(cek_stok_bahan="1")).load().cek_stok_bahan, True)
		self.assertEqual(setup(D(stok_minimal_bahan=-3)).load().stok_minimal_bahan, 0.0)
		settings = doctype_json("inkasakti_custom_settings")
		f = {x["fieldname"]: x for x in settings["fields"]}
		self.assertEqual((f["gudang_bahan"]["fieldtype"], f["gudang_bahan"]["options"], f["gudang_bahan"]["default"]), ("Link", "Warehouse", "Gudang Bahan Baku - IKS"))
		self.assertEqual((f["cek_stok_bahan"]["fieldtype"], f["cek_stok_bahan"]["default"]), ("Check", "1"))
		self.assertEqual((f["stok_minimal_bahan"]["fieldtype"], f["stok_minimal_bahan"]["default"]), ("Float", "0"))
		tingkat = doctype_json("inkasakti_custom_tingkat_bahan")
		tf = {x["fieldname"]: x for x in tingkat["fields"]}
		self.assertEqual(tingkat["field_order"], ["bahan", "grup", "price_list_sofa", "price_list_dipan"])
		self.assertEqual((tf["grup"]["fieldtype"], tf["grup"]["options"], tf["grup"]["in_list_view"], tf["grup"]["columns"]), ("Select", "\nKain\nKulit", 1, 2))
		self.assertEqual(tf["price_list_dipan"]["columns"], 2)

	def test_load_maps_springbed_and_kasur(self):
		doc = D(
			springbed_ukuran=[D(item="JS 1", lebar=90, twin=1), D(item="JS 2", lebar="100", twin=0)],
			springbed_kain=[D(nama="Motif", price_list="Custom Springbed | Motif"), D(nama="Knitting", price_list="Custom Springbed | Knitting")],
			price_list_dipan_springbed="Custom Dipan Springbed",
			item_sandaran_kayu="CS-TAMBAH-SANDARAN-KAYU", item_kancing="CS-TAMBAH-KANCING",
			item_single_bed_knitting="CS-TAMBAH-SINGLE-BED-KNITTING", model_single_bed="Single Bed",
			kasur=[D(item="K-1", kelas="Super", ukuran="160x200")],
			price_list_kasur="Custom Kasur",
		)
		s = setup(doc).load()
		self.assertEqual(s.springbed_ukuran, (("JS 1", 90, True), ("JS 2", 100, False)))
		self.assertIs(s.springbed_ukuran[0][2], True)
		self.assertEqual(list(s.springbed_kain), ["Motif", "Knitting"])
		self.assertEqual(s.springbed_kain["Knitting"], "Custom Springbed | Knitting")
		self.assertEqual(s.price_list_dipan_springbed, "Custom Dipan Springbed")
		self.assertEqual((s.item_sandaran_kayu, s.item_kancing), ("CS-TAMBAH-SANDARAN-KAYU", "CS-TAMBAH-KANCING"))
		self.assertEqual((s.item_single_bed_knitting, s.model_single_bed), ("CS-TAMBAH-SINGLE-BED-KNITTING", "Single Bed"))
		self.assertEqual(s.kasur, (("K-1", "Super", "160x200"),))
		self.assertEqual(s.price_list_kasur, "Custom Kasur")

	def test_empty_springbed_and_kasur(self):
		s = setup(D()).load()
		self.assertEqual((s.springbed_ukuran, s.kasur), ((), ()))
		self.assertEqual(s.springbed_kain, {})
		for f in ("price_list_dipan_springbed", "item_sandaran_kayu", "item_kancing", "item_single_bed_knitting", "model_single_bed", "price_list_kasur"):
			self.assertIsNone(getattr(s, f), f)

	def test_new_doctype_json(self):
		f = {x["fieldname"]: x for x in doctype_json("inkasakti_custom_settings")["fields"]}
		for name, opt in (("springbed_ukuran", "Inkasakti Custom Springbed Ukuran"), ("springbed_kain", "Inkasakti Custom Springbed Kain"), ("kasur", "Inkasakti Custom Kasur")):
			self.assertEqual((f[name]["fieldtype"], f[name]["options"]), ("Table", opt))
			child = doctype_json(opt.lower().replace(" ", "_"))
			self.assertEqual((child["istable"], child["name"]), (1, opt))
		self.assertEqual((f["model_single_bed"]["fieldtype"], f["model_single_bed"]["options"]), ("Link", "Item"))
		order = doctype_json("inkasakti_custom_settings")["field_order"]
		self.assertEqual(sorted(order), sorted(f))
		k = {x["fieldname"]: x for x in doctype_json("inkasakti_custom_kasur")["fields"]}
		self.assertEqual(k["kelas"]["options"], "Biasa\nSuper\nHQ")

	def test_empty_and_blank_lines(self):
		s = setup(D(dipan_tanpa_kolam=" A \n\n  \nB")).load()
		self.assertEqual(s.dipan_tanpa_kolam, frozenset({"A", "B"}))
		self.assertEqual(s.tingkat, {})
		self.assertEqual(s.bongkar_pasang, {})

	def test_doctype_json_defaults(self):
		j = doctype_json("inkasakti_custom_settings")
		f = {x["fieldname"]: x for x in j["fields"]}
		self.assertEqual(j["issingle"], 1)
		self.assertEqual(j["module"], "Inkasakti Theme")
		self.assertEqual(f["dp_persen"]["default"], "50")
		self.assertEqual(f["refund_pelanggan_persen"]["default"], "80")
		self.assertEqual(f["batas_perjanjian"]["default"], "5000000")
		self.assertEqual(f["peran_dp_kurang"]["options"], "Inkasakti HR Role")
		self.assertEqual(doctype_json("inkasakti_custom_tingkat_bahan")["istable"], 1)
		self.assertEqual(doctype_json("inkasakti_custom_bongkar_pasang")["istable"], 1)

	def test_user_has_any_role(self):
		m = setup(D(), roles=("Kasir POS",))
		self.assertFalse(m.user_has_any_role(("System Manager",)))
		self.assertTrue(m.user_has_any_role(("System Manager", "Kasir POS")))
		self.assertFalse(m.user_has_any_role(()))


if __name__ == "__main__":
	unittest.main()

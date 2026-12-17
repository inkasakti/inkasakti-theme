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
	def test_load_maps_tables(self):
		doc = D(
			tingkat_bahan=[
				D(bahan="KAIN-KIMMY", price_list_sofa="Custom Sofa | Kimmy-Clio", price_list_dipan="Custom Dipan | Kimmy"),
				D(bahan="KULIT-AUSTIN", price_list_sofa="Custom Sofa | Austin", price_list_dipan="Custom Dipan | Upgrade"),
			],
			bongkar_pasang=[D(ukuran=160, item="CS-BONGKAR-PASANG-160")],
			dipan_tanpa_kolam="CS-DIPAN-MOLISS\n",
			peran_lihat_modal=[D(role="Accounts Manager")],
			peran_dp_kurang=[],
			dp_persen="50", batas_perjanjian="5000000", estimasi_selesai_hari="14",
		)
		s = setup(doc).load()
		self.assertEqual(s.tingkat["KULIT-AUSTIN"], ("Custom Sofa | Austin", "Custom Dipan | Upgrade"))
		self.assertEqual(s.bongkar_pasang[160], "CS-BONGKAR-PASANG-160")
		self.assertEqual(s.dipan_tanpa_kolam, {"CS-DIPAN-MOLISS"})
		self.assertEqual(s.peran_lihat_modal, ("Accounts Manager",))
		self.assertEqual(s.peran_dp_kurang, ())
		self.assertEqual((s.dp_persen, s.batas_perjanjian, s.estimasi_selesai_hari), (50.0, 5000000.0, 14))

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

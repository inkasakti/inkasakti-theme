"""Instalasi field/grup item custom dan validasi perjanjian tertulis."""

import importlib
import sys
import types
import unittest
from unittest.mock import Mock, patch

from tests import frappe_stub
from tests.helpers import load_app_module
from tests.test_pos_payment_settings import Doc

D = frappe_stub._dict
ITEM_FIELDS = {"custom_ik_kain", "custom_ik_warna", "custom_ik_ukuran", "custom_ik_konfigurasi", "custom_ik_tambahan", "custom_ik_catatan_produksi", "custom_ik_spesifikasi"}
HEADER_FIELDS = {"custom_ik_jenis_pesanan", "custom_ik_perjanjian_tertulis"}
SO_ONLY = {"custom_ik_alasan_batal", "custom_ik_batal_diproses", "custom_ik_client_key"}


def setup(batas=5000000, parents=("Raw Material", "All Item Groups")):
	frappe = frappe_stub.install()
	load_app_module("brand")
	for m in [m for m in sys.modules if m.startswith("inkasakti_theme.custom_order") or m.startswith("inkasakti_theme.pos_payment")]:
		del sys.modules[m]
	frappe.get_cached_doc = lambda dt, name=None: D(batas_perjanjian=batas)
	frappe.created_fields = []
	mod = types.ModuleType("frappe.custom.doctype.custom_field.custom_field")
	mod.create_custom_fields = lambda fields, update=False: frappe.created_fields.append(fields)
	for name in ("frappe.custom", "frappe.custom.doctype", "frappe.custom.doctype.custom_field"):
		sys.modules[name] = types.ModuleType(name)
	sys.modules[mod.__name__] = mod
	frappe.inserted_groups = []
	existing = set(parents)

	def get_doc(data, name=None):
		doc = D(data)
		doc.insert = lambda ignore_permissions=False: (frappe.inserted_groups.append(dict(doc)), existing.add(doc["item_group_name"]))
		return doc

	frappe.get_doc = get_doc
	frappe.db.exists = lambda dt, name=None: dt == "Item Group" and name in existing
	return frappe


def load(name):
	return importlib.import_module(f"inkasakti_theme.custom_order.{name}")


class InstallTests(unittest.TestCase):
	def test_run_seeds_defaults_and_adds_workspace_label(self):
		setup()
		install = load("install")
		with patch.object(install, "seed_defaults") as seed, patch.object(install, "add_workspace_link") as link:
			install.run()
		seed.assert_called_once_with()
		link.assert_called_once_with(doctype="Inkasakti Custom Settings", block_id="ik-custom-settings", label="Produk Custom Setting")

	def test_seed_defaults_idempotent(self):
		frappe = setup()
		install = load("install")
		doc = Doc(flags=D())
		seeded_fields = ("sofa_tanpa_dudukan_tunggal", "bahan_laci_kulit", "cek_stok_bahan", "stok_minimal_bahan", "gudang_bahan")
		frappe.db.exists = lambda dt, name: (dt, name) in {("DocType", install.DOCTYPE), ("Warehouse", install.DEFAULT_GUDANG_BAHAN)}
		frappe.db.get_singles_dict = lambda dt: {k: v for k, v in doc.items() if k in seeded_fields}
		frappe.db.set_single_value = Mock(side_effect=lambda dt, field, val: doc.update({field: val}))
		frappe.get_single = lambda dt: doc
		frappe.get_all = Mock(return_value=[D(item_code=c) for c in ("CS-AKS-BANTAL-1", "CS-AKS-MEJA-1", "CS-AKS-STOOL-1")])
		install.seed_defaults()
		self.assertEqual(doc.sofa_tanpa_dudukan_tunggal, "CS-SOFA-KERANG\nCS-SOFA-PRINCESS")
		self.assertEqual(doc.bahan_laci_kulit, "KULIT-AUSTIN\nKULIT-HUMMER")
		self.assertEqual((doc.cek_stok_bahan, doc.stok_minimal_bahan, doc.gudang_bahan), (1, 0, "Gudang Bahan Baku - IKS"))
		self.assertEqual([(r.item, r.kelompok) for r in doc.produk_tambahan], [("CS-AKS-BANTAL-1", "Bantal"), ("CS-AKS-MEJA-1", "Meja")])
		self.assertTrue(doc.flags.ignore_validate)
		doc.update(sofa_tanpa_dudukan_tunggal="", bahan_laci_kulit="KULIT-CLIO", cek_stok_bahan=0, stok_minimal_bahan=5, gudang_bahan="")
		install.seed_defaults()
		self.assertEqual(frappe.db.set_single_value.call_count, 5)
		self.assertEqual(doc.saves, 1)
		self.assertEqual(frappe.get_all.call_count, 1)
		self.assertEqual(frappe.get_all.call_args.kwargs["filters"], {"item_group": "Custom | Sofa Aksesori", "disabled": 0})
		self.assertEqual(frappe.errors, [])

	def test_seed_skips_missing_warehouse(self):
		frappe = setup()
		install = load("install")
		doc = Doc(flags=D())
		frappe.db.exists = lambda dt, name: (dt, name) == ("DocType", install.DOCTYPE)
		frappe.db.get_singles_dict = lambda dt: {}
		frappe.db.set_single_value = Mock(side_effect=lambda dt, field, val: doc.update({field: val}))
		frappe.get_single = lambda dt: doc
		frappe.get_all = Mock(return_value=[])
		install.seed_defaults()
		self.assertEqual((doc.cek_stok_bahan, doc.stok_minimal_bahan), (1, 0))
		self.assertNotIn("gudang_bahan", doc)

	def test_seed_skips_missing_settings_and_items(self):
		frappe = setup()
		install = load("install")
		install.seed_defaults()
		doc = Doc(flags=D())
		frappe.db.exists = lambda dt, name: True
		frappe.db.get_singles_dict = lambda dt: {
			"sofa_tanpa_dudukan_tunggal": "",
			"bahan_laci_kulit": "",
			"cek_stok_bahan": 0,
			"stok_minimal_bahan": 0,
			"gudang_bahan": "",
		}
		frappe.db.set_single_value = Mock()
		frappe.get_single = lambda dt: doc
		frappe.get_all = Mock(return_value=[])
		install.seed_defaults()
		self.assertEqual(frappe.db.set_single_value.call_count, 0)
		self.assertIsNone(doc.saves)
		self.assertEqual(frappe.errors, [])
		frappe.db.savepoint, frappe.db.rollback = Mock(), Mock()
		frappe.get_all.side_effect = frappe.DoesNotExistError("Item")
		install.seed_defaults()
		frappe.db.rollback.assert_called_once_with(save_point=frappe.db.savepoint.call_args.args[0])
		self.assertEqual(len(frappe.errors), 1)

	def test_fields_declared(self):
		frappe = setup()
		load("install").install_fields()
		fields = {}
		for batch in frappe.created_fields:
			for dt, rows in batch.items():
				fields.setdefault(dt, set()).update(r["fieldname"] for r in rows)
		for dt in ("Quotation", "Sales Order"):
			self.assertTrue(HEADER_FIELDS <= fields[dt], dt)
		self.assertTrue(SO_ONLY <= fields["Sales Order"])
		self.assertFalse(SO_ONLY & fields["Quotation"])
		for dt in ("Quotation Item", "Sales Order Item"):
			self.assertTrue(ITEM_FIELDS <= fields[dt], dt)

	def test_item_groups_created_once(self):
		frappe = setup()
		install = load("install")
		install.install_item_groups()
		install.install_item_groups()
		by_name = {g["item_group_name"]: g for g in frappe.inserted_groups}
		self.assertEqual(len(frappe.inserted_groups), 8)
		self.assertNotIn("Kulit", by_name)
		self.assertEqual(by_name["Custom"]["is_group"], 1)
		self.assertEqual(by_name["Custom"]["parent_item_group"], "All Item Groups")
		subs = [n for n in by_name if n.startswith("Custom | ")]
		self.assertEqual(len(subs), 7)
		self.assertIn("Custom | Dipan Springbed", subs)
		self.assertTrue(all(by_name[n]["parent_item_group"] == "Custom" for n in subs))


	def test_missing_parent_group_skipped_without_failing(self):
		frappe = setup(parents=())
		load("install").install_item_groups()  # tidak boleh melempar
		self.assertEqual(frappe.inserted_groups, [])
		self.assertEqual(len(frappe.errors), 8)  # Custom + 7 subgrup, masing-masing dilewati

	def test_client_key_field_hidden_readonly_nocopy(self):
		frappe = setup()
		load("install").install_fields()
		field = next(r for b in frappe.created_fields for r in b.get("Sales Order", []) if r["fieldname"] == "custom_ik_client_key")
		self.assertTrue(field["hidden"] and field["read_only"] and field["no_copy"])


class PerjanjianTests(unittest.TestCase):
	def check(self, **kw):
		frappe = setup()
		load("orders").validate_perjanjian(D(kw))
		return frappe

	def test_validate_perjanjian(self):
		with self.assertRaises(frappe_stub.ValidationError):
			self.check(custom_ik_jenis_pesanan="Custom", grand_total=5000001, custom_ik_perjanjian_tertulis=0)
		self.check(custom_ik_jenis_pesanan="Custom", grand_total=5000000, custom_ik_perjanjian_tertulis=0)
		self.check(custom_ik_jenis_pesanan="Ready Stock", grand_total=9000000, custom_ik_perjanjian_tertulis=0)
		self.check(custom_ik_jenis_pesanan="Custom", grand_total=9000000, custom_ik_perjanjian_tertulis=1)

	def test_message_formats_batas(self):
		with self.assertRaises(frappe_stub.ValidationError) as cm:
			self.check(custom_ik_jenis_pesanan="Custom", grand_total=6000000)
		self.assertIn("Rp5.000.000", str(cm.exception))


if __name__ == "__main__":
	unittest.main()

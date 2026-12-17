"""Instalasi field/grup item custom dan validasi perjanjian tertulis."""

import importlib
import sys
import types
import unittest

from tests import frappe_stub
from tests.helpers import load_app_module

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
		self.assertEqual(by_name["Kulit"]["parent_item_group"], "Raw Material")
		self.assertEqual(by_name["Custom"]["is_group"], 1)
		self.assertEqual(by_name["Custom"]["parent_item_group"], "All Item Groups")
		subs = [n for n in by_name if n.startswith("Custom | ")]
		self.assertEqual(len(subs), 6)
		self.assertTrue(all(by_name[n]["parent_item_group"] == "Custom" for n in subs))


	def test_missing_parent_group_skipped_without_failing(self):
		frappe = setup(parents=("All Item Groups",))
		load("install").install_item_groups()  # tidak boleh melempar
		names = {g["item_group_name"] for g in frappe.inserted_groups}
		self.assertNotIn("Kulit", names)
		self.assertIn("Custom", names)
		self.assertEqual(len(frappe.errors), 1)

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

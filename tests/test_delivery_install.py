import importlib
import json
import pathlib
import sys
import unittest

from tests import frappe_stub
from tests.test_pos_payment_settings import Doc, setup


class DeliveryInstallTests(unittest.TestCase):
	def setUp(self):
		self.workspace = Doc(content="[]")
		frappe, self.doc, _, _, self.fields = setup(workspace=self.workspace)
		self.frappe = frappe
		self.roles = {"Kasir POS", "Sales Manager", "System Manager"}
		self.uoms = {"Liter", "Pcs"}
		exists, get_doc = frappe.db.exists, frappe.get_doc

		def get_or_create(data, name=None):
			if isinstance(data, dict):
				return frappe_stub.FakeDoc(data)
			return get_doc(data, name)

		frappe.get_doc = get_or_create
		frappe.doc_validators["Role"] = [lambda doc: self.roles.add(doc.role_name)]
		frappe.db.exists = lambda dt, name: name in self.roles if dt == "Role" else (
			name in self.uoms if dt == "UOM" else exists(dt, name))
		frappe.db.get_singles_dict = lambda dt: dict(self.doc) if self.doc.saves else {}
		for name in ("install", "settings"):
			sys.modules.pop("inkasakti_theme.delivery." + name, None)
		self.install = importlib.import_module("inkasakti_theme.delivery.install")

	def test_install_creates_roles_fields_and_does_not_overwrite_settings(self):
		self.doc.update(
			peran_kepala_pengiriman=[{"role": "Dispatch"}], peran_tim_pengiriman=[{"role": "Fleet"}],
			peran_verifikator_bayar=[{"role": "Finance"}], wajib_mengetahui=0, wajib_foto_kirim=0,
			template_pesan_wa="Hai", default_fuel_uom="Gallon", tanggal_mulai_antrean="2026-01-01",
			wilayah_pencarian_alamat="Kabupaten Jayapura", batas_gratis_ongkir_sentani="Patokan toko",
		)
		self.doc.save()
		before = dict(self.doc)
		self.install.run()
		self.install.run()
		self.assertEqual(self.doc, before)
		self.assertCountEqual([r.role_name for r in frappe_stub.FakeDoc.inserted], ["Kepala Pengiriman", "Tim Pengiriman"])
		fields = {(dt, f["fieldname"]): f for dt, rows in self.fields[0].items() for f in rows}
		self.assertEqual({k: v["fieldtype"] for k, v in fields.items()}, {
			("Vehicle", "custom_ik_bbm_barcode"): "Attach Image",
			("Vehicle", "custom_ik_bbm_catatan"): "Data",
			("Sales Order", "custom_ik_siap_kirim"): "Check",
			("Payment Entry", "custom_ik_ekspedisi_stop"): "Data",
		})
		ready = fields["Sales Order", "custom_ik_siap_kirim"]
		self.assertEqual((int(ready["default"]), ready["no_copy"], ready["allow_on_submit"]), (0, 1, 1))
		stop = fields["Payment Entry", "custom_ik_ekspedisi_stop"]
		self.assertEqual((stop["read_only"], stop["no_copy"]), (1, 1))

	def test_first_install_seeds_valid_links_once_and_preserves_cleared_date(self):
		self.doc.default_fuel_uom = "Litre"
		self.install.run()
		self.assertEqual([r.role for r in self.doc.peran_kepala_pengiriman], ["Kepala Pengiriman", "System Manager"])
		self.assertEqual([r.role for r in self.doc.peran_tim_pengiriman], ["Tim Pengiriman", "Kepala Pengiriman", "System Manager"])
		self.assertEqual([r.role for r in self.doc.peran_verifikator_bayar], ["Kasir POS", "Sales Manager", "System Manager"])
		self.assertEqual(self.doc.default_fuel_uom, "Liter")
		self.assertEqual(self.doc.tanggal_mulai_antrean, self.frappe.utils.today())
		self.assertIn("{sisa_info}", self.doc.template_pesan_wa)
		self.assertEqual(self.doc.wilayah_pencarian_alamat.splitlines(), ["Kota Jayapura", "Kabupaten Jayapura"])
		self.assertEqual(self.doc.batas_gratis_ongkir_sentani, "Kali Bambar")
		self.doc.tanggal_mulai_antrean = None
		self.install.run()
		self.assertIsNone(self.doc.tanggal_mulai_antrean)
		self.assertEqual(self.doc.saves, 1)

	def test_workspace_shortcuts_added_once(self):
		self.install.add_workspace_shortcuts()
		self.install.add_workspace_shortcuts()
		self.assertCountEqual([(s.type, s.link_to or s.url) for s in self.workspace.shortcuts], [
			("DocType", "Inkasakti Delivery Settings"), ("DocType", "Inkasakti Ekspedisi"), ("URL", "/delivery"),
		])
		self.assertCountEqual([b["data"]["shortcut_name"] for b in json.loads(self.workspace.content)],
			["Inkasakti Delivery Settings", "Inkasakti Ekspedisi", "Pengiriman / Delivery"])

	def test_linux_install_script_compiles_and_runs_the_deploy_steps(self):
		path = pathlib.Path(__file__).resolve().parents[1] / "integrations" / "delivery" / "install.py"
		source = path.read_text(encoding="utf-8")
		compile(source, str(path), "exec")
		for step in ('"migrate"', '"build", "--app", "inkasakti_theme"', '"clear-cache"', "fcntl.flock", "site_config.json",
				"package-lock.json", '"npm"', '"ci"', '"--frozen-lockfile"', "sw.js", "delivery.html"):
			self.assertIn(step, source)

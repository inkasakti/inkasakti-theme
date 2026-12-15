"""Inkasakti POS Settings: pembaca aturan, isi awal, link workspace, validasi."""

import importlib
import json
import sys
import types
import unittest

from tests import frappe_stub
from tests.helpers import APP, load_app_module, load_hooks

DT = APP / "inkasakti_theme" / "doctype"


class Doc(frappe_stub._dict):
	validator = None  # set to the controller's validate to mimic a real save

	def append(self, field, row):
		self.setdefault(field, []).append(frappe_stub._dict(row))

	def save(self, ignore_permissions=False):
		if Doc.validator and not (self.flags or {}).get("ignore_validate"):
			Doc.validator(self)
		self.saves = (self.saves or 0) + 1


def setup(settings=None, modes=(), workspace=None):
	frappe = frappe_stub.install()
	load_app_module("brand")
	doc = Doc(settings or {})
	doc.flags = frappe_stub._dict()  # every real Document has flags
	frappe.get_cached_doc = lambda dt, name=None: doc
	frappe.get_single = lambda dt: doc
	docs = {("Workspace", "Inkasakti"): workspace} if workspace is not None else {}
	frappe.db.exists = lambda dt, name=None: (dt == "Mode of Payment" and name in modes) or (dt, name) in docs
	frappe.get_doc = lambda dt, name=None: docs[(dt, name)]
	created = []
	cf = types.ModuleType("frappe.custom.doctype.custom_field.custom_field")
	cf.create_custom_fields = lambda fields, update=True: created.append(fields)
	for name in ("frappe.custom", "frappe.custom.doctype", "frappe.custom.doctype.custom_field"):
		sys.modules[name] = types.ModuleType(name)
	sys.modules["frappe.custom.doctype.custom_field.custom_field"] = cf
	for name in [m for m in sys.modules if m.startswith("inkasakti_theme.pos_payment")]:
		del sys.modules[name]
	settings_mod = importlib.import_module("inkasakti_theme.pos_payment.settings")
	install = importlib.import_module("inkasakti_theme.pos_payment.install")
	return frappe, doc, settings_mod, install, created


ROW = dict(mode_of_payment="QRIS", wajib_foto_bukti=0, biaya_persen=1, minimal_total=0, keterangan="")
TRANSFER = dict(mode_of_payment="Transfer BCA", wajib_foto_bukti=1, biaya_persen=0, minimal_total=0, keterangan="")


class SettingsTests(unittest.TestCase):
	def test_defaults_when_never_saved(self):
		_, _, s, _, _ = setup()
		ps = s.load()
		self.assertTrue(ps.foto_aktif)
		self.assertTrue(ps.biaya_aktif)
		self.assertEqual(ps.rules, {})

	def test_rules_from_doc(self):
		_, _, s, _, _ = setup(dict(aktifkan_foto_bukti=1, aktifkan_biaya=1, akun_biaya="Admin Bank - IK", metode_bayar=[frappe_stub._dict(ROW), frappe_stub._dict(TRANSFER)]))
		ps = s.load()
		self.assertEqual(ps.akun_biaya, "Admin Bank - IK")
		self.assertEqual(ps.rules["QRIS"].biaya_persen, 1)
		self.assertTrue(ps.rules["Transfer BCA"].wajib_foto)

	def test_switch_off_zeroes_fees_and_photos(self):
		_, _, s, _, _ = setup(dict(aktifkan_foto_bukti=0, aktifkan_biaya=0, metode_bayar=[frappe_stub._dict(ROW), frappe_stub._dict(TRANSFER)]))
		ps = s.load()
		self.assertEqual(ps.rules["QRIS"].biaya_persen, 0)
		self.assertFalse(ps.rules["Transfer BCA"].wajib_foto)

	def test_as_client_shape(self):
		_, _, s, _, _ = setup(dict(metode_bayar=[frappe_stub._dict(ROW)]))
		data = s.as_client(s.load())
		self.assertEqual(data["rules"], [{"mode_of_payment": "QRIS", "wajib_foto": False, "biaya_persen": 1.0, "minimal_total": 0.0, "keterangan": ""}])
		json.dumps(data)

	def test_seed_only_when_empty(self):
		modes = ("QRIS", "Debit BCA", "Debit", "Transfer BCA", "Transfer BRI", "Transfer Mandiri", "FIF Transfer")
		_, doc, _, install, _ = setup(dict(metode_bayar=[frappe_stub._dict(ROW)]), modes=modes)
		install.seed_rules()
		self.assertEqual(len(doc.metode_bayar), 1)
		self.assertFalse(doc.saves)
		_, doc, _, install, _ = setup(dict(metode_bayar=[]), modes=modes)
		install.seed_rules()
		rows = {r.mode_of_payment: r for r in doc.metode_bayar}
		self.assertEqual(len(rows), 7)
		self.assertEqual((rows["QRIS"].biaya_persen, rows["QRIS"].minimal_total), (1, 0))
		self.assertEqual((rows["Debit"].biaya_persen, rows["Debit"].minimal_total), (0.1, 5000000))
		self.assertEqual(rows["Debit BCA"].biaya_persen, 0)
		self.assertTrue(all(rows[m].wajib_foto_bukti for m in ("Transfer BCA", "Transfer BRI", "Transfer Mandiri", "FIF Transfer")))

	def test_seed_survives_settings_validate_without_account(self):
		_, doc, _, install, _ = setup(dict(metode_bayar=[], akun_biaya=None), modes=("QRIS", "Debit"))
		controller = importlib.import_module("inkasakti_theme.inkasakti_theme.doctype.inkasakti_pos_settings.inkasakti_pos_settings")
		doc.flags = frappe_stub._dict()
		Doc.validator = lambda d: controller.InkasaktiPOSSettings.validate(d)
		try:
			install.seed_rules()
		finally:
			Doc.validator = None
		self.assertEqual(doc.saves, 1)

	def test_seed_skips_missing_modes(self):
		_, doc, _, install, _ = setup(dict(metode_bayar=[]), modes=("QRIS",))
		install.seed_rules()
		self.assertEqual([r.mode_of_payment for r in doc.metode_bayar], ["QRIS"])

	def test_workspace_link_idempotent(self):
		ws = Doc(shortcuts=[], content=json.dumps([{"type": "header", "data": {}}]))
		_, _, _, install, _ = setup(workspace=ws)
		install.add_workspace_link()
		install.add_workspace_link()
		self.assertEqual([s.link_to for s in ws.shortcuts], ["Inkasakti POS Settings"])
		blocks = [b for b in json.loads(ws.content) if b["type"] == "shortcut"]
		self.assertEqual(len(blocks), 1)
		self.assertEqual(blocks[0]["data"]["shortcut_name"], "Inkasakti POS Settings")
		self.assertEqual(ws.saves, 1)

	def test_workspace_missing_is_fine(self):
		_, _, _, install, _ = setup()
		install.add_workspace_link()

	def test_install_fields(self):
		_, _, _, install, created = setup()
		install.install_fields()
		fields = created[0]
		self.assertEqual([f["fieldname"] for f in fields["Sales Invoice Payment"]], ["custom_ik_porsi", "custom_ik_biaya", "custom_ik_bukti_transfer"])
		self.assertEqual(fields["Sales Taxes and Charges"][0]["fieldname"], "custom_ik_biaya_metode")
		self.assertTrue(all(f["read_only"] for rows in fields.values() for f in rows))


class DocTypeTests(unittest.TestCase):
	def load_controller(self):
		setup()
		return importlib.import_module("inkasakti_theme.inkasakti_theme.doctype.inkasakti_pos_settings.inkasakti_pos_settings")

	def test_doctype_json(self):
		meta = json.loads((DT / "inkasakti_pos_settings" / "inkasakti_pos_settings.json").read_text())
		self.assertEqual((meta["name"], meta["issingle"], meta["module"]), ("Inkasakti POS Settings", 1, "Inkasakti Theme"))
		self.assertEqual({f["fieldname"] for f in meta["fields"] if f["fieldtype"] not in ("Section Break", "Column Break") and not f["fieldname"].startswith("struk_")}, {"aktifkan_foto_bukti", "aktifkan_biaya", "akun_biaya", "metode_bayar"})
		child = json.loads((DT / "inkasakti_pos_metode_bayar" / "inkasakti_pos_metode_bayar.json").read_text())
		self.assertEqual(child["istable"], 1)
		self.assertEqual([f["fieldname"] for f in child["fields"]], ["mode_of_payment", "wajib_foto_bukti", "biaya_persen", "minimal_total", "keterangan"])

	def test_validate_requires_account_when_fee(self):
		mod = self.load_controller()
		doc = mod.InkasaktiPOSSettings(dict(aktifkan_biaya=1, akun_biaya="", metode_bayar=[frappe_stub._dict(ROW)]))
		with self.assertRaises(frappe_stub.ValidationError) as ctx:
			doc.validate()
		self.assertIn("Isi Akun Biaya di Inkasakti POS Settings.", str(ctx.exception))
		mod.InkasaktiPOSSettings(dict(aktifkan_biaya=1, akun_biaya="Admin Bank - IK", metode_bayar=[frappe_stub._dict(ROW)])).validate()

	def test_validate_rejects_duplicate_mode(self):
		mod = self.load_controller()
		doc = mod.InkasaktiPOSSettings(dict(akun_biaya="A", metode_bayar=[frappe_stub._dict(ROW), frappe_stub._dict(ROW)]))
		with self.assertRaises(frappe_stub.ValidationError):
			doc.validate()


class HookTests(unittest.TestCase):
	def test_install_hooks_keep_pos_delivery(self):
		hooks = load_hooks()
		for key in ("after_install", "after_migrate"):
			self.assertIn("inkasakti_theme.pos_delivery.install_fields", getattr(hooks, key))
			self.assertIn("inkasakti_theme.pos_payment.install.run", getattr(hooks, key))

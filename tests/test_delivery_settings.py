import importlib
import json
import sys
import unittest
from datetime import date

from tests import frappe_stub
from tests.helpers import APP


def load_settings():
	sys.modules.pop("inkasakti_theme.delivery.settings", None)
	return importlib.import_module("inkasakti_theme.delivery.settings")


class DeliverySettingsTests(unittest.TestCase):
	def schema(self, name):
		folder = name.lower().replace(" ", "_")
		path = APP / "inkasakti_theme" / "doctype" / folder / f"{folder}.json"
		doc = json.loads(path.read_text(encoding="utf-8"))
		self.assertEqual((doc["name"], doc["module"]), (name, "Inkasakti Theme"))
		fields = {f["fieldname"]: f for f in doc["fields"]}
		self.assertEqual(doc["field_order"], list(fields))
		return doc, fields

	def test_doctype_schemas_match_spec(self):
		role, fields = self.schema("Inkasakti Delivery Role")
		self.assertEqual(role["istable"], 1)
		self.assertEqual([fields["role"][k] for k in ("fieldtype", "options", "reqd", "in_list_view")],
			["Link", "Role", 1, 1])
		settings, fields = self.schema("Inkasakti Delivery Settings")
		self.assertEqual(settings["issingle"], 1)
		for key in ("peran_kepala_pengiriman", "peran_tim_pengiriman", "peran_verifikator_bayar"):
			self.assertEqual((fields[key]["fieldtype"], fields[key]["options"]), ("Table MultiSelect", role["name"]))
		for key in ("wajib_mengetahui", "wajib_foto_kirim"):
			self.assertEqual(fields[key]["default"], "1")
		self.assertEqual(fields["default_fuel_uom"]["default"], "Litre")

		trip, header = self.schema("Inkasakti Ekspedisi")
		stop, row = self.schema("Inkasakti Ekspedisi Stop")
		self.assertEqual((trip["is_submittable"], trip["autoname"]), (0, "naming_series:"))
		self.assertEqual(header["naming_series"]["default"], "EKS-.YYYY.-.####")
		self.assertEqual((header["stops"]["options"], stop["istable"]), (stop["name"], 1))
		for key in ("tanggal", "company", "driver", "vehicle", "stops"):
			self.assertEqual(header[key]["reqd"], 1)
		self.assertEqual((row["reference_name"]["fieldtype"], row["reference_name"]["options"]),
			("Dynamic Link", "reference_doctype"))
		for field, options in (
			(header["status"], "Draft\nSiap Berangkat\nDalam Perjalanan\nSelesai\nDibatalkan"),
			(row["reference_doctype"], "Sales Invoice\nSales Order"),
			(row["status_bayar_awal"], "Lunas\nDP\nBelum Lunas"),
			(row["status_kirim"], "Menunggu\nDiantar\nTerkirim\nGagal Kirim"),
			(row["metode_bayar_lapangan"], "\nCash\nTransfer\nTidak Ada"),
			(row["status_verifikasi_bayar"], "Tidak Perlu\nBelum Ditagih\nTunai di Sopir\nMenunggu Verifikasi\nPerlu Tinjau\nTerverifikasi\nDitolak"),
		):
			self.assertEqual((field["fieldtype"], field["options"]), ("Select", options))
		for key, kind in (("biaya_metode", "Currency"), ("synced_client_keys", "Small Text"),
			("diverifikasi_oleh", "Link"), ("diverifikasi_pada", "Datetime"), ("payment_entry", "Link")):
			self.assertEqual((row[key]["fieldtype"], row[key]["read_only"]), (kind, 1))

	def test_load_falls_back_to_default_roles_when_empty(self):
		frappe = frappe_stub.install(roles=["Tim Pengiriman"], settings={"peran_tim_pengiriman": []})
		settings = load_settings()
		s = settings.load()
		self.assertEqual(s.kepala_roles, ("Kepala Pengiriman", "System Manager"))
		self.assertEqual(s.tim_roles, ("Tim Pengiriman", "Kepala Pengiriman", "System Manager"))
		self.assertEqual(s.verifikator_roles, ("Kasir POS", "Sales Manager", "System Manager"))
		self.assertTrue(s.wajib_mengetahui and s.wajib_foto_kirim)
		self.assertEqual((s.default_fuel_uom, s.tanggal_mulai_antrean), ("Litre", None))
		self.assertEqual(s.template_pesan_wa, settings.DEFAULT_WA_TEMPLATE)
		self.assertFalse(settings.is_kepala())
		self.assertTrue(settings.is_tim())
		self.assertFalse(settings.is_verifikator())
		frappe.roles = ["System Manager"]
		self.assertTrue(settings.is_kepala() and settings.is_tim() and settings.is_verifikator())

	def test_admin_roles_replace_defaults_and_check_the_requested_user(self):
		frappe = frappe_stub.install(settings=dict(
			peran_kepala_pengiriman=[{"role": "Dispatch"}], peran_tim_pengiriman=[{"role": "Fleet"}],
			peran_verifikator_bayar=[{"role": "Finance"}], wajib_mengetahui="0", wajib_foto_kirim=0,
			default_fuel_uom="Liter", tanggal_mulai_antrean=date(2026, 12, 21), template_pesan_wa="Hai {customer}",
		))
		frappe.get_roles = lambda user=None: ["Dispatch", "Fleet", "Finance"] if user == "other" else ["System Manager"]
		settings = load_settings()
		for check in (settings.is_kepala, settings.is_tim, settings.is_verifikator):
			self.assertFalse(check())
			self.assertTrue(check("other"))
		s = settings.load()
		self.assertFalse(s.wajib_mengetahui or s.wajib_foto_kirim)
		self.assertEqual((s.default_fuel_uom, s.tanggal_mulai_antrean, s.template_pesan_wa),
			("Liter", "2026-12-21", "Hai {customer}"))

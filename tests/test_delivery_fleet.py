"""Armada ERPNext dan akses ke gambar BBM privat."""

import importlib
import json
import sys
import unittest
from unittest.mock import patch

from tests.test_delivery_api import D, setup
from tests.test_pos_payment_proof import data_url


class FleetTests(unittest.TestCase):
	def setUp(self):
		self.f = setup(self)
		self.fleet = importlib.import_module("inkasakti_theme.delivery.fleet")
		self.rows = self.f.db.rows

	def vehicle(self):
		return self.fleet.save_vehicle(json.dumps(dict(license_plate="PA 234", make="A", model="M",
			fuel_type="Diesel", bbm_barcode_data_url=data_url(), bbm_catatan="Solar", company="Other")))

	def test_save_vehicle_fills_erp_required_defaults_and_stores_private_bbm_barcode(self):
		saved = self.vehicle()
		car, photo = self.rows["Vehicle"][-1], self.rows["File"][0]
		self.assertEqual((car.company, car.last_odometer, car.uom), ("PT", 0, "Liter"))
		self.assertEqual((photo.is_private, photo.attached_to_doctype, photo.attached_to_name), (1, "Vehicle", car.name))
		self.assertEqual(car.custom_ik_bbm_barcode, saved["bbm_barcode"])
		self.assertIn("get_private_image", saved["bbm_barcode_api_url"])
		car.last_odometer = 42
		self.fleet.save_vehicle(name=car.name, bbm_catatan="Baru", last_odometer=0)
		self.assertEqual((car.last_odometer, car.custom_ik_bbm_catatan, car.custom_ik_bbm_barcode), (42, "Baru", photo.file_url))

	def test_save_driver_links_employee_and_user_from_any_department(self):
		driver = self.fleet.save_driver(employee="E", user="override", license_number="SIM-1")
		self.assertEqual((driver["employee"], driver["full_name"], driver["user"], driver["cell_number"]),
			("E", "Eka", "helper", "081234567890"))
		self.assertEqual(self.fleet.list_fleet()["employees"][0]["department"], "Produksi")
		self.rows["Employee"][0].status = "Left"
		with self.assertRaises(self.f.ValidationError):
			self.fleet.save_driver(employee="E")
		manual = self.fleet.save_driver({"full_name": "Dodi", "cell_number": "081234567891", "user": "override"})
		self.assertFalse(manual["user"])

	def test_non_kepala_can_read_bbm_barcode_but_cannot_edit_fleet(self):
		url = self.vehicle()["bbm_barcode"]
		self.f.roles = ["Tim Pengiriman"]
		api = importlib.import_module("inkasakti_theme.delivery.api")
		pwa = importlib.import_module("inkasakti_theme.delivery.pwa")
		fleet = api.list_fleet()
		self.assertFalse(fleet["employees"])
		self.assertEqual(fleet["vehicles"][-1]["bbm_barcode"], url)
		with patch.dict(sys.modules, {"werkzeug.wrappers": D(Response=lambda data, mimetype: D(data=data, headers={}))}):
			self.assertEqual(pwa.get_private_image(url).data, self.rows["File"][0].content)
		for fn in (api.save_vehicle, api.save_driver):
			with self.assertRaises(self.f.PermissionError):
				fn({})
		self.f.roles = ["Employee"]
		with self.assertRaises(self.f.PermissionError):
			pwa.get_private_image(url)
		with self.assertRaises(self.f.PermissionError):
			self.fleet.list_fleet()

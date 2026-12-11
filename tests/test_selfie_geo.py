import importlib
import unittest

from tests import frappe_stub
from tests.helpers import load_app_module

OFFICE = (-2.559865, 140.714109)


def modules(office=None, **values):
	"""office: the Shift Location row (latitude, longitude, checkin_radius) linked in the settings."""
	frappe = frappe_stub.install(settings=dict(values, office_location="Kantor") if office else values)
	if office:
		frappe.db.get_value = lambda doctype, name, fields, as_dict=False: frappe_stub._dict(office) if doctype == "Shift Location" else None
	load_app_module("brand")
	return importlib.import_module("inkasakti_theme.selfie.geo"), importlib.import_module("inkasakti_theme.selfie.settings")


class DistanceTest(unittest.TestCase):
	def test_zero_distance(self):
		geo, _ = modules()
		self.assertAlmostEqual(geo.distance_m(*OFFICE, *OFFICE), 0.0, places=3)

	def test_known_distance(self):
		geo, _ = modules()
		# 0.001 deg latitude ~ 111.19 m
		self.assertAlmostEqual(geo.distance_m(0, 0, 0.001, 0), 111.19, delta=0.1)
		# observed check-ins ~13 m from the office pin
		self.assertLess(geo.distance_m(*OFFICE, -2.55992, 140.71406), 20)


class ClassifyTest(unittest.TestCase):
	def test_inside_and_outside_default_radius_350(self):
		geo, settings = modules()
		s = settings.get()
		status, d = geo.classify(s, -2.55992, 140.71406)
		self.assertEqual(status, geo.INSIDE)
		self.assertLess(d, 20)
		# ~0.004 deg lat = ~445 m -> outside 350 m
		status, d = geo.classify(s, OFFICE[0] + 0.004, OFFICE[1])
		self.assertEqual(status, geo.PENDING)
		self.assertGreater(d, 350)
		# ~0.003 deg = ~334 m -> inside
		self.assertEqual(geo.classify(s, OFFICE[0] + 0.003, OFFICE[1])[0], geo.INSIDE)

	def test_missing_gps_is_pending(self):
		geo, settings = modules()
		s = settings.get()
		self.assertEqual(geo.classify(s, None, None), (geo.PENDING, None))
		self.assertEqual(geo.classify(s, 0, 0), (geo.PENDING, None))
		self.assertEqual(geo.classify(s, "", ""), (geo.PENDING, None))

	def test_disabled_or_unset_office_is_inside(self):
		geo, settings = modules(require_office_radius=0)
		self.assertEqual(geo.classify(settings.get(), None, None)[0], geo.INSIDE)
		geo, settings = modules(office={"latitude": 0, "longitude": 0, "checkin_radius": 350})
		self.assertEqual(geo.classify(settings.get(), 5, 5)[0], geo.INSIDE)

	def test_custom_radius(self):
		geo, settings = modules(office={"latitude": OFFICE[0], "longitude": OFFICE[1], "checkin_radius": 1000})
		self.assertEqual(geo.classify(settings.get(), OFFICE[0] + 0.004, OFFICE[1])[0], geo.INSIDE)

	def test_status_labels(self):
		geo, _ = modules()
		self.assertEqual((geo.INSIDE, geo.PENDING, geo.APPROVED, geo.REJECTED), ("Di area kantor", "Menunggu persetujuan", "Disetujui", "Ditolak"))
		self.assertEqual(geo.REASONS, ("Perjalanan dinas", "Kerja lapangan"))


class SettingsOfficeTest(unittest.TestCase):
	def test_office_defaults(self):
		_, settings = modules()
		s = settings.get()
		self.assertEqual((s.office_lat, s.office_lon, s.office_radius_m), OFFICE + (350,))
		self.assertTrue(s.require_office_radius)
		self.assertEqual(s.notify_users, ("Administrator",))

	def test_office_values(self):
		users = [frappe_stub._dict(user="a@x.id"), frappe_stub._dict(user="b@x.id")]
		_, settings = modules(office={"latitude": 1.5, "longitude": 2.5, "checkin_radius": 200}, notify_users=users)
		s = settings.get()
		self.assertEqual((s.office_lat, s.office_lon, s.office_radius_m), (1.5, 2.5, 200))
		self.assertEqual(s.notify_users, ("a@x.id", "b@x.id"))


if __name__ == "__main__":
	unittest.main()

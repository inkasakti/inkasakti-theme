import importlib
import unittest

from tests import frappe_stub
from tests.helpers import load_app_module

HR = ("Employee", "HR Manager")
EMP = ("Employee",)


def setup(roles=EMP, **settings):
	frappe = frappe_stub.install(roles=roles, settings=settings)
	load_app_module("brand")
	return frappe, importlib.import_module("inkasakti_theme.selfie.rules")


def checkin(**kw):
	return frappe_stub.FakeDoc(doctype="Employee Checkin", employee="HR-EMP-00023", log_type="IN", **kw)


class RulesTest(unittest.TestCase):
	def assert_rejected(self, rules, doc):
		with self.assertRaises(frappe_stub.ValidationError) as ctx:
			rules.validate(doc)
		self.assertEqual(str(ctx.exception), rules.REJECT_MESSAGE)

	def test_message(self):
		_, rules = setup()
		self.assertEqual(rules.REJECT_MESSAGE, "Absen harus dilakukan lewat kamera di app Inkasakti HR.")
		self.assertEqual(rules.FLAG, "ik_selfie_checkin")

	def test_off_when_not_required(self):
		_, rules = setup(require_selfie=0)
		doc = checkin()
		rules.validate(doc)
		self.assertIsNone(doc.get("ik_source"))

	def test_camera_flag_passes_and_marks_kamera(self):
		frappe, rules = setup()
		frappe.flags.ik_selfie_checkin = True
		doc = checkin(ik_selfie="/private/files/x.jpg")
		rules.validate(doc)
		self.assertEqual(doc.ik_source, "Kamera")

	def test_device_with_hr_role_passes_marks_mesin(self):
		_, rules = setup(roles=HR)
		doc = checkin(device_id="FP-01")
		rules.validate(doc)
		self.assertEqual(doc.ik_source, "Mesin")

	def test_device_switch_off_rejected(self):
		_, rules = setup(roles=HR, exempt_device_logs=0, exempt_manual_entry=0)
		self.assert_rejected(rules, checkin(device_id="FP-01"))

	def test_device_custom_role(self):
		_, rules = setup(roles=("Fingerprint Sync",), hr_roles=[frappe_stub._dict(role="Fingerprint Sync")])
		doc = checkin(device_id="FP-01")
		rules.validate(doc)
		self.assertEqual(doc.ik_source, "Mesin")

	def test_employee_with_device_id_rejected(self):
		_, rules = setup(roles=EMP)
		self.assert_rejected(rules, checkin(device_id="FP-01"))

	def test_manual_hr_passes_marks_manual(self):
		_, rules = setup(roles=HR)
		doc = checkin()
		rules.validate(doc)
		self.assertEqual(doc.ik_source, "Manual")

	def test_manual_switch_off_rejected(self):
		_, rules = setup(roles=HR, exempt_manual_entry=0)
		self.assert_rejected(rules, checkin())

	def test_device_switch_off_but_manual_on_counts_as_manual(self):
		_, rules = setup(roles=HR, exempt_device_logs=0)
		doc = checkin(device_id="FP-01")
		rules.validate(doc)
		self.assertEqual(doc.ik_source, "Manual")

	def test_employee_plain_insert_rejected(self):
		_, rules = setup(roles=EMP)
		self.assert_rejected(rules, checkin())

	def test_selfie_field_alone_not_enough(self):
		_, rules = setup(roles=EMP)
		self.assert_rejected(rules, checkin(ik_selfie="/private/files/old.jpg"))

	def test_existing_doc_untouched(self):
		_, rules = setup(roles=EMP)
		doc = checkin(ik_source="Kamera")
		doc["__saved"] = True
		rules.validate(doc)
		self.assertEqual(doc.ik_source, "Kamera")


if __name__ == "__main__":
	unittest.main()

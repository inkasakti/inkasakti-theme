import importlib
import unittest

from tests import frappe_stub
from tests.helpers import load_app_module
from tests.test_selfie_images import img_b64

USER = "emp@inkasakti.co.id"
EMP = frappe_stub._dict(name="HR-EMP-00023", employee_name="Budi")


def setup(last_log=None, employee=EMP, user=USER):
	frappe = frappe_stub.install(user=user)
	load_app_module("brand")
	rules = importlib.import_module("inkasakti_theme.selfie.rules")
	api = importlib.import_module("inkasakti_theme.selfie.api")

	def lookup(doctype, filters, fieldname, as_dict, order_by):
		if doctype == "Employee":
			return employee
		if doctype == "Employee Checkin":
			return last_log
		return None

	frappe.db.lookup = lookup
	frappe.doc_validators["Employee Checkin"] = [rules.validate]
	return frappe, api


class StartTest(unittest.TestCase):
	def test_start_requires_login(self):
		_, api = setup(user="Guest")
		with self.assertRaises(frappe_stub.PermissionError):
			api.start()

	def test_start_requires_active_employee(self):
		_, api = setup(employee=None)
		with self.assertRaises(frappe_stub.ValidationError):
			api.start()

	def test_start_next_action(self):
		self.assertEqual(setup(last_log=None)[1].start()["next_action"], "IN")
		self.assertEqual(setup(last_log="IN")[1].start()["next_action"], "OUT")
		self.assertEqual(setup(last_log="OUT")[1].start()["next_action"], "IN")

	def test_start_issues_token_120s(self):
		frappe, api = setup()
		r = api.start()
		self.assertEqual(r["employee"], "HR-EMP-00023")
		self.assertEqual(r["employee_name"], "Budi")
		value, until = frappe.cache.data[f"ik_selfie_token:{r['token']}"]
		self.assertEqual(value, USER)
		self.assertEqual((until - frappe.clock.now).total_seconds(), 120)


class SubmitTest(unittest.TestCase):
	def checkins(self):
		return [d for d in frappe_stub.FakeDoc.inserted if d.doctype == "Employee Checkin"]

	def test_submit_sets_flag_server_time_gps(self):
		frappe, api = setup(last_log="IN")
		token = api.start()["token"]
		r = api.submit(token, img_b64(), latitude="-2.5599", longitude="140.714")
		doc = self.checkins()[0]
		self.assertEqual(r["log_type"], "OUT")
		self.assertEqual(doc.log_type, "OUT")
		self.assertEqual(doc.time, frappe.clock.now)
		self.assertEqual((doc.latitude, doc.longitude), (-2.5599, 140.714))
		self.assertEqual(doc.ik_source, "Kamera")
		self.assertTrue(doc.ik_selfie.startswith("/private/files/ik-selfie-"))
		f = [d for d in frappe_stub.FakeDoc.inserted if d.doctype == "File"][0]
		self.assertEqual(f.is_private, 1)
		self.assertIn(("File", f.name, {"attached_to_doctype": "Employee Checkin", "attached_to_name": doc.name, "attached_to_field": "ik_selfie"}, None, False), frappe.db.set_calls)

	def test_submit_token_once(self):
		_, api = setup()
		token = api.start()["token"]
		api.submit(token, img_b64())
		with self.assertRaises(frappe_stub.ValidationError):
			api.submit(token, img_b64(size=(65, 65)))

	def test_submit_token_other_user(self):
		frappe, api = setup()
		token = api.start()["token"]
		frappe.session.user = "other@inkasakti.co.id"
		with self.assertRaises(frappe_stub.PermissionError):
			api.submit(token, img_b64())

	def test_submit_token_expired(self):
		import datetime as dt
		frappe, api = setup()
		token = api.start()["token"]
		frappe.clock.now += dt.timedelta(seconds=121)
		with self.assertRaises(frappe_stub.ValidationError):
			api.submit(token, img_b64())

	def test_submit_without_token_rejected(self):
		_, api = setup()
		with self.assertRaises(frappe_stub.ValidationError):
			api.submit("", img_b64())

	def test_submit_duplicate_photo_rejected(self):
		frappe, api = setup()
		frappe.db.rows["File"] = [{"name": "FILE-OLD"}]
		token = api.start()["token"]
		with self.assertRaises(frappe_stub.ValidationError):
			api.submit(token, img_b64())
		self.assertEqual(self.checkins(), [])

	def test_file_removed_when_checkin_fails(self):
		frappe, api = setup()
		token = api.start()["token"]
		real_insert = frappe_stub.FakeDoc.insert

		def failing(self, ignore_permissions=False):
			if self.get("doctype") == "Employee Checkin":
				raise frappe_stub.ValidationError("shift error")
			return real_insert(self, ignore_permissions)

		frappe_stub.FakeDoc.insert = failing
		try:
			with self.assertRaises(frappe_stub.ValidationError):
				api.submit(token, img_b64())
		finally:
			frappe_stub.FakeDoc.insert = real_insert
		f = [d for d in frappe_stub.FakeDoc.inserted if d.doctype == "File"][0]
		self.assertIn(("File", f.name), frappe.deleted)

	def test_flag_reset_after_submit(self):
		frappe, api = setup()
		api.submit(api.start()["token"], img_b64())
		self.assertFalse(frappe.flags.get("ik_selfie_checkin"))

	def test_file_name_carries_hash(self):
		_, api = setup()
		api.submit(api.start()["token"], img_b64())
		f = [d for d in frappe_stub.FakeDoc.inserted if d.doctype == "File"][0]
		self.assertRegex(f.file_name, r"^ik-selfie-[0-9a-f]{16}-[0-9a-f]{6}\.jpg$")


if __name__ == "__main__":
	unittest.main()

import importlib
import unittest

from tests import frappe_stub
from tests.helpers import load_app_module
from tests.test_selfie_images import img_b64

USER = "emp@inkasakti.co.id"
EMP = frappe_stub._dict(name="HR-EMP-00023", employee_name="Budi")
IN_OFFICE = {"latitude": "-2.55992", "longitude": "140.71406"}
FAR = {"latitude": "-2.5310", "longitude": "140.7000"}  # ~3.5 km away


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


class LunchTest(unittest.TestCase):
	def test_half_day_and_timed_permits_cover_only_the_matching_checkpoint(self):
		from datetime import timedelta
		_, api = setup()
		permit = frappe_stub._dict(kind="Izin Setengah Hari", session_part="Pagi")
		self.assertTrue(api._covers_break(permit, 12, "Pagi"))
		self.assertFalse(api._covers_break(permit, 13, "Sore"))
		permit.update(kind="Izin di Tengah Jam Kerja", start_time=timedelta(hours=11), end_time="13:00:00")
		self.assertTrue(api._covers_break(permit, 12, "Pagi"))
		self.assertFalse(api._covers_break(permit, 13, "Sore"))
		permit.kind = "Lupa Absen"
		self.assertFalse(api._covers_break(permit, 12, "Pagi"))
		permit.missed_session = "Kembali bekerja"
		self.assertTrue(api._covers_break(permit, 13, "Sore"))

	def test_break_selfie_skips_auto_attendance(self):
		from unittest.mock import patch
		frappe, api = setup(last_log="IN")
		token = api.start()["token"]
		with patch.object(api, "break_slots", return_value=[{"event": api.BREAK_START, "available": True}]):
			result = api.submit(token, img_b64(), break_event=api.BREAK_START, **IN_OFFICE)
		self.assertEqual(result["log_type"], "OUT")
		doc = next(d for d in frappe_stub.FakeDoc.inserted if d.name == result["name"])
		self.assertEqual(doc.skip_auto_attendance, 1)
		self.assertEqual(doc.ik_break_event, api.BREAK_START)
		self.assertTrue(doc.ik_break_slot_key)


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

	def test_next_action_resets_at_midnight(self):
		frappe, api = setup(last_log="IN")
		seen = []
		orig = frappe.db.lookup

		def capture(doctype, filters, fieldname, as_dict, order_by):
			if doctype == "Employee Checkin":
				seen.append(filters)
			return orig(doctype, filters, fieldname, as_dict, order_by)

		frappe.db.lookup = capture
		api.start()
		self.assertEqual(seen[-1]["time"], ["between", ["2026-12-09 00:00:00", "2026-12-09 23:59:59"]])

	def test_late_checkout_requires_reason_after_shift_end(self):
		import datetime as dt

		frappe, api = setup(last_log="IN")
		frappe.clock.now = dt.datetime(2026, 12, 9, 17, 15, 0)
		info = api.start()
		self.assertTrue(info["late_checkout"])
		self.assertEqual(info["shift_end"], "16.30")
		with self.assertRaises(frappe_stub.ValidationError):
			api.submit(info["token"], img_b64(), **IN_OFFICE)
		with self.assertRaises(frappe_stub.ValidationError):
			api.submit(info["token"], img_b64(), late_reason="Lainnya", late_note=" ", **IN_OFFICE)
		# token not spent by failed validation; valid late checkout succeeds
		api.submit(info["token"], img_b64(), late_reason="Lupa check-out", late_note="Kelupaan", **IN_OFFICE)
		doc = [d for d in frappe_stub.FakeDoc.inserted if d.doctype == "Employee Checkin"][0]
		self.assertEqual(doc.ik_late_checkout_reason, "Lupa check-out")
		self.assertEqual(doc.ik_late_checkout_note, "Kelupaan")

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
		api.submit(token, img_b64(), **IN_OFFICE)
		with self.assertRaises(frappe_stub.ValidationError):
			api.submit(token, img_b64(size=(65, 65)), **IN_OFFICE)

	def test_token_spent_by_a_parallel_send(self):
		"""Both sends read the token before either deletes it: only the one whose delete removes it goes on."""
		frappe, api = setup()
		token = api.start()["token"]
		read = frappe.cache.get_value
		frappe.cache.get_value = lambda key: (read(key), frappe.cache.data.pop(key))[0]  # the other send deletes it now
		with self.assertRaises(frappe_stub.ValidationError):
			api.submit(token, img_b64(), **IN_OFFICE)

	def test_submit_token_other_user(self):
		frappe, api = setup()
		token = api.start()["token"]
		frappe.session.user = "other@inkasakti.co.id"
		with self.assertRaises(frappe_stub.PermissionError):
			api.submit(token, img_b64(), **IN_OFFICE)

	def test_submit_token_expired(self):
		import datetime as dt
		frappe, api = setup()
		token = api.start()["token"]
		frappe.clock.now += dt.timedelta(seconds=121)
		with self.assertRaises(frappe_stub.ValidationError):
			api.submit(token, img_b64(), **IN_OFFICE)

	def test_submit_without_token_rejected(self):
		_, api = setup()
		with self.assertRaises(frappe_stub.ValidationError):
			api.submit("", img_b64(), **IN_OFFICE)

	def test_submit_duplicate_photo_rejected(self):
		frappe, api = setup()
		frappe.db.rows["File"] = [{"name": "FILE-OLD"}]
		token = api.start()["token"]
		with self.assertRaises(frappe_stub.ValidationError):
			api.submit(token, img_b64(), **IN_OFFICE)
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
				api.submit(token, img_b64(), **IN_OFFICE)
		finally:
			frappe_stub.FakeDoc.insert = real_insert
		f = [d for d in frappe_stub.FakeDoc.inserted if d.doctype == "File"][0]
		self.assertIn(("File", f.name), frappe.deleted)

	def test_flag_reset_after_submit(self):
		frappe, api = setup()
		api.submit(api.start()["token"], img_b64(), **IN_OFFICE)
		self.assertFalse(frappe.flags.get("ik_selfie_checkin"))

	def test_file_name_carries_hash(self):
		_, api = setup()
		api.submit(api.start()["token"], img_b64(), **IN_OFFICE)
		f = [d for d in frappe_stub.FakeDoc.inserted if d.doctype == "File"][0]
		self.assertRegex(f.file_name, r"^ik-selfie-[0-9a-f]{16}-[0-9a-f]{6}\.jpg$")


class LocationTest(unittest.TestCase):
	def checkins(self):
		return [d for d in frappe_stub.FakeDoc.inserted if d.doctype == "Employee Checkin"]

	def notes(self):
		return [d for d in frappe_stub.FakeDoc.inserted if d.doctype == "Notification Log"]

	def test_start_returns_office(self):
		_, api = setup()
		self.assertEqual(api.start()["office"], {"lat": -2.559865, "lon": 140.714109, "radius": 350})

	def test_start_office_none_when_disabled(self):
		frappe, api = setup()
		frappe.settings_doc["require_office_radius"] = 0
		self.assertIsNone(api.start()["office"])

	def test_inside_counts_immediately(self):
		_, api = setup()
		r = api.submit(api.start()["token"], img_b64(), **IN_OFFICE)
		doc = self.checkins()[0]
		self.assertEqual(doc.ik_location_status, "Di area kantor")
		self.assertEqual(doc.skip_auto_attendance, 0)
		self.assertLess(doc.ik_distance_m, 20)
		self.assertEqual(r["status"], "Di area kantor")
		self.assertEqual(self.notes(), [])

	def test_outside_needs_reason_before_anything_is_saved(self):
		_, api = setup()
		token = api.start()["token"]
		with self.assertRaises(frappe_stub.ValidationError):
			api.submit(token, img_b64(), **FAR)
		self.assertEqual(frappe_stub.FakeDoc.inserted, [])
		# the same camera session can still send once the reason is filled in
		api.submit(token, img_b64(), reason="Kerja lapangan", note="Pasang kasur pelanggan", **FAR)
		self.assertEqual(len(self.checkins()), 1)

	def test_outside_rejects_bad_reason_or_note(self):
		_, api = setup()
		token = api.start()["token"]
		for kw in ({"reason": "Liburan", "note": "x"}, {"reason": "Kerja lapangan", "note": "  "}, {"reason": "Kerja lapangan", "note": "x" * 141}):
			with self.assertRaises(frappe_stub.ValidationError):
				api.submit(token, img_b64(), **FAR, **kw)
		self.assertEqual(frappe_stub.FakeDoc.inserted, [])

	def test_outside_saved_pending_and_notified(self):
		_, api = setup()
		r = api.submit(api.start()["token"], img_b64(), reason="Perjalanan dinas", note=" Kunjungan pabrik Sentani ", **FAR)
		doc = self.checkins()[0]
		self.assertEqual(doc.ik_location_status, "Menunggu persetujuan")
		self.assertEqual(doc.skip_auto_attendance, 1)
		self.assertEqual((doc.ik_reason, doc.ik_reason_note), ("Perjalanan dinas", "Kunjungan pabrik Sentani"))
		self.assertGreater(doc.ik_distance_m, 3000)
		self.assertEqual(r["status"], "Menunggu persetujuan")
		self.assertEqual([n.for_user for n in self.notes()], ["Administrator"])

	def test_no_gps_is_pending(self):
		_, api = setup()
		api.submit(api.start()["token"], img_b64(), reason="Kerja lapangan", note="GPS mati")
		doc = self.checkins()[0]
		self.assertEqual(doc.ik_location_status, "Menunggu persetujuan")
		self.assertIsNone(doc.ik_distance_m)

	def test_reason_ignored_inside(self):
		_, api = setup()
		api.submit(api.start()["token"], img_b64(), reason="Kerja lapangan", note="x", **IN_OFFICE)
		doc = self.checkins()[0]
		self.assertIsNone(doc.ik_reason)
		self.assertIsNone(doc.ik_reason_note)


if __name__ == "__main__":
	unittest.main()

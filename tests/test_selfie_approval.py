import importlib
import unittest

from tests import frappe_stub
from tests.helpers import load_app_module

EMP_USER = "emp@inkasakti.co.id"
BOSS = "boss@inkasakti.co.id"
LEAVE = "claudya@inkasakti.co.id"


def setup(user=BOSS, roles=("Employee",), employee=None, settings=None, checkin=None):
	frappe = frappe_stub.install(user=user, roles=roles, settings=settings or {})
	load_app_module("brand")
	approval = importlib.import_module("inkasakti_theme.selfie.approval")
	employee = employee if employee is not None else {"reports_to": "HR-EMP-BOSS", "leave_approver": LEAVE, "user_id": EMP_USER, "employee_name": "Budi"}
	users = {"HR-EMP-BOSS": BOSS}

	def lookup(doctype, filters, fieldname, as_dict, order_by):
		if doctype == "Employee":
			if filters in users:
				return users[filters]
			return frappe_stub._dict(employee) if as_dict else employee.get(fieldname)
		return None

	frappe.db.lookup = lookup
	if checkin is not None:
		frappe.docs[("Employee Checkin", checkin["name"])] = frappe_stub._dict(checkin)
	return frappe, approval


def pending(**kw):
	base = dict(name="EMP-CKIN-1", employee="HR-EMP-00023", employee_name="Budi", ik_location_status="Menunggu persetujuan", ik_approver=BOSS, ik_reason="Kerja lapangan", ik_reason_note="Survei toko", ik_distance_m=3200.0, skip_auto_attendance=1, log_type="IN")
	base.update(kw)
	return base


def logs():
	return [d for d in frappe_stub.FakeDoc.inserted if d.doctype == "Notification Log"]


class ApproverTest(unittest.TestCase):
	def test_reports_to_user_first(self):
		_, a = setup()
		self.assertEqual(a.approver_for("HR-EMP-00023"), BOSS)

	def test_falls_back_to_leave_approver(self):
		_, a = setup(employee={"reports_to": None, "leave_approver": LEAVE, "user_id": EMP_USER})
		self.assertEqual(a.approver_for("HR-EMP-00023"), LEAVE)

	def test_none_when_nobody(self):
		_, a = setup(employee={"reports_to": None, "leave_approver": None, "user_id": EMP_USER})
		self.assertIsNone(a.approver_for("HR-EMP-00023"))

	def test_recipients_unique_ordered(self):
		_, a = setup(settings={"notify_users": [frappe_stub._dict(user="Administrator"), frappe_stub._dict(user=BOSS)]})
		self.assertEqual(a.recipients(frappe_stub._dict(ik_approver=BOSS)), [BOSS, "Administrator"])
		self.assertEqual(a.recipients(frappe_stub._dict(ik_approver=None)), ["Administrator", BOSS])


class NotifyTest(unittest.TestCase):
	def test_notify_pending_creates_alert_per_recipient(self):
		_, a = setup()
		a.notify_pending(frappe_stub._dict(pending()))
		got = logs()
		self.assertEqual([n.for_user for n in got], [BOSS, "Administrator"])
		n = got[0]
		self.assertEqual((n.document_type, n.document_name, n.type), ("Employee Checkin", "EMP-CKIN-1", "Alert"))
		self.assertIn("Budi", n.subject)
		self.assertIn("persetujuan", n.subject)
		self.assertIn("Kerja lapangan", n.email_content)
		self.assertIn("Survei toko", n.email_content)
		self.assertIn("3,2 km", n.email_content)

	def test_notify_never_raises(self):
		_, a = setup()
		frappe_stub.FakeDoc.fail_insert = RuntimeError("mail down")
		a.notify_pending(frappe_stub._dict(pending()))  # no exception


class ReviewTest(unittest.TestCase):
	def sets(self, frappe):
		return {c[2] if isinstance(c[2], str) else None: c for c in frappe.db.set_calls}

	def test_approve_by_approver(self):
		frappe, a = setup(checkin=pending())
		r = a.review("EMP-CKIN-1", "approve")
		self.assertEqual(r["status"], "Disetujui")
		doctype, name, values, _, _ = frappe.db.set_calls[-1]
		self.assertEqual((doctype, name), ("Employee Checkin", "EMP-CKIN-1"))
		self.assertEqual(values["ik_location_status"], "Disetujui")
		self.assertEqual(values["skip_auto_attendance"], 0)
		self.assertEqual(values["ik_reviewed_by"], BOSS)
		self.assertEqual(values["ik_reviewed_on"], frappe.clock.now)
		self.assertEqual([n.for_user for n in logs()], [EMP_USER])
		self.assertIn("disetujui", logs()[0].subject)

	def test_reject_keeps_skipped(self):
		frappe, a = setup(checkin=pending())
		self.assertEqual(a.review("EMP-CKIN-1", "reject")["status"], "Ditolak")
		values = frappe.db.set_calls[-1][2]
		self.assertEqual((values["ik_location_status"], values["skip_auto_attendance"]), ("Ditolak", 1))
		self.assertIn("ditolak", logs()[0].subject)

	def test_hr_manager_and_notify_users_may_review(self):
		_, a = setup(user="hr@inkasakti.co.id", roles=("HR Manager",), checkin=pending())
		self.assertEqual(a.review("EMP-CKIN-1", "approve")["status"], "Disetujui")
		_, a = setup(user="Administrator", checkin=pending())
		self.assertEqual(a.review("EMP-CKIN-1", "approve")["status"], "Disetujui")

	def test_hr_user_may_review(self):
		"""Same roles as leave and kasbon: the Persetujuan list shows HR User these check-ins, so they must be decidable."""
		_, a = setup(user="hr@inkasakti.co.id", roles=("HR User",), checkin=pending())
		self.assertEqual(a.review("EMP-CKIN-1", "approve")["status"], "Disetujui")

	def test_note_is_escaped(self):
		_, a = setup(checkin=pending())
		self.assertIn("&lt;b&gt;", a._details({"ik_reason_note": "<b>x</b>"}))

	def test_other_employee_cannot_review(self):
		_, a = setup(user="other@inkasakti.co.id", checkin=pending())
		with self.assertRaises(frappe_stub.PermissionError):
			a.review("EMP-CKIN-1", "approve")

	def test_employee_cannot_approve_own(self):
		_, a = setup(user=EMP_USER, checkin=pending(ik_approver=EMP_USER))
		with self.assertRaises(frappe_stub.PermissionError):
			a.review("EMP-CKIN-1", "approve")

	def test_already_decided(self):
		_, a = setup(checkin=pending(ik_location_status="Disetujui"))
		with self.assertRaises(frappe_stub.ValidationError):
			a.review("EMP-CKIN-1", "reject")

	def test_bad_decision(self):
		_, a = setup(checkin=pending())
		with self.assertRaises(frappe_stub.ValidationError):
			a.review("EMP-CKIN-1", "maybe")

	def test_can_review_flag(self):
		_, a = setup(checkin=pending())
		self.assertTrue(a.can_review(frappe_stub._dict(pending())))
		_, a = setup(user="other@inkasakti.co.id", checkin=pending())
		self.assertFalse(a.can_review(frappe_stub._dict(pending())))

	def test_push_on_log_forwards_with_target_link(self):
		import sys
		import types

		_, a = setup(checkin=pending())
		sent = []

		class FakePush:
			def __init__(self, project): self.project = project
			def is_enabled(self): return True
			def send_notification_to_user(self, user, title, body, link=None, icon=None):
				sent.append((self.project, user, title, body, link))

		sys.modules["frappe.push_notification"] = types.SimpleNamespace(PushNotification=FakePush)
		try:
			a.push_on_log(frappe_stub._dict(type="Alert", for_user="mgr@x", subject="<b>Kasbon</b> Budi menunggu persetujuan Anda"))
			a.push_on_log(frappe_stub._dict(type="Alert", for_user="emp@x", subject="Kasbon Anda disetujui", email_content="<i>Rp2.000</i>"))
			a.push_on_log(frappe_stub._dict(type="Energy Point", for_user="emp@x", subject="skip"))
		finally:
			sys.modules.pop("frappe.push_notification", None)
		self.assertEqual(len(sent), 2)
		self.assertEqual(sent[0], ("hrms", "mgr@x", "Kasbon Budi menunggu persetujuan Anda", "Kasbon Budi menunggu persetujuan Anda", "/hrms/persetujuan"))
		self.assertEqual(sent[1], ("hrms", "emp@x", "Kasbon Anda disetujui", "Rp2.000", "/hrms/notifikasi"))

	def test_push_on_log_defers_until_after_commit(self):
		import sys
		import types

		frappe, a = setup(checkin=pending())
		callbacks = []
		frappe.db.after_commit = types.SimpleNamespace(add=callbacks.append)
		sent = []

		class FakePush:
			def __init__(self, project): pass
			def is_enabled(self): return True
			def send_notification_to_user(self, user, title, body, link=None, icon=None):
				sent.append(user)

		sys.modules["frappe.push_notification"] = types.SimpleNamespace(PushNotification=FakePush)
		try:
			a.push_on_log(frappe_stub._dict(type="Alert", for_user="emp@x", subject="Disetujui"))
			self.assertEqual(sent, [])
			self.assertEqual(len(callbacks), 1)
			callbacks[0]()
			self.assertEqual(sent, ["emp@x"])
		finally:
			sys.modules.pop("frappe.push_notification", None)


if __name__ == "__main__":
	unittest.main()

import datetime as dt
import importlib
import sys
import unittest

from tests import frappe_stub
from tests.helpers import load_app_module

EMP = "emp@inkasakti.co.id"


def load(name, user=EMP, roles=("Employee",)):
	frappe = frappe_stub.install(user=user, roles=roles)
	for m in [m for m in sys.modules if m.startswith(("inkasakti_theme.hr", "inkasakti_theme.kasbon"))]:
		del sys.modules[m]
	load_app_module("brand")
	return frappe, importlib.import_module(f"inkasakti_theme.hr.{name}")


class PayslipPinTest(unittest.TestCase):
	def setUp(self):
		self.frappe, self.p = load("payslip")
		self.p._employee = lambda: frappe_stub._dict(name="HR-EMP-1")
		self.frappe.db.lookup = lambda doctype, filters, fieldname, *a: dt.date(1989, 4, 24) if fieldname == "date_of_birth" else None
		self.p._slips = lambda employee: [{"name": "SAL-1"}]

	def test_pin_is_birth_date(self):
		self.assertEqual(self.p.pin_of("1989-04-24"), "240489")
		self.assertIsNone(self.p.pin_of(None))

	def test_unlock_and_lock(self):
		self.assertEqual(self.p.slips(), {"locked": True})
		with self.assertRaises(self.frappe.PermissionError):
			self.p.slip("SAL-1")
		self.assertEqual(self.p.unlock("240489")["slips"], [{"name": "SAL-1"}])
		self.assertFalse(self.p.slips()["locked"])
		self.frappe.clock.now += dt.timedelta(seconds=self.p.UNLOCK_SECONDS)
		self.assertTrue(self.p.slips()["locked"])

	def test_five_wrong_pins_lock_the_screen(self):
		for left in (4, 3, 2, 1):
			with self.assertRaisesRegex(self.frappe.ValidationError, f"Sisa {left}"):
				self.p.unlock("111111")
		with self.assertRaisesRegex(self.frappe.ValidationError, "15 menit"):
			self.p.unlock("111111")
		with self.assertRaisesRegex(self.frappe.ValidationError, "15 menit"):
			self.p.unlock("240489")  # even the right PIN waits
		self.frappe.clock.now += dt.timedelta(seconds=self.p.LOCK_SECONDS)
		self.assertFalse(self.p.unlock("240489")["locked"])

	def test_missing_birth_date(self):
		self.frappe.db.lookup = lambda *a: None
		with self.assertRaisesRegex(self.frappe.ValidationError, "Tanggal lahir"):
			self.p.unlock("240489")


class RequestStatusTest(unittest.TestCase):
	def setUp(self):
		self.frappe, self.r = load("requests")

	def test_status_labels(self):
		s = self.r.status_of
		self.assertEqual(s("cuti", {"status": "Open"}), ("Menunggu persetujuan", "wait"))
		self.assertEqual(s("cuti", {"status": "Approved"})[1], "ok")
		self.assertEqual(s("reimburse", {"approval_status": "Approved", "status": "Paid"}), ("Dibayar", "ok"))
		self.assertEqual(s("reimburse", {"approval_status": "Rejected"})[1], "bad")
		self.assertEqual(s("shift", {"status": "Draft"})[1], "wait")
		self.assertEqual(s("koreksi", {"docstatus": 0})[1], "wait")
		self.assertEqual(s("pengganti", {"docstatus": 2}), ("Ditolak", "bad"))

	def test_every_kind_has_a_form_and_open_filter(self):
		self.assertEqual(set(self.r.KINDS), set(self.r.OPEN))
		self.assertEqual(set(self.r.KINDS) | {"kasbon", "absen"}, set(self.r.LABEL))

	def test_unknown_kind_and_decision(self):
		with self.assertRaises(self.frappe.ValidationError):
			self.r.decide("cuti", "X", "maybe")
		with self.assertRaises(self.frappe.ValidationError):
			self.r.decide("lembur", "X", "approve")

	def test_self_approval_refused(self):
		doc = frappe_stub._dict(employee="HR-EMP-1", leave_approver="boss@x")
		self.frappe.db.lookup = lambda doctype, filters, fieldname, *a: EMP if fieldname == "user_id" else None
		self.assertFalse(self.r.can_decide("cuti", doc, EMP))
		self.assertTrue(self.r.can_decide("cuti", doc, "boss@x"))
		self.assertFalse(self.r.can_decide("cuti", doc, "other@x"))


class MonthTest(unittest.TestCase):
	def setUp(self):
		self.frappe, self.m = load("month")

	def test_month_range(self):
		self.assertEqual(self.m.month_range("2026-02"), (dt.date(2026, 2, 1), dt.date(2026, 2, 28)))
		self.assertEqual(self.m.month_range("2028-02-10"), (dt.date(2028, 2, 1), dt.date(2028, 2, 29)))

	def test_late(self):
		start = dt.timedelta(hours=8, minutes=30)
		self.assertFalse(self.m.is_late("2026-12-10 08:30:00", start))
		self.assertTrue(self.m.is_late("2026-12-10 08:31:00", start))
		self.assertFalse(self.m.is_late("2026-12-10 09:00:00", None))

	def test_late_uses_hrms_shift_and_grace(self):
		row = frappe_stub._dict(time="2026-12-10 08:40:00", shift="Normal", shift_start="2026-12-10 08:30:00")
		self.frappe.db.get_value = lambda doctype, name, field, *a, **k: 15 if field == "late_entry_grace_period" else None
		self.assertFalse(self.m.checkin_late(row, None, {}))  # 10 min late, 15 min grace
		self.assertTrue(self.m.checkin_late(frappe_stub._dict(row, time="2026-12-10 08:46:00"), None, {}))
		start = dt.timedelta(hours=8, minutes=30)  # no shift found by HRMS: the employee's shift start
		self.assertTrue(self.m.checkin_late(frappe_stub._dict(time="2026-12-10 08:31:00"), start, {}))

	def test_team_follows_reports_to(self):
		boss = frappe_stub._dict(lft=1, rgt=10)
		self.frappe.db.get_value = lambda doctype, filters, fields, *a, **k: boss if doctype == "Employee" else None
		calls = []
		self.frappe.get_all = lambda doctype, filters=None, pluck=None, **kw: calls.append(filters) or (["E-2", "E-3"] if pluck else [])
		self.assertTrue(self.m.can_see_team())
		self.assertEqual(calls[0]["lft"], [">", 1])
		self.assertEqual(calls[0]["rgt"], ["<", 10])
		self.frappe.db.get_value = lambda *a, **k: None  # no Employee, no reports, no HR role
		with self.assertRaises(self.frappe.PermissionError):
			self.m.team()
		self.frappe.roles = ["Employee", "HR User"]
		self.assertTrue(self.m.can_see_team())


class TeamTest(unittest.TestCase):
	def test_team_follows_approver_rule(self):
		frappe, r = load("requests", user="boss@x")
		frappe.get_all = lambda doctype, filters=None, pluck=None, **kw: {"leave_approver": ["E-1", "E-2"], "reports_to": ["E-3", "ME"]}[next(iter(filters))]
		approver = {"E-1": "boss@x", "E-2": "other@x", "E-3": "boss@x", "ME": "boss@x"}
		r.approval.approver_for = approver.get  # E-2 reports to someone else, so their leave approver is not asked
		self.assertEqual(sorted(r._team("boss@x", "ME")), ["E-1", "E-3"])

	def test_check_dates_rejects_end_before_start(self):
		frappe, r = load("requests")
		r._check_dates({"from_date": "2026-12-20", "to_date": "2026-12-20"})
		with self.assertRaises(frappe.ValidationError):
			r._check_dates({"from_date": "2026-12-20", "to_date": "2026-12-19"})

	def test_defer_push_drops_on_error_and_flushes_on_success(self):
		import types

		frappe, r = load("requests")
		sent = []

		class FakePush:
			def __init__(self, project="hrms"): pass
			def send_notification_to_user(self, user, *a, **kw): sent.append(user)

		sys.modules["frappe.push_notification"] = types.SimpleNamespace(PushNotification=FakePush)
		try:
			with self.assertRaises(RuntimeError):
				with r._defer_push():
					FakePush().send_notification_to_user("emp@x")
					raise RuntimeError("submit failed")
			self.assertEqual(sent, [])
			with r._defer_push():
				FakePush().send_notification_to_user("emp@x")
			self.assertEqual(sent, ["emp@x"])
		finally:
			sys.modules.pop("frappe.push_notification", None)

	def test_decide_reimburse_fills_cost_center_and_checks_payable_account(self):
		frappe, r = load("requests", user="boss@x", roles=("HR Manager",))
		row = frappe_stub._dict(cost_center=None)
		doc = frappe_stub._dict(doctype="Expense Claim", name="EXP-1", employee="HR-EMP-1", company="PT. Inkasakti", docstatus=0, cost_center=None, payable_account=None, is_paid=0, expenses=[row], flags=frappe_stub._dict())
		doc.submit = lambda: None
		frappe.docs[("Expense Claim", "EXP-1")] = doc
		frappe.db.lookup = lambda dt_name, filt, fn, *a: frappe_stub._dict(cost_center="Main - IKS", default_expense_claim_payable_account=None) if dt_name == "Company" else None
		with self.assertRaisesRegex(frappe.ValidationError, "Default Expense Claim Payable Account"):
			r.decide("reimburse", "EXP-1", "approve")
		self.assertEqual(doc.cost_center, "Main - IKS")
		self.assertEqual(row.cost_center, "Main - IKS")

	def test_checkin_out_tag(self):
		frappe, m = load("month")
		frappe.db.get_value = lambda *a, **k: 0
		end = dt.timedelta(hours=16, minutes=30)
		self.assertEqual(m.checkin_out_tag(frappe_stub._dict(time="2026-12-10 15:00:00"), end, {}), "Pulang cepat")
		self.assertEqual(m.checkin_out_tag(frappe_stub._dict(time="2026-12-10 16:30:00"), end, {}), "Tepat waktu")
		self.assertEqual(m.checkin_out_tag(frappe_stub._dict(time="2026-12-10 17:05:00"), end, {}), "Lewat jam kerja")

	def test_change_password_requires_login_and_returns_csrf(self):
		import types

		frappe, api = load("api", user="Guest")
		with self.assertRaises(frappe.PermissionError):
			api.change_password("old", "new")
		frappe, api = load("api", user=EMP)
		with self.assertRaises(frappe.ValidationError):
			api.change_password("", "new")
		called = []
		frappe.sessions = types.SimpleNamespace(get_csrf_token=lambda: "new-csrf")
		user_mod = types.SimpleNamespace(update_password=lambda new_password, old_password: called.append((old_password, new_password)))
		sys.modules["frappe.core"] = types.ModuleType("frappe.core")
		sys.modules["frappe.core.doctype"] = types.ModuleType("frappe.core.doctype")
		sys.modules["frappe.core.doctype.user"] = types.ModuleType("frappe.core.doctype.user")
		sys.modules["frappe.core.doctype.user.user"] = user_mod
		try:
			res = api.change_password("old", "new")
			self.assertEqual(res, {"ok": True, "csrf_token": "new-csrf"})
			self.assertEqual(called, [("old", "new")])
		finally:
			for k in ("frappe.core.doctype.user.user", "frappe.core.doctype.user", "frappe.core.doctype", "frappe.core"):
				sys.modules.pop(k, None)

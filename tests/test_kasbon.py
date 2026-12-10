import importlib
import sys
import unittest

from tests import frappe_stub
from tests.helpers import load_app_module

EMP = "emp@inkasakti.co.id"
BOSS = "boss@inkasakti.co.id"


def setup(user=BOSS, roles=("Employee",)):
	frappe = frappe_stub.install(user=user, roles=roles)
	for name in [m for m in sys.modules if m.startswith("inkasakti_theme.kasbon") or m.endswith("doctype.kasbon.kasbon")]:
		del sys.modules[name]
	load_app_module("brand")
	frappe.db.lookup = lambda doctype, filters, fieldname, as_dict, order_by: EMP if (doctype, fieldname) == ("Employee", "user_id") else None
	ctrl = importlib.import_module("inkasakti_theme.inkasakti_theme.doctype.kasbon.kasbon")
	api = importlib.import_module("inkasakti_theme.kasbon.api")
	return frappe, ctrl, api


def kasbon(ctrl, **kw):
	rows = [frappe_stub._dict(amount=1_000_000, paid=p) for p in (1, 1, 0)]
	doc = ctrl.Kasbon(name="KSB-2026-0001", employee="HR-EMP-1", approver=BOSS, status=ctrl.PENDING, docstatus=0, amount=3_000_000, schedule=rows, flags=frappe_stub._dict())
	doc.update(kw)
	return doc


class KasbonTest(unittest.TestCase):
	def test_who_may_decide(self):
		cases = [(EMP, ("Employee", "HR Manager"), False), (BOSS, ("Employee",), True), ("hr@x", ("HR User",), True), ("other@x", ("Employee",), False), ("Administrator", (), True)]
		for user, roles, expected in cases:
			frappe, ctrl, _ = setup(user, roles)
			self.assertEqual(kasbon(ctrl).can_review(), expected, user)

	def test_totals(self):
		_, ctrl, _ = setup()
		doc = kasbon(ctrl, status=ctrl.APPROVED)
		doc.update_totals()
		self.assertEqual((doc.paid_amount, doc.outstanding_amount, doc.repayment_status), (2_000_000, 1_000_000, "Belum lunas"))
		doc.schedule[2].paid = 1
		doc.update_totals()
		self.assertEqual((doc.outstanding_amount, doc.repayment_status), (0, "Lunas"))
		doc = kasbon(ctrl, status=ctrl.REJECTED)
		doc.update_totals()
		self.assertEqual((doc.outstanding_amount, doc.repayment_status), (0, ""))

	def _review(self, user, roles, decision="approve", **kw):
		frappe, ctrl, api = setup(user, roles)
		doc = kasbon(ctrl, **kw)
		doc.submitted = False
		doc.submit = lambda: doc.update(submitted=True)
		frappe.docs[("Kasbon", doc.name)] = doc
		return frappe, api, doc

	def test_review_by_approver_submits(self):
		_, api, doc = self._review(BOSS, ("Employee",), "approve")
		self.assertEqual(api.review(doc.name, "approve"), {"name": doc.name, "status": "Disetujui"})
		self.assertTrue(doc.submitted)

	def test_review_refused(self):
		frappe, api, doc = self._review("other@x", ("Employee",))
		with self.assertRaises(frappe.PermissionError):
			api.review(doc.name, "approve")
		frappe, api, doc = self._review(EMP, ("Employee",))
		with self.assertRaises(frappe.PermissionError):
			api.review(doc.name, "approve")
		frappe, api, doc = self._review(BOSS, ("Employee",), docstatus=1)
		with self.assertRaises(frappe.ValidationError):
			api.review(doc.name, "approve")
		with self.assertRaises(frappe.ValidationError):
			api.review(doc.name, "maybe")
		self.assertFalse(doc.submitted)


if __name__ == "__main__":
	unittest.main()


class PaidTickTest(unittest.TestCase):
	def test_only_hr_writes_paid_tick(self):
		"""Employees may edit their own kasbon, so the after-submit 'Sudah dipotong' tick sits on permlevel 1."""
		import json

		from tests.helpers import APP

		folder = APP / "inkasakti_theme" / "doctype"
		child = json.loads((folder / "kasbon_cicilan" / "kasbon_cicilan.json").read_text(encoding="utf-8"))
		self.assertEqual(next(f for f in child["fields"] if f["fieldname"] == "paid")["permlevel"], 1)
		perms = json.loads((folder / "kasbon" / "kasbon.json").read_text(encoding="utf-8"))["permissions"]
		writers = {p["role"] for p in perms if p.get("permlevel") == 1 and p.get("write")}
		self.assertEqual(writers, {"HR User", "HR Manager", "System Manager"})

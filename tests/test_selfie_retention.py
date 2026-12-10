import importlib
import unittest

from tests import frappe_stub
from tests.helpers import load_app_module


def setup(rows, files=(), **settings):
	frappe = frappe_stub.install(settings=settings)
	load_app_module("brand")
	retention = importlib.import_module("inkasakti_theme.selfie.retention")
	calls = []

	def get_all(doctype, filters=None, fields=None, limit=None, order_by=None, pluck=None, **kw):
		calls.append((doctype, filters, limit))
		if doctype == "Employee Checkin":
			batch, rows[:] = rows[:limit], rows[limit:]
			return batch
		if doctype == "File":
			return [f for f in files if all(f.get(key) == value for key, value in filters.items())]
		return []

	frappe.db.get_all = get_all
	return frappe, retention, calls


class RetentionTest(unittest.TestCase):
	def test_filters_by_age_and_photo(self):
		frappe, retention, calls = setup([], selfie_retention_days=30)
		retention.purge()
		doctype, filters, _ = calls[0]
		self.assertEqual(doctype, "Employee Checkin")
		self.assertEqual(filters["ik_selfie"], ["is", "set"])
		self.assertEqual(str(filters["time"][1])[:10], "2026-11-09")
		self.assertEqual(filters["time"][0], "<")

	def test_deletes_file_and_marks_checkin(self):
		rows = [frappe_stub._dict(name="CK-1", ik_selfie="/private/files/ik-selfie-a.jpg")]
		files = [
			{"name": "FILE-A", "attached_to_doctype": "Employee Checkin", "attached_to_name": "CK-1",
				"attached_to_field": "ik_selfie", "file_url": "/private/files/ik-selfie-a.jpg"},
			{"name": "FILE-B", "attached_to_doctype": "Employee Checkin", "attached_to_name": "CK-1",
				"attached_to_field": None, "file_url": "/private/files/attachment.pdf"},
		]
		frappe, retention, _ = setup(rows, files)
		self.assertEqual(retention.purge(), 1)
		self.assertIn(("File", "FILE-A"), frappe.deleted)
		self.assertNotIn(("File", "FILE-B"), frappe.deleted)
		self.assertIn(("Employee Checkin", "CK-1", {"ik_selfie": None, "ik_selfie_removed_on": "2026-12-09"}, None, False), frappe.db.set_calls)

	def test_missing_file_still_clears_field(self):
		rows = [frappe_stub._dict(name="CK-2", ik_selfie="/private/files/gone.jpg")]
		frappe, retention, _ = setup(rows, [])
		self.assertEqual(retention.purge(), 1)
		self.assertEqual(frappe.deleted, [])
		self.assertEqual(frappe.db.set_calls[0][1], "CK-2")

	def test_batches_and_commits(self):
		rows = [frappe_stub._dict(name=f"CK-{i}", ik_selfie="x") for i in range(5)]
		frappe, retention, calls = setup(rows)
		self.assertEqual(retention.purge(batch_size=2), 5)
		self.assertEqual(frappe.commits, 3)
		self.assertEqual({limit for doctype, _f, limit in calls if doctype == "Employee Checkin"}, {2})


if __name__ == "__main__":
	unittest.main()

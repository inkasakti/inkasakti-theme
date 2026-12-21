import importlib
import json
import unittest

from tests import frappe_stub
from tests.helpers import APP, load_app_module, load_hooks

DT = APP / "inkasakti_theme" / "doctype" / "inkasakti_hr_settings"


def settings_module(**values):
	frappe_stub.install(settings=values)
	load_app_module("brand")  # ensures the package is registered
	return importlib.import_module("inkasakti_theme.selfie.settings")


class SettingsTest(unittest.TestCase):
	def test_defaults_when_unsaved(self):
		s = settings_module(require_selfie=None, exempt_device_logs=None, exempt_manual_entry=None, hr_roles=None, selfie_retention_days=None).get()
		self.assertTrue(s.require_selfie)
		self.assertTrue(s.exempt_device_logs)
		self.assertTrue(s.exempt_manual_entry)
		self.assertEqual(s.exempt_roles, {"System Manager", "HR Manager"})
		self.assertEqual(s.notify_users, ("Administrator",))
		self.assertEqual((s.office_lat, s.office_lon, s.office_radius_m), (-2.559865, 140.714109, 350))
		self.assertEqual(s.retention_days, 30)

	def test_values_from_doc(self):
		roles = [frappe_stub._dict(role="HR Manager"), frappe_stub._dict(role="Fingerprint Sync")]
		users = [frappe_stub._dict(user="hr@x"), frappe_stub._dict(user="hr@x")]
		m = settings_module(require_selfie=0, exempt_device_logs=0, exempt_manual_entry=1, hr_roles=roles, notify_users=users,
			office_location="Kantor", selfie_retention_days=14)
		office = frappe_stub._dict(latitude=-2.5, longitude=140.7, checkin_radius=200)
		m.frappe.db.get_value = lambda doctype, name, fields, as_dict=False: office if (doctype, name) == ("Shift Location", "Kantor") else None
		s = m.get()
		self.assertFalse(s.require_selfie)
		self.assertFalse(s.exempt_device_logs)
		self.assertTrue(s.exempt_manual_entry)
		self.assertEqual(s.exempt_roles, {"HR Manager", "Fingerprint Sync"})
		self.assertEqual(s.notify_users, ("hr@x",))
		self.assertEqual((s.office_lat, s.office_lon, s.office_radius_m), (-2.5, 140.7, 200))
		self.assertEqual(s.retention_days, 14)

	def test_retention_minimum_one(self):
		self.assertEqual(settings_module(selfie_retention_days=0).get().retention_days, 30)
		self.assertEqual(settings_module(selfie_retention_days=-5).get().retention_days, 1)

	def test_doctype_json_fields(self):
		meta = json.loads((DT / "inkasakti_hr_settings.json").read_text())
		self.assertEqual(meta["name"], "Inkasakti HR Settings")
		self.assertEqual(meta["issingle"], 1)
		self.assertEqual(meta["module"], "Inkasakti Theme")
		fields = {f["fieldname"]: f for f in meta["fields"]}
		for name, ftype, default in [("require_selfie", "Check", "1"), ("exempt_device_logs", "Check", "1"), ("exempt_manual_entry", "Check", "1"), ("selfie_retention_days", "Int", "30"), ("require_office_radius", "Check", "1")]:
			self.assertEqual(fields[name]["fieldtype"], ftype, name)
			self.assertEqual(fields[name]["default"], default, name)
		# links to master data, never typed copies
		for name, ftype, options in [("office_location", "Link", "Shift Location"), ("hr_roles", "Table MultiSelect", "Inkasakti HR Role"), ("notify_users", "Table MultiSelect", "Inkasakti HR User")]:
			self.assertEqual((fields[name]["fieldtype"], fields[name]["options"]), (ftype, options), name)
		for child, field, target in [("inkasakti_hr_role", "role", "Role"), ("inkasakti_hr_user", "user", "User")]:
			c = json.loads((APP / "inkasakti_theme" / "doctype" / child / f"{child}.json").read_text())
			self.assertEqual((c["istable"], c["fields"][0]["fieldname"], c["fields"][0]["options"]), (1, field, target))
		self.assertEqual(meta["field_order"], [f["fieldname"] for f in meta["fields"]])
		roles = {p["role"] for p in meta["permissions"]}
		self.assertEqual(roles, {"System Manager", "HR Manager"})
		self.assertTrue((DT / "inkasakti_hr_settings.py").is_file())
		self.assertTrue((DT / "__init__.py").is_file())

	def test_fixture_fields(self):
		rows = {r["fieldname"]: r for r in json.loads((APP / "fixtures" / "custom_field.json").read_text())}
		self.assertEqual(set(rows), {"ik_selfie", "ik_selfie_removed_on", "ik_source", "ik_location_status", "ik_distance_m", "ik_reason", "ik_reason_note", "ik_approver", "ik_reviewed_by", "ik_reviewed_on", "ik_late_checkout_reason", "ik_late_checkout_note", "ik_break_event", "ik_break_slot_key"})
		self.assertEqual(rows["ik_break_slot_key"]["unique"], 1)
		self.assertEqual(rows["ik_location_status"]["options"], "\nDi area kantor\nMenunggu persetujuan\nDisetujui\nDitolak")
		self.assertEqual((rows["ik_location_status"]["in_list_view"], rows["ik_location_status"]["in_standard_filter"]), (1, 1))
		self.assertEqual(rows["ik_reason"]["options"], "\nPerjalanan dinas\nKerja lapangan")
		for name, ftype in [("ik_distance_m", "Float"), ("ik_reason_note", "Small Text"), ("ik_approver", "Link"), ("ik_reviewed_by", "Link"), ("ik_reviewed_on", "Datetime")]:
			self.assertEqual(rows[name]["fieldtype"], ftype, name)
		self.assertEqual(rows["ik_approver"]["options"], "User")
		self.assertEqual(rows["ik_reviewed_by"]["options"], "User")
		# every insert_after points at a real field or an earlier ik_ field
		known = {"longitude", "skip_auto_attendance", "device_id", *rows}
		for r in rows.values():
			self.assertIn(r["insert_after"], known, r["fieldname"])
		for r in rows.values():
			self.assertEqual(r["dt"], "Employee Checkin")
			self.assertEqual(r["doctype"], "Custom Field")
			self.assertEqual(r["name"], f"Employee Checkin-{r['fieldname']}")
			self.assertEqual(r["read_only"], 1)
		self.assertEqual(rows["ik_selfie"]["fieldtype"], "Attach Image")
		self.assertEqual(rows["ik_selfie"]["no_copy"], 1)
		self.assertEqual(rows["ik_selfie_removed_on"]["fieldtype"], "Date")
		self.assertEqual(rows["ik_source"]["fieldtype"], "Select")
		self.assertEqual(rows["ik_source"]["options"], "\nKamera\nMesin\nManual")
		self.assertEqual(rows["ik_source"]["in_list_view"], 1)
		self.assertEqual(rows["ik_source"]["in_standard_filter"], 1)

	def test_hooks_selfie(self):
		h = load_hooks()
		self.assertEqual(h.required_apps, ["erpnext", "hrms"])
		self.assertEqual(h.doc_events["Employee Checkin"]["validate"], "inkasakti_theme.selfie.rules.validate")
		self.assertIn("inkasakti_theme.selfie.retention.purge", h.scheduler_events["daily"])
		self.assertIn({"dt": "Custom Field", "filters": [["dt", "=", "Employee Checkin"], ["fieldname", "like", "ik_%"]]}, h.fixtures)
		self.assertEqual(h.doctype_js["Employee Checkin"], "public/js/employee_checkin.js")
		self.assertEqual(__import__("inkasakti_theme").__version__, "3.6.0")


if __name__ == "__main__":
	unittest.main()

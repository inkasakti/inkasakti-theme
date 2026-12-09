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
		s = settings_module(require_selfie=None, exempt_device_logs=None, exempt_manual_entry=None, exempt_roles=None, selfie_retention_days=None).get()
		self.assertTrue(s.require_selfie)
		self.assertTrue(s.exempt_device_logs)
		self.assertTrue(s.exempt_manual_entry)
		self.assertEqual(s.exempt_roles, {"System Manager", "HR Manager"})
		self.assertEqual(s.retention_days, 30)

	def test_values_from_doc(self):
		s = settings_module(require_selfie=0, exempt_device_logs=0, exempt_manual_entry=1, exempt_roles="HR Manager\n Fingerprint Sync \n", selfie_retention_days=14).get()
		self.assertFalse(s.require_selfie)
		self.assertFalse(s.exempt_device_logs)
		self.assertTrue(s.exempt_manual_entry)
		self.assertEqual(s.exempt_roles, {"HR Manager", "Fingerprint Sync"})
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
		for name, ftype, default in [("require_selfie", "Check", "1"), ("exempt_device_logs", "Check", "1"), ("exempt_manual_entry", "Check", "1"), ("exempt_roles", "Small Text", "System Manager\nHR Manager"), ("selfie_retention_days", "Int", "30")]:
			self.assertEqual(fields[name]["fieldtype"], ftype, name)
			self.assertEqual(fields[name]["default"], default, name)
		roles = {p["role"] for p in meta["permissions"]}
		self.assertEqual(roles, {"System Manager", "HR Manager"})
		self.assertTrue((DT / "inkasakti_hr_settings.py").is_file())
		self.assertTrue((DT / "__init__.py").is_file())

	def test_fixture_fields(self):
		rows = {r["fieldname"]: r for r in json.loads((APP / "fixtures" / "custom_field.json").read_text())}
		self.assertEqual(set(rows), {"ik_selfie", "ik_selfie_removed_on", "ik_source"})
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
		self.assertEqual(h.fixtures, [{"dt": "Custom Field", "filters": [["dt", "=", "Employee Checkin"], ["fieldname", "like", "ik_%"]]}])
		self.assertEqual(__import__("inkasakti_theme").__version__, "1.1.0")


if __name__ == "__main__":
	unittest.main()

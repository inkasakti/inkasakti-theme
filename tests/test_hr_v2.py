import importlib
import json
import re
import unittest

from tests.helpers import PUBLIC, load_app_module, stub_frappe


def load_shell():
	load_app_module("brand")  # loads the inkasakti_theme package from source
	return importlib.import_module("inkasakti_theme.hr.shell")


class ShellTest(unittest.TestCase):
	def setUp(self):
		stub_frappe()
		self.shell = load_shell()

	def test_switch(self):
		w = self.shell.wants_v2
		self.assertFalse(w("Tidak ada", "a@x", ["HR v2 Tester"]))
		self.assertFalse(w(None, "a@x", ["HR v2 Tester"]))
		self.assertTrue(w("Penguji", "a@x", ["HR v2 Tester"]))
		self.assertFalse(w("Penguji", "a@x", ["Employee"]))
		self.assertFalse(w("Penguji", "Guest", ["HR v2 Tester"]))
		self.assertTrue(w("Semua karyawan", "a@x", []))
		self.assertFalse(w("Semua karyawan", "Guest", []))  # signed out: the HRMS sign-in page

	def test_render(self):
		html = self.shell.render({"user": "a@x", "csrf_token": "t</script>"})
		self.assertIn('<div id="app"></div>', html)
		self.assertIn("/assets/inkasakti_theme/hr/app.js", html)
		self.assertIn("vendor/vue/vue.esm-browser.prod.js", html)
		self.assertNotIn("t</script>", html)
		v = __import__("inkasakti_theme").__version__
		for name in self.shell.MODULES:  # every module app.js imports must be pinned to the release
			self.assertIn(f'"/assets/inkasakti_theme/hr/{name}.js": "/assets/inkasakti_theme/hr/{name}.js?v={v}"', html)
		app = (PUBLIC / "hr/app.js").read_text(encoding="utf-8")
		self.assertEqual(sorted(re.findall(r'from "\./(\w+)\.js"', app)), sorted(self.shell.MODULES))
		self.assertLess(html.index("selfie_core.js"), html.index("hr/app.js"))
		for path in ("hr/app.js", "hr/core.js", "hr/icons.js", "css/hr/app.css", "vendor/vue/vue.esm-browser.prod.js"):
			self.assertTrue((PUBLIC / path).exists(), path)

	def test_settings_field_and_role_fixture(self):
		root = PUBLIC.parent
		d = json.loads((root / "inkasakti_theme/doctype/inkasakti_hr_settings/inkasakti_hr_settings.json").read_text(encoding="utf-8"))
		field = next(f for f in d["fields"] if f["fieldname"] == "hr_v2_for")
		self.assertEqual(field["options"].split("\n"), [self.shell.OFF, self.shell.TESTERS, self.shell.EVERYONE])
		self.assertEqual(field["default"], self.shell.OFF)
		roles = json.loads((root / "fixtures/role.json").read_text())
		self.assertEqual([r["name"] for r in roles], [self.shell.TESTER_ROLE, "Manager"])


class InjectV2Test(unittest.TestCase):
	def setUp(self):
		stub_frappe()
		self.inject = load_app_module("inject")

	def test_v2_page_replaces_hrms(self):
		shell = load_shell()

		class R:
			mimetype, status_code, data = "text/html", 200, "<html><head></head><body>old</body></html>"
			get_data = lambda self, as_text=False: self.data  # noqa: E731
			set_data = lambda self, d: setattr(self, "data", d)  # noqa: E731

		shell.page_for = lambda request: "<html>v2</html>"
		r = R()
		self.inject.after_request(r, type("Q", (), {"path": "/hrms/absen"})())
		self.assertEqual(r.data, "<html>v2</html>")

		shell.page_for = lambda request: None
		r = R()
		self.inject.after_request(r, type("Q", (), {"path": "/hrms"})())
		self.assertIn("old", r.data)
		self.assertIn("tokens.css", r.data)

		def boom(request):
			raise RuntimeError("db down")
		shell.page_for = boom
		r = R()
		self.inject.after_request(r, type("Q", (), {"path": "/hrms"})())
		self.assertIn("old", r.data)

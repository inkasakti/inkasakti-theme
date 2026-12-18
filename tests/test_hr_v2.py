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

	def test_every_signed_in_user_gets_the_hr_app(self):
		self.assertTrue(self.shell.signed_in("a@x"))
		for guest in ("Guest", "", None):  # signed out: the HRMS sign-in page
			self.assertFalse(self.shell.signed_in(guest))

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
		for path in ("hr/app.js", "hr/core.js", "hr/icons.js", "hr/push.js", "hr/push-sw.js", "css/hr/app.css", "vendor/vue/vue.esm-browser.prod.js"):
			self.assertTrue((PUBLIC / path).exists(), path)

	def test_no_switch_and_no_role_fixture(self):
		root = PUBLIC.parent
		d = json.loads((root / "inkasakti_theme/doctype/inkasakti_hr_settings/inkasakti_hr_settings.json").read_text(encoding="utf-8"))
		self.assertNotIn("hr_v2_for", {f["fieldname"] for f in d["fields"]})
		self.assertFalse((root / "fixtures/role.json").exists())

	def test_push_relay_url(self):
		frappe = self.shell.frappe
		frappe.db = type("DB", (), {"get_single_value": staticmethod(lambda dt, f: 0)})()
		frappe.conf = {"push_relay_server_url": "https://erp.inkasakti.co.id/"}
		self.assertEqual(self.shell.push_relay_url(), "")
		frappe.db = type("DB", (), {"get_single_value": staticmethod(lambda dt, f: 1)})()
		self.assertEqual(self.shell.push_relay_url(), "https://erp.inkasakti.co.id")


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
		self.assertIn("hrms_login.js", r.data)
		self.assertNotIn("selfie_camera.js", r.data)  # HRMS shows only its sign-in page now

		def boom(request):
			raise RuntimeError("db down")
		shell.page_for = boom
		r = R()
		self.inject.after_request(r, type("Q", (), {"path": "/hrms"})())
		self.assertIn("old", r.data)

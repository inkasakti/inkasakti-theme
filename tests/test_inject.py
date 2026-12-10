import unittest

from tests.helpers import load_app_module, stub_frappe

HR_PAGE = """<html><head><title>Frappe HR</title>
<meta name="apple-mobile-web-app-title" content="Frappe HR">
<meta name="theme-color" content="#ffffff">
<link rel="icon" href="/assets/hrms/manifest/favicon-196.png">
<link rel="apple-touch-icon" href="/assets/hrms/manifest/apple-icon-180.png">
<link rel="apple-touch-startup-image" href="/assets/hrms/manifest/apple-splash-750-1334.jpg">
<link rel="manifest" href="/assets/hrms/manifest/manifest.webmanifest">
</head><body></body></html>"""


class Response:
	def __init__(self, html, mimetype="text/html", status=200):
		self.data, self.mimetype, self.status_code = html, mimetype, status

	def get_data(self, as_text=False):
		return self.data

	def set_data(self, data):
		self.data = data


class Request:
	def __init__(self, path):
		self.path = path


class InjectTest(unittest.TestCase):
	def setUp(self):
		stub_frappe()
		self.inject = load_app_module("inject")
		self.brand = load_app_module("brand")

	def run_hook(self, html=HR_PAGE, path="/hrms/home", **kw):
		r = Response(html, **kw)
		self.inject.after_request(r, Request(path))
		return r.data

	def test_hr_title_and_manifest(self):
		html = self.run_hook()
		v = __import__("inkasakti_theme").__version__
		self.assertIn("<title>Inkasakti HR</title>", html)
		self.assertIn('name="apple-mobile-web-app-title" content="Inkasakti HR"', html)
		self.assertIn(f'name="theme-color" content="{self.brand.THEME_COLOR}"', html)
		self.assertIn(f'href="/assets/inkasakti_theme/hrms/manifest.webmanifest?v={v}"', html)
		self.assertIn(f"/assets/inkasakti_theme/hrms/apple-splash-750-1334.jpg?v={v}", html)
		self.assertIn(f"/assets/inkasakti_theme/hrms/favicon-196.png?v={v}", html)

	def test_inject_is_idempotent(self):
		once = self.run_hook()
		twice = self.run_hook(html=once)
		self.assertEqual(once, twice)
		self.assertEqual(twice.count("/assets/inkasakti_theme/css/tokens.css"), 1)

	def test_brand_hr_tolerates_missing_tags(self):
		html = self.run_hook(html="<html><head></head><body></body></html>")
		self.assertIn("/assets/inkasakti_theme/css/tokens.css", html)
		self.assertIn("/assets/inkasakti_theme/js/hrms_install.js", html)

	def test_non_html_untouched(self):
		self.assertEqual(self.run_hook(html='{"a":1}', mimetype="application/json"), '{"a":1}')
		self.assertEqual(self.run_hook(path="/app/user"), HR_PAGE)
		self.assertEqual(self.run_hook(status=404), HR_PAGE)

	def test_no_apk_flag(self):
		stub_frappe(installed=("frappe", "erpnext", "hrms", "fizmoh_hr"))
		self.assertNotIn("data-apk", self.run_hook())

	def test_inject_links_order(self):
		html = self.run_hook(path="/pos")
		a, b, c = (html.index(f"/assets/inkasakti_theme/css/{n}.css") for n in ("tokens", "spa/spa", "spa/pos"))
		self.assertLess(a, b)
		self.assertLess(b, c)

	def test_hrms_gets_selfie_camera(self):
		html = self.run_hook()
		v = __import__("inkasakti_theme").__version__
		self.assertIn(f'<link rel="stylesheet" href="/assets/inkasakti_theme/css/spa/selfie.css?v={v}">', html)
		self.assertIn(f'<script src="/assets/inkasakti_theme/js/selfie_core.js?v={v}"></script>', html)
		self.assertIn(f'<script type="module" src="/assets/inkasakti_theme/js/selfie_camera.js?v={v}"></script>', html)
		self.assertLess(html.index("selfie_core.js"), html.index("selfie_camera.js"))
		self.assertIn(f'<link rel="stylesheet" href="/assets/inkasakti_theme/css/spa/kasbon.css?v={v}">', html)
		self.assertIn(f'<script src="/assets/inkasakti_theme/js/kasbon.js?v={v}"></script>', html)
		self.assertLess(html.index("selfie_core.js"), html.index("kasbon.js"))

	def test_other_apps_without_camera(self):
		html = self.run_hook(path="/pos")
		self.assertNotIn("selfie", html)

	def test_hook_never_raises(self):
		class Broken(Response):
			def get_data(self, as_text=False):
				raise RuntimeError("boom")
		self.inject.after_request(Broken(""), Request("/hrms"))


if __name__ == "__main__":
	unittest.main()

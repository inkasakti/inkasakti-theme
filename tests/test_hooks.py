import unittest

from tests.helpers import PUBLIC, load_app_module, load_hooks, read


def asset(path):
	return PUBLIC / path.split("?")[0].replace("/assets/inkasakti_theme/", "")


class HooksTest(unittest.TestCase):
	def setUp(self):
		self.hooks = load_hooks()

	def test_app_identity(self):
		h = self.hooks
		self.assertEqual(h.app_name, "inkasakti_theme")
		self.assertEqual(h.app_title, "Inkasakti Theme")
		self.assertEqual(h.app_publisher, "PT Inkasakti")
		self.assertEqual(h.app_email, "it@inkasakti.co.id")
		self.assertEqual(h.required_apps, ["erpnext", "hrms"])

	def test_version_drives_cache_key(self):
		pkg = load_app_module("hooks") and __import__("inkasakti_theme")
		self.assertRegex(pkg.__version__, r"^\d+\.\d+\.\d+$")
		self.assertEqual(self.hooks.V, pkg.__version__)

	def test_every_included_asset_exists(self):
		h = self.hooks
		paths = [*h.app_include_css, *h.app_include_js, *h.web_include_css, h.app_logo_url, h.website_context["favicon"]]
		for p in paths:
			self.assertTrue(p.startswith("/assets/inkasakti_theme/"), p)
			self.assertTrue(asset(p).is_file(), f"missing {p}")

	def test_pyproject_name(self):
		text = read("pyproject.toml")
		self.assertIn('name = "inkasakti_theme"', text)
		self.assertNotIn("fizmoh.cloud", text)


if __name__ == "__main__":
	unittest.main()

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

	def test_custom_order_hooks(self):
		h = self.hooks
		self.assertIn("inkasakti_theme.custom_order.install.run", h.after_install)
		self.assertIn("inkasakti_theme.custom_order.install.run", h.after_migrate)
		self.assertEqual(h.doc_events["Sales Order"]["before_submit"], "inkasakti_theme.custom_order.orders.validate_perjanjian")
		self.assertEqual(h.doctype_js["Sales Order"], "public/js/sales_order_custom.js")
		self.assertTrue((PUBLIC / "js/sales_order_custom.js").is_file())

	def test_delivery_hooks(self):
		h = self.hooks
		self.assertIn({"from_route": "/delivery/<path:app_path>", "to_route": "delivery"}, h.website_route_rules)
		self.assertEqual(h.doc_events["Payment Entry"]["on_cancel"], "inkasakti_theme.delivery.settlement.on_payment_entry_cancel")
		self.assertIn("inkasakti_theme.delivery.install.run", h.after_install)
		self.assertIn("inkasakti_theme.delivery.install.run", h.after_migrate)

	def test_pesanan_hooks(self):
		h = self.hooks
		self.assertIn({"from_route": "/pesanan/<path:app_path>", "to_route": "pesanan"}, h.website_route_rules)
		self.assertIn("inkasakti_theme.pesanan.install.run", h.after_install)
		self.assertIn("inkasakti_theme.pesanan.install.run", h.after_migrate)
		self.assertEqual(h.doc_events["Sales Order"], {
			"before_submit": "inkasakti_theme.custom_order.orders.validate_perjanjian",
			"before_cancel": "inkasakti_theme.pesanan.kesiapan.validate_sales_order_cancel"})

	def test_pos_install_runs_every_patch(self):
		"""Frappe marks an app's patches as done on install without running them."""
		pos = {}
		exec(read("terminal/easy_pos/hooks.py"), pos)
		lines = read("terminal/easy_pos/patches.txt").splitlines()
		patches = [f"{line.strip()}.execute" for line in lines if line.startswith("easy_pos.patches.")]
		self.assertEqual(pos["after_install"], patches)


if __name__ == "__main__":
	unittest.main()

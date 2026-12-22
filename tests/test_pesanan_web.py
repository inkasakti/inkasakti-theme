import importlib.util
import re
import sys
import types
import unittest

from tests.helpers import APP, PUBLIC, load_app_module, strip_comments

RAW_COLOR = re.compile(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(")


def load_pesanan_www():
	load_app_module("brand")
	spec = importlib.util.spec_from_file_location("inkasakti_theme.www.pesanan", APP / "www" / "pesanan.py")
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod


class PesananWebTest(unittest.TestCase):
	def test_www_pesanan_get_context(self):
		commits = []
		frappe = types.ModuleType("frappe")
		frappe.sessions = types.SimpleNamespace(get_csrf_token=lambda: "csrf-test-token-123")
		frappe.db = types.SimpleNamespace(commit=lambda: commits.append(1))
		frappe.local = types.SimpleNamespace(site="erp.inkasakti.local")
		frappe.session = types.SimpleNamespace(user="manajer@inkasakti.co.id")
		frappe.utils = types.SimpleNamespace(get_system_timezone=lambda: "Asia/Jayapura")
		sys.modules["frappe"] = frappe

		mod = load_pesanan_www()
		self.assertEqual(mod.no_cache, 1)
		ctx = {}
		out = mod.get_context(ctx)
		self.assertIs(out, ctx)
		self.assertEqual(len(commits), 1)
		self.assertEqual(ctx["csrf_token"], "csrf-test-token-123")
		self.assertEqual(ctx["app_name"], "Pesanan Inkasakti")
		self.assertEqual(ctx["boot"]["site_name"], "erp.inkasakti.local")
		self.assertEqual(ctx["boot"]["system_timezone"], "Asia/Jayapura")
		self.assertEqual(ctx["boot"]["user"], "manajer@inkasakti.co.id")
		self.assertTrue(ctx["version"])
		self.assertEqual(ctx["boot"]["version"], ctx["version"])

	def test_www_pesanan_html_importmap_and_assets_exist(self):
		html = (APP / "www" / "pesanan.html").read_text(encoding="utf-8")
		for expected in (
			'localStorage.getItem("pesanan-theme")',
			'data-theme',
			'/assets/inkasakti_theme/css/tokens.css?v={{version}}',
			'/assets/inkasakti_theme/css/pesanan/app.css?v={{version}}',
			'<script type="importmap">',
			'"vue": "/assets/inkasakti_theme/vendor/vue/vue.esm-browser.prod.js"',
			'"/assets/inkasakti_theme/pesanan/core.js": "/assets/inkasakti_theme/pesanan/core.js?v={{version}}"',
			'"/assets/inkasakti_theme/pesanan/api.js": "/assets/inkasakti_theme/pesanan/api.js?v={{version}}"',
			'window.csrf_token = "{{csrf_token}}"',
			'window.pesanan_boot = {{boot | tojson}}',
			'<div id="app"></div>',
			'/assets/inkasakti_theme/pesanan/app.js?v={{version}}',
		):
			self.assertIn(expected, html)

		for rel in (
			"css/tokens.css",
			"css/pesanan/app.css",
			"vendor/vue/vue.esm-browser.prod.js",
			"pesanan/core.js",
			"pesanan/api.js",
			"pesanan/app.js",
			"brand/mark.svg",
		):
			self.assertTrue((PUBLIC / rel).is_file(), rel)

	def test_zero_raw_colors_in_pesanan_assets(self):
		files = [
			PUBLIC / "css" / "pesanan" / "app.css",
			PUBLIC / "pesanan" / "core.js",
			PUBLIC / "pesanan" / "api.js",
			PUBLIC / "pesanan" / "app.js",
		]
		for path in files:
			text = strip_comments(path.read_text(encoding="utf-8"))
			text = re.sub(r"(?m)^\s*//.*$", "", text)
			self.assertIsNone(RAW_COLOR.search(text), f"Raw color found in {path.name}")

	def test_yellow_background_pairs_with_black_text(self):
		css = strip_comments((PUBLIC / "css" / "pesanan" / "app.css").read_text(encoding="utf-8"))
		rules = re.findall(r"\{([^{}]*background(?:-color)?\s*:\s*var\(--ik-yellow\)[^{}]*)\}", css)
		self.assertTrue(rules, "pesanan app.css should style primary yellow elements")
		for body in rules:
			# Purely decorative pilar bar has no text; every button/card rule with yellow bg must set black text.
			if "content:" in body or "width: 4px" in body:
				continue
			self.assertRegex(body, r"(?<!-)color\s*:\s*var\(--ik-black\)")

	def test_no_v_html_in_pesanan_app(self):
		app_js = (PUBLIC / "pesanan" / "app.js").read_text(encoding="utf-8")
		self.assertNotIn("v-html", app_js)

	def test_pesanan_a11y_and_api_guards(self):
		api_js = (PUBLIC / "pesanan" / "api.js").read_text(encoding="utf-8")
		app_js = (PUBLIC / "pesanan" / "app.js").read_text(encoding="utf-8")
		css = strip_comments((PUBLIC / "css" / "pesanan" / "app.css").read_text(encoding="utf-8"))

		self.assertIn('keepEmptyKeys: ["status"]', api_js)
		self.assertIn("@keydown.enter.self.prevent", app_js)
		self.assertIn("@keydown.space.self.prevent", app_js)
		self.assertIn("lastFocusedEl", app_js)
		self.assertIn('tabindex="-1"', app_js)
		self.assertIn("btn-stage-active", app_js)
		self.assertIn(".btn-stage-active", css)
		self.assertRegex(css, r'html\[data-theme="dark"\]\s+\.tab-badge\s*\{[^}]*color\s*:\s*var\(--ik-black\)')


if __name__ == "__main__":
	unittest.main()

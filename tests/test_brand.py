import csv
import json
import re
import unittest

from tests.helpers import APP, PUBLIC, ROOT

SKIP_DIRS = {".git", ".superpowers", "docs", "tests", "__pycache__", "node_modules"}


class BrandTest(unittest.TestCase):
	def test_manifest_names(self):
		m = json.loads((PUBLIC / "hrms" / "manifest.webmanifest").read_text())
		self.assertEqual(m["name"], "Inkasakti HR")
		self.assertEqual(m["short_name"], "Inkasakti HR")
		self.assertEqual(m["theme_color"], "#16150F")
		self.assertEqual(m["background_color"], "#16150F")
		self.assertEqual(m["lang"], "id")
		for icon in m["icons"]:
			self.assertTrue(icon["src"].startswith("/assets/inkasakti_theme/hrms/"), icon["src"])
			self.assertTrue((PUBLIC / icon["src"].replace("/assets/inkasakti_theme/", "")).is_file())

	def test_translations_cover_new_strings(self):
		with open(APP / "translations" / "id.csv", newline="", encoding="utf-8") as f:
			rows = {r[0]: r[1] for r in csv.reader(f) if r}
		self.assertEqual(rows.get("Login to Frappe HR"), "Masuk ke Inkasakti HR")
		missing = set()
		for js in (PUBLIC / "js").glob("*.js"):
			text = js.read_text()
			missing |= {s for s in re.findall(r'\bt\("([^"]+)"\)|__\("([^"]+)"\)', text) for s in s if s and s not in rows}
		# labels of the Inkasakti workspace, its number cards, and the shortcuts added to module workspaces
		module = APP / "inkasakti_theme"
		labels = {json.loads(p.read_text(encoding="utf-8"))["label"] for p in (module / "number_card").glob("*/*.json")}
		ws = json.loads((module / "workspace" / "inkasakti" / "inkasakti.json").read_text(encoding="utf-8"))
		labels |= {r["label"] for key in ("links", "shortcuts", "number_cards") for r in ws[key]}
		labels |= set(re.findall(r"<b>([^<]+)</b>", ws["content"]))
		add = json.loads((APP / "desk" / "workspaces.json").read_text(encoding="utf-8"))
		labels |= {s["label"] for w in add.values() for s in w["shortcuts"]}
		missing |= labels - set(rows)
		self.assertEqual(sorted(missing), [])


	def test_no_fizmoh_branding(self):
		"""FizMoh may only appear as credit (LICENSE, NOTICE.md), or in README's steps to remove the old app."""
		hits = []
		for p in ROOT.rglob("*"):
			if not p.is_file() or SKIP_DIRS & set(p.relative_to(ROOT).parts) or p.name in ("LICENSE", "NOTICE.md"):
				continue
			try:
				text = p.read_text(encoding="utf-8")
			except UnicodeDecodeError:
				continue
			if p.name == "README.md":
				text = text.replace("fizmoh_theme", "")  # instructions to remove the old app
			if re.search("fizmoh", text, re.I):
				hits.append(str(p.relative_to(ROOT)))
		self.assertEqual(hits, [])

	def test_readme_has_install_commands(self):
		text = (ROOT / "README.md").read_text()
		self.assertIn("bench get-app https://github.com/inkasakti/inkasakti-theme", text)
		self.assertIn("install-app inkasakti_theme", text)
		self.assertIn("/desk/inkasakti", text)

	def test_license_keeps_original_copyright(self):
		text = (ROOT / "LICENSE").read_text()
		self.assertIn("Copyright (c) 2026 FizMoh", text)  # MIT requires the original notice to stay
		self.assertTrue(text.index("PT Inkasakti") < text.index("FizMoh"), "Inkasakti is the primary copyright holder")


	def test_notice_credits_selfie_sources(self):
		notice = (ROOT / "NOTICE.md").read_text()
		self.assertIn("suhana-3311", notice)
		self.assertIn("employee_attendance_customization", notice)
		self.assertIn("MediaPipe", notice)
		self.assertIn("Apache License 2.0", notice)
		self.assertIn("Apache License", (ROOT / "LICENSE-MEDIAPIPE.txt").read_text())
		self.assertIn("suhana-3311", (PUBLIC / "js" / "selfie_camera.js").read_text())

	def test_readme_explains_selfie(self):
		text = (ROOT / "README.md").read_text()
		self.assertIn("## Absen swafoto", text)
		self.assertIn("bench --site site1.local migrate", text)
		self.assertIn("Inkasakti HR Settings", text)
		self.assertIn("HTTPS", text)


if __name__ == "__main__":
	unittest.main()

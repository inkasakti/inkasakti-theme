import re
import unittest

from tests.helpers import PUBLIC, strip_comments

TOKENS = PUBLIC / "css" / "tokens.css"
RAW = re.compile(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(")


def defined_tokens():
	return set(re.findall(r"(--ik-[a-z0-9-]+)\s*:", TOKENS.read_text()))


def code_files():
	"""Theme code only; third-party files in public/vendor and compiled delivery bundle keep their own values."""
	return [p for p in PUBLIC.rglob("*") if p.suffix in (".css", ".js") and not {"vendor", "delivery"}.intersection(p.relative_to(PUBLIC).parts)]


def delivery_src_files():
	src = PUBLIC.parents[1] / "delivery_app" / "src"
	if not src.is_dir():
		return []
	return [p for p in src.rglob("*") if p.suffix in (".css", ".js", ".jsx")]


class TokensTest(unittest.TestCase):
	def test_no_raw_colors_outside_tokens(self):
		offenders = []
		for p in [*code_files(), *delivery_src_files()]:
			if p == TOKENS:
				continue
			text = strip_comments(p.read_text(encoding="utf8"))
			text = re.sub(r"(?m)^\s*//.*$", "", text)
			if RAW.search(text):
				offenders.append(str(p.relative_to(PUBLIC.parents[1])))
		self.assertEqual(offenders, [])

	def test_every_used_token_is_defined(self):
		defined = defined_tokens()
		missing = {}
		for p in [*code_files(), *delivery_src_files()]:
			used = set(re.findall(r"var\((--ik-[a-z0-9-]+)", p.read_text(encoding="utf8")))
			if used - defined:
				missing[p.name] = sorted(used - defined)
		self.assertEqual(missing, {})

	def test_core_tokens_have_spec_values(self):
		text = TOKENS.read_text()
		for name, value in {
			"--ik-yellow": "#FFBA01", "--ik-black": "#040001", "--ik-night": "#16150F",
			"--ik-canvas": "#F4F4F2", "--ik-yellow-soft": "#FFF3CC", "--ik-yellow-ink": "#8A6400",
			"--ik-radius-sm": "8px", "--ik-radius-md": "14px", "--ik-radius-lg": "22px",
		}.items():
			self.assertRegex(text, rf"{name}\s*:\s*{re.escape(value)}\s*;", name)

	def test_spa_primary_text_black(self):
		import re as _re
		text = strip_comments((PUBLIC / "css" / "spa" / "spa.css").read_text())
		rules = _re.findall(r"\{([^{}]*background(?:-color)?\s*:\s*var\(--ik-yellow\)[^{}]*)\}", text)
		self.assertTrue(rules, "spa.css paints primary buttons yellow")
		for body in rules:
			self.assertRegex(body, r"(?<!-)color\s*:\s*var\(--ik-black\)")

	def test_no_old_font_names(self):
		for p in code_files():
			self.assertNotIn("FZ Arabic", p.read_text(), p.name)
			self.assertNotIn("FZ Heading", p.read_text(), p.name)

	def test_font_files_exist_and_no_old_fonts(self):
		fonts = PUBLIC / "fonts"
		for name in ("archivo-latin-wdth-normal.woff2", "archivo-latin-ext-wdth-normal.woff2", "OFL.txt"):
			self.assertTrue((fonts / name).is_file(), name)
		old = [p.name for p in fonts.iterdir() if p.name.startswith(("IBMPlex", "jakarta"))]
		self.assertEqual(old, [])
		self.assertIn('font-family: "Archivo"', TOKENS.read_text())


if __name__ == "__main__":
	unittest.main()

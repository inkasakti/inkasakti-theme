import re
import unittest

from tests.helpers import PUBLIC, strip_comments

CSS = PUBLIC / "css"
DESK = "html[data-theme]"  # Frappe's desk sets data-theme to light or dark; the theme styles both
DARK = 'html[data-theme="dark"]'
MAPPED = [
	"--primary", "--primary-color", "--brand-color", "--btn-primary", "--bg-color", "--subtle-accent",
	"--highlight-color", "--border-color", "--table-border-color", "--text-color", "--heading-color",
	"--control-bg", "--btn-default-bg", "--btn-default-hover-bg", "--date-active-bg", "--date-active-text",
	"--checkbox-gradient", "--checkbox-focus-shadow", "--card-shadow", "--modal-shadow", "--font-stack",
	"--surface-menu-bar", "--sidebar-active-color",
]


def top_level_selectors(text):
	"""Selectors of the rules at brace depth 0."""
	text, out, depth, start = strip_comments(text), [], 0, 0
	for i, ch in enumerate(text):
		if ch == "{":
			if depth == 0:
				out.append(text[start:i].strip())
			depth += 1
		elif ch == "}":
			depth -= 1
			if depth == 0:
				start = i + 1
	return out


def desk_files():
	return [CSS / "frappe-map.css", *sorted((CSS / "desk").glob("*.css"))]


class DeskCssTest(unittest.TestCase):
	def test_frappe_variables_mapped(self):
		text = strip_comments((CSS / "frappe-map.css").read_text())
		for var in MAPPED:
			m = re.search(rf"(?<![\w-]){re.escape(var)}\s*:\s*([^;]+);", text)
			self.assertIsNotNone(m, f"{var} not mapped")
			self.assertIn("var(--ik-", m.group(1), f"{var} must use a token, got {m.group(1)}")

	def test_primary_button_text_is_black(self):
		text = strip_comments((CSS / "desk" / "controls.css").read_text())
		for state in (r"\.btn-primary", r"\.btn-primary:hover", r"\.btn-primary:focus-visible", r"\.btn-primary:disabled"):
			rule = re.search(rf"{state}[^{{]*\{{([^}}]*)\}}", text)
			self.assertIsNotNone(rule, state)
			self.assertRegex(rule.group(1), r"(?<!-)color\s*:\s*var\(--ik-black\)", state)

	def test_desk_overrides_scoped_to_desk(self):
		"""Every rule hangs off html[data-theme], so the theme never leaks into pages Frappe does not theme."""
		for p in desk_files():
			for sel in top_level_selectors(p.read_text()):
				self.assertTrue(sel.startswith(DESK) or sel.startswith(DARK) or sel.startswith("@media"), f"{p.name}: top-level rule '{sel}' outside the desk")

	def test_dark_mode_is_inkasakti(self):
		"""Dark mode aliases the tokens and turns Frappe's gray scale into night tones, all from tokens."""
		tokens = strip_comments((CSS / "tokens.css").read_text())
		block = re.search(re.escape(DARK) + r"\s*\{([^}]*)\}", tokens)
		self.assertIsNotNone(block)
		for name in ("--ik-canvas", "--ik-surface", "--ik-text", "--ik-text-muted", "--ik-line"):
			self.assertRegex(block.group(1), rf"{name}\s*:\s*var\(--ik-")
		mapping = strip_comments((CSS / "frappe-map.css").read_text())
		block = re.search(re.escape(DARK) + r"\s*\{(.*?)\n\}", mapping, re.S)
		self.assertIsNotNone(block)
		for step in ("950", "900", "700", "400", "300", "50"):
			m = re.search(rf"--gray-{step}\s*:\s*([^;]+);", block.group(1))
			self.assertIsNotNone(m, step)
			self.assertIn("var(--ik-", m.group(1))

	def test_focus_visible_and_reduced_motion(self):
		text = strip_comments((CSS / "desk" / "base.css").read_text())
		self.assertRegex(text, r":focus-visible[^{]*\{[^}]*box-shadow\s*:\s*var\(--ik-focus\)")
		m = re.search(r"@media \(prefers-reduced-motion: reduce\)\s*\{(.*)\}\s*$", text, re.S)
		self.assertIsNotNone(m)
		self.assertIn("transition: none", m.group(1))
		self.assertIn("animation: none", m.group(1))

	def test_no_hover_lift(self):
		for p in desk_files():
			self.assertNotIn("translateY(", p.read_text(), p.name)

	def test_important_is_commented(self):
		for p in desk_files():
			for line in p.read_text().splitlines():
				if "!important" in line:
					self.assertIn("/*", line, f"{p.name}: {line.strip()}")

	def test_pillar_marker_defined(self):
		text = strip_comments((CSS / "desk" / "base.css").read_text())
		self.assertRegex(text, r"\.ik-pillar::before\s*\{[^}]*background\s*:\s*var\(--ik-yellow\)")
		self.assertRegex(text, r"\.ik-pillar::after\s*\{[^}]*border-radius\s*:\s*50%")


if __name__ == "__main__":
	unittest.main()

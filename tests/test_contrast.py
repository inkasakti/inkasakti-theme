import re
import unittest

from tests.helpers import PUBLIC, css_files, strip_comments

TOKENS = PUBLIC / "css" / "tokens.css"

PAIRS = [
	("--ik-black", "--ik-yellow", 4.5),
	("--ik-text", "--ik-canvas", 4.5),
	("--ik-text-muted", "--ik-canvas", 4.5),
	("--ik-text-muted", "--ik-surface", 4.5),
	("--ik-yellow-ink", "--ik-surface", 4.5),
	("--ik-text-on-dark", "--ik-night", 4.5),
	("--ik-text-on-dark-muted", "--ik-night", 4.5),
	("--ik-yellow", "--ik-night", 3),
	("--ik-field-line", "--ik-surface", 3),
	("--ik-text", "--ik-yellow-soft", 4.5),
	("--ik-success", "--ik-surface", 4.5),
	("--ik-danger", "--ik-surface", 4.5),
	("--ik-info", "--ik-surface", 4.5),
	("--ik-success", "--ik-canvas", 4.5),
	("--ik-danger", "--ik-canvas", 4.5),
	("--ik-info", "--ik-canvas", 4.5),
	("--ik-text-on-dark", "--ik-danger", 4.5),
	("--ik-text-on-dark", "--ik-night-raised", 4.5),
	# HR v2 dark mode (data-ik-theme="dark"): surface = night-raised, canvas = night
	("--ik-text-on-dark-muted", "--ik-night-raised", 4.5),
	("--ik-yellow", "--ik-night-raised", 4.5),
	("--ik-success-on-dark", "--ik-night-raised", 4.5),
	("--ik-danger-on-dark", "--ik-night-raised", 4.5),
	("--ik-info-on-dark", "--ik-night-raised", 4.5),
	("--ik-success-on-dark", "--ik-night", 4.5),
	("--ik-danger-on-dark", "--ik-night", 4.5),
	# desk dark mode (html[data-theme="dark"]): canvas = black, surface = night, sunk = night-raised
	("--ik-text-on-dark-muted", "--ik-black", 4.5),
	("--ik-info-on-dark", "--ik-night", 4.5),
	("--ik-yellow", "--ik-black", 4.5),
]


def hex_of(name, seen=()):
	text = TOKENS.read_text()
	m = re.search(rf"{name}\s*:\s*([^;]+);", text)
	if not m:
		raise AssertionError(f"{name} not defined")
	value = m.group(1).strip()
	ref = re.fullmatch(r"var\((--ik-[a-z0-9-]+)\)", value)
	if ref:
		return hex_of(ref.group(1))
	if not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
		raise AssertionError(f"{name} must be a hex or var() for contrast checks, got {value}")
	return value


def luminance(hex_value):
	c = [int(hex_value[i:i + 2], 16) / 255 for i in (1, 3, 5)]
	c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
	return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def ratio(a, b):
	la, lb = sorted((luminance(a), luminance(b)), reverse=True)
	return (la + 0.05) / (lb + 0.05)


class ContrastTest(unittest.TestCase):
	def test_pairs_meet_wcag(self):
		failures = []
		for fg, bg, minimum in PAIRS:
			r = ratio(hex_of(fg), hex_of(bg))
			if r < minimum:
				failures.append(f"{fg} on {bg}: {r:.2f} < {minimum}")
		self.assertEqual(failures, [])

	def test_status_colours_are_not_yellow(self):
		for name in ("--ik-success", "--ik-danger", "--ik-info"):
			h = hex_of(name)
			r, g, b = (int(h[i:i + 2], 16) for i in (1, 3, 5))
			self.assertFalse(r > 150 and g > 100 and b < 80, f"{name} {h} looks yellow/orange")

	def test_white_on_yellow_is_forbidden(self):
		self.assertLess(ratio("#FFFFFF", hex_of("--ik-yellow")), 3)
		bad = []
		for p in css_files():
			for block in re.findall(r"\{([^{}]*)\}", strip_comments(p.read_text())):
				if re.search(r"background(-color)?\s*:\s*var\(--ik-yellow\)", block) and re.search(
					r"(?<!-)color\s*:\s*var\(--ik-(surface|text-on-dark)\)", block
				):
					bad.append(p.name)
		self.assertEqual(bad, [])


if __name__ == "__main__":
	unittest.main()

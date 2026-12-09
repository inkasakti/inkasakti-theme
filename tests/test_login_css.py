import re
import unittest

from tests.helpers import PUBLIC, load_hooks, strip_comments
from tests.test_desk_css import top_level_selectors

LOGIN = PUBLIC / "css" / "web" / "login.css"
SCOPE = 'body[data-path="login"], body[data-path="update-password"]'


class LoginCssTest(unittest.TestCase):
	def test_scoped_to_login_pages(self):
		for sel in top_level_selectors(LOGIN.read_text()):
			self.assertEqual(" ".join(sel.split()), SCOPE)

	def test_login_button_yellow_with_black_text(self):
		text = strip_comments(LOGIN.read_text())
		rule = re.search(r"\.btn-login[^{]*\{([^}]*)\}", text)
		self.assertIsNotNone(rule)
		self.assertRegex(rule.group(1), r"background\s*:\s*var\(--ik-yellow\)")
		self.assertRegex(rule.group(1), r"(?<!-)color\s*:\s*var\(--ik-black\)")

	def test_navbar_hidden_only_on_login(self):
		text = strip_comments(LOGIN.read_text())
		self.assertRegex(text, r"\.navbar[^{]*\{[^}]*display\s*:\s*none")

	def test_card_shows_horizontal_logo(self):
		self.assertIn('url("../../brand/logo-horizontal.png")', LOGIN.read_text())
		self.assertTrue((PUBLIC / "brand" / "logo-horizontal.png").is_file())

	def test_hooks_load_tokens_then_login(self):
		names = [p.split("/css/")[1].split("?")[0] for p in load_hooks().web_include_css]
		self.assertEqual(names, ["tokens.css", "web/login.css"])


if __name__ == "__main__":
	unittest.main()

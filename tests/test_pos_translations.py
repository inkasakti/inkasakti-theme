"""Server hanya mengirim terjemahan untuk teks yang terdaftar di main.pot (easy_pos/api/language.py)."""

import ast
import re
import unittest
from pathlib import Path

TERMINAL = Path(__file__).resolve().parents[1] / "terminal"


def msgids(name: str) -> set:
	text = (TERMINAL / "easy_pos/locale" / name).read_text(encoding="utf8")
	blocks = re.findall(r'^msgid ((?:".*"\n)+)', text, re.M)
	return {"".join(ast.literal_eval(line) for line in block.splitlines()) for block in blocks}


def used_in_posapp() -> set:
	sources = (p for p in (TERMINAL / "posapp/src").rglob("*") if p.suffix in (".js", ".jsx"))
	calls = re.compile(r"""\b_[_t]\(\s*("(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*')""")
	return {ast.literal_eval(text) for p in sources for text in calls.findall(p.read_text(encoding="utf8"))} - {"..."}  # contoh di komentar


class PosTranslationsTest(unittest.TestCase):
	def test_every_posapp_text_is_registered(self):
		used = used_in_posapp()
		self.assertGreater(len(used), 500)
		self.assertEqual(sorted(used - msgids("main.pot")), [])


if __name__ == "__main__":
	unittest.main()

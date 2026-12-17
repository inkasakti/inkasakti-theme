"""Rumus harga custom (inkasakti_theme/custom_order/rules.py), digerakkan fixture."""

import importlib
import json
import unittest

from tests.helpers import ROOT

CASES = json.loads((ROOT / "tests/fixtures/custom_price_cases.json").read_text())
SIZES = {"90": 3980000, "100": 4470000, "120": 5365000, "160": 7150000, "180": 8020000, "200": 8935000}


class CustomRulesTests(unittest.TestCase):
	def setUp(self):
		self.rules = importlib.import_module("inkasakti_theme.custom_order.rules")

	def test_cases_from_fixture(self):
		for case in CASES:
			with self.subTest(case["name"]):
				result = getattr(self.rules, case["fn"])(**case["args"])
				got = result.unit_total if hasattr(result, "unit_total") else list(result)
				self.assertEqual(got, case["expected"])

	def test_sofa_rejects_invalid(self):
		for kwargs in (
			{"sets": [], "tunggal": 0},
			{"sets": [[2, 0, 1]], "tunggal": 0},
			{"sets": [[2, 2, 1]], "tunggal": -1},
		):
			with self.subTest(kwargs), self.assertRaises(self.rules.RuleError):
				self.rules.sofa_quote(per_seat=1357000, tunggal_fee=112000, **kwargs)

	def test_size_base_rejects_invalid_width(self):
		for width in (0, -5, "abc"):
			with self.subTest(width), self.assertRaises(self.rules.RuleError):
				self.rules.size_base(width, [90, 100, 200])

	def test_dipan_rejects_negative_laci(self):
		with self.assertRaises(self.rules.RuleError):
			self.rules.dipan_quote(SIZES, 160, laci=-1)

	def test_laci_kulit(self):
		check = self.rules.check_laci_kulit
		with self.assertRaises(self.rules.RuleError):
			check(1, "Kulit", "KULIT-CLIO")
		check(1, "Kulit", "KULIT-AUSTIN")
		check(1, "Kain", "KAIN-KIMMY")
		check(0, "Kulit", "KULIT-CLIO")

	def test_cancellation_rejects_unknown_cause(self):
		with self.assertRaises(self.rules.RuleError):
			self.rules.cancellation_split(5000000, "Lain", 80, 100)

	def test_sofa_lines(self):
		quote = self.rules.sofa_quote(1357000, [[2, 2, 1]], 2, 112000)
		self.assertEqual(quote.lines, (self.rules.Line("Sofa 7 dudukan", 9499000), self.rules.Line("Dudukan tunggal × 2", 224000)))

	def test_dipan_base_size_prorata(self):
		self.assertEqual(self.rules.dipan_quote(SIZES, 210).base_size, 200)

	def test_dipan_bongkar_pasang_no_prorata(self):
		quote = self.rules.dipan_quote({"160": 7150000, "200": 8935000}, 210, bongkar_pasang_by_size={"160": 300000, "200": 400000})
		self.assertEqual(quote.unit_total, 9381750 + 400000)
		quote = self.rules.dipan_quote({"100": 4470000, "120": 5365000}, 100, bongkar_pasang_by_size={"120": 250000})
		self.assertEqual(quote.unit_total, 4470000 + 250000)


if __name__ == "__main__":
	unittest.main()

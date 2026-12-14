"""Rumus biaya metode bayar (inkasakti_theme/pos_payment/fees.py), kasus dipakai bersama dengan terminal."""

import json
import unittest

import importlib

from tests.helpers import ROOT

CASES = json.loads((ROOT / "tests/fixtures/pos_fee_cases.json").read_text())


class FeeTests(unittest.TestCase):
	def setUp(self):
		self.fees = importlib.import_module("inkasakti_theme.pos_payment.fees")

	def rules(self, rows):
		return {r["mode_of_payment"]: self.fees.Rule(r["mode_of_payment"], False, r["biaya_persen"], r["minimal_total"]) for r in rows}

	def test_cases_from_fixture(self):
		for case in CASES:
			with self.subTest(case["name"]):
				lines = self.fees.compute_fees(case["total_belanja"], case["payments"], self.rules(case["rules"]), case["precision"])
				got = [{"mode_of_payment": l.mode_of_payment, "biaya": l.biaya} for l in lines]
				self.assertEqual(got, case["expected"])

	def test_porsi_prefers_custom_field(self):
		rules = self.rules([{"mode_of_payment": "QRIS", "biaya_persen": 1, "minimal_total": 0}])
		lines = self.fees.compute_fees(100000, [{"mode_of_payment": "QRIS", "amount": 101000, "custom_ik_porsi": 100000}], rules, 0)
		self.assertEqual((lines[0].porsi, lines[0].biaya), (100000, 1000))

	def test_describe_default_and_override(self):
		Rule = self.fees.Rule
		self.assertEqual(self.fees.describe(Rule("QRIS", False, 1, 0)), "Biaya layanan QRIS 1%")
		self.assertEqual(self.fees.describe(Rule("Debit", False, 0.1, 5000000)), "Biaya layanan Debit 0.1%")
		self.assertEqual(self.fees.describe(Rule("QRIS", False, 1, 0, "Admin QRIS")), "Admin QRIS")

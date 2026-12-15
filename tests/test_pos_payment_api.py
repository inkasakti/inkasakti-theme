"""Endpoint aturan bayar untuk terminal, dan retur tanpa biaya metode bayar (terminal/easy_pos/api/pos.py)."""

import importlib
import sys
import unittest

from tests import frappe_stub
from tests.helpers import load_app_module
from tests.test_pos_price_lock import load as load_pos

D = frappe_stub._dict


def setup_api(user="kasir@inkasakti.co.id", can_read=True):
	frappe = frappe_stub.install(user=user)
	load_app_module("brand")
	doc = D(metode_bayar=[D(mode_of_payment="QRIS", wajib_foto_bukti=0, biaya_persen=1, minimal_total=0)])
	frappe.get_cached_doc = lambda dt, name=None: doc
	frappe.get_all = lambda dt, filters=None, pluck=None: ["Cash"]
	frappe.has_permission = lambda doctype, ptype="read", *a, **k: can_read
	for m in [m for m in sys.modules if m.startswith("inkasakti_theme.pos_payment")]:
		del sys.modules[m]
	return importlib.import_module("inkasakti_theme.pos_payment.api")


class ApiTests(unittest.TestCase):
	def test_rules_shape(self):
		data = setup_api().get_payment_rules()
		self.assertEqual(data["rules"][0]["mode_of_payment"], "QRIS")
		self.assertEqual(data["rules"][0]["biaya_persen"], 1.0)
		self.assertEqual(data["cash"], ["Cash"])

	def test_guest_rejected(self):
		with self.assertRaises(frappe_stub.PermissionError):
			setup_api(user="Guest").get_payment_rules()

	def test_needs_pos_profile_read(self):
		with self.assertRaises(frappe_stub.PermissionError):
			setup_api(can_read=False).get_payment_rules()


class CreditNoteFeeTests(unittest.TestCase):
	def test_credit_note_drops_fee_rows_keeps_ppn(self):
		pos = load_pos([10000])
		original = D(taxes=[
			D(account_head="PPN - IK", description="PPN 11%"),
			D(account_head="Admin Bank - IK", description="Biaya layanan QRIS 1%", custom_ik_biaya_metode="QRIS"),
		])
		sent = [
			{"charge_type": "On Net Total", "account_head": "PPN - IK", "description": "PPN 11%", "rate": 11, "tax_amount": 0},
			{"charge_type": "Actual", "account_head": "Admin Bank - IK", "description": "Biaya layanan QRIS 1%", "tax_amount": 1000},
		]
		rows = pos._return_taxes(original, sent, 0)
		self.assertEqual([r["description"] for r in rows], ["PPN 11%"])
		self.assertEqual(rows[0]["rate"], 11.0)


class PrecisionTests(unittest.TestCase):
	def test_explicit_zero_currency_precision_is_zero(self):
		pos = load_pos([10000])
		pos.frappe.db.get_default = lambda key: "0" if key == "currency_precision" else None
		pos.get_number_format_info = lambda fmt: (",", ".", 2)
		self.assertEqual(pos.get_currency_precision(), 0)

	def test_unset_currency_precision_uses_number_format(self):
		pos = load_pos([10000])
		pos.frappe.db.get_default = lambda key: None
		pos.get_number_format_info = lambda fmt: (",", ".", 2)
		self.assertEqual(pos.get_currency_precision(), 2)

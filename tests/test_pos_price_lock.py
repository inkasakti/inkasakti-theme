"""The POS price lock (terminal/easy_pos/api/pos.py, _check_price_lock) runs on the server, not only in the browser."""

import importlib
import sys
import types
import unittest
from unittest import mock

from tests import frappe_stub
from tests.helpers import ROOT


def load(server_rates):
	frappe = frappe_stub.install(user="kasir@inkasakti.co.id", roles=("Sales User",))
	frappe.db.get_default = lambda key: 0
	frappe.utils.get_number_format_info = lambda fmt: (".", ",", 0)
	frappe.utils.now = lambda: "2026-12-11 10:00:00"
	qb = types.ModuleType("frappe.query_builder")
	functions = types.ModuleType("frappe.query_builder.functions")
	functions.Count = functions.Sum = object
	sys.modules["frappe.query_builder"], sys.modules["frappe.query_builder.functions"] = qb, functions
	for name in [m for m in sys.modules if m == "easy_pos" or m.startswith("easy_pos.")]:
		del sys.modules[name]
	currency = types.ModuleType("easy_pos.api.currency")
	currency.get_profile_currency = currency.get_profile_currency_context = lambda *a, **k: None
	pricing = types.ModuleType("easy_pos.api.pricing")
	pricing.get_cart_pricing = lambda items, profile, customer, coupon: {"items": [{"rate": r} for r in server_rates]}
	sys.modules["easy_pos.api.currency"], sys.modules["easy_pos.api.pricing"] = currency, pricing
	path = str(ROOT / "terminal")
	if path not in sys.path:
		sys.path.insert(0, path)
	return importlib.import_module("easy_pos.api.pos")


def invoice(*rates, discount=0):
	rows = [frappe_stub._dict(idx=i + 1, item_code=f"ITEM-{i}", qty=1, rate=r, is_free_item=0) for i, r in enumerate(rates)]
	# a namespace, not _dict: a Sales Invoice's .items is its child table, which a dict's .items() would hide
	return types.SimpleNamespace(items=rows, customer="Umum", additional_discount_percentage=discount, discount_amount=0)


def profile(rate=0, discount=0):
	return frappe_stub._dict(name="Toko", allow_rate_change=rate, allow_discount_change=discount)


class DutyCashierTest(unittest.TestCase):
	def test_names_come_from_field_options(self):
		pos = load([])
		for field, names in ((None, []), (types.SimpleNamespace(options="\nFarhan\nSilvia"), ["Farhan", "Silvia"])):
			pos.frappe.get_meta = lambda doctype: types.SimpleNamespace(get_field=lambda name: field)
			self.assertEqual(pos.get_duty_cashiers(), names)


class PaymentTotalsTest(unittest.TestCase):
	def test_change_reaches_erpnext_totals(self):
		"""ERPNext's get_payments takes the change off the cash row, if the invoice carries these fields."""
		pos = load([])
		row = frappe_stub._dict(name="SINV-1", change_amount=9000, account_for_change_amount="Kas")
		query = mock.MagicMock()
		query.from_.return_value.select.return_value.where.return_value.run.return_value = [row]
		pos.frappe.qb = query
		name = "erpnext.accounts.doctype.pos_closing_entry.pos_closing_entry"
		closing = types.SimpleNamespace(get_payments=mock.Mock(return_value=["totals"]))
		parents = {name.rsplit(".", i)[0]: types.ModuleType("parent") for i in range(1, 5)}
		with mock.patch.dict(sys.modules, {**parents, name: closing}):
			self.assertEqual(pos._payments_by_mode("condition"), ["totals"])
		query.from_.return_value.select.return_value.where.assert_called_once_with("condition")
		closing.get_payments.assert_called_once_with([{**row, "doctype": "Sales Invoice"}])


class PriceLockTest(unittest.TestCase):
	def test_lowered_price_is_refused(self):
		pos = load([10000])
		with self.assertRaises(frappe_stub.PermissionError):
			pos._check_price_lock(invoice(1), profile())

	def test_server_price_passes(self):
		load([10000])._check_price_lock(invoice(10000), profile())

	def test_rate_change_allowed_skips_check(self):
		load([10000])._check_price_lock(invoice(1), profile(rate=1))

	def test_invoice_discount_needs_permission(self):
		pos = load([10000])
		with self.assertRaises(frappe_stub.PermissionError):
			pos._check_price_lock(invoice(10000, discount=10), profile())
		pos._check_price_lock(invoice(10000, discount=10), profile(discount=1))


if __name__ == "__main__":
	unittest.main()

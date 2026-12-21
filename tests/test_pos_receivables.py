"""Daftar dan ringkasan piutang POS per perusahaan."""

import importlib
import sys
import unittest
from datetime import date
from unittest.mock import Mock

from tests import frappe_stub
from tests.test_custom_order_orders import COMPANY, D, setup


def _match_filter(row, filters):
	for key, cond in filters.items():
		val = row.get(key)
		if isinstance(cond, list):
			op, target = cond[0], cond[1]
			if op == "in" and val not in target:
				return False
			if op == "not in" and val in target:
				return False
			if op == ">" and not ((val or 0) > target):
				return False
		elif val != cond:
			return False
	return True


def invoice(name, due, outstanding, **changes):
	row = D(
		name=name, company=COMPANY, docstatus=1, is_pos=1, is_return=0, currency="IDR", pos_profile="POS-1",
		customer="CUST-1", customer_name="Budi Jaya", due_date=due, posting_date="2026-12-01",
		grand_total=500, paid_amount=500 - outstanding, outstanding_amount=outstanding, status="Unpaid",
	)
	row.update(changes)
	return row


def custom(name, **changes):
	row = D(
		name=name, company=COMPANY, docstatus=1, custom_ik_jenis_pesanan="Custom", currency="IDR", customer="Ana",
		transaction_date="2026-11-28", delivery_date=date(2026, 12, 8), grand_total=1000.5, advance_paid=300.5,
		status="To Deliver and Bill", custom_ik_perjanjian_tertulis=1,
	)
	row.update(changes)
	return row


SUMMARY = {
	"invoice_outstanding": 800, "invoice_count": 4, "invoice_overdue_count": 2,
	"custom_remaining": 1300, "custom_dp_paid": 600, "custom_count": 2, "custom_overdue_count": 1,
	"total_count": 6, "total_remaining": 2100,
}


class ReceivablesTests(unittest.TestCase):
	def setUp(self):
		_, _, self.frappe = setup()
		self.api = importlib.import_module("inkasakti_theme.pos_payment.receivables")
		self.frappe.get_cached_value = Mock(return_value="IDR")
		self.table = {
			"Sales Invoice": [
				invoice("I3", None, 300, posting_date="2026-12-03"),
				invoice("I2", date(2026, 12, 8), 200, customer="CUST-2", customer_name="Sari"),
				invoice("I1", "2026-12-08 09:30:00", 200),
				invoice("I4", "2026-12-09", 100, posting_date=date(2026, 12, 2)),
				invoice("I5", "2026-12-01", -10, status="Paid", customer_name=None),
				invoice("I6", "", 0, status="Paid"),
				invoice("Other", None, 100, company="PT. Default"), invoice("Draft", None, 10, docstatus=0),
				invoice("Return", None, 10, is_return=1), invoice("Desk", None, 10, is_pos=0),
			],
			"Sales Order": [
				custom("S1"), custom("S2", rounded_total=900, delivery_date="2026-12-10", per_billed=50),
				custom("S3", status="Closed"), custom("S4", status="Completed"), custom("S5", status="Cancelled"),
				custom("S6", per_billed=100), custom("S7", advance_paid=1000), custom("S8", per_billed=101),
				custom("Other", company="PT. Default"), custom("Draft", docstatus=0), custom("Stock", custom_ik_jenis_pesanan="Ready Stock"),
			],
			"Sales Order Item": [
				D(parent="S1", item_code="A", item_name="Dipan", qty=2, custom_ik_ukuran="120 cm"),
				D(parent="S2", item_code="B", item_name="Sofa", qty=1, custom_ik_konfigurasi="2-1", custom_ik_warna="Merah"),
				D(parent="S3", item_code="C", item_name="Bantal", qty=1),
			],
		}

		def get_all(doctype, filters, fields, **kw):
			return [{key: r.get(key) for key in fields} for r in self.table[doctype] if _match_filter(r, filters)]

		self.frappe.get_all = Mock(side_effect=get_all)

	def names(self, **kw):
		return [r["name"] for r in self.api.list_receivables(**kw)["rows"]]

	def item_calls(self):
		return [call for call in self.frappe.get_all.call_args_list if call.args[0] == "Sales Order Item"]

	def test_guest_and_no_shift_without_read_denied(self):
		shift = self.frappe.shift
		for endpoint in (self.api.get_summary, self.api.list_receivables):
			self.frappe.shift = shift
			self.frappe.session.user = "Guest"
			with self.assertRaises(frappe_stub.PermissionError):
				endpoint()
			self.frappe.session.user = "kasir"
			self.frappe.shift = None
			with self.assertRaises(frappe_stub.PermissionError):
				endpoint()
		self.frappe.get_all.assert_not_called()

	def test_shift_grants_access_only_to_its_company(self):
		self.assertEqual(self.names(), ["I1", "I2", "I4", "I3"])
		self.assertEqual(self.names(tab="custom"), ["S1", "S2"])
		self.frappe.get_cached_value.assert_called_with("Company", COMPANY, "default_currency")

	def test_either_read_permission_uses_default_company(self):
		self.frappe.shift = None
		self.frappe.get_cached_value.return_value = None
		for doctype in ("Sales Invoice", "Sales Order"):
			self.frappe.perms = {(doctype, "read"): True}
			self.assertEqual(self.names(), ["Other"])
			self.assertEqual(self.names(tab="custom"), ["Other"])
			self.assertEqual(self.api.get_summary()["currency"], "IDR")
			self.frappe.get_cached_value.assert_called_with("Company", "PT. Default", "default_currency")

	def test_missing_company_denied_before_data_query(self):
		self.frappe.shift = None
		self.frappe.perms = {("Sales Invoice", "read"): True}
		sys.modules["erpnext"].get_default_company = lambda: None
		with self.assertRaisesRegex(frappe_stub.ValidationError, "Company default belum diatur"):
			self.api.get_summary()
		self.frappe.get_all.assert_not_called()

	def test_invoice_status_and_amounts(self):
		self.assertEqual(self.names(status="all"), ["I5", "I1", "I2", "I4", "I3", "I6"])
		paid = self.api.list_receivables(status="paid")["rows"]
		self.assertEqual([r["name"] for r in paid], ["I5", "I6"])
		self.assertEqual(paid[0]["customer_name"], "CUST-1")
		for row in paid:
			self.assertFalse(row["can_settle"] or row["is_overdue"])
			self.assertEqual((row["remaining"], row["outstanding_amount"]), (0, 0))
		row = self.api.list_receivables()["rows"][0]
		self.assertTrue(row["can_settle"] and row["is_overdue"])
		self.assertEqual((row["grand_total"], row["paid_amount"], row["remaining"]), (500, 300, 200))
		self.assertEqual(self.item_calls(), [])

	def test_search_matches_customer_code_name_and_document(self):
		for query, expected in (("JaYa", ["I1", "I4", "I3"]), ("cust-2", ["I2"]), ("i3", ["I3"])):
			self.assertEqual(self.names(search=query), expected)

	def test_due_bounds_and_overdue(self):
		self.assertEqual(self.names(due_from="2026-12-08", due_to="2026-12-08"), ["I1", "I2"])
		self.assertEqual(self.names(due_from="2026-12-09"), ["I4"])
		self.assertEqual(self.names(due_to="2026-12-09"), ["I1", "I2", "I4"])
		for flag in (1, "1", True, "true"):
			self.assertEqual(self.names(status="all", overdue_only=flag), ["I1", "I2"])
		self.assertEqual(self.names(tab="custom", status="all", overdue_only="true"), ["S1"])
		self.assertEqual(self.names(tab="custom", overdue_only="0", due_from="2026-12-09"), ["S2"])

	def test_sort_with_ties_and_missing_dates(self):
		for sort, expected in (
			("due_asc", ["I1", "I2", "I4", "I3"]), ("due_desc", ["I4", "I1", "I2", "I3"]),
			("amount_desc", ["I3", "I1", "I2", "I4"]), ("amount_asc", ["I4", "I1", "I2", "I3"]),
			("date_desc", ["I3", "I4", "I2", "I1"]),
		):
			with self.subTest(sort=sort):
				self.assertEqual(self.names(sort=sort), expected)
		self.assertEqual(self.names(tab="custom", sort="date_desc"), ["S2", "S1"])

	def test_pagination_bounds(self):
		self.assertEqual(self.names(limit_start="-5", limit_page_length="-1"), ["I1"])
		self.assertEqual(self.names(limit_start="1", limit_page_length="2"), ["I2", "I4"])
		self.table["Sales Invoice"] = [invoice(f"I{i}", None, 1) for i in range(102)]
		result = self.api.list_receivables(limit_page_length=500)
		self.assertEqual((len(result["rows"]), result["total_count"]), (100, 102))

	def test_custom_balance_and_status(self):
		rows = self.api.list_receivables(tab="custom", status="all")["rows"]
		self.assertEqual(len(rows), 8)
		by_name = {r["name"]: r for r in rows}
		self.assertEqual(self.names(tab="custom", status="paid"), ["S4", "S6", "S7", "S8"])
		for name, total in (("S1", 1000), ("S2", 900)):
			row = by_name[name]
			self.assertEqual((row["grand_total"], row["dp_paid"], row["remaining"]), (total, 300, total - 300))
			self.assertTrue(row["can_pay_dp"] and row["perjanjian"])
		for name in ("S3", "S4", "S5", "S6", "S7", "S8"):
			self.assertEqual(by_name[name]["remaining"], 0)
			self.assertFalse(by_name[name]["can_pay_dp"] or by_name[name]["is_overdue"])

	def test_only_current_page_items_fetched_once(self):
		result = self.api.list_receivables(tab="custom", status="all", sort="amount_desc", limit_start=1, limit_page_length=2)
		calls = self.item_calls()
		self.assertEqual(len(calls), 1)
		self.assertEqual(calls[0].kwargs["filters"], {"parent": ["in", ["S2", "S3"]]})
		self.assertEqual(calls[0].kwargs["parent_doctype"], "Sales Order")
		self.assertEqual(calls[0].kwargs["order_by"], "idx asc")
		self.assertEqual(result["rows"][0]["items_summary"], [{
			"item_code": "B", "item_name": "Sofa", "qty": 1, "konfigurasi": "2-1", "warna": "Merah", "ukuran": "",
		}])
		self.assertEqual(result["rows"][1]["items_summary"][0]["item_code"], "C")
		self.assertEqual(self.names(tab="custom", limit_start=100), [])
		self.assertEqual(len(self.item_calls()), 1)

	def test_summary_unaffected_by_tab_filters_or_page(self):
		self.assertEqual(self.api.get_summary(), {"currency": "IDR", **SUMMARY})
		calls = {call.args[0]: call.kwargs["filters"] for call in self.frappe.get_all.call_args_list}
		self.assertEqual(calls["Sales Invoice"]["outstanding_amount"], [">", 0])
		self.assertEqual(calls["Sales Order"]["status"], ["not in", ["Closed", "Completed", "Cancelled"]])
		self.assertEqual(self.item_calls(), [])
		for kwargs in ({"search": "Sari"}, {"tab": "custom", "status": "paid", "limit_start": 3}, {"due_to": "2000-01-01"}):
			result = self.api.list_receivables(limit_page_length=1, **kwargs)
			self.assertEqual(result["summary"], SUMMARY)
			self.assertEqual(result["currency"], "IDR")

	def test_bad_options_rejected(self):
		for field in ("tab", "status", "sort"):
			with self.subTest(field=field), self.assertRaises(frappe_stub.ValidationError):
				self.api.list_receivables(**{field: "invalid"})
		self.frappe.get_all.assert_not_called()

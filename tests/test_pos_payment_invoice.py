"""Hook Sales Invoice: biaya metode bayar dan wajib foto bukti (inkasakti_theme/pos_payment/invoice.py)."""

import importlib
import sys
import unittest

from tests import frappe_stub
from tests.helpers import load_app_module, load_hooks

D = frappe_stub._dict
QRIS = D(mode_of_payment="QRIS", wajib_foto_bukti=0, biaya_persen=1, minimal_total=0)
DEBIT = D(mode_of_payment="Debit", wajib_foto_bukti=0, biaya_persen=0.1, minimal_total=5000000)
TRANSFER = D(mode_of_payment="Transfer BCA", wajib_foto_bukti=1, biaya_persen=0, minimal_total=0)


class Invoice(D):
	"""Cukup untuk hook: set/append seperti Document, total = item + pajak/biaya."""

	def set(self, field, rows):
		self[field] = list(rows)

	def append(self, field, row):
		self.setdefault(field, []).append(D(row))

	def precision(self, field):
		return 0

	def calculate_taxes_and_totals(self):
		taxes = sum(t.tax_amount for t in self.get("taxes") or [])
		if self.get("additional_discount_percentage"):
			# ERPNext (apply_discount_on Grand Total) takes the % of a grand total that already holds Actual rows
			self.discount_amount = (self.net_total + taxes) * self.additional_discount_percentage / 100
		self.grand_total = self.net_total + taxes - (self.get("discount_amount") or 0)


def invoice(total, *payments, **kw):
	values = dict(name="SINV-1", is_pos=1, is_return=0, pos_profile="Toko", company="IK", custom_ep_opening_entry="EP-OPEN-1",
		net_total=total, grand_total=total, taxes=[], payments=[D(p) for p in payments])
	values.update(kw)
	return Invoice(values)


def setup(rows=(QRIS, DEBIT, TRANSFER), **settings):
	frappe = frappe_stub.install()
	load_app_module("brand")
	doc = D(dict(akun_biaya="Admin Bank - IK", metode_bayar=list(rows)), **settings)
	frappe.get_cached_doc = lambda dt, name=None: doc
	frappe.db.lookup = lambda dt, filters=None, field=None, *a: "Toko - IK" if dt == "POS Profile" else None
	frappe.get_cached_value = lambda dt, name, field: "Main - IK"
	frappe.get_all = lambda dt, filters=None, pluck=None: ["Cash"]
	for m in [m for m in sys.modules if m.startswith("inkasakti_theme.pos_payment")]:
		del sys.modules[m]
	return doc, importlib.import_module("inkasakti_theme.pos_payment.invoice")


def fee_rows(inv):
	return [t for t in inv.taxes if t.get("custom_ik_biaya_metode")]


class BeforeValidateTests(unittest.TestCase):
	def test_non_terminal_invoice_untouched(self):
		_, hook = setup()
		inv = invoice(100000, {"mode_of_payment": "QRIS", "amount": 100000}, custom_ep_opening_entry=None)
		hook.before_validate(inv)
		self.assertEqual((inv.taxes, inv.payments[0].amount), ([], 100000))

	def test_return_untouched(self):
		_, hook = setup()
		inv = invoice(-100000, {"mode_of_payment": "QRIS", "amount": -100000}, is_return=1)
		hook.before_validate(inv)
		self.assertEqual(inv.taxes, [])

	def test_qris_fee_row_added_and_payment_amount_includes_fee(self):
		_, hook = setup()
		inv = invoice(150000, {"mode_of_payment": "Cash", "amount": 50000}, {"mode_of_payment": "QRIS", "amount": 101000, "custom_ik_porsi": 100000})
		hook.before_validate(inv)
		(row,) = fee_rows(inv)
		self.assertEqual((row.charge_type, row.account_head, row.tax_amount, row.description, row.cost_center, row.custom_ik_biaya_metode),
			("Actual", "Admin Bank - IK", 1000, "Biaya layanan QRIS 1%", "Toko - IK", "QRIS"))
		cash, qris = inv.payments
		self.assertEqual((qris.custom_ik_porsi, qris.custom_ik_biaya, qris.amount), (100000, 1000, 101000))
		self.assertEqual((cash.custom_ik_biaya, cash.amount), (0, 50000))

	def test_revalidate_does_not_double_fee(self):
		_, hook = setup()
		inv = invoice(100000, {"mode_of_payment": "QRIS", "amount": 100000})
		hook.before_validate(inv)
		hook.before_validate(inv)
		self.assertEqual(len(fee_rows(inv)), 1)
		self.assertEqual(inv.payments[0].amount, 101000)

	def test_keeps_other_tax_rows(self):
		_, hook = setup()
		inv = invoice(100000, {"mode_of_payment": "QRIS", "amount": 100000}, taxes=[D(description="PPN", tax_amount=0)])
		hook.before_validate(inv)
		self.assertEqual([t.description for t in inv.taxes], ["PPN", "Biaya layanan QRIS 1%"])

	def test_online_without_porsi_uses_amount(self):
		_, hook = setup()
		inv = invoice(6000500, {"mode_of_payment": "Debit", "amount": 6000500})
		hook.before_validate(inv)
		self.assertEqual((inv.payments[0].custom_ik_porsi, inv.payments[0].custom_ik_biaya, inv.payments[0].amount), (6000500, 6000, 6006500))

	def test_percentage_discount_does_not_discount_fee(self):
		_, hook = setup()
		inv = invoice(1000000, {"mode_of_payment": "QRIS", "amount": 900000}, additional_discount_percentage=10, apply_discount_on="Grand Total")
		hook.before_validate(inv)
		inv.calculate_taxes_and_totals()  # what Sales Invoice.validate does next
		self.assertEqual((inv.additional_discount_percentage, inv.discount_amount), (0, 100000))
		self.assertEqual((inv.grand_total, inv.payments[0].amount), (909000, 909000))

	def test_offline_without_porsi_charges_no_fee(self):
		# queued before the terminal knew the rules: the customer paid `amount`, so nothing is added
		_, hook = setup()
		inv = invoice(100000, {"mode_of_payment": "QRIS", "amount": 100000}, ep_offline_id="uuid-1")
		hook.before_validate(inv)
		self.assertEqual((fee_rows(inv), inv.payments[0].amount), ([], 100000))

	def test_debit_exactly_threshold_no_fee(self):
		_, hook = setup()
		inv = invoice(5000000, {"mode_of_payment": "Debit", "amount": 5000000})
		hook.before_validate(inv)
		self.assertEqual(fee_rows(inv), [])

	def test_online_rules_changed_uses_current(self):
		_, hook = setup(rows=(D(QRIS, biaya_persen=2),))
		inv = invoice(100000, {"mode_of_payment": "QRIS", "amount": 101000, "custom_ik_porsi": 100000, "custom_ik_biaya": 1000})
		hook.before_validate(inv)
		self.assertEqual((fee_rows(inv)[0].tax_amount, inv.payments[0].amount), (2000, 102000))

	def test_offline_keeps_fee_the_customer_paid(self):
		# rules changed between the offline sale and its sync: the books follow what was collected
		_, hook = setup(rows=(D(QRIS, biaya_persen=2),))
		inv = invoice(100000, {"mode_of_payment": "QRIS", "amount": 101000, "custom_ik_porsi": 100000, "custom_ik_biaya": 1000}, ep_offline_id="uuid-1")
		hook.before_validate(inv)
		(row,) = fee_rows(inv)
		self.assertEqual((row.tax_amount, row.description, inv.payments[0].amount), (1000, "Biaya layanan QRIS 2%", 101000))

	def test_missing_account_throws(self):
		doc, hook = setup()
		doc.akun_biaya = None
		with self.assertRaises(frappe_stub.ValidationError) as ctx:
			hook.before_validate(invoice(100000, {"mode_of_payment": "QRIS", "amount": 100000}))
		self.assertIn("Isi Akun Biaya di Inkasakti POS Settings.", str(ctx.exception))


class BeforeSubmitTests(unittest.TestCase):
	def test_submit_requires_proof_for_transfer(self):
		_, hook = setup()
		with self.assertRaises(frappe_stub.ValidationError) as ctx:
			hook.before_submit(invoice(100000, {"mode_of_payment": "Transfer BCA", "amount": 100000}))
		self.assertEqual(str(ctx.exception), "Foto bukti transfer untuk Transfer BCA wajib diambil sebelum menyelesaikan transaksi.")

	def test_submit_offline_without_rules_needs_no_proof(self):
		_, hook = setup()
		hook.before_submit(invoice(100000, {"mode_of_payment": "Transfer BCA", "amount": 100000}, ep_offline_id="uuid-1"))

	def test_submit_offline_with_rules_still_needs_proof(self):
		_, hook = setup()
		with self.assertRaises(frappe_stub.ValidationError):
			hook.before_submit(invoice(100000, {"mode_of_payment": "Transfer BCA", "amount": 100000, "custom_ik_porsi": 100000}, ep_offline_id="uuid-1"))

	def test_submit_refuses_non_cash_above_the_bill(self):
		_, hook = setup()
		for kw in ({}, {"rounded_total": 100000}, {"loyalty_amount": 20000}):
			qris = 90000 if "loyalty_amount" in kw else 100001
			with self.assertRaises(frappe_stub.ValidationError) as ctx:
				hook.before_submit(invoice(100000, {"mode_of_payment": "QRIS", "amount": qris}, {"mode_of_payment": "Cash", "amount": 50000}, **kw))
			self.assertEqual(str(ctx.exception), hook.EXCESS_MESSAGE)

	def test_submit_allows_cash_change_exact_fee_and_offline(self):
		_, hook = setup()
		hook.before_submit(invoice(100000, {"mode_of_payment": "QRIS", "amount": 40000}, {"mode_of_payment": "Cash", "amount": 100000}))
		hook.before_submit(invoice(99999.6, {"mode_of_payment": "QRIS", "amount": 100000}, rounded_total=100000))
		hook.before_submit(invoice(100000, {"mode_of_payment": "QRIS", "amount": 150000}, ep_offline_id="uuid-1"))
		inv = invoice(100000, {"mode_of_payment": "QRIS", "amount": 100000})
		hook.before_validate(inv)
		inv.calculate_taxes_and_totals()
		hook.before_submit(inv)

	def test_submit_accepts_file_url(self):
		_, hook = setup()
		hook.before_submit(invoice(100000, {"mode_of_payment": "Transfer BCA", "amount": 100000, "custom_ik_bukti_transfer": "/private/files/bukti.jpg"}))

	def test_submit_ignores_zero_amount_transfer_row(self):
		_, hook = setup()
		hook.before_submit(invoice(100000, {"mode_of_payment": "Transfer BCA", "amount": 0}, {"mode_of_payment": "Cash", "amount": 100000}))

	def test_submit_skips_when_photo_switch_off(self):
		_, hook = setup(aktifkan_foto_bukti=0)
		hook.before_submit(invoice(100000, {"mode_of_payment": "Transfer BCA", "amount": 100000}))

	def test_submit_skips_non_terminal_and_returns(self):
		_, hook = setup()
		hook.before_submit(invoice(100000, {"mode_of_payment": "Transfer BCA", "amount": 100000}, custom_ep_opening_entry=""))
		hook.before_submit(invoice(-100000, {"mode_of_payment": "Transfer BCA", "amount": -100000}, is_return=1))


class HookRegistrationTests(unittest.TestCase):
	def test_sales_invoice_hooks(self):
		events = load_hooks().doc_events["Sales Invoice"]
		self.assertEqual(events["before_validate"], "inkasakti_theme.pos_payment.invoice.before_validate")
		self.assertEqual(events["before_submit"], ["inkasakti_theme.pos_delivery.validate_before_submit", "inkasakti_theme.pos_payment.invoice.before_submit"])

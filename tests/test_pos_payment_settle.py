"""Pelunasan piutang dari halaman STRUK (inkasakti_theme/pos_payment/settle.py)."""

import importlib
import sys
import types
import unittest

from tests import frappe_stub
from tests.helpers import load_app_module
from tests.test_pos_payment_invoice import QRIS, TRANSFER
from tests.test_pos_payment_proof import data_url

D = frappe_stub._dict
SHIFT = D(name="EP-1", company="IK", pos_profile="Toko")


class Doc(frappe_stub.FakeDoc):
	def __init__(self, data):
		super().__init__(data)
		self["flags"] = D()

	def set(self, key, value):
		self[key] = value

	def submit(self):
		self["docstatus"] = 1


class Invoice(D):
	def check_permission(self, ptype):
		self["checked"] = ptype

	def precision(self, field):
		return 0


def invoice(**changes):
	return Invoice({
		"name": "SINV-1", "docstatus": 1, "company": "IK", "currency": "IDR", "customer": "Budi", "debit_to": "Piutang", "pos_profile": "Toko",
		"grand_total": 1010000, "outstanding_amount": 400000, "taxes": [D(custom_ik_biaya_metode="QRIS", tax_amount=10000)], **changes,
	})


class SettleTests(unittest.TestCase):
	def setUp(self):
		self.frappe = f = frappe_stub.install(user="kasir@x")
		load_app_module("brand")
		for m in [m for m in sys.modules if m.startswith("inkasakti_theme.pos_payment")]:
			del sys.modules[m]
		self.settings = D(akun_biaya="Beban Adm", metode_bayar=[QRIS, TRANSFER])
		profile = D(payments=[D(mode_of_payment=m) for m in ("Cash", "QRIS", "Transfer BCA")])
		f.get_cached_doc = lambda dt, name=None: profile if dt == "POS Profile" else self.settings
		f.get_cached_value = lambda dt, name, field: "IDR" if field == "default_currency" else "Main"
		f.get_meta = lambda dt: types.SimpleNamespace(get_field=lambda name: types.SimpleNamespace(options="\nAni\nBudi"))
		self.shift, self.accounts = SHIFT, {"Cash": "Kas", "QRIS": "Bank QRIS", "Transfer BCA": "BCA"}
		f.db.lookup = self.lookup
		self.inv = invoice()
		self.locked = []

		def get_doc(data, name=None, for_update=False):
			if isinstance(data, dict):
				return Doc(data)
			self.locked.append(for_update)
			return self.inv

		f.get_doc = get_doc
		f.get_all = lambda dt, filters=None, pluck=None: ["Cash"]
		self.s = importlib.import_module("inkasakti_theme.pos_payment.settle")

	def lookup(self, doctype, filters=None, field=None, *a):
		return {
			"EP Opening Entry": lambda: self.shift,
			"Mode of Payment": lambda: "Cash" if filters == "Cash" else "Bank",
			"Mode of Payment Account": lambda: self.accounts.get(filters["parent"]),
			"Account": lambda: D(account_currency="IDR", account_type="Bank"),
			"POS Profile": lambda: "Toko - IK",
		}[doctype]()

	def settle(self, *rows, outstanding=400000, kasir="Ani"):
		payments = [{"mode_of_payment": mode, "amount": amount, **(extra[0] if extra else {})} for mode, amount, *extra in rows]
		return self.s.settle("SINV-1", payments, outstanding, kasir)

	def entries(self):
		return [d for d in frappe_stub.FakeDoc.inserted if d.doctype == "Payment Entry"]

	def refused(self, text, *rows, **kw):
		with self.assertRaises(frappe_stub.ValidationError) as ctx:
			self.settle(*rows, **kw)
		self.assertIn(text, str(ctx.exception))
		self.assertEqual(self.entries(), [])

	def test_cash_in_full_with_change(self):
		result = self.settle(("Cash", 500000))
		(pe,) = self.entries()
		self.assertEqual(result, {"payment_entries": [pe.name], "change": 100000})
		self.assertEqual((pe.paid_amount, pe.received_amount, pe.paid_from, pe.paid_to, pe.docstatus), (400000, 400000, "Piutang", "Kas", 1))
		self.assertEqual(pe.references, [{"reference_doctype": "Sales Invoice", "reference_name": "SINV-1", "allocated_amount": 400000}])
		self.assertEqual((pe.custom_ep_opening_entry, pe.custom_kasir_bertugas, pe.deductions), ("EP-1", "Ani", []))
		self.assertEqual((self.locked, self.inv.checked), ([True], "read"))

	def test_fee_is_paid_by_the_customer_and_balances(self):
		self.settle(("Cash", 100000), ("QRIS", 200000))
		cash, qris = self.entries()
		self.assertEqual(cash.custom_ik_biaya, 0)
		self.assertEqual((qris.paid_amount, qris.references[0]["allocated_amount"], qris.custom_ik_biaya), (202000, 200000, 2000))
		self.assertEqual((qris.deductions[0]["account"], qris.deductions[0]["amount"]), ("Beban Adm", -2000))
		# ERPNext menolak submit bila selisih ini tidak nol
		self.assertEqual(qris.references[0]["allocated_amount"] - qris.received_amount - qris.deductions[0]["amount"], 0)

	def test_transfer_needs_a_photo_attached_to_the_payment_entry(self):
		self.refused("Transfer BCA", ("Transfer BCA", 400000))
		self.refused("Transfer BCA", ("Transfer BCA", 400000, {"custom_ik_bukti_transfer": "/private/files/lama.jpg"}))
		self.settle(("Transfer BCA", 400000, {"custom_ik_bukti_transfer": data_url()}))
		(pe,) = self.entries()
		photo = next(d for d in frappe_stub.FakeDoc.inserted if d.doctype == "File")
		self.assertEqual((photo.attached_to_doctype, photo.attached_to_name, pe.custom_ik_bukti_transfer), ("Payment Entry", pe.name, photo.file_url))

	def test_refusals(self):
		self.refused("melebihi", ("QRIS", 500000))
		self.refused("melebihi", ("Cash", 50000), ("QRIS", 500000))
		self.refused("sudah berubah", ("Cash", 100000), outstanding=500000)
		self.refused("kasir bertugas", ("Cash", 100000), kasir="Orang Lain")
		self.refused("tidak berlaku", ("COD", 100000))
		self.refused("tidak berlaku", ("Cash", 1000), ("Cash", 1000))
		self.refused("minus", ("Cash", -1000))
		self.refused("Isi nominal", ("Cash", 0))
		self.accounts.pop("Cash")
		self.refused("Akun untuk", ("Cash", 1000))
		self.shift = None
		self.refused("Buka shift", ("Cash", 1000))

	def test_invoice_that_cannot_be_settled(self):
		for changes, text in (
			({"outstanding_amount": 0}, "tidak punya sisa"), ({"docstatus": 2}, "tidak punya sisa"), ({"docstatus": 0}, "tidak punya sisa"),
			({"is_return": 1}, "tidak punya sisa"), ({"company": "Lain"}, "perusahaan lain"), ({"currency": "USD"}, "mata uang asing"),
		):
			self.inv = invoice(**changes)
			self.refused(text, ("Cash", 1000))

	def test_dialog_data(self):
		data = self.s.get_settlement("SINV-1")
		self.assertEqual((data["outstanding"], data["total_belanja"], data["cashiers"]), (400000, 1000000, ["Ani", "Budi"]))
		self.assertEqual((data["modes"], data["cash"]), (["Cash", "QRIS", "Transfer BCA"], ["Cash"]))
		self.assertEqual(data["rules"][0]["mode_of_payment"], "QRIS")


if __name__ == "__main__":
	unittest.main()

"""Verifikasi setoran, pembatalan dan pengaman pembayaran langsung."""

import importlib
import sys
import unittest
from unittest.mock import Mock, patch

from tests import frappe_stub
from tests.test_custom_order_orders import COMPANY, D, Doc, docs, setup
from tests.test_pos_payment_invoice import QRIS, TRANSFER
from tests.test_pos_payment_settle import invoice
from tests.test_pos_receivables import _match_filter, custom

TRIP = "Inkasakti Ekspedisi"
STOP = "Inkasakti Ekspedisi Stop"
PROOF = "/private/files/bukti.jpg"


class DeliverySettlementTests(unittest.TestCase):
	def setUp(self):
		_, self.orders, f = setup()
		self.f = f
		for module in list(sys.modules):
			if module.startswith("inkasakti_theme.delivery"):
				del sys.modules[module]
		f.roles = ["Kasir POS"]
		f.get_roles = lambda user=None: f.roles
		sys.modules["erpnext"].get_default_company = lambda: COMPANY
		cfg = f.get_cached_doc("Inkasakti Custom Settings")
		self.ps = D(akun_biaya="Adm", metode_bayar=[QRIS, TRANSFER])
		profile = D(payments=[D(mode_of_payment=m) for m in ("Cash", "Transfer BCA", "QRIS")])
		f.get_cached_doc = lambda dt, name=None: {
			"POS Profile": profile, "Inkasakti POS Settings": self.ps, "Inkasakti Custom Settings": cfg,
		}.get(dt, D())
		f.get_cached_value = lambda dt, name, field: "IDR" if field == "default_currency" else "Main"
		self.trip = f.store[TRIP, "E1"] = D(name="E1", driver_user="driver", helper_user="helper",
			driver_nama="Eka", plat_nomor="B1", company=COMPANY, status="Dalam Perjalanan", tanggal="2026-12-21")
		self.stop = f.store[STOP, "S1"] = D(name="S1", parent="E1", parenttype=TRIP, reference_doctype="Sales Order",
			reference_name="SO1", customer_name="Ana", total_nota=1000000, sisa_tagihan=400000,
			status_kirim="Terkirim", status_verifikasi_bayar="Menunggu Verifikasi", metode_bayar_lapangan="Transfer",
			nominal_lapangan=400000, mode_of_payment="QRIS", biaya_metode=4000, foto_bukti_bayar=PROOF)
		self.so = f.store["Sales Order", "SO1"] = Doc(custom("SO1", grand_total=1000000, advance_paid=600000,
			per_billed=0, per_delivered=0, payments=[D(mode_of_payment="QRIS", amount=600000)]))
		self.inv = f.store["Sales Invoice", "I1"] = invoice(name="I1", company=COMPANY, is_pos=1, is_return=0)
		self.photo = f.store["File", "F1"] = D(name="F1", file_url=PROOF, is_private=1, attached_to_doctype=TRIP,
			attached_to_name="E1", get_content=lambda: b"\xff\xd8\xffimage")

		def get_all(dt, filters=None, fields=None, pluck=None, **kw):
			if dt == "Mode of Payment":
				return ["Cash"]
			rows = [r for (kind, _), r in f.store.items() if kind == dt and _match_filter(r, filters or {})]
			if pluck:
				return [r[pluck] for r in rows]
			return [D({k: r.get(k) for k in fields}) for r in rows] if fields else rows

		def get_value(dt, name=None, field="name", **kw):
			if dt == "EP Opening Entry":
				return f.shift
			if dt == "Mode of Payment":
				return "Cash" if name == "Cash" else "Bank"
			if dt == "Account":
				return D(account_currency="IDR", account_type="Bank")
			if dt == "Mode of Payment Account":
				return "Bank"
			rows = get_all(dt, name if isinstance(name, dict) else {"name": name})
			if rows:
				return rows[0] if kw.get("as_dict") else rows[0].get(field)

		f.get_all = get_all
		f.db.get_value = Mock(side_effect=get_value)
		f.db.set_value = lambda dt, name, values, **kw: f.store[dt, name].update(values)
		f.db.exists = lambda dt, name: name == STOP if dt == "DocType" else get_value(dt, name)
		f.get_doc = Mock(wraps=f.get_doc)
		self.api = importlib.import_module("inkasakti_theme.delivery.settlement")
		self.receivables = importlib.import_module("inkasakti_theme.pos_payment.receivables")

	def verify(self, mode="Cash", amount=400000):
		return self.api.verify_settlement("S1", mode, amount, "Ani", "OK")

	def test_dp_qris_then_delivery_cash_or_transfer_zero_fee(self):
		for kind, name in (("Sales Order", "SO1"), ("Sales Invoice", "I1")):
			for mode, fee in (("Cash", 0), ("Transfer BCA", 0), ("QRIS", 4000)):
				with self.subTest(kind=kind, mode=mode):
					self.stop.update(reference_doctype=kind, reference_name=name, payment_entry=None,
						status_verifikasi_bayar="Menunggu Verifikasi")
					result = self.verify(mode, 450000 if mode == "Cash" else 400000)
					pe = self.f.store["Payment Entry", result["payment_entry"]]
					self.assertEqual(result["change"], 50000 if mode == "Cash" else 0)
					self.assertEqual((pe.docstatus, pe.custom_ep_opening_entry, pe.custom_kasir_bertugas), (1, "EPOE-1", "Ani"))
					self.assertEqual((pe.custom_ik_ekspedisi_stop, pe.custom_ik_bukti_transfer), ("S1", PROOF))
					self.assertEqual((pe.custom_ik_biaya, self.stop.biaya_metode, result["biaya"]), (fee, fee, fee))
					self.assertEqual((pe.paid_amount, pe.received_amount), (400000 + fee, 400000 + fee))
					self.assertEqual(pe.references, [dict(reference_doctype=kind, reference_name=name, allocated_amount=400000)])
					self.assertEqual([(d["account"], d["amount"]) for d in pe.deductions], [("Adm", -fee)] if fee else [])

	def test_verify_idempotency_self_check_and_cancel_revert(self):
		for user in ("driver", "helper"):
			self.f.session.user = user
			with self.assertRaises(frappe_stub.PermissionError):
				self.verify()
		self.f.roles = ["System Manager"]
		self.verify()
		self.assertEqual((self.stop.status_verifikasi_bayar, self.stop.diverifikasi_oleh), ("Terverifikasi", "helper"))
		with self.assertRaises(frappe_stub.ValidationError):
			self.verify()
		pe, = docs(self.f, "Payment Entry")
		locks = {c.args[0] for fn in (self.f.get_doc, self.f.db.get_value) for c in fn.call_args_list if c.kwargs.get("for_update")}
		self.assertTrue({TRIP, STOP, "Sales Order"} <= locks)
		self.api.on_payment_entry_cancel(D(name="other", custom_ik_ekspedisi_stop="S1"))
		self.assertEqual(self.stop.payment_entry, pe.name)
		for mode, status in (("Transfer", "Menunggu Verifikasi"), ("Cash", "Tunai di Sopir")):
			self.stop.update(metode_bayar_lapangan=mode, payment_entry=pe.name)
			self.api.on_payment_entry_cancel(pe)
			self.assertEqual(self.stop.status_verifikasi_bayar, status)
			self.assertFalse(self.stop.payment_entry or self.stop.diverifikasi_oleh or self.stop.diverifikasi_pada)
			self.assertIn(pe.name, self.stop.catatan_verifikasi)
			self.assertIn("OK", self.stop.catatan_verifikasi)

	def test_verify_checks_shift_role_balance_and_proof(self):
		self.stop.foto_bukti_bayar = None
		with self.assertRaisesRegex(frappe_stub.ValidationError, "Transfer BCA"):
			self.verify("Transfer BCA")
		for amount in (0, -1, float("nan"), 500000):
			with self.assertRaises(frappe_stub.ValidationError):
				self.verify("QRIS", amount)
		self.so.per_billed = 1
		with self.assertRaises(frappe_stub.ValidationError):
			self.verify()
		self.so.per_billed = 0
		self.f.roles = []
		with self.assertRaises(frappe_stub.PermissionError):
			self.verify()
		self.f.shift = None
		with self.assertRaises(frappe_stub.PermissionError):
			self.api.list_pending_settlements()
		self.f.roles = ["Kasir POS"]
		with self.assertRaisesRegex(frappe_stub.ValidationError, "shift"):
			self.verify()
		self.assertEqual(docs(self.f, "Payment Entry"), [])

	def test_reject_requires_reason_and_creates_no_payment_entry(self):
		self.f.shift = None
		self.stop.catatan_verifikasi = "bukti kedua /private/files/kedua.jpg"
		with self.assertRaises(frappe_stub.ValidationError):
			self.api.reject_settlement("S1", "   ")
		for user in ("driver", "helper"):
			self.f.session.user = user
			with self.assertRaises(frappe_stub.PermissionError):
				self.api.reject_settlement("S1", "tolak sendiri")
		self.f.session.user = "kasir"
		self.api.reject_settlement("S1", " belum masuk ")
		self.assertEqual(self.stop.status_verifikasi_bayar, "Ditolak")
		self.assertIn("bukti kedua /private/files/kedua.jpg", self.stop.catatan_verifikasi)
		self.assertIn("belum masuk", self.stop.catatan_verifikasi)
		with self.assertRaises(frappe_stub.ValidationError):
			self.verify()
		self.assertEqual(docs(self.f, "Payment Entry"), [])

	def test_verify_appends_to_existing_review_note(self):
		self.stop.catatan_verifikasi = "bukti konflik /private/files/konflik.jpg"
		self.verify()
		self.assertIn("bukti konflik /private/files/konflik.jpg", self.stop.catatan_verifikasi)
		self.assertIn("OK", self.stop.catatan_verifikasi)

	def test_verifier_tab_and_invoice_preview_exclude_old_fee(self):
		self.stop.update(reference_doctype="Sales Invoice", reference_name="I1", total_nota=1010000)
		self.f.store["Sales Taxes and Charges", "FEE"] = D(parent="I1", parenttype="Sales Invoice", **self.inv.taxes[0])
		self.assertTrue(self.receivables.list_receivables()["can_verify_delivery"])
		row, = self.api.list_pending_settlements()["rows"]
		self.assertEqual(row["total_belanja"], 1000000)
		self.f.roles = []
		self.assertFalse(self.receivables.list_receivables()["can_verify_delivery"])
		non_verifier = self.api.list_pending_settlements()
		self.assertFalse(non_verifier["can_verify"])
		self.assertEqual(non_verifier["rows"], [])
		self.assertEqual(non_verifier["total_count"], 0)

	def test_stop_with_link_cannot_be_verified_or_rejected_even_if_pending(self):
		self.stop.payment_entry = "EXISTING"
		with self.assertRaises(frappe_stub.ValidationError):
			self.verify()
		with self.assertRaises(frappe_stub.ValidationError):
			self.api.reject_settlement("S1", "Batal")
		self.assertEqual(docs(self.f, "Payment Entry"), [])

	def test_cancel_custom_order_blocked_when_in_active_or_delivered_ekspedisi(self):
		for status, delivered in (("Draft", "Menunggu"), ("Siap Berangkat", "Menunggu"),
			("Dalam Perjalanan", "Diantar"), ("Selesai", "Terkirim")):
			self.trip.status, self.stop.status_kirim = status, delivered
			with self.assertRaisesRegex(frappe_stub.ValidationError, "ekspedisi"):
				self.orders.cancel_custom_order("SO1", "Perusahaan", "Cash")
		self.assertEqual(self.f.log, [])

	def test_receivables_locks_regular_settle_when_delivery_pending(self):
		self.f.store[STOP, "S2"] = D(self.stop, name="S2", reference_doctype="Sales Invoice",
			reference_name="I1", status_verifikasi_bayar="Perlu Tinjau")
		for tab, key, status in (("custom", "can_pay_dp", "Menunggu Verifikasi"), ("invoice", "can_settle", "Perlu Tinjau")):
			data = self.receivables.list_receivables(tab=tab)
			self.assertEqual(data["summary"]["delivery_pending_count"], 2)
			self.assertFalse(data["rows"][0][key])
			self.assertEqual(data["rows"][0]["delivery_pending_status"], status)
		with self.assertRaisesRegex(frappe_stub.ValidationError, "verifikasi"):
			self.orders.pay_custom_dp("SO1", 400000, "Cash", "Ani")
		with self.assertRaisesRegex(frappe_stub.ValidationError, "verifikasi"):
			self.api.settle.settle("I1", [D(mode_of_payment="Cash", amount=400000)], 400000, "Ani")

	def test_list_filters_summary_paging_and_company(self):
		self.so.advance_paid = 650000
		self.f.store[TRIP, "E2"] = D(self.trip, name="E2", company="Other")
		self.f.store[STOP, "S2"] = D(self.stop, name="S2", parent="E2")
		self.f.store[STOP, "S3"] = D(self.stop, name="S3", metode_bayar_lapangan="Cash", status_verifikasi_bayar="Perlu Tinjau")
		self.f.store[STOP, "S4"] = D(self.stop, name="S4", status_verifikasi_bayar="Ditolak")
		data = self.api.list_pending_settlements(search="eka", limit_page_length=1)
		self.assertEqual(data["total_count"], 2)
		self.assertEqual(len(data["rows"]), 1)
		self.assertEqual(data["rows"][0]["sisa_tagihan"], 350000)
		self.assertEqual(data["summary"], dict(pending_count=2, cash_count=1, cash_total=400000,
			transfer_count=1, transfer_total=400000, review_count=1))
		self.assertIn("get_proof_image?stop_name=", data["rows"][0]["proof_image_url"])
		self.assertEqual(data["rows"][0]["plat_nomor"], "B1")
		self.assertEqual(self.api.list_pending_settlements(status="all")["total_count"], 3)
		self.assertEqual(self.api.list_pending_settlements(status="rejected")["rows"][0]["stop_name"], "S4")
		self.assertEqual(self.api.list_pending_settlements(status="verified")["total_count"], 0)

	def test_proof_role_and_safe_image(self):
		self.f.roles = []
		with self.assertRaises(frappe_stub.PermissionError):
			self.api.get_proof_image("S1")
		self.f.roles = ["Tim Pengiriman"]
		with self.assertRaises(frappe_stub.PermissionError):
			self.api.get_proof_image("S1")
		self.f.session.user = self.trip.driver_user
		with patch.dict(sys.modules, {"werkzeug.wrappers": D(Response=lambda data, mimetype: D(data=data, headers={}))}):
			response = self.api.get_proof_image("S1")
			self.assertEqual(response.data, self.photo.get_content())
			self.assertIn("no-store", response.headers["Cache-Control"])
			self.photo.get_content = lambda: b"<html>unsafe</html>"
			with self.assertRaises(frappe_stub.PermissionError):
				self.api.get_proof_image("S1")

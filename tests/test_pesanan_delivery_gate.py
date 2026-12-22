"""Pesanan yang hasil produksinya belum diterima penuh tidak dapat dikirim, baik lewat Sales Order maupun notanya."""

import importlib
import unittest

from tests.test_pesanan import Base as PesananBase, Ditolak

SI, SO = "Sales Invoice", "Sales Order"


class GerbangKirimTests(PesananBase):
	def setUp(self):
		super().setUp()
		self.delivery = importlib.import_module("inkasakti_theme.delivery.api")
		raw = self.f.raw
		raw("Has Role", "HR-kepala", parent="kepala@x", parenttype="User", role="Kepala Pengiriman")
		common = {"company": "PT. Inkasakti", "docstatus": 1, "customer": "Budi", "grand_total": 100000}
		order = {**common, "transaction_date": "2027-01-05", "status": "To Deliver and Bill", "custom_ik_jenis_pesanan": "Custom",
			"per_billed": 0, "advance_paid": 0, "custom_ik_siap_kirim": 0}
		for name, item in (("SO-A", "A-DIPAN"), ("SO-B", "B-DIPAN")):
			raw(SO, name, **order)
			raw("Sales Order Item", item, parent=name, parenttype=SO, qty=1.0, item_code="CUSTOM", item_group="Custom | Dipan",
				item_name="Dipan Box", custom_ik_spesifikasi='{"kategori": "Dipan"}')
			raw(SI, "INV-" + name, **common, posting_date="2027-01-06", is_pos=0, is_return=0, outstanding_amount=100000)
			raw(SI + " Item", "II-" + name, parent="INV-" + name, parenttype=SI, sales_order=name, qty=1.0, item_name="Dipan Box")

	def kirim(self, fn, *args, **kw):
		self.f.session.user = "kepala@x"
		return self.db.request(fn, *args, **kw)

	def antrean(self):
		rows = self.kirim(self.delivery.list_queue, include_unready_custom=1)
		return {key: [r["name"] for r in value if r["name"] != "SO-1"] for key, value in rows.items()}

	def tujuan(self, dt, name):
		return self.kirim(self.delivery._snapshot_stops, "PT. Inkasakti", [{"reference_doctype": dt, "reference_name": name}])

	def ditolak(self, pattern, fn, *args, **kw):
		before = self.db.committed
		with self.assertRaisesRegex(Ditolak, pattern):
			fn(*args, **kw)
		self.assertIs(self.db.committed, before)

	def kartu_a(self):
		return self.kartu(None, 1, "Unit", jenis="Custom", model=None, sales_order="SO-A", sales_order_item="A-DIPAN")

	def test_tanpa_kartu_alur_manual_tetap(self):
		self.assertEqual(self.antrean(), {"ready_invoices": ["INV-SO-A", "INV-SO-B"], "ready_custom": [], "unready_custom": ["SO-A", "SO-B"]})
		self.assertEqual(self.kirim(self.delivery.set_custom_ready, "SO-B")["siap_kirim"], 1)
		self.assertEqual(self.antrean()["ready_custom"], ["SO-B"])
		self.assertEqual(self.tujuan(SI, "INV-SO-A")[0]["reference_name"], "INV-SO-A")
		self.assertEqual(self.kirim(self.delivery.set_custom_ready, "SO-B", 0)["siap_kirim"], 0)

	def test_produksi_belum_diterima_menahan_pesanan_dan_nota_sampai_acc(self):
		pesanan = self.kartu_a()
		self.assertEqual(self.antrean(), {"ready_invoices": ["INV-SO-B"], "ready_custom": [], "unready_custom": ["SO-A", "SO-B"]})
		self.ditolak("belum diterima penuh", self.kirim, self.delivery.set_custom_ready, "SO-A")
		self.ditolak("belum siap", self.tujuan, SI, "INV-SO-A")
		self.assertEqual(self.kirim(self.delivery.set_custom_ready, "SO-A", 0)["siap_kirim"], 0)
		# Tanda lama atau perubahan langsung pada Sales Order tidak membuka gerbang.
		self.db.request(self.f.db.set_value, SO, "SO-A", "custom_ik_siap_kirim", 1)
		self.assertEqual(self.antrean()["ready_custom"], [])
		self.ditolak("belum siap", self.tujuan, SO, "SO-A")

		laporan = self.lapor(pesanan, self.tugaskan(pesanan, qty=1), 1)
		self.ditolak("belum siap", self.tujuan, SI, "INV-SO-A")
		self.terima(laporan)
		self.assertEqual(self.antrean(), {"ready_invoices": ["INV-SO-A", "INV-SO-B"], "ready_custom": ["SO-A"], "unready_custom": ["SO-B"]})
		for ref in ((SI, "INV-SO-A"), (SO, "SO-A")):
			self.assertEqual(len(self.tujuan(*ref)), 1)

	def test_jumlah_pesanan_dinaikkan_setelah_acc_menahan_nota(self):
		pesanan = self.kartu_a()
		self.terima(self.lapor(pesanan, self.tugaskan(pesanan, qty=1), 1))
		self.assertEqual(len(self.tujuan(SI, "INV-SO-A")), 1)
		self.db.request(self.db.set_value, SO + " Item", "A-DIPAN", "qty", 2.0)
		self.assertEqual(self.antrean()["ready_custom"], [])
		self.ditolak("belum siap", self.tujuan, SI, "INV-SO-A")

	def test_penerimaan_dibatalkan_saat_menunggu_kunci_menahan_nota(self):
		pesanan = self.kartu_a()
		card = self.terima(self.lapor(pesanan, self.tugaskan(pesanan, qty=1), 1))

		def batal():
			self.f.session.user = "likfaida@x"
			self.api.cancel_receipt(card["penerimaan"][0]["name"], "Rusak", "batal-bersamaan")

		self.db.race(SI, batal)
		with self.assertRaisesRegex(Ditolak, "belum siap"):
			self.tujuan(SI, "INV-SO-A")

	def test_urutan_kunci_sales_order_lalu_kartu(self):
		self.kartu_a()
		self.db.locks.clear()
		with self.assertRaises(Ditolak):
			self.tujuan(SI, "INV-SO-A")
		self.assertLess(self.db.locks.index(SO), self.db.locks.index("Inkasakti Pesanan Produksi"))


if __name__ == "__main__":
	unittest.main()

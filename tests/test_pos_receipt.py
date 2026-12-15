"""Struk POS (inkasakti_theme/pos_receipt.py): isi, escape, sakelar setelan, dan hak simpan."""

import json
import sys
import unittest

from tests import frappe_stub
from tests.helpers import APP, load_app_module, load_hooks

D = frappe_stub._dict


def load(**kwargs):
	frappe = frappe_stub.install(**kwargs)
	frappe.has_permission = lambda *a, **k: True
	sys.modules.pop("inkasakti_theme.pos_receipt", None)
	return frappe, load_app_module("pos_receipt")


def invoice(**changes):
	return D({
		"docstatus": 1, "name": "INV-1", "company": "PT. Contoh", "currency": "IDR", "posting_date": "2026-12-15",
		"posting_time": "9:18:27.123", "customer_name": "Budi <b>", "total": 15301750, "discount_amount": 765087.5,
		"additional_discount_percentage": 5, "coupon_code": "Telemarketing", "grand_total": 14536662.5,
		"outstanding_amount": 7268162.5, "due_date": "2027-01-15", "contact_mobile": "0800", "shipping_address": "Jalan A<br>\nJayapura<br>\n",
		"items": [
			D(item_name="Dipan", qty=1, uom="Pcs", price_list_rate=2714000, rate=2632580, amount=2632580),
			D(item_name="Bantal", qty=4, uom="Pcs", price_list_rate=0, rate=100, amount=400),
		],
		"payments": [D(mode_of_payment="Transfer BRI", amount=7268500), D(mode_of_payment="Cash", amount=0)],
		"taxes": [], **changes,
	})


class ReceiptTests(unittest.TestCase):
	def setUp(self):
		self.frappe, self.r = load()

	def html(self, doc=None, **settings):
		return self.r.render(doc or invoice(), {**self.r.DEFAULTS, **settings}, {"company_logo": "/files/l.png", "tax_id": "123"}, "Ani")

	def test_credit_sale_matches_the_sample_receipt(self):
		html = self.html()
		for text in (
			"2026-12-15 09:18:27", "1. Dipan", "1 x Rp 2.714.000", "Diskon (3%) &nbsp;Rp 2.632.580", "Total QTY : 5",
			"Rp 15.301.750", "Diskon: Telemarketing (5%)", "Rp 765.087,5", "Rp 14.536.662,5", "Rp 846.507,5",
			"Tipe: kredit", "Jatuh Tempo: 2027-01-15", "STATUS: BELUM LUNAS", "SISA KREDIT: Rp 7.268.162,5",
			"Riwayat Pembayaran :", "Transfer BRI", "Rp 7.268.500", "Jalan A, Jayapura", "Kasir: Ani", "NPWP: 123", "Terima kasih",
		):
			self.assertIn(text, html)
		self.assertNotIn(">Cash<", html)  # baris bayar nol

	def test_document_text_is_escaped(self):
		html = self.html(struk_footer="<script>x</script>")
		self.assertNotIn("Budi <b>", html)
		self.assertNotIn("<script>", html)

	def test_pos_note_is_centered_before_the_footer_and_escaped(self):
		html = self.html(invoice(remarks="Kirim sore\n<jaga baik-baik>"))
		note = '<div class="c catatan catatan-tebal"><b>Catatan</b><br>Kirim sore<br>&lt;jaga baik-baik&gt;</div>'
		self.assertIn(note, html)
		self.assertLess(html.index("STATUS:"), html.index(note))
		self.assertLess(html.index(note), html.index("Terima kasih"))

	def test_pos_note_can_be_printed_without_bold(self):
		html = self.html(invoice(remarks="Kirim sore"), struk_catatan_tebal=0)
		self.assertIn('<div class="c catatan"><b>Catatan</b><br>Kirim sore</div>', html)

	def test_empty_pos_note_prints_a_dash(self):
		for value in (None, "", "  \n "):
			self.assertIn('<div class="c catatan catatan-tebal"><b>Catatan</b><br>-</div>', self.html(invoice(remarks=value)))

	def test_paid_return_cancelled_draft(self):
		self.assertIn("STATUS: LUNAS", self.html(invoice(outstanding_amount=0)))
		self.assertNotIn("Jatuh Tempo", self.html(invoice(outstanding_amount=0)))
		self.assertIn("STATUS: RETUR", self.html(invoice(is_return=1, outstanding_amount=0)))
		self.assertIn("STATUS: DIBATALKAN", self.html(invoice(docstatus=2)))
		self.assertIn("STATUS: DRAF", self.html(invoice(docstatus=0)))

	def test_switches_hide_their_part(self):
		for key, text in {
			"struk_logo": "<img", "struk_no_struk": "INV-1", "struk_kasir": "Kasir:", "struk_alamat": "Jalan A",
			"struk_no_urut": "1. Dipan", "struk_total_qty": "Total QTY", "struk_tanda_tangan": "ttd\"",
		}.items():
			self.assertIn(text, self.html(), key)
			self.assertNotIn(text, self.html(**{key: 0}), key)
		self.assertIn("4 Pcs x Rp 100", self.html(struk_satuan=1))

	def test_taxes(self):
		doc = invoice(taxes=[
			D(description="PPN", rate=11, tax_amount=10, included_in_print_rate=1),
			D(description="Biaya layanan QRIS 1%", rate=0, tax_amount=410),
		])
		self.assertIn("Harga Sudah Termasuk PPN 11%", self.html(doc))
		self.assertIn("Harga Sudah Termasuk PPN<", self.html(doc, struk_persen_pajak=0))
		self.assertIn("Rp 410", self.html(doc))

	def test_clean_settings(self):
		self.assertEqual(
			self.r.clean_settings({"struk_logo": 1, "struk_kasir": "0", "struk_lebar_logo": 900, "struk_header": None, "akun_biaya": "x"}),
			{"struk_logo": 1, "struk_kasir": 0, "struk_lebar_logo": 60, "struk_header": ""},
		)

	def test_save_needs_write_permission(self):
		doc = D()

		def deny(ptype):
			raise frappe_stub.PermissionError

		doc.check_permission = deny
		self.frappe.docs[(self.r.DOCTYPE, self.r.DOCTYPE)] = doc
		with self.assertRaises(frappe_stub.PermissionError):
			self.r.save_receipt_settings({"struk_logo": 0})
		self.assertNotIn("struk_logo", doc)

	def test_guest_cannot_read_settings(self):
		_, r = load(user="Guest")
		with self.assertRaises(frappe_stub.PermissionError):
			r.get_receipt_settings()

	def test_seed_fills_only_missing_values(self):
		done = {}
		self.frappe.db.get_singles_dict = lambda dt: {"struk_logo": "0"}
		self.frappe.db.set_single_value = lambda dt, key, value: done.update({key: value})
		self.r.seed_settings()
		self.assertNotIn("struk_logo", done)
		self.assertEqual(done["struk_lebar_logo"], 28)

	def test_settings_fields_and_print_format_are_wired(self):
		folder = APP / "inkasakti_theme"
		fields = {f["fieldname"]: f for f in json.loads((folder / "doctype/inkasakti_pos_settings/inkasakti_pos_settings.json").read_text("utf-8"))["fields"]}
		for key, default in self.r.CHECKS.items():
			self.assertEqual(fields[key]["default"], str(default), key)
		self.assertLessEqual(set(self.r.DEFAULTS), set(fields))
		fmt = json.loads((folder / "print_format/struk_pos_inkasakti/struk_pos_inkasakti.json").read_text("utf-8"))
		self.assertIn("ik_struk(doc)", fmt["html"])
		self.assertIn("inkasakti_theme.pos_receipt.ik_struk", load_hooks().jinja["methods"])


if __name__ == "__main__":
	unittest.main()

"""Unit tests untuk inkasakti_theme.pesanan.sources (sumber ERPNext untuk Pesanan)."""

import datetime as dt
import importlib
import json
import sys
import unittest
from unittest.mock import patch

from tests import frappe_stub

D = frappe_stub._dict
COMPANY = "PT. Inkasakti"
KARTU = "Inkasakti Pesanan Produksi"
TRIP = "Inkasakti Ekspedisi"
STOP = TRIP + " Stop"


def _match_cond(val, cond):
	if isinstance(cond, (list, tuple)):
		op, target = cond[0], cond[1]
		if op == "in":
			return val in target
		if op == "not in":
			return val not in target
		if op == "!=":
			return val != target
		if op == ">=":
			return val is not None and str(val) >= str(target)
		if op == "like":
			return target.strip("%").casefold() in str(val or "").casefold()
		raise AssertionError(f"Unsupported filter op: {op}")
	return val == cond


def _match(row, filters):
	for key, cond in (filters or {}).items():
		val = row.get(key, 0 if key == "disabled" else None)
		if not _match_cond(val, cond):
			return False
	return True


def _sort(rows, order_by):
	if not order_by:
		return rows
	out = list(rows)
	for part in reversed([p.strip().split() for p in order_by.split(",") if p.strip()]):
		key = part[0]
		desc = len(part) > 1 and part[-1].lower() == "desc"
		out.sort(key=lambda r, k=key: (r.get(k) is None, str(r.get(k) or "")), reverse=desc)
	return out


class PesananSourcesTests(unittest.TestCase):
	def setUp(self):
		self.f = frappe_stub.install(user="manajer@x", roles=["Manajer Pesanan"])
		self.rows = self.f.db.rows
		self.pesanan_settings = D(penerima_hasil="manajer@x")
		self.custom_settings = D(
			gudang_bahan="Gudang Bahan - IKS",
			tingkat_bahan=[
				D(bahan="KAIN-RIVOLI", grup="Kain", price_list_sofa="PL-S", price_list_dipan="PL-D"),
				D(bahan="KULIT-OSCAR", grup="Kulit", price_list_sofa="PL-S", price_list_dipan="PL-D"),
			],
		)

		def get_cached_doc(dt_name, name=None):
			if dt_name == "Inkasakti Pesanan Settings":
				return self.pesanan_settings
			if dt_name == "Inkasakti Custom Settings":
				return self.custom_settings
			raise self.f.DoesNotExistError(dt_name)

		def get_all(dt_name, filters=None, fields=None, pluck=None, order_by=None, limit=None, parent_doctype=None, **kw):
			if dt_name in ("Sales Order Item", "Payment Entry Reference", "Sales Invoice Item", STOP, "Item Variant Attribute"):
				self.assertTrue(parent_doctype, f"Child table {dt_name} requires parent_doctype")
			found = [r for r in self.rows.get(dt_name, []) if _match(r, filters)]
			found = _sort(found, order_by)
			if limit:
				found = found[:limit]
			if pluck:
				return [r.get(pluck) for r in found]
			if fields:
				return [D({k: r.get(k) for k in fields}) for r in found]
			return [D(r) for r in found]

		def get_value(dt_name, filters=None, fieldname="name", as_dict=False, **kw):
			cond = filters if isinstance(filters, dict) else {"name": filters}
			found = get_all(dt_name, filters=cond, limit=1)
			if not found:
				return None
			row = found[0]
			if isinstance(fieldname, str):
				return row.get(fieldname)
			return D({k: row.get(k) for k in fieldname})

		self.f.get_cached_doc = get_cached_doc
		self.f.get_all = get_all
		self.f.db.get_all = get_all
		self.f.db.get_value = get_value

		erpnext_patch = patch.dict(sys.modules, {"erpnext": D(get_default_company=lambda: COMPANY)})
		erpnext_patch.start()
		self.addCleanup(erpnext_patch.stop)

		for name in [m for m in sys.modules if m.startswith(("inkasakti_theme.pesanan", "inkasakti_theme.custom_order", "inkasakti_theme.delivery", "inkasakti_theme.pos_payment"))]:
			del sys.modules[name]
		self.sources = importlib.import_module("inkasakti_theme.pesanan.sources")

		self._seed_base()

	def _seed_base(self):
		self.rows["Item"] = [
			D(item_code="CS-SOFA-RETRO", item_name="Sofa Retro", item_group="Custom | Sofa", stock_uom="Set", disabled=0),
			D(item_code="CS-DIPAN-BOX-160", item_name="Dipan Box 160", item_group="Custom | Dipan", stock_uom="Unit", variant_of="CS-DIPAN-BOX", disabled=0),
			D(item_code="CS-DIPAN-BOX", item_name="Dipan Box", item_group="Custom | Dipan", stock_uom="Unit", disabled=0),
			D(item_code="CS-AKS-BANTAL", item_name="Bantal Sofa", item_group="Custom | Sofa Aksesori", stock_uom="Buah", disabled=0),
			D(item_code="CS-DIPAN-SB", item_name="Dipan Springbed", item_group="Custom | Dipan Springbed", stock_uom="Unit", disabled=0),
			D(item_code="CS-KASUR-160", item_name="Kasur Super 160", item_group="Custom | Kasur", stock_uom="Unit", disabled=0),
			D(item_code="RS-SOFA-MIN", item_name="Sofa Minimalis Ready", item_group="Sofa", stock_uom="Set", disabled=0),
			D(item_code="RS-DIPAN-STD", item_name="Dipan Standar Ready", item_group="Dipan", stock_uom="Unit", disabled=0),
			D(item_code="RS-SOFA-OFF", item_name="Sofa Nonaktif", item_group="Sofa", stock_uom="Set", disabled=1),
			D(item_code="PROD-SOFA-FAKE", item_name="Sofa Nama Saja", item_group="Products", stock_uom="Unit", disabled=0),
			D(item_code="KAIN-RIVOLI", item_name="Kain Rivoli", item_group="Kain & Kulit", has_variants=1, stock_uom="Meter", disabled=0),
			D(item_code="KAIN-RIVOLI-ABU", item_name="Rivoli Abu", item_group="Kain & Kulit", variant_of="KAIN-RIVOLI", stock_uom="Meter", disabled=0),
			D(item_code="KAIN-RIVOLI-BIRU", item_name="Rivoli Biru", item_group="Kain & Kulit", variant_of="KAIN-RIVOLI", stock_uom="Meter", disabled=0),
			D(item_code="KULIT-OSCAR", item_name="Kulit Oscar Hitam", item_group="Kain & Kulit", has_variants=0, stock_uom="Meter", disabled=0),
		]
		self.rows["Item Variant Attribute"] = [
			D(parent="KAIN-RIVOLI-ABU", attribute="Colour", attribute_value="Grey"),
			D(parent="KAIN-RIVOLI-ABU", attribute="Varian Kain", attribute_value="Abu Tua"),
			D(parent="KAIN-RIVOLI-BIRU", attribute="Colour", attribute_value="Biru Laut"),
		]
		self.rows["Bin"] = [
			D(item_code="KAIN-RIVOLI-ABU", warehouse="Gudang Bahan - IKS", actual_qty=24.5),
			D(item_code="KAIN-RIVOLI-ABU", warehouse="Gudang Toko - IKS", actual_qty=3.0),
			D(item_code="KAIN-RIVOLI-BIRU", warehouse="Gudang Bahan - IKS", actual_qty=0),
			D(item_code="KULIT-OSCAR", warehouse="Gudang Bahan - IKS", actual_qty=12.0),
			D(item_code="CS-SOFA-RETRO", warehouse="Gudang Jadi - IKS", actual_qty=2),
			D(item_code="CS-SOFA-RETRO", warehouse="Showroom - IKS", actual_qty=1),
			D(item_code="RS-SOFA-MIN", warehouse="Gudang Jadi - IKS", actual_qty=4),
			D(item_code="RS-DIPAN-STD", warehouse="Showroom - IKS", actual_qty=3),
		]
		self.rows["Sales Order"] = [
			D(
				name="SO-001", company=COMPANY, docstatus=1, status="To Deliver and Bill",
				custom_ik_jenis_pesanan="Custom", custom_ik_perjanjian_tertulis=1, custom_ik_siap_kirim=0,
				customer="CUST-1", customer_name="Budi Santoso",
				transaction_date="2027-01-10", delivery_date=dt.date(2027, 1, 25),
				rounded_total=10000000, grand_total=10000000, advance_paid=3000000, per_billed=0,
			),
		]
		self.rows["Sales Order Item"] = [
			D(
				name="SOI-SOFA-1", parent="SO-001", parenttype="Sales Order", idx=1,
				item_code="CS-SOFA-RETRO", item_name="Sofa Retro", item_group="Custom | Sofa",
				qty=1, delivery_date=dt.date(2027, 1, 20),
				custom_ik_kain="KAIN-RIVOLI-ABU", custom_ik_warna="Abu Tua",
				custom_ik_ukuran="", custom_ik_konfigurasi="3-2-1",
				custom_ik_tambahan="Bantal 2", custom_ik_catatan_produksi="Kaki kayu jati",
				custom_ik_spesifikasi=json.dumps({"kategori": "Sofa", "warna": "Abu Tua"}),
			),
			D(
				name="SOI-DIPAN-1", parent="SO-001", parenttype="Sales Order", idx=2,
				item_code="CS-DIPAN-BOX-160", item_name="Dipan Box 160", item_group="Custom | Dipan",
				qty=2, delivery_date=None,
				custom_ik_kain="KULIT-OSCAR", custom_ik_warna="",
				custom_ik_ukuran="", custom_ik_konfigurasi="",
				custom_ik_tambahan="", custom_ik_catatan_produksi="",
				custom_ik_spesifikasi=json.dumps({"lebar": 160, "laci": 2, "kolam": True, "warna": "Hitam"}),
			),
			D(
				name="SOI-KASUR-1", parent="SO-001", parenttype="Sales Order", idx=3,
				item_code="CS-KASUR-160", item_name="Kasur Super 160", item_group="Custom | Kasur",
				qty=1, delivery_date=dt.date(2027, 1, 25),
				custom_ik_spesifikasi=json.dumps({"kategori": "Kasur"}),
			),
		]
		self.rows["Payment Entry Reference"] = [
			D(parent="PE-001", reference_doctype="Sales Order", reference_name="SO-001", allocated_amount=3000000, docstatus=1),
		]
		self.rows["Sales Invoice"] = []
		self.rows["Sales Invoice Item"] = []
		self.rows[KARTU] = []
		self.rows[TRIP] = []
		self.rows[STOP] = []

	# --- 1. production_line ---

	def test_production_line_valid_sofa_and_dipan(self):
		sofa = self.sources.production_line("SO-001", "SOI-SOFA-1")
		self.assertEqual(set(sofa.keys()), {
			"item_code", "model", "category", "fabric", "color", "specification",
			"qty", "due_date", "customer", "sales_order", "sales_order_item",
		})
		self.assertEqual(sofa["category"], "Sofa")
		self.assertEqual(sofa["model"], "Sofa Retro")
		self.assertEqual(sofa["fabric"], "Rivoli Abu")
		self.assertEqual(sofa["color"], "Abu Tua")
		self.assertEqual(sofa["specification"], "3-2-1 · Bantal 2 · Kaki kayu jati")
		self.assertEqual(sofa["qty"], 1.0)
		self.assertEqual(sofa["due_date"], dt.date(2027, 1, 20))
		self.assertEqual(sofa["customer"], "CUST-1")

		dipan = self.sources.production_line("SO-001", "SOI-DIPAN-1")
		self.assertEqual(dipan["category"], "Dipan")
		self.assertEqual(dipan["fabric"], "Kulit Oscar Hitam")
		self.assertEqual(dipan["color"], "Hitam")
		self.assertEqual(dipan["due_date"], dt.date(2027, 1, 25))
		self.assertIn("Lebar 160 cm", dipan["specification"])
		self.assertIn("Laci × 2", dipan["specification"])
		self.assertIn("Kolam", dipan["specification"])

		# Fallback item_group from Item master when Sales Order Item.item_group is blank
		self.rows["Sales Order Item"][1].item_group = None
		self.assertEqual(self.sources.production_line("SO-001", "SOI-DIPAN-1")["category"], "Dipan")

	def test_production_line_wrong_company_raises_permission_error(self):
		self.rows["Sales Order"].append(D(
			name="SO-OTHER", company="PT. Lain", docstatus=1, status="To Deliver and Bill",
			custom_ik_jenis_pesanan="Custom", customer="CUST-2",
		))
		with self.assertRaises(self.f.PermissionError):
			self.sources.production_line("SO-OTHER", "SOI-X")

	def test_production_line_rejects_invalid_so_states_and_inputs(self):
		for bad_so, bad_item in (("", "SOI-SOFA-1"), ("SO-001", ""), ("   ", "SOI-SOFA-1"), (None, "SOI-SOFA-1"), ("MISSING", "SOI-SOFA-1")):
			with self.subTest(bad_so=bad_so, bad_item=bad_item), self.assertRaises(self.f.ValidationError):
				self.sources.production_line(bad_so, bad_item)

		self.rows["Sales Order"].extend([
			D(name="SO-DRAFT", company=COMPANY, docstatus=0, status="Draft", custom_ik_jenis_pesanan="Custom"),
			D(name="SO-CANCEL", company=COMPANY, docstatus=2, status="Cancelled", custom_ik_jenis_pesanan="Custom"),
			D(name="SO-CLOSED", company=COMPANY, docstatus=1, status="Closed", custom_ik_jenis_pesanan="Custom"),
			D(name="SO-READY", company=COMPANY, docstatus=1, status="To Deliver and Bill", custom_ik_jenis_pesanan="Ready Stock"),
		])
		for so_name in ("SO-DRAFT", "SO-CANCEL", "SO-CLOSED", "SO-READY"):
			with self.subTest(so=so_name), self.assertRaises(self.f.ValidationError):
				self.sources.production_line(so_name, "SOI-SOFA-1")

	def test_production_line_rejects_wrong_item_and_non_sofa_dipan(self):
		with self.assertRaises(self.f.ValidationError):
			self.sources.production_line("SO-001", "SOI-TIDAK-ADA")
		# Kasur rejected
		with self.assertRaisesRegex(self.f.ValidationError, "Sofa atau Dipan"):
			self.sources.production_line("SO-001", "SOI-KASUR-1")
		# Tambahan rejected even though item_group is Custom | Sofa Aksesori
		self.rows["Sales Order Item"].append(D(
			name="SOI-TAMBAH", parent="SO-001", parenttype="Sales Order", idx=4,
			item_code="CS-AKS-BANTAL", item_name="Bantal Sofa", item_group="Custom | Sofa Aksesori",
			qty=1, custom_ik_spesifikasi=json.dumps({"kategori": "Tambahan"}),
		))
		with self.assertRaisesRegex(self.f.ValidationError, "Sofa atau Dipan"):
			self.sources.production_line("SO-001", "SOI-TAMBAH")
		# Non-custom item group with "Sofa" in name must still be rejected strictly
		self.rows["Sales Order Item"].append(D(
			name="SOI-FAKE", parent="SO-001", parenttype="Sales Order", idx=5,
			item_code="PROD-SOFA-FAKE", item_name="Sofa Nama Saja", item_group="Products",
			qty=1, custom_ik_spesifikasi="",
		))
		with self.assertRaisesRegex(self.f.ValidationError, "Sofa atau Dipan"):
			self.sources.production_line("SO-001", "SOI-FAKE")

	# --- 2. order_finance_map & 3. custom_lines ---

	def test_custom_lines_auth_rejection(self):
		for user, roles in (("Guest", []), ("tukang@x", ["Tukang Borongan"]), ("emp@x", ["Employee"])):
			self.f.session.user = user
			self.f.roles = roles
			for fn in (self.sources.custom_lines, self.sources.materials, self.sources.ready_stock_models):
				with self.subTest(user=user, fn=fn.__name__), self.assertRaises(self.f.PermissionError):
					fn()

	def test_custom_lines_filters_linked_start_date_and_search(self):
		self.pesanan_settings.tanggal_mulai_antrean = "2027-01-05"
		self.rows["Sales Order"].append(D(
			name="SO-OLD", company=COMPANY, docstatus=1, status="To Deliver and Bill",
			custom_ik_jenis_pesanan="Custom", customer="CUST-OLD", customer_name="Lama",
			transaction_date="2027-01-01", delivery_date=dt.date(2027, 1, 12),
			rounded_total=5000000, grand_total=5000000, advance_paid=1000000, per_billed=0,
		))
		self.rows["Sales Order Item"].append(D(
			name="SOI-OLD", parent="SO-OLD", parenttype="Sales Order", idx=1,
			item_code="CS-SOFA-RETRO", item_name="Sofa Lama", item_group="Custom | Sofa",
			qty=1, custom_ik_spesifikasi=json.dumps({"kategori": "Sofa"}),
		))
		# Active card on SOI-SOFA-1 + cancelled card on SOI-DIPAN-1
		self.rows[KARTU] = [
			D(name="PSN-001", company=COMPANY, status="Dikerjakan", sales_order_item="SOI-SOFA-1"),
			D(name="PSN-002", company=COMPANY, status="Dibatalkan", sales_order_item="SOI-DIPAN-1"),
		]

		unlinked = self.sources.custom_lines()
		self.assertEqual([r["sales_order_item"] for r in unlinked], ["SOI-DIPAN-1"])
		self.assertFalse(unlinked[0]["has_card"])
		self.assertIsNone(unlinked[0]["card_name"])
		self.assertEqual(unlinked[0]["customer_name"], "Budi Santoso")
		self.assertEqual(unlinked[0]["perjanjian_tertulis"], 1)
		self.assertEqual(unlinked[0]["fabric_item_code"], "KULIT-OSCAR")
		self.assertEqual(unlinked[0]["fabric_stock"], {"actual_qty": 12.0, "stock_uom": "Meter", "warehouse": "Gudang Bahan - IKS"})

		all_rows = self.sources.custom_lines(include_linked=1)
		self.assertEqual([r["sales_order_item"] for r in all_rows], ["SOI-SOFA-1", "SOI-DIPAN-1"])
		self.assertTrue(all_rows[0]["has_card"])
		self.assertEqual(all_rows[0]["card_name"], "PSN-001")
		self.assertEqual(all_rows[0]["fabric_stock"]["actual_qty"], 24.5)

		# Search across model, color, customer_name, specification
		self.assertEqual([r["sales_order_item"] for r in self.sources.custom_lines(search="kayu jati", include_linked=1)], ["SOI-SOFA-1"])
		self.assertEqual([r["sales_order_item"] for r in self.sources.custom_lines(search="budi", include_linked=1)], ["SOI-SOFA-1", "SOI-DIPAN-1"])
		self.assertEqual(self.sources.custom_lines(search="tidak-ada", include_linked=1), [])

	def test_live_balance_after_followup_dp_and_partial_invoice_payment(self):
		# Initial: total 10M, DP 3M -> balance 7M
		fin = self.sources.order_finance_map(["SO-001", "SO-001"])["SO-001"]
		self.assertEqual((fin["total"], fin["dp_paid"], fin["customer_balance"], fin["status_bayar"]), (10000000, 3000000, 7000000, "DP"))
		self.assertEqual(fin["dp_entries"], [{"name": "PE-001", "amount": 3000000.0}])

		# Follow-up DP of 2M on SO -> total DP 5M, balance 5M
		self.rows["Sales Order"][0].advance_paid = 5000000
		self.rows["Payment Entry Reference"].append(
			D(parent="PE-002", reference_doctype="Sales Order", reference_name="SO-001", allocated_amount=2000000, docstatus=1)
		)
		row = self.sources.custom_lines()[0]
		self.assertEqual(row["dp_paid"], 5000000)
		self.assertEqual(row["customer_balance"], 5000000)
		self.assertEqual(len(row["dp_entries"]), 2)

		# Partial SI of 6M (per_billed=60) pulling 5M DP + 1M cash -> SI outstanding = 0; unbilled SO remainder = 4M -> balance = 4M
		self.rows["Sales Order"][0].per_billed = 60
		self.rows["Sales Invoice"] = [
			D(name="SINV-1", company=COMPANY, docstatus=1, is_return=0, rounded_total=6000000, grand_total=6000000, outstanding_amount=0),
			D(name="SINV-RET", company=COMPANY, docstatus=1, is_return=1, rounded_total=-6000000, grand_total=-6000000, outstanding_amount=-6000000),
		]
		self.rows["Sales Invoice Item"] = [
			D(parent="SINV-1", sales_order="SO-001", docstatus=1),
			D(parent="SINV-RET", sales_order="SO-001", docstatus=1),
		]
		fin_partial = self.sources.order_finance_map(["SO-001"])["SO-001"]
		self.assertEqual(fin_partial["customer_balance"], 4000000)
		self.assertEqual(fin_partial["linked_invoices"], ["SINV-1"])
		self.assertEqual(fin_partial["status_bayar"], "DP")

		# Full SI of 10M (per_billed=100) with partial payment leaving 2.5M outstanding -> balance = 2.5M
		self.rows["Sales Order"][0].per_billed = 100
		self.rows["Sales Invoice"][0].update(rounded_total=10000000, grand_total=10000000, outstanding_amount=2500000)
		row_si = self.sources.custom_lines()[0]
		self.assertEqual(row_si["customer_balance"], 2500000)
		self.assertEqual(row_si["status_bayar"], "DP")

		# Full payment on SI -> balance 0, Lunas
		self.rows["Sales Invoice"][0].outstanding_amount = 0
		fin_paid = self.sources.order_finance_map(["SO-001"])["SO-001"]
		self.assertEqual((fin_paid["customer_balance"], fin_paid["status_bayar"]), (0.0, "Lunas"))

		# Unpaid SO (Belum Lunas) & partial SI where DP not yet allocated (no double count)
		self.rows["Sales Order"].extend([
			D(
				name="SO-UNPAID", company=COMPANY, docstatus=1, status="To Deliver and Bill",
				custom_ik_jenis_pesanan="Custom", customer="CUST-2",
				rounded_total=4000000, grand_total=4000000, advance_paid=0, per_billed=0,
			),
			D(
				name="SO-PART-UNALLOC", company=COMPANY, docstatus=1, status="To Deliver and Bill",
				custom_ik_jenis_pesanan="Custom", customer="CUST-3",
				rounded_total=10000000, grand_total=10000000, advance_paid=3000000, per_billed=60,
			),
		])
		self.rows["Sales Invoice"].append(
			D(name="SINV-UNALLOC", company=COMPANY, docstatus=1, is_return=0, rounded_total=6000000, grand_total=6000000, outstanding_amount=6000000)
		)
		self.rows["Sales Invoice Item"].append(D(parent="SINV-UNALLOC", sales_order="SO-PART-UNALLOC", docstatus=1))
		fin_extra = self.sources.order_finance_map(["SO-UNPAID", "SO-PART-UNALLOC"])
		self.assertEqual((fin_extra["SO-UNPAID"]["customer_balance"], fin_extra["SO-UNPAID"]["status_bayar"]), (4000000.0, "Belum Lunas"))
		self.assertEqual(fin_extra["SO-PART-UNALLOC"]["customer_balance"], 7000000.0)

	def test_order_finance_map_delivery_trip_priority_and_url(self):
		# No trip yet
		fin0 = self.sources.order_finance_map(["SO-001"])["SO-001"]
		self.assertEqual((fin0["delivery_status"], fin0["delivery_url"]), ("Belum Dijadwalkan", "/delivery"))
		self.rows["Sales Order"][0].custom_ik_siap_kirim = 1
		fin_ready = self.sources.order_finance_map(["SO-001"])["SO-001"]
		self.assertEqual((fin_ready["delivery_status"], fin_ready["delivery_url"]), ("Siap Kirim", "/delivery"))

		# Linked SI has an active trip, SO has an older failed trip -> prefers active trip
		self.rows["Sales Invoice"] = [
			D(name="SINV-10", company=COMPANY, docstatus=1, is_return=0, rounded_total=10000000, grand_total=10000000, outstanding_amount=7000000),
		]
		self.rows["Sales Invoice Item"] = [D(parent="SINV-10", sales_order="SO-001", docstatus=1)]
		self.rows[TRIP] = [
			D(name="TRP-001", status="Selesai", tanggal="2027-01-15"),
			D(name="TRP-002", status="Dalam Perjalanan", tanggal="2027-01-16"),
		]
		self.rows[STOP] = [
			D(parent="TRP-001", parenttype=TRIP, reference_doctype="Sales Order", reference_name="SO-001", status_kirim="Gagal Kirim"),
			D(parent="TRP-002", parenttype=TRIP, reference_doctype="Sales Invoice", reference_name="SINV-10", status_kirim="Diantar"),
		]
		fin_active = self.sources.order_finance_map(["SO-001"])["SO-001"]
		self.assertEqual(fin_active["delivery_status"], "Dalam Perjalanan")
		self.assertEqual(fin_active["delivery_url"], "/delivery/trip/TRP-002")

		# When TRP-002 finishes as Terkirim and a later TRP-003 is Dibatalkan -> prefers Terkirim
		self.rows[TRIP][1].status = "Selesai"
		self.rows[STOP][1].status_kirim = "Terkirim"
		self.rows[TRIP].append(D(name="TRP-003", status="Dibatalkan", tanggal="2027-01-17"))
		self.rows[STOP].append(D(parent="TRP-003", parenttype=TRIP, reference_doctype="Sales Order", reference_name="SO-001", status_kirim="Menunggu"))
		fin_done = self.sources.order_finance_map(["SO-001"])["SO-001"]
		self.assertEqual(fin_done["delivery_status"], "Terkirim")
		self.assertEqual(fin_done["delivery_url"], "/delivery/trip/TRP-002")

		self.assertEqual(self.sources.order_finance_map([]), {})

	# --- 4. materials ---

	def test_materials_variants_warehouse_stock_and_search(self):
		rows = self.sources.materials()
		by_code = {r["item_code"]: r for r in rows}
		self.assertEqual(set(by_code), {"KAIN-RIVOLI-ABU", "KAIN-RIVOLI-BIRU", "KULIT-OSCAR"})
		abu = by_code["KAIN-RIVOLI-ABU"]
		self.assertEqual(abu["color"], "Abu Tua")  # Varian Kain beats Colour
		self.assertEqual(abu["warehouse"], "Gudang Bahan - IKS")
		self.assertEqual(abu["actual_qty"], 24.5)
		self.assertEqual(abu["stock_uom"], "Meter")
		self.assertEqual(abu["by_warehouse"], {"Gudang Bahan - IKS": 24.5, "Gudang Toko - IKS": 3.0})
		self.assertEqual(by_code["KAIN-RIVOLI-BIRU"]["color"], "Biru Laut")
		self.assertEqual(by_code["KULIT-OSCAR"]["actual_qty"], 12.0)

		# Pesanan Settings gudang_bahan overrides Custom Settings; blank sums all warehouses
		self.pesanan_settings.gudang_bahan = "Gudang Toko - IKS"
		toko_abu = next(r for r in self.sources.materials("abu") if r["item_code"] == "KAIN-RIVOLI-ABU")
		self.assertEqual((toko_abu["warehouse"], toko_abu["actual_qty"]), ("Gudang Toko - IKS", 3.0))

		self.pesanan_settings.gudang_bahan = ""
		self.custom_settings.gudang_bahan = ""
		summed_abu = next(r for r in self.sources.materials("rivoli") if r["item_code"] == "KAIN-RIVOLI-ABU")
		self.assertEqual((summed_abu["warehouse"], summed_abu["actual_qty"]), ("", 27.5))

	def test_materials_fallback_when_custom_settings_unconfigured(self):
		self.custom_settings = D()  # empty tingkat_bahan
		rows = self.sources.materials()
		self.assertEqual({r["item_code"] for r in rows}, {"KAIN-RIVOLI-ABU", "KAIN-RIVOLI-BIRU", "KULIT-OSCAR"})

		# Missing settings DocTypes do not crash
		self.f.get_cached_doc = lambda dt_name, name=None: (_ for _ in ()).throw(self.f.DoesNotExistError(dt_name))
		self.assertEqual(len(self.sources.materials()), 3)

		# Empty Item table returns [] cleanly without crashing
		self.rows["Item"] = []
		self.assertEqual(self.sources.materials(), [])

	# --- 5. ready_stock_models ---

	def test_ready_stock_models_and_bin_breakdown(self):
		self.pesanan_settings.gudang_barang_jadi = "Gudang Jadi - IKS"
		rows = self.sources.ready_stock_models()
		by_code = {r["item_code"]: r for r in rows}
		self.assertEqual(set(by_code), {"CS-SOFA-RETRO", "CS-DIPAN-BOX", "RS-SOFA-MIN", "RS-DIPAN-STD"})
		self.assertEqual(by_code["CS-SOFA-RETRO"]["category"], "Sofa")
		self.assertEqual(by_code["CS-SOFA-RETRO"]["actual_qty"], 2.0)
		self.assertEqual(by_code["CS-SOFA-RETRO"]["by_warehouse"], {"Gudang Jadi - IKS": 2.0, "Showroom - IKS": 1.0})
		self.assertEqual(by_code["RS-DIPAN-STD"]["category"], "Dipan")
		self.assertEqual(by_code["RS-DIPAN-STD"]["actual_qty"], 0.0)
		self.assertEqual(by_code["RS-DIPAN-STD"]["by_warehouse"], {"Showroom - IKS": 3.0})

		# Blank gudang_barang_jadi sums all warehouses
		self.pesanan_settings.gudang_barang_jadi = ""
		summed = {r["item_code"]: r for r in self.sources.ready_stock_models("sofa")}
		self.assertEqual(set(summed), {"CS-SOFA-RETRO", "RS-SOFA-MIN"})
		self.assertEqual(summed["CS-SOFA-RETRO"]["actual_qty"], 3.0)


if __name__ == "__main__":
	unittest.main()

"""Draft Quotation, Sales Order + DP, dan pembatalan pesanan custom (custom_order/orders.py + api.py)."""

import json
import sys
import types
import unittest
from unittest.mock import patch

from tests import frappe_stub
from tests.test_custom_order_api import dipan, setup as api_setup, sofa, tambahan

D = frappe_stub._dict
AKUN_DP = "2121.002 - Uang Muka Pelanggan - IKS"
AKUN_FEE = "4480.000 - Pendapatan Lain lain - IKS"
COMPANY = "PT. Inkasakti"
SHIFT = D(name="EPOE-1", company=COMPANY, pos_profile="POS-1")


class Doc(D):
	"""Dokumen palsu: insert/save/submit dicatat di frappe.log, total dihitung seperti ERPNext."""

	def _totals(self):
		for i, row in enumerate(self.get("items") or []):
			self["items"][i] = row = D(row)
			row.setdefault("name", f"{self['name']}-ROW-{i + 1}")
		if self.get("items"):
			base = sum(r["rate"] * r["qty"] for r in self["items"])
			self["grand_total"] = round(base * (1 - (self.get("additional_discount_percentage") or 0) / 100), 2)
			if frappe_stub.FRAPPE.round_totals:
				self["rounded_total"] = round(self["grand_total"])

	def insert(self):
		frappe = frappe_stub.FRAPPE
		if frappe.fail_on == ("insert", self["doctype"]):
			raise frappe_stub.ValidationError("gagal")
		# ERPNext get_reference_details: izin read Sales Order, tidak terlewati ignore_permissions
		for ref in self.get("references") or []:
			if ref["reference_doctype"] == "Sales Order" and ("Sales Order", ref["reference_name"], frappe.session.user) not in frappe.shares:
				raise frappe_stub.PermissionError("Sales Order")
		frappe.counter += 1
		self.setdefault("name", f"{self['doctype'].replace(' ', '-').upper()}-{frappe.counter:04d}")
		self.setdefault("docstatus", 0)
		self.setdefault("owner", frappe.session.user)
		self._totals()
		frappe.store[(self["doctype"], self["name"])] = self
		frappe.log.append(("insert", self["doctype"], self["name"]))
		return self

	def save(self):
		self._totals()
		frappe_stub.FRAPPE.log.append(("save", self["doctype"], self["name"]))

	def submit(self):
		self["docstatus"] = 1
		frappe_stub.FRAPPE.log.append(("submit", self["doctype"], self["name"]))

	def set(self, key, value):
		self[key] = [D(v) for v in value]

	@property
	def flags(self):
		return self.setdefault("_flags", D())

	def update_status(self, status):
		self["status"] = status
		frappe_stub.FRAPPE.log.append(("status", self["doctype"], self["name"], status))


def setup(roles=("Kasir POS",), peran_dp_kurang=(), dp_persen=50, refs=(), shift=SHIFT, **api_kw):
	api = api_setup(roles=roles, **api_kw)
	frappe = frappe_stub.FRAPPE
	frappe.get_cached_doc("Inkasakti Custom Settings").update(
		dp_persen=dp_persen, refund_pelanggan_persen=80, refund_perusahaan_persen=100, masa_berlaku_draft_hari=7,
		estimasi_selesai_hari=14, akun_dp=AKUN_DP, akun_cancellation_fee=AKUN_FEE,
		peran_dp_kurang=[D(role=r) for r in peran_dp_kurang],
	)
	frappe.store, frappe.log, frappe.counter, frappe.fail_on, frappe.rollbacks = {}, [], 0, None, 0
	frappe.round_totals = False
	frappe.shares = []
	frappe.share = types.SimpleNamespace(add_docshare=lambda dt, name, user, **kw: frappe.shares.append((dt, name, user)))
	frappe.get_doc = lambda data, name=None, for_update=False: Doc(data) if isinstance(data, dict) else frappe.store[(data, name)]
	frappe.db.exists = lambda dt, name=None: dt == "Customer" and name == "Budi"
	frappe.shift = shift
	accounts = {AKUN_DP: ("IDR", "Payable"), "Kas Tunai - IKS": ("IDR", "Cash")}
	frappe.db.get_value = lambda dt, name=None, field=None, **kw: (
		frappe.shift if dt == "EP Opening Entry"
		else D(account_currency=accounts[name][0], account_type=accounts[name][1]) if dt == "Account" and name in accounts
		else f"Kas {name['parent']} - IKS" if dt == "Mode of Payment Account"
		else None
	)
	cfg = frappe.get_cached_doc("Inkasakti Custom Settings")
	profile = D(payments=[D(mode_of_payment="Tunai")])
	frappe.get_cached_doc = lambda dt, name=None: profile if dt == "POS Profile" else cfg
	frappe.get_meta = lambda dt: types.SimpleNamespace(get_field=lambda name: types.SimpleNamespace(options="\nAni\nBudi"))

	def rollback():
		frappe.rollbacks += 1

	frappe.db.rollback = rollback
	frappe.perms = {("Sales Order", "cancel"): True, ("Customer", "read"): True}
	frappe.has_permission = lambda doctype, ptype="read", doc=None, **kw: frappe.perms.get((doctype, ptype), False)
	frappe.get_cached_value = lambda dt, name, field: "Main - IKS"
	frappe.refs = list(refs)
	base_get_all = frappe.get_all

	def get_all(doctype, filters=None, fields=None, **kw):
		if doctype == "Payment Entry Reference":
			rows = [r for r in frappe.refs if all(r.get(k) == v for k, v in filters.items())]
			return [r.get("parent") for r in rows] if kw.get("pluck") == "parent" else rows
		if doctype == "Sales Order":
			return [d["name"] for d in frappe.store.values() if d.get("doctype") == doctype and all(d.get(k) == v for k, v in filters.items())]
		if doctype == "Quotation":
			frappe.list_filters.append(filters)
			return [D(name="QTN-1", party_name="Budi", grand_total=1, transaction_date="2026-12-09", valid_till="2026-12-16")]
		return base_get_all(doctype, filters=filters, fields=fields, **kw)

	frappe.get_all = get_all
	frappe.list_filters = []
	erp = types.ModuleType("erpnext")
	erp.get_default_company = lambda: "PT. Default"
	si = types.ModuleType("erpnext.accounts.doctype.sales_invoice.sales_invoice")
	def get_bank_cash_account(mode, company):  # ERPNext >= 16.63: cek izin select Mode of Payment, kasir tidak punya
		raise frappe_stub.PermissionError("Mode of Payment")

	si.get_bank_cash_account = get_bank_cash_account
	for name in ("erpnext.accounts", "erpnext.accounts.doctype", "erpnext.accounts.doctype.sales_invoice"):
		sys.modules[name] = types.ModuleType(name)
	sys.modules["erpnext"] = erp
	sys.modules[si.__name__] = si
	for m in [m for m in sys.modules if m.startswith("inkasakti_theme.pos_payment")]:
		del sys.modules[m]  # settle memegang frappe palsu dari tes sebelumnya
	import importlib

	return api, importlib.import_module("inkasakti_theme.custom_order.orders"), frappe


def payload(amount=4861500, **kw):
	return {
		"customer": "Budi",
		"lines": [{"spec": sofa(), "qty": 1, "rate": 1}],
		"dp": {"mode_of_payment": "Tunai", "amount": amount},
		"perjanjian": 1, "coupon_code": None, "kasir_bertugas": "Ani", "opening_entry": "EPOE-1", "quotation": None, "client_key": "key-1", **kw,
	}


def docs(frappe, doctype):
	return [d for (dt, _), d in frappe.store.items() if dt == doctype]


class BuilderTests(unittest.TestCase):
	def test_build_sales_order_fields(self):
		api, orders, frappe = setup()
		computed = [api.compute(sofa()), api.compute(dipan(lebar=210))]
		lines = orders.build_lines(computed, [1, 2])
		so = orders.build_sales_order("Budi", lines, COMPANY, "2026-12-09", "2026-12-23", True, "PROFIL-PAJAK", 10, "Net Total")
		self.assertEqual(so["items"][0]["custom_ik_konfigurasi"], "2-2-1 + 2 tunggal")
		self.assertEqual(so["items"][0]["rate"], 9723000)
		self.assertEqual(so["items"][1]["rate"], computed[1]["unit_total"])
		self.assertEqual(so["items"][1]["qty"], 2)
		self.assertEqual(so["items"][1]["custom_ik_ukuran"], "210 cm")
		self.assertEqual(json.loads(so["items"][1]["custom_ik_spesifikasi"])["qty"], 2)
		self.assertEqual(so["custom_ik_jenis_pesanan"], "Custom")
		self.assertEqual(so["custom_ik_perjanjian_tertulis"], 1)

	def test_build_lines_tambahan_kain_link(self):
		api, orders, _ = setup()
		line = orders.build_lines([api.compute(tambahan())], [2])[0]
		self.assertEqual((line["custom_ik_kain"], line["custom_ik_warna"]), ("KAIN-KIMMY-MERAH", "Merah"))
		self.assertEqual(api.compute(line["custom_ik_spesifikasi"])["unit_total"], 120000)
		plain = orders.build_lines([api.compute(dipan())], [1])[0]
		self.assertEqual((plain["custom_ik_kain"], plain["custom_ik_warna"]), ("KULIT-CLIO", ""))

	def test_orders_reject_out_of_stock_fabric(self):
		api, orders, frappe = setup(bins=[])
		with self.assertRaisesRegex(frappe_stub.ValidationError, "habis atau tidak mencukupi"):
			api.save_draft([{"spec": sofa(), "qty": 1}], "Budi")
		with self.assertRaisesRegex(frappe_stub.ValidationError, "habis atau tidak mencukupi"):
			api.create_order(payload())
		self.assertEqual(frappe.store, {})

	def test_build_lines_springbed_no_kain_link(self):
		api, orders, frappe = setup()
		spec = {"kategori": "Springbed", "kain": "Latex 1.5", "ukuran": "120 cm", "konfigurasi": "Kain Latex 1.5", "tambahan": ""}
		line = orders.build_lines([{"item_code": "JS 3", "unit_total": 1, "spesifikasi": spec}], [1])[0]
		self.assertEqual((line["custom_ik_kain"], line["custom_ik_ukuran"]), ("", "120 cm"))

	def test_create_order_delivery_date(self):
		api, orders, frappe = setup()
		so = frappe.store[("Sales Order", orders.create_order(payload())["sales_order"])]
		self.assertEqual(str(so["delivery_date"]), "2026-12-23")

	def test_dp_payment_entry_uses_dp_account(self):
		api, orders, frappe = setup()
		pe = orders.build_dp_payment_entry(D(name="SO-1", customer="Budi", company=COMPANY), 100, "Tunai", "Kas - IKS", AKUN_DP, "Ani", "EPOE-1")
		self.assertEqual(pe["paid_from"], AKUN_DP)
		self.assertEqual((pe["payment_type"], pe["paid_to"], pe["party"]), ("Receive", "Kas - IKS", "Budi"))
		self.assertEqual(pe["references"][0]["reference_doctype"], "Sales Order")
		self.assertEqual(pe["references"][0]["allocated_amount"], 100)
		self.assertEqual((pe["custom_kasir_bertugas"], pe["custom_ep_opening_entry"]), ("Ani", "EPOE-1"))

	def test_payment_entries_carry_account_info_and_cost_center(self):
		api, orders, frappe = setup()
		so = D(name="SO-1", customer="Budi", company=COMPANY)
		dp = orders.build_dp_payment_entry(so, 100, "Tunai", "Kas Tunai - IKS", AKUN_DP, "Ani", "EPOE-1", "CC - IKS")
		refund = orders.build_refund_payment_entry(so, 100, "Tunai", "Kas Tunai - IKS", AKUN_DP, "CC - IKS")
		self.assertEqual((dp["paid_from_account_currency"], dp["paid_from_account_type"]), ("IDR", "Payable"))
		self.assertEqual((dp["paid_to_account_currency"], dp["paid_to_account_type"]), ("IDR", "Cash"))
		self.assertEqual((refund["paid_from_account_currency"], refund["paid_from_account_type"]), ("IDR", "Cash"))
		self.assertEqual((refund["paid_to_account_currency"], refund["paid_to_account_type"]), ("IDR", "Payable"))
		self.assertEqual((dp["cost_center"], refund["cost_center"]), ("CC - IKS", "CC - IKS"))
		pe = frappe.store[("Payment Entry", orders.create_order(payload())["payment_entry"])]
		self.assertEqual((pe["paid_to_account_type"], pe["cost_center"]), ("Cash", "Main - IKS"))


class CreateOrderTests(unittest.TestCase):
	def test_create_order_ignores_client_rate(self):
		api, orders, frappe = setup()
		out = api.create_order(payload())
		so = frappe.store[("Sales Order", out["sales_order"])]
		self.assertEqual(so["items"][0]["rate"], 9723000)
		self.assertEqual(so["docstatus"], 1)
		pe = frappe.store[("Payment Entry", out["payment_entry"])]
		self.assertEqual((pe["docstatus"], pe["paid_amount"], pe["paid_to"]), (1, 4861500, "Kas Tunai - IKS"))
		self.assertEqual(pe["references"][0]["reference_name"], so["name"])

	def test_company_and_opening_entry_from_shift(self):
		api, orders, frappe = setup()
		out = api.create_order(payload(opening_entry="EPOE-LAIN"))
		so = frappe.store[("Sales Order", out["sales_order"])]
		pe = frappe.store[("Payment Entry", out["payment_entry"])]
		self.assertEqual((so["company"], pe["company"], pe["custom_ep_opening_entry"]), (COMPANY, COMPANY, "EPOE-1"))
		self.assertTrue(so["_flags"].ignore_permissions and pe["_flags"].ignore_permissions)

	def test_create_order_without_shift_rejected(self):
		api, orders, frappe = setup(shift=None)
		with self.assertRaises(frappe_stub.ValidationError):
			api.create_order(payload())
		self.assertEqual(frappe.store, {})

	def test_mode_not_in_pos_profile_rejected(self):
		api, orders, frappe = setup()
		with self.assertRaises(frappe_stub.ValidationError):
			api.create_order(payload(dp={"mode_of_payment": "Transfer BCA", "amount": 4861500}))

	def test_kasir_bertugas_checked(self):
		api, orders, frappe = setup()
		with self.assertRaises(frappe_stub.ValidationError):
			api.create_order(payload(kasir_bertugas="Orang Lain"))

	def test_customer_without_read_permission_rejected(self):
		api, orders, frappe = setup()
		frappe.perms[("Customer", "read")] = False
		with self.assertRaises(frappe_stub.PermissionError):
			api.create_order(payload())

	def test_expired_quotation_rejected(self):
		api, orders, frappe = setup()
		name = api.save_draft([{"spec": sofa(), "qty": 1}], "Budi")
		frappe.store[("Quotation", name)]["valid_till"] = "2026-12-08"
		with self.assertRaises(frappe_stub.ValidationError) as cm:
			api.create_order(payload(quotation=name))
		self.assertIn("simpan ulang", str(cm.exception).lower())
		self.assertEqual(frappe.store[("Quotation", name)]["docstatus"], 0)

	def test_dp_rounded_to_whole_rupiah(self):
		api, orders, frappe = setup()
		out = api.create_order(payload(amount=4861500.5))
		self.assertEqual(frappe.store[("Payment Entry", out["payment_entry"])]["paid_amount"], 4861500)
		api, orders, frappe = setup(roles=("Sales Manager",), peran_dp_kurang=("Sales Manager",))
		with self.assertRaises(frappe_stub.ValidationError):
			api.create_order(payload(amount=0.4))  # dibulatkan menjadi 0

	def test_akun_dp_required(self):
		api, orders, frappe = setup()
		frappe.get_cached_doc("Inkasakti Custom Settings")["akun_dp"] = None
		with self.assertRaises(frappe_stub.ValidationError):
			api.create_order(payload())
		self.assertEqual(frappe.store, {})

	def test_dp_below_minimum_rejected(self):
		api, orders, frappe = setup()
		with self.assertRaises(frappe_stub.ValidationError):
			api.create_order(payload(amount=3889200))  # 40%
		self.assertEqual(frappe.rollbacks, 1)
		self.assertEqual(docs(frappe, "Payment Entry"), [])

	def test_dp_minimum_is_rounded_up(self):
		api, orders, frappe = setup(dp_persen=33.33)  # 9.723.000 x 33,33% = 3.240.675,9 -> minimal 3.240.676
		with self.assertRaises(frappe_stub.ValidationError):
			api.create_order(payload(amount=3240675))
		api, orders, frappe = setup(dp_persen=33.33)
		self.assertTrue(api.create_order(payload(amount=3240676))["payment_entry"])

	def test_dp_below_minimum_allowed_for_role(self):
		api, orders, frappe = setup(roles=("Sales Manager",), peran_dp_kurang=("Sales Manager",))
		out = api.create_order(payload(amount=1000000))
		self.assertEqual(frappe.store[("Payment Entry", out["payment_entry"])]["paid_amount"], 1000000)

	def test_sales_order_ignores_pricing_rules_coupon_and_applies_discount(self):
		api, orders, frappe = setup()
		frappe.get_cached_doc("POS Profile").update(allow_discount_change=1, taxes_and_charges="PPN 11%")
		out = api.create_order(payload(amount=4375350, coupon_code="PROMO", discount_percentage=10, apply_discount_on="Net Total"))
		so = frappe.store[("Sales Order", out["sales_order"])]
		self.assertEqual(so["ignore_pricing_rule"], 1)
		self.assertIsNone(so.get("coupon_code"))
		self.assertEqual((so["additional_discount_percentage"], so["apply_discount_on"], so["taxes_and_charges"]), (10, "Net Total", "PPN 11%"))

	def test_discount_not_allowed_by_profile_rejected(self):
		api, orders, frappe = setup()
		with self.assertRaises(frappe_stub.PermissionError):
			api.create_order(payload(discount_percentage=5))
		self.assertEqual(docs(frappe, "Sales Order"), [])

	def test_discount_out_of_range_rejected(self):
		api, orders, frappe = setup()
		frappe.get_cached_doc("POS Profile").update(allow_discount_change=1)
		for bad in (-1, 100.5, "5", True, float("nan")):
			with self.subTest(bad=bad), self.assertRaises(frappe_stub.ValidationError):
				api.create_order(payload(discount_percentage=bad))

	def test_dp_minimum_uses_discounted_total(self):
		api, orders, frappe = setup()
		frappe.get_cached_doc("POS Profile").update(allow_discount_change=1)
		# 9.723.000 diskon 10% = 8.750.700; minimal 50% = 4.375.350
		with self.assertRaises(frappe_stub.ValidationError):
			api.create_order(payload(amount=4375349, discount_percentage=10))
		self.assertTrue(api.create_order(payload(amount=4375350, discount_percentage=10))["payment_entry"])

	def test_dp_above_total_rejected(self):
		api, orders, frappe = setup()
		with self.assertRaises(frappe_stub.ValidationError):
			api.create_order(payload(amount=9723001))

	def test_create_order_is_idempotent_per_client_key(self):
		api, orders, frappe = setup()
		first = api.create_order(payload())
		self.assertEqual(frappe.store[("Sales Order", first["sales_order"])]["custom_ik_client_key"], "key-1")
		frappe.refs = [D(reference_doctype="Sales Order", reference_name=first["sales_order"], docstatus=1, parent=first["payment_entry"])]
		inserts = len([e for e in frappe.log if e[0] == "insert"])
		again = api.create_order(payload())
		self.assertEqual(again, first)
		self.assertEqual(len([e for e in frappe.log if e[0] == "insert"]), inserts)

	def test_client_key_required(self):
		api, orders, frappe = setup()
		for bad in (None, "", 5, "k" * 141):
			with self.subTest(bad=bad), self.assertRaises(frappe_stub.ValidationError):
				api.create_order(payload(client_key=bad))
		self.assertEqual(frappe.store, {})

	def test_dp_checked_against_rounded_total(self):
		api, orders, frappe = setup()
		frappe.round_totals = True
		frappe.get_cached_doc("POS Profile").update(allow_discount_change=1)
		# total 9.722.999,90 dibulatkan terminal ke 9.723.000: DP sebesar total bulat harus diterima
		self.assertTrue(api.create_order(payload(amount=9723000, discount_percentage=0.000001))["payment_entry"])

	def test_bad_payload_rejected(self):
		api, orders, frappe = setup()
		bad = [
			payload(customer="Tidak Ada"), payload(lines=[]), payload(lines="x"), payload(lines=[{"spec": sofa(), "qty": 0}]),
			payload(lines=[{"spec": sofa(), "qty": True}]), payload(lines=[{"spec": sofa(), "qty": 1.5}]),
			payload(lines=[{"spec": sofa(kategori=["Sofa"]), "qty": 1}]), payload(lines=[{"spec": sofa(kategori={}), "qty": 1}]),
			payload(dp=None), payload(dp={"amount": 5000000}), payload(amount=0), payload(amount="5000000"), payload(amount=True),
			"bukan json",
		]
		for p in bad:
			with self.subTest(p=p), self.assertRaises(frappe_stub.ValidationError):
				api.create_order(p)

	def test_settings_not_configured(self):
		api, orders, frappe = setup(dp_persen=0)
		with self.assertRaises(frappe_stub.ValidationError):
			api.create_order(payload())
		with self.assertRaises(frappe_stub.ValidationError):
			api.save_draft([{"spec": sofa(), "qty": 1}], "Budi")

	def test_payment_entry_failure_rolls_back(self):
		api, orders, frappe = setup()
		frappe.fail_on = ("insert", "Payment Entry")
		with self.assertRaises(frappe_stub.ValidationError):
			api.create_order(payload())
		self.assertEqual(frappe.rollbacks, 1)

	def test_create_order_from_quotation(self):
		api, orders, frappe = setup()
		name = api.save_draft([{"spec": sofa(), "qty": 1}], "Budi")
		out = api.create_order(payload(quotation=name))
		q = frappe.store[("Quotation", name)]
		so = frappe.store[("Sales Order", out["sales_order"])]
		self.assertEqual(q["docstatus"], 1)
		self.assertEqual((so["items"][0]["prevdoc_docname"], so["items"][0]["quotation_item"]), (name, q["items"][0]["name"]))
		submits = [e for e in frappe.log if e[0] == "submit"]
		self.assertEqual([e[1] for e in submits], ["Quotation", "Sales Order", "Payment Entry"])

	def test_quotation_changed_items_rejected(self):
		api, orders, frappe = setup()
		name = api.save_draft([{"spec": sofa(), "qty": 1}], "Budi")
		for lines in ([{"spec": dipan(), "qty": 1}], [{"spec": sofa(), "qty": 1}, {"spec": sofa(), "qty": 1}]):
			with self.subTest(n=len(lines)), self.assertRaises(frappe_stub.ValidationError) as cm:
				api.create_order(payload(lines=lines, quotation=name))
			self.assertIn("Draft sudah berubah", str(cm.exception))
		self.assertEqual(frappe.store[("Quotation", name)]["docstatus"], 0)

	def test_quotation_qty_change_allowed(self):
		api, orders, frappe = setup()
		name = api.save_draft([{"spec": sofa(), "qty": 1}], "Budi")
		out = api.create_order(payload(amount=9723000, lines=[{"spec": sofa(), "qty": 2}], quotation=name))
		self.assertEqual(frappe.store[("Quotation", name)]["items"][0]["qty"], 2)
		self.assertTrue(out["sales_order"])

	def test_quotation_other_customer_rejected(self):
		api, orders, frappe = setup()
		name = api.save_draft([{"spec": sofa(), "qty": 1}], "Budi")
		frappe.store[("Quotation", name)]["party_name"] = "Lain"
		with self.assertRaises(frappe_stub.ValidationError):
			api.create_order(payload(quotation=name))


class DraftTests(unittest.TestCase):
	def test_save_draft_recomputes(self):
		api, orders, frappe = setup()
		name = api.save_draft([{"spec": sofa(), "qty": 2, "rate": 1}], "Budi")
		q = frappe.store[("Quotation", name)]
		self.assertEqual((q["items"][0]["rate"], q["items"][0]["qty"]), (9723000, 2))
		self.assertEqual((q["party_name"], q["custom_ik_jenis_pesanan"], str(q["valid_till"])), ("Budi", "Custom", "2026-12-16"))

	def test_draft_endpoints_need_shift_or_quotation_permission(self):
		api, orders, frappe = setup(shift=None)
		name = frappe.get_doc({"doctype": "Quotation", "custom_ik_jenis_pesanan": "Custom", "party_name": "Budi"}).insert()["name"]
		calls = [
			lambda: api.save_draft([{"spec": sofa(), "qty": 1}], "Budi"), api.list_drafts, lambda: api.load_draft(name),
		]
		for call in calls:
			with self.assertRaises(frappe_stub.PermissionError):
				call()
		frappe.perms[("Quotation", "create")] = True
		q = frappe.store[("Quotation", api.save_draft([{"spec": sofa(), "qty": 1}], "Budi"))]
		self.assertEqual(q["company"], "PT. Default")
		self.assertTrue(q["_flags"].ignore_permissions)

	def test_save_draft_company_from_shift(self):
		api, orders, frappe = setup()
		self.assertEqual(frappe.store[("Quotation", api.save_draft([{"spec": sofa(), "qty": 1}], "Budi"))]["company"], COMPANY)

	def test_save_draft_of_other_user_rejected(self):
		api, orders, frappe = setup()
		name = api.save_draft([{"spec": sofa(), "qty": 1}], "Budi")
		frappe.store[("Quotation", name)]["owner"] = "lain@inkasakti.co.id"
		with self.assertRaises(frappe_stub.PermissionError):
			api.save_draft([{"spec": sofa(), "qty": 1}], "Budi", name)

	def test_save_draft_updates_existing(self):
		api, orders, frappe = setup()
		name = api.save_draft([{"spec": sofa(), "qty": 1}], "Budi")
		self.assertEqual(api.save_draft([{"spec": dipan(), "qty": 1}], "Budi", name), name)
		self.assertEqual(frappe.store[("Quotation", name)]["items"][0]["rate"], 7150000)

	def test_load_draft_roundtrip(self):
		api, orders, frappe = setup()
		spec = api.compute(dipan(lebar=210, qty=3))["spesifikasi"]
		lines = orders.build_lines([api.compute(dipan(lebar=210, qty=3))], [3])
		q = frappe.get_doc(orders.build_quotation("Budi", lines, COMPANY, "2026-12-09", "2026-12-16"))
		q.update(custom_ik_jenis_pesanan="Custom")
		q.insert()
		out = api.load_draft(q["name"])
		self.assertEqual(out["customer"], "Budi")
		self.assertEqual(out["lines"], [{"spec": spec, "qty": 3}])
		self.assertEqual(api.compute(out["lines"][0]["spec"])["unit_total"], lines[0]["rate"])

	def test_load_draft_of_other_user_rejected(self):
		api, orders, frappe = setup()
		name = api.save_draft([{"spec": sofa(), "qty": 1}], "Budi")
		frappe.store[("Quotation", name)]["owner"] = "lain@inkasakti.co.id"
		with self.assertRaises(frappe_stub.PermissionError):
			api.load_draft(name)

	def test_list_drafts_scoped_to_owner(self):
		api, orders, frappe = setup()
		rows = api.list_drafts()
		self.assertEqual(frappe.list_filters[-1]["owner"], frappe.session.user)
		self.assertEqual(rows[0]["customer"], "Budi")
		self.assertEqual(set(rows[0]), {"name", "customer", "grand_total", "transaction_date", "valid_till"})
		api, orders, frappe = setup(roles=("Sales Manager",))
		api.list_drafts()
		self.assertNotIn("owner", frappe.list_filters[-1])
		self.assertEqual(frappe.list_filters[-1]["custom_ik_jenis_pesanan"], "Custom")


def submitted_so(frappe, **kw):
	so = Doc(doctype="Sales Order", name="SO-1", customer="Budi", company=COMPANY, docstatus=1, custom_ik_jenis_pesanan="Custom", **kw)
	frappe.store[("Sales Order", "SO-1")] = so
	return so


REFS = [
	D(reference_doctype="Sales Order", reference_name="SO-1", docstatus=1, allocated_amount=3000000),
	D(reference_doctype="Sales Order", reference_name="SO-1", docstatus=1, allocated_amount=2000000),
	D(reference_doctype="Sales Order", reference_name="SO-1", docstatus=2, allocated_amount=9000000),
	D(reference_doctype="Sales Order", reference_name="SO-2", docstatus=1, allocated_amount=9000000),
]


class AdditionalDPTests(unittest.TestCase):
	def setUp(self):
		self.api, _, self.frappe = setup()
		self.so = submitted_so(self.frappe, grand_total=1000.9, rounded_total=1001, advance_paid=400.5)

	def pay(self, amount=100, mode="Tunai", cashier="Ani", expected=None):
		return self.api.pay_custom_dp("SO-1", amount, mode, cashier, expected)

	def test_context(self):
		self.assertEqual(self.api.get_dp_payment_context("SO-1"), {
			"sales_order": "SO-1", "customer": "Budi", "customer_name": "Budi", "total": 1001,
			"dp_paid": 400, "remaining": 601, "modes": ["Tunai"], "cashiers": ["Ani", "Budi"],
		})

	def test_partial_payment_locks_order_and_submits_linked_entry(self):
		with patch.object(self.frappe, "get_doc", wraps=self.frappe.get_doc) as get_doc:
			out = self.pay(100.5, expected=601.1)
			get_doc.assert_any_call("Sales Order", "SO-1", for_update=True)
		pe, = docs(self.frappe, "Payment Entry")
		self.assertEqual(out, {"payment_entry": pe.name, "sales_order": "SO-1", "dp_paid": 500, "remaining": 501})
		self.assertTrue(pe.flags.ignore_permissions)
		self.assertEqual((pe.docstatus, pe.paid_from, pe.paid_to, pe.paid_amount), (1, AKUN_DP, "Kas Tunai - IKS", 100))
		self.assertEqual((pe.custom_ep_opening_entry, pe.custom_kasir_bertugas, pe.cost_center), (SHIFT.name, "Ani", "Main - IKS"))
		self.assertEqual(pe.references, [{"reference_doctype": "Sales Order", "reference_name": "SO-1", "allocated_amount": 100}])

	def test_full_payment_without_configured_cashiers(self):
		self.frappe.get_meta = lambda dt: types.SimpleNamespace(get_field=lambda name: None)
		out = self.pay(601, cashier=None)
		self.assertEqual((out["dp_paid"], out["remaining"]), (1001, 0))

	def test_invalid_amount_or_overpayment(self):
		for amount in (602, 0, 0.5, -1, True, "100", None, float("nan"), float("inf")):
			with self.subTest(amount=amount), self.assertRaises(frappe_stub.ValidationError):
				self.pay(amount)
		self.assertEqual(self.frappe.log, [])

	def test_changed_or_invalid_expected_remaining(self):
		for expected in (600, 602, True, "601", float("nan"), float("inf")):
			with self.subTest(expected=expected), self.assertRaisesRegex(frappe_stub.ValidationError, "Sisa pembayaran sudah berubah"):
				self.pay(expected=expected)
		self.assertEqual(self.frappe.log, [])

	def assert_unpayable(self):
		with self.assertRaises(frappe_stub.ValidationError):
			self.api.get_dp_payment_context("SO-1")
		with self.assertRaises(frappe_stub.ValidationError):
			self.pay()
		self.assertEqual(self.frappe.log, [])

	def test_shift_required(self):
		self.frappe.shift = None
		self.assert_unpayable()

	def test_unpayable_orders_denied_in_both_endpoints(self):
		for changes in (
			{"docstatus": 0}, {"docstatus": 2}, {"custom_ik_jenis_pesanan": "Ready Stock"}, {"company": "PT Lain"},
			{"status": "Closed"}, {"status": "Completed"}, {"status": "Cancelled"}, {"per_billed": 100},
			{"per_billed": 101}, {"advance_paid": 1001}, {"advance_paid": 1200},
		):
			with self.subTest(changes=changes), patch.dict(self.so, changes):
				self.assert_unpayable()

	def test_invalid_mode_or_cashier(self):
		for kwargs in ({"mode": ""}, {"mode": True}, {"mode": "Transfer"}, {"cashier": None}, {"cashier": "Lain"}):
			with self.subTest(kwargs=kwargs), self.assertRaises(frappe_stub.ValidationError):
				self.pay(**kwargs)
		self.assertEqual(self.frappe.log, [])

	def test_dp_account_required(self):
		self.frappe.get_cached_doc("Inkasakti Custom Settings").akun_dp = None
		with self.assertRaisesRegex(frappe_stub.ValidationError, "Akun DP"):
			self.pay()
		self.assertEqual(self.frappe.log, [])

	def test_insert_failure_rolls_back(self):
		self.frappe.fail_on = ("insert", "Payment Entry")
		with self.assertRaises(frappe_stub.ValidationError):
			self.pay()
		self.assertEqual(self.frappe.rollbacks, 1)

	def test_submit_failure_rolls_back(self):
		with patch.object(Doc, "submit", side_effect=RuntimeError("gagal")), self.assertRaises(RuntimeError):
			self.pay()
		self.assertEqual(self.frappe.rollbacks, 1)


class CancelTests(unittest.TestCase):
	def test_cancel_customer_fault(self):
		api, orders, frappe = setup(refs=REFS)
		so = submitted_so(frappe)
		out = api.cancel_custom_order("SO-1", "Pelanggan", "Tunai")
		self.assertEqual((out["refund"], out["fee"]), (4000000, 1000000))
		pe = frappe.store[("Payment Entry", out["refund_payment_entry"])]
		self.assertEqual((pe["payment_type"], pe["paid_amount"], pe["paid_from"], pe["paid_to"]), ("Pay", 4000000, "Kas Tunai - IKS", AKUN_DP))
		self.assertEqual((pe["docstatus"], pe["references"]), (1, []))
		je = frappe.store[("Journal Entry", out["journal_entry"])]
		debit, credit = je["accounts"]
		self.assertEqual((debit["account"], debit["debit_in_account_currency"], debit["party"]), (AKUN_DP, 1000000, "Budi"))
		self.assertEqual((credit["account"], credit["credit_in_account_currency"]), (AKUN_FEE, 1000000))
		self.assertEqual(je["docstatus"], 1)
		self.assertTrue(pe["_flags"].ignore_permissions and je["_flags"].ignore_permissions)
		self.assertIn(("Sales Order", "SO-1", {"custom_ik_alasan_batal": "Pelanggan", "custom_ik_batal_diproses": 1}), [c[:3] for c in frappe.db.set_calls])
		self.assertEqual(so["status"], "Closed")

	def test_cancel_company_fault_no_journal(self):
		api, orders, frappe = setup(refs=REFS)
		submitted_so(frappe)
		out = api.cancel_custom_order("SO-1", "Perusahaan", "Tunai")
		self.assertEqual((out["refund"], out["fee"], out["journal_entry"]), (5000000, 0, None))
		self.assertEqual(frappe.store[("Payment Entry", out["refund_payment_entry"])]["paid_amount"], 5000000)
		self.assertEqual(docs(frappe, "Journal Entry"), [])

	def test_cancel_dp_sum_whole_rupiah(self):
		refs = [D(reference_doctype="Sales Order", reference_name="SO-1", docstatus=1, allocated_amount=a) for a in (2500000.3, 2500000.3)]
		api, orders, frappe = setup(refs=refs)
		submitted_so(frappe)
		out = api.cancel_custom_order("SO-1", "Pelanggan", "Tunai")  # DP 5.000.000,6 -> 5.000.001
		self.assertEqual((out["refund"], out["fee"]), (4000001, 1000000))
		self.assertEqual(out["refund"] + out["fee"], 5000001)

	def test_cancel_needs_accounts(self):
		api, orders, frappe = setup(refs=REFS)
		submitted_so(frappe)
		cfg = frappe.get_cached_doc("Inkasakti Custom Settings")
		cfg["akun_cancellation_fee"] = None
		with self.assertRaises(frappe_stub.ValidationError):
			api.cancel_custom_order("SO-1", "Pelanggan", "Tunai")
		self.assertEqual(docs(frappe, "Payment Entry"), [])
		self.assertIsNone(api.cancel_custom_order("SO-1", "Perusahaan", "Tunai")["journal_entry"])  # tanpa fee, akun fee tidak perlu
		api, orders, frappe = setup(refs=REFS)
		submitted_so(frappe)
		frappe.get_cached_doc("Inkasakti Custom Settings")["akun_dp"] = ""
		with self.assertRaises(frappe_stub.ValidationError):
			api.cancel_custom_order("SO-1", "Perusahaan", "Tunai")
		self.assertEqual(docs(frappe, "Payment Entry"), [])

	def test_cancel_twice_rejected(self):
		api, orders, frappe = setup(refs=REFS)
		so = submitted_so(frappe)
		api.cancel_custom_order("SO-1", "Pelanggan", "Tunai")
		so["custom_ik_batal_diproses"] = 1  # yang ditulis set_value
		with self.assertRaises(frappe_stub.ValidationError):
			api.cancel_custom_order("SO-1", "Pelanggan", "Tunai")
		self.assertEqual(len(docs(frappe, "Payment Entry")), 1)

	def test_cancel_rejections(self):
		cases = [
			({"docstatus": 0}, "Pelanggan", frappe_stub.ValidationError),
			({"custom_ik_jenis_pesanan": "Ready Stock"}, "Pelanggan", frappe_stub.ValidationError),
			({}, "Lupa", frappe_stub.ValidationError),
		]
		for override, penyebab, exc in cases:
			with self.subTest(override=override, penyebab=penyebab):
				api, orders, frappe = setup(refs=REFS)
				submitted_so(frappe).update(override)
				with self.assertRaises(exc):
					api.cancel_custom_order("SO-1", penyebab, "Tunai")
				self.assertEqual(docs(frappe, "Payment Entry"), [])

	def test_cancel_blocked_when_billed_delivered_or_closed(self):
		for override in ({"per_billed": 10}, {"per_delivered": 5}, {"status": "Closed"}, {"status": "Completed"}):
			with self.subTest(override=override):
				api, orders, frappe = setup(refs=REFS)
				submitted_so(frappe).update(override)
				with self.assertRaises(frappe_stub.ValidationError):
					api.cancel_custom_order("SO-1", "Pelanggan", "Tunai")
				self.assertEqual(docs(frappe, "Payment Entry"), [])
				self.assertEqual(frappe.db.set_calls, [])

	def test_cancel_refund_percentage_out_of_range_rejected(self):
		for field, penyebab, bad in (("refund_perusahaan_persen", "Perusahaan", 0), ("refund_pelanggan_persen", "Pelanggan", 100.5), ("refund_pelanggan_persen", "Pelanggan", -1)):
			with self.subTest(field=field, bad=bad):
				api, orders, frappe = setup(refs=REFS)
				submitted_so(frappe)
				frappe.get_cached_doc("Inkasakti Custom Settings")[field] = bad
				with self.assertRaises(frappe_stub.ValidationError):
					api.cancel_custom_order("SO-1", penyebab, "Tunai")
				self.assertEqual(docs(frappe, "Payment Entry"), [])

	def test_cancel_needs_permission(self):
		api, orders, frappe = setup(refs=REFS)
		submitted_so(frappe)
		frappe.perms[("Sales Order", "cancel")] = False
		with self.assertRaises(frappe_stub.PermissionError):
			api.cancel_custom_order("SO-1", "Pelanggan", "Tunai")


if __name__ == "__main__":
	unittest.main()

"""Pengiriman dengan DocType dalam memori, termasuk bukti privat dan replay offline."""

import importlib
import json
import sys
import unittest
from unittest.mock import mock_open, patch

from tests import frappe_stub
from tests.test_pos_payment_proof import data_url
from tests.test_pos_receivables import _match_filter

D = frappe_stub._dict
TRIP = "Inkasakti Ekspedisi"
STOP = TRIP + " Stop"
SI, SO = "Sales Invoice", "Sales Order"


class Doc(frappe_stub.FakeDoc):
	def insert(self, ignore_permissions=False):
		super().insert(ignore_permissions)
		rows = frappe_stub.FRAPPE.db.rows
		rows.setdefault(self.doctype, []).append(self)
		for i, row in enumerate(self.stops or []):
			stop = Doc(row, name=f"{self.name}-{i}", parent=self.name, parenttype=TRIP, doctype=STOP)
			self.stops[i] = stop
			rows.setdefault(STOP, []).append(stop)
		return self

	def save(self, ignore_permissions=False):
		return self

	def as_dict(self):
		return D(self)

	def get_content(self):
		return self.content


def setup(test):
	frappe = frappe_stub.install(user="lead", roles=["Kepala Pengiriman"], settings={
		"tanggal_mulai_antrean": "2027-01-01", "default_fuel_uom": "Liter",
		"metode_bayar": [D(mode_of_payment="QRIS", biaya_persen=1)],
	})
	rows = frappe.db.rows
	rows.update({
		"User": [Doc(name="lead", full_name="Kepala")],
		"Driver": [Doc(name="D", user="driver", full_name="Doni", status="Active")],
		"Employee": [Doc(name="E", employee_name="Eka", user_id="helper", status="Active",
			company="PT", department="Produksi", cell_number="081234567890"),
			Doc(name="E2", employee_name="Eko", user_id=None, status="Active", company="PT", department="Produksi")],
		"Vehicle": [Doc(name="V", company="PT", license_plate="PA 123")],
		"Customer": [Doc(name="C", mobile_no="081234567890")],
		"Dynamic Link": [D(parenttype="Address", parent="A", link_doctype="Customer", link_name="C")],
		"Address": [D(name="A", address_line1="Jl. Raya", city="Jayapura", disabled=0)],
		"Mode of Payment": [D(name="QRIS", type="Bank", enabled=1), D(name="Tunai", type="Cash", enabled=1)],
	})

	def get_all(dt, filters=None, fields=None, pluck=None, or_filters=None, **kw):
		def match(row, cond):
			for key, value in cond.items():
				if isinstance(value, list) and value[0] == ">=":
					if str(row[key]) < str(value[1]):
						return False
				elif not _match_filter(row, {key: value}):
					return False
			return True

		return [r[fields if pluck is True else pluck] if pluck else D({k: r.get(k) for k in fields}) if fields else r
			for r in rows.get(dt, []) if match(r, filters or {})
			and (not or_filters or any(match(r, {k: v}) for k, v in or_filters.items()))]

	def get_value(dt, name, fieldname="name", **kw):
		found = get_all(dt, name if isinstance(name, dict) else {"name": name})
		if found:
			return found[0].get(fieldname) if isinstance(fieldname, str) else D({k: found[0].get(k) for k in fieldname})

	def get_doc(dt, name=None, **kw):
		if isinstance(dt, dict):
			return Doc(dt)
		for row in rows.get(dt, []):
			if row.name == name:
				return row
		raise frappe.DoesNotExistError

	frappe.get_all = get_all
	frappe.get_doc = get_doc
	frappe.db.get_value = get_value
	frappe.db.get_values = get_all
	frappe.db.set_value = lambda dt, name, key, val: get_doc(dt, name).update({key: val})
	frappe.utils.get_fullname = lambda user=None: "Kepala"
	frappe.NotFound = frappe.DoesNotExistError
	modules = patch.dict(sys.modules, {"erpnext": D(get_default_company=lambda: "PT")})
	modules.start()
	test.addCleanup(modules.stop)
	for mod in ("delivery", "pesanan", "pos_payment", "custom_order", "www"):
		for name in list(sys.modules):
			if name == "inkasakti_theme." + mod or name.startswith("inkasakti_theme." + mod + "."):
				del sys.modules[name]
	return frappe


def source(dt, name, **kw):
	row = Doc(doctype=dt, name=name, company="PT", docstatus=1, customer="C", customer_name="Budi",
		grand_total=100000, posting_date="2027-01-01", transaction_date="2027-01-01",
		is_pos=1, is_return=0, custom_ik_pos_fulfillment="Dikirim", outstanding_amount=70000,
		custom_ik_jenis_pesanan="Custom", per_billed=0, advance_paid=30000, custom_ik_siap_kirim=1,
		status="To Deliver and Bill")
	row.update(kw)
	return row


class DeliveryTests(unittest.TestCase):
	def setUp(self):
		self.f = setup(self)
		self.api = importlib.import_module("inkasakti_theme.delivery.api")
		self.rows = self.f.db.rows
		self.rows[SI] = [source(SI, "I")]
		self.rows[SO] = [source(SO, "S")]
		self.rows["Sales Order Item"] = [D(parent="S", qty=2, item_name="Kasur")]

	def create(self, dt=SI, name="I", **kw):
		kw.setdefault("helper", "E")
		return self.api.create_trip(driver="D", vehicle="V", stops=[
			dict(reference_doctype=dt, reference_name=name, total_nota=1, barang_cocok=1)], **kw)

	def start(self, dt=SI, name="I"):
		trip = self.create(dt, name)
		args = trip["name"], trip["stops"][0]["name"]
		self.api.update_checklist(*args, 1, 1)
		self.api.approve_trip(args[0])
		self.api.depart_trip(args[0])
		return args

	def delivered(self, *args):
		return self.api.deliver_stop(*args, "Terkirim", "Budi", foto_data_url=data_url(), client_key="photo")

	def test_boot_roles_modes_and_guest(self):
		boot = self.api.get_boot()
		self.assertEqual(boot["roles"], dict(kepala=True, tim=True, verifikator=False))
		self.assertEqual(boot["company"], "PT")
		self.assertEqual(boot["payment_rules"][0]["biaya_persen"], 1)
		self.assertEqual(boot["modes_of_payment"][0]["type"], "Bank")
		self.f.session.user = "Guest"
		with self.assertRaises(self.f.PermissionError):
			self.api.get_boot()

	def test_queue_excludes_old_invoices_billed_custom_so_and_active_or_delivered_stops(self):
		self.rows[SI] += [source(SI, "old", posting_date="2026-12-31"), source(SI, "converted", is_pos=0),
			source(SI, "pickup", custom_ik_pos_fulfillment="Ambil Sendiri"), source(SI, "return", is_return=1),
			source(SI, "active"), source(SI, "sent"), source(SI, "failed"), source(SI, "other", company="X")]
		self.rows[SO] += [source(SO, "billed", per_billed=10), source(SO, "closed", status="Closed"),
			source(SO, "waiting", custom_ik_siap_kirim=0)]
		self.rows["Sales Invoice Item"] = [D(parent="converted", sales_order="billed", qty=1, item_name="Sofa")]
		self.rows[TRIP] = [D(name="T", status="Draft"), D(name="P", status="Selesai")]
		self.rows[STOP] = [D(parent=p, parenttype=TRIP, reference_doctype=SI, reference_name=n, status_kirim=s)
			for p, n, s in [("T", "active", "Menunggu"), ("P", "sent", "Terkirim"), ("P", "failed", "Gagal Kirim")]]
		q = self.api.list_queue(include_unready_custom=1)
		self.assertCountEqual([r["reference_name"] for r in q["ready_invoices"]], ["I", "converted", "failed"])
		self.assertEqual([r["reference_name"] for r in q["ready_custom"]], ["S"])
		self.assertEqual([r["reference_name"] for r in q["unready_custom"]], ["waiting"])
		self.assertFalse(self.api.list_queue()["unready_custom"])
		self.assertFalse(self.api.list_queue("missing")["ready_invoices"])
		self.api.set_custom_ready("waiting")
		self.assertEqual(len(self.api.list_queue()["ready_custom"]), 2)

	def test_create_trip_rejects_duplicate_active_nota_and_populates_custom_address(self):
		stop = self.create(SO, "S")["stops"][0]
		self.assertIn("Jl. Raya", stop["alamat"])
		self.assertIn("Kasur", stop["ringkasan_barang"])
		self.assertEqual((stop["total_nota"], stop["dp_terbayar"], stop["sisa_tagihan"]), (100000, 30000, 70000))
		self.assertTrue(stop["wa_url"].startswith("https://wa.me/6281234567890?"))
		self.assertTrue(stop["tel_url"].startswith("tel:"))
		with self.assertRaises(self.f.ValidationError):
			self.create(SO, "S")
		ref = dict(reference_doctype=SI, reference_name="I")
		with self.assertRaises(self.f.ValidationError):
			self.api.create_trip(json.dumps(dict(driver="D", helper="E", vehicle="V", stops=[ref, ref])))
		with self.assertRaises(self.f.ValidationError):  # helper wajib: helper PIC pengiriman
			self.api.create_trip(json.dumps(dict(driver="D", vehicle="V", stops=[ref])))
		self.rows[SI][0].is_pos = 0
		with self.assertRaises(self.f.ValidationError):
			self.create()

	def test_trip_access_restricted_to_driver_helper_or_kepala_and_handles_no_user_driver(self):
		self.rows["Driver"][0].user = None
		other = self.create(helper="E2")["name"]
		mine = self.create(SO, "S")["name"]
		self.f.session.user, self.f.roles = "helper", ["Tim Pengiriman"]
		self.assertEqual([t["name"] for t in self.api.list_trips()], [mine])
		self.assertEqual(self.api.get_trip(mine)["helper_user"], "helper")
		for fn, args in [(self.api.get_trip, (other,)), (self.api.cancel_trip, (mine,)),
				(self.api.set_custom_ready, ("S",)), (self.api.list_queue, ()), (self.create, ())]:
			with self.assertRaises(self.f.PermissionError):
				fn(*args)

	def test_approve_mengetahui_role_based_not_hardcoded_user_and_gates_depart(self):
		trip = self.create()
		name, stop = trip["name"], trip["stops"][0]["name"]
		self.f.session.user, self.f.roles = "driver", ["Tim Pengiriman"]
		with self.assertRaises(self.f.PermissionError):
			self.api.approve_trip(name)
		with self.assertRaises(self.f.ValidationError):
			self.api.depart_trip(name)
		self.f.settings_doc.peran_kepala_pengiriman = [D(role="Supervisor")]
		self.f.roles = ["Supervisor"]
		self.assertEqual(self.api.approve_trip(name)["mengetahui_user"], "driver")
		with self.assertRaises(self.f.ValidationError):
			self.api.depart_trip(name)
		self.api.update_checklist(name, stop, 1, 1, "key")
		self.api.update_checklist(name, stop, 0, 0, "key")
		self.assertEqual(self.api.depart_trip(name)["status"], "Dalam Perjalanan")
		with self.assertRaises(self.f.ValidationError):
			self.api.cancel_trip(name)
		with self.assertRaises(self.f.ValidationError):
			self.api.complete_trip(name)

	def test_deliver_stop_and_field_payment_idempotent_with_distinct_client_keys(self):
		args = self.start()
		for _ in range(2):
			self.delivered(*args)
			trip = self.api.record_field_payment(*args, "Cash", 50000, "Tunai", client_key="pay")
		self.assertEqual(len(self.rows["File"]), 1)
		self.assertEqual(trip["cash_held_total"], 50000)
		self.assertEqual(trip["stops"][0]["biaya_metode"], 0)
		self.assertEqual(self.api.list_trips()[0]["delivered_stops"], 1)
		for _ in range(2):
			self.assertEqual(self.api.complete_trip(args[0], "finish")["status"], "Selesai")
		self.assertFalse(self.api.list_trips())

	def test_delivery_and_transfer_require_valid_evidence(self):
		args = self.start()
		for status in ("Terkirim", "Gagal Kirim", "Keliru"):
			with self.assertRaises(self.f.ValidationError):
				self.api.deliver_stop(*args, status)
		self.delivered(*args)
		with self.assertRaises(self.f.ValidationError):
			self.api.record_field_payment(*args, "Transfer", 100, "QRIS")
		for amount in (-1, 0, float("nan"), float("inf")):
			with self.assertRaises(self.f.ValidationError):
				self.api.record_field_payment(*args, "Cash", amount)

	def test_offline_replay_conflict_preserves_evidence_as_perlu_tinjau(self):
		args = self.start()
		self.delivered(*args)
		self.rows[SI][0].outstanding_amount = 0
		self.assertEqual(self.api.get_trip(args[0])["stops"][0]["sisa_tagihan"], 0)
		for _ in range(2):
			trip = self.api.record_field_payment(*args, "Transfer", 40000, "QRIS", data_url(), client_key="pay")
		stop = trip["stops"][0]
		self.assertEqual(stop["status_verifikasi_bayar"], "Perlu Tinjau")
		self.assertTrue(stop["catatan_verifikasi"])
		self.assertEqual((stop["nominal_lapangan"], stop["biaya_metode"]), (40000, 400))
		self.assertEqual(stop["foto_bukti_bayar"], self.rows["File"][-1].file_url)
		self.assertEqual([f.is_private for f in self.rows["File"]], [1, 1])

	def test_custom_overpayment_and_conflicting_delivery_keep_both_accounts(self):
		args = self.start(SO, "S")
		self.delivered(*args)
		self.rows[SO][0].advance_paid = 90000
		stop = self.api.record_field_payment(*args, "Cash", 20000)["stops"][0]
		self.assertEqual(stop["status_verifikasi_bayar"], "Perlu Tinjau")
		stop = self.api.deliver_stop(*args, "Gagal Kirim", catatan_kirim="Tutup", foto_data_url=data_url("PNG"))["stops"][0]
		self.assertEqual(stop["status_kirim"], "Terkirim")
		self.assertIn("Tutup", stop["catatan_verifikasi"])
		self.assertIn("20000", stop["catatan_verifikasi"])
		self.assertEqual(len(self.rows["File"]), 2)

	def test_cancelled_trip_replay_keeps_photo_and_cash(self):
		trip = self.create()
		args = trip["name"], trip["stops"][0]["name"]
		self.api.cancel_trip(args[0], "Batal")
		self.delivered(*args)
		stop = self.api.record_field_payment(*args, "Cash", 20000, catatan="titipan")["stops"][0]
		self.assertEqual(stop["status_verifikasi_bayar"], "Perlu Tinjau")
		self.assertIn("titipan", stop["catatan_verifikasi"])
		self.assertEqual(len(self.rows["File"]), 1)
		self.assertEqual(stop["nominal_lapangan"], 20000)

	def test_resubmit_payment_allowed_after_trip_selesai_when_ditolak(self):
		args = self.start()
		self.delivered(*args)
		self.api.complete_trip(args[0])
		self.api.record_field_payment(*args, "Cash", 20000)
		self.rows[STOP][0].status_verifikasi_bayar = "Ditolak"
		trip = self.api.record_field_payment(*args, "Transfer", 30000, "QRIS", data_url())
		self.assertEqual(trip["stops"][0]["status_verifikasi_bayar"], "Menunggu Verifikasi")
		self.assertEqual(trip["status"], "Selesai")
		self.assertEqual(trip["cash_held_total"], 0)

	def test_pwa_service_worker_sets_allowed_header_and_handles_missing_build(self):
		pwa = importlib.import_module("inkasakti_theme.delivery.pwa")
		self.f.get_app_path = lambda *parts: "/".join(parts)
		with patch.dict(sys.modules, {"werkzeug.wrappers": D(Response=lambda data, mimetype: D(headers={}, data=data))}):
			with patch("builtins.open", mock_open(read_data=b"js")):
				response = pwa.service_worker()
			self.assertEqual(response.headers["Service-Worker-Allowed"], "/delivery/")
			self.assertEqual(response.headers["Cache-Control"], "no-cache")
			with patch("builtins.open", side_effect=FileNotFoundError), self.assertRaises(self.f.NotFound):
				pwa.service_worker()

	def test_pwa_csrf_token_endpoint_is_self_contained(self):
		pwa = importlib.import_module("inkasakti_theme.delivery.pwa")
		self.f.sessions = D(get_csrf_token=lambda: "csrf")
		self.assertEqual(pwa.get_csrf_token(), "csrf")

	def test_private_image_rejects_paths_and_unrelated_attachments(self):
		pwa = importlib.import_module("inkasakti_theme.delivery.pwa")
		for url in ("/private/files/../keys.png", "/private/files/no.jpg", "/files/file.jpg"):
			with self.assertRaises(self.f.PermissionError):
				pwa.get_private_image(url)
		self.rows["File"] = [Doc(name="F", file_url="/private/files/private.jpg", is_private=1,
			attached_to_doctype="Employee", attached_to_name="E")]
		with self.assertRaises(self.f.PermissionError):
			pwa.get_private_image(self.rows["File"][0].file_url)

	def test_shell_includes_csrf_and_site(self):
		page = importlib.import_module("inkasakti_theme.www.delivery")
		self.f.sessions = D(get_csrf_token=lambda: "csrf")
		self.f.local = D(site="test")
		self.f.utils.get_system_timezone = lambda: "Asia/Jayapura"
		context = page.get_context({})
		self.assertEqual((page.no_cache, context["app_name"], context["csrf_token"]), (1, "Inkasakti Delivery", "csrf"))
		self.assertEqual(context["boot"]["site_name"], "test")
		self.assertTrue(context["boot"]["version"])

	def test_queue_picker_uses_real_nota_and_address_text(self):
		row = self.api.list_queue()["ready_invoices"][0]
		self.assertEqual(row["name"], row["reference_name"])
		self.assertEqual(row["addresses"][0]["alamat"], row["addresses"][0]["display"])

	def test_converted_invoice_does_not_redispatch_delivered_custom_order(self):
		args = self.start(SO, "S")
		self.delivered(*args)
		self.api.complete_trip(args[0])
		self.rows[SO][0].per_billed = 100
		self.rows[SI][0].is_pos = 0
		self.rows["Sales Invoice Item"] = [D(parent="I", sales_order="S", qty=1, item_name="Sofa")]
		self.assertEqual(self.api.list_queue()["ready_invoices"], [])
		with self.assertRaises(self.f.ValidationError):
			self.create()

	def test_second_payment_preserves_first_evidence_and_exact_new_amount(self):
		args = self.start()
		self.delivered(*args)
		first = self.api.record_field_payment(*args, "Transfer", 50000, "QRIS", data_url(), client_key="a")
		second = self.api.record_field_payment(*args, "Cash", 1234567, catatan="kedua", client_key="b")
		stop = second["stops"][0]
		self.assertEqual(stop["status_verifikasi_bayar"], "Perlu Tinjau")
		self.assertEqual(stop["nominal_lapangan"], 50000)
		self.assertEqual(stop["foto_bukti_bayar"], first["stops"][0]["foto_bukti_bayar"])
		self.assertIn("1234567", stop["catatan_verifikasi"])
		self.assertIn("kedua", stop["catatan_verifikasi"])

	def test_cash_before_confirmation_matches_offline_total_and_failed_delivery_needs_review(self):
		self.f.settings_doc.metode_bayar.append(D(mode_of_payment="Tunai", biaya_persen=1))
		args = self.start()
		trip = self.api.record_field_payment(*args, "Cash", 50000, "Tunai")
		self.assertEqual(trip["cash_held_total"], 50500)
		self.assertEqual(self.api.list_trips()[0]["cash_held_total"], 50500)
		stop = self.api.deliver_stop(*args, "Gagal Kirim", catatan_kirim="Toko tutup")["stops"][0]
		self.assertEqual(stop["status_verifikasi_bayar"], "Perlu Tinjau")
		self.assertEqual(stop["nominal_lapangan"], 50000)

	def test_payment_entry_access_limited_to_delivery_proofs(self):
		pwa = importlib.import_module("inkasakti_theme.delivery.pwa")
		self.f.roles = ["Kasir POS"]
		self.rows["Payment Entry"] = [D(name="PE", company="PT")]
		url = "/private/files/bukti.jpg"
		self.rows["File"] = [Doc(name="F", file_url=url, content=b"\xff\xd8\xffimage", is_private=1,
			attached_to_doctype="Payment Entry", attached_to_name="PE")]
		with patch.dict(sys.modules, {"werkzeug.wrappers": D(Response=lambda data, mimetype: D(data=data, headers={}))}):
			with self.assertRaises(self.f.PermissionError):
				pwa.get_private_image(url)
			self.rows["Payment Entry"][0].custom_ik_ekspedisi_stop = "S"
			self.assertEqual(pwa.get_private_image(url).data, b"\xff\xd8\xffimage")

	def test_conflict_on_verified_or_paid_stop_preserves_status_and_records_note(self):
		args = self.start()
		self.delivered(*args)
		self.rows[STOP][0].update(status_verifikasi_bayar="Terverifikasi", payment_entry="ACC-PAY-0001")
		stop = self.api.deliver_stop(*args, "Gagal Kirim", catatan_kirim="Helper telat", foto_data_url=data_url("PNG"), client_key="dup-d")["stops"][0]
		self.assertEqual(stop["status_verifikasi_bayar"], "Terverifikasi")
		self.assertIn("Helper telat", stop["catatan_verifikasi"])
		self.assertEqual(len(self.rows["File"]), 2)
		stop = self.api.record_field_payment(*args, "Cash", 50000, catatan="Cash telat", client_key="dup-p")["stops"][0]
		self.assertEqual(stop["status_verifikasi_bayar"], "Terverifikasi")
		self.assertIn("Cash telat", stop["catatan_verifikasi"])
		self.rows[STOP][0].update(status_verifikasi_bayar="Tidak Perlu", payment_entry=None)
		stop = self.api.deliver_stop(*args, "Gagal Kirim", catatan_kirim="Stop lunas", client_key="dup-l")["stops"][0]
		self.assertEqual(stop["status_verifikasi_bayar"], "Tidak Perlu")
		self.assertIn("Stop lunas", stop["catatan_verifikasi"])

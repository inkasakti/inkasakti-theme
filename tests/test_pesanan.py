"""Pesanan: penugasan, laporan, ACC, kesiapan kirim, hak akses, dan pengulangan permintaan."""

import base64
import importlib
import io
import itertools
import sys
import unittest
from unittest.mock import patch

from tests import frappe_stub, pesanan_db

Ditolak, Izin = frappe_stub.ValidationError, frappe_stub.PermissionError
D = frappe_stub._dict


def jpeg():
	from PIL import Image

	out = io.BytesIO()
	Image.new("RGB", (2, 2)).save(out, "JPEG")
	return "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode()


class Base(unittest.TestCase):
	def setUp(self):
		self.f, self.db, self.api = pesanan_db.setup()
		self.keys = itertools.count(1)
		self.andi = self.tukang("Andi", "andi@x")
		self.beni = self.tukang("Beni", "beni@x")

	def call(self, user, name, /, *args, key=None, **kw):
		self.f.session.user = user
		fn = getattr(self.api, name)
		if "client_key" in fn.__code__.co_varnames[:fn.__code__.co_argcount]:
			kw["client_key"] = key or f"kunci-{next(self.keys):06d}"
		return self.db.request(fn, *args, **kw)

	def tukang(self, nama, user, **kw):
		return self.call("pic@x", "save_tukang", nama, user, **{"bisa_sofa": 1, "bisa_dipan": 1, **kw})["name"]

	def kartu(self, kategori="Dipan", qty=3, satuan="Unit", siap=True, **kw):
		data = {"jenis": "Ready Stock", "kategori": kategori, "model": f"{kategori} RS", **kw}
		name = self.call("pic@x", "create_order", satuan=satuan, qty=qty, **data)["name"]
		if siap:
			self.call("pic@x", "set_material", name, "Siap")
		return name

	def tugaskan(self, pesanan, tukang=None, qty=3, tarif=250000, **kw):
		return self.call("pic@x", "assign_order", pesanan, tukang or self.andi, qty, tarif=tarif, **kw)["penugasan"][-1]

	def lapor(self, pesanan, tugas, qty, user="andi@x", **kw):
		hasil = qty if isinstance(qty, list) else [{"baris": tugas["baris"][0]["baris"], "qty": qty}]
		return self.call(user, "report_result", pesanan, tugas["penugasan"], hasil, **kw)["laporan"][0]["name"]

	def terima(self, laporan, hasil=None, user="likfaida@x", **kw):
		return self.call(user, "accept_result", laporan, hasil=hasil, **kw)

	def selesai(self, qty=3, lapor=2, **kw):
		"""Kartu dipan dengan `lapor` unit sudah diterima."""
		pesanan = self.kartu(qty=qty)
		tugas = self.tugaskan(pesanan, qty=qty, **kw)
		self.terima(self.lapor(pesanan, tugas, lapor))
		return pesanan, tugas

	def tolak(self, exc, pattern, *args, **kw):
		before = self.db.committed
		with self.assertRaisesRegex(exc, pattern):
			self.call(*args, **kw)
		self.assertIs(self.db.committed, before)


class ProduksiTests(Base):
	def test_penerimaan_parsial_pengembalian_dan_pembatalan_menjaga_jumlah(self):
		pesanan = self.kartu()
		tugas = self.tugaskan(pesanan)
		laporan = self.lapor(pesanan, tugas, 3)
		baris = tugas["baris"][0]["baris"]
		self.tolak(Ditolak, "melebihi sisa 0", "andi@x", "report_result", pesanan, tugas["penugasan"], [{"baris": baris, "qty": 1}])
		self.tolak(Ditolak, "melebihi sisa 3", "likfaida@x", "accept_result", laporan, hasil=[{"baris": baris, "qty": 4}])
		card = self.terima(laporan, [{"baris": baris, "qty": 2}])
		self.assertEqual((card["status"], card["qty_dilaporkan"], card["qty_diterima"]), ("Dilaporkan Selesai", 1, 2))
		receipt = card["penerimaan"][0]
		self.assertEqual((receipt["diterima_oleh"], receipt["hasil"][0]["qty"], receipt["total"]), ("likfaida@x", 2, 500000))
		self.assertEqual(receipt["diterima_pada"], self.f.clock.now)
		card = self.call("likfaida@x", "return_report", laporan, "Kaki goyang")
		self.assertEqual((card["laporan"][0]["status"], card["qty_sisa"], card["status"]), ("Diterima Sebagian", 1, "Dikerjakan"))
		self.tolak(Ditolak, "sudah diputuskan", "likfaida@x", "accept_result", laporan)
		card = self.call("likfaida@x", "cancel_receipt", receipt["name"], "Salah hitung")
		self.assertEqual((card["laporan"][0]["status"], card["qty_dilaporkan"], card["qty_diterima"], card["qty_sisa"]), ("Menunggu", 2, 0, 1))
		self.assertEqual(card["status_upah"], "Belum Ada")
		self.assertEqual(self.terima(laporan)["qty_diterima"], 2)
		self.assertEqual([r["aksi"] for r in self.call("pic@x", "get_order", pesanan)["riwayat"]][:3],
			["Terima hasil", "Batalkan penerimaan", "Kembalikan laporan"])

	def test_sofa_satu_tukang_dipan_boleh_dibagi(self):
		sofa = self.kartu("Sofa", 5, "Dudukan")
		self.tolak(Ditolak, "satu tukang", "pic@x", "assign_order", sofa, self.andi, 3)
		tugas = self.tugaskan(sofa, qty=5)
		self.tolak(Ditolak, "belum ditugaskan", "pic@x", "assign_order", sofa, self.beni, 1)
		self.call("andi@x", "set_stage", sofa, tugas["penugasan"], "Potong")
		self.tolak(Ditolak, "tukang yang sama", "pic@x", "withdraw_assignment", sofa, tugas["penugasan"], "Ganti")

		dipan = self.kartu()
		first = self.tugaskan(dipan, qty=2)
		self.assertEqual(self.tugaskan(dipan, self.beni, 1)["tukang"], self.beni)
		self.terima(self.lapor(dipan, first, 1))
		card = self.call("pic@x", "withdraw_assignment", dipan, first["penugasan"], "Tukang sakit")
		self.assertEqual((card["qty_ditugaskan"], card["qty_belum_ditugaskan"], card["qty_diterima"]), (2, 1, 1))
		self.assertEqual(self.tugaskan(dipan, self.beni, 1)["status"], "Aktif")

	def test_sofa_satu_sales_order_satu_tukang(self):
		cards = [self.kartu(None, 1, "Set", jenis="Custom", model=None, sales_order="SO-1", sales_order_item=i) for i in ("I-SOFA1", "I-SOFA2")]
		self.tugaskan(cards[0], qty=1)
		self.tolak(Ditolak, "tukang berbeda", "pic@x", "assign_order", cards[1], self.beni, 1)
		self.assertEqual(self.tugaskan(cards[1], qty=1)["tukang"], self.andi)

	def test_bahan_keterampilan_dan_kapasitas_per_satuan(self):
		pesanan = self.kartu(siap=False)
		self.tolak(Ditolak, "bahan siap", "pic@x", "assign_order", pesanan, self.andi, 3)
		self.call("pic@x", "set_material", pesanan, "Siap", catatan="Kain cukup")
		self.tukang("Andi", "andi@x", name=self.andi, bisa_dipan=0)
		self.tolak(Ditolak, "mengerjakan dipan", "pic@x", "assign_order", pesanan, self.andi, 3)
		self.tukang("Andi", "andi@x", name=self.andi, kapasitas=[{"satuan": "Unit", "kapasitas": 4}])
		self.tugaskan(pesanan)
		other = self.kartu(qty=2)
		self.tolak(Ditolak, "5 Unit, melebihi kapasitas 4", "pic@x", "assign_order", other, self.andi, 2)
		self.tugaskan(self.kartu("Sofa", 6, "Dudukan"), qty=6)
		self.tugaskan(other, qty=2, izinkan_lebih=1)
		row = next(r for r in self.call("pic@x", "list_tukang") if r["name"] == self.andi)
		self.assertEqual(row["beban"], [{"satuan": "Dudukan", "sisa": 6, "kapasitas": None}, {"satuan": "Unit", "sisa": 5, "kapasitas": 4}])
		self.assertEqual(row["tugas_aktif"], 3)
		self.tolak(Ditolak, "Tarik atau selesaikan", "pic@x", "save_tukang", "Andi", "andi@x", name=self.andi, aktif=0)

	def test_kapasitas_dihitung_ulang_saat_penugasan_bersamaan(self):
		self.tukang("Andi", "andi@x", name=self.andi, kapasitas=[{"satuan": "Unit", "kapasitas": 3}])
		a, b = self.kartu(qty=3), self.kartu(qty=2)
		self.db.race("Inkasakti Tukang", lambda: self.api.assign_order(a, self.andi, 3, "bersamaan-1"))
		with self.assertRaisesRegex(Ditolak, "melebihi kapasitas"):
			self.call("pic@x", "assign_order", b, self.andi, 2)
		self.assertEqual(self.call("pic@x", "get_order", a)["status"], "Ditugaskan")
		self.assertEqual(self.call("pic@x", "get_order", b)["status"], "Antrean")

	def test_nonaktifkan_tukang_melihat_penugasan_bersamaan(self):
		pesanan = self.kartu()
		self.db.race("Inkasakti Tukang", lambda: self.api.assign_order(pesanan, self.andi, 3, "bersamaan-1"))
		with self.assertRaisesRegex(Ditolak, "Tarik atau selesaikan"):
			self.tukang("Andi", "andi@x", name=self.andi, aktif=0)
		self.assertEqual(self.db.committed["Inkasakti Tukang", self.andi].aktif, 1)

	def test_penugasan_ditolak_bila_sales_order_tidak_berjalan(self):
		args = dict(jenis="Custom", model=None, sales_order="SO-1", sales_order_item="I-DIPAN")
		pesanan = self.kartu(None, 3, "Unit", **args)
		ubah = lambda **kw: self.db.request(self.db.set_value, "Sales Order", "SO-1", kw)
		for docstatus, status in ((2, "Cancelled"), (1, "Closed"), (0, "Draft")):
			ubah(docstatus=docstatus, status=status)
			self.tolak(Ditolak, "SO-1 belum disubmit", "pic@x", "assign_order", pesanan, self.andi, 3)
		ubah(docstatus=1, status="To Deliver and Bill")
		# Pembatalan yang selesai saat permintaan ini menunggu kunci Sales Order.
		batal = lambda: self.db.set_value("Sales Order", "SO-1", {"docstatus": 2, "status": "Cancelled"})
		self.db.race("Sales Order", batal)
		with self.assertRaisesRegex(Ditolak, "SO-1 belum disubmit"):
			self.tugaskan(pesanan)
		ubah(docstatus=1, status="To Deliver and Bill")
		self.db.race("Sales Order", batal)
		with self.assertRaisesRegex(Ditolak, "SO-1 belum disubmit"):
			self.kartu("Sofa", 1, "Set", **{**args, "sales_order_item": "I-SOFA1"})

	def test_custom_membaca_sales_order_dan_menolak_baris_ganda(self):
		args = dict(jenis="Custom", sales_order="SO-1", sales_order_item="I-DIPAN", satuan="Unit")
		self.tolak(Ditolak, "sama dengan pesanan", "pic@x", "create_order", qty=2, **args)
		card = self.call("pic@x", "create_order", qty=3, **args)
		self.assertEqual((card["model"], card["customer"], card["kain"], str(card["tanggal_target"]), card["pic"]),
			("Dipan Box", "Budi", "Rivoli", "2027-01-20", "pic@x"))
		self.assertEqual(card["spesifikasi"], "Kaki kayu")
		self.tolak(Ditolak, "sudah memiliki kartu", "pic@x", "create_order", qty=3, **args)
		self.call("pic@x", "cancel_order", card["name"], "Salah pilih")
		self.assertEqual(self.call("pic@x", "create_order", qty=3, **args)["status"], "Antrean")
		self.f.raw("Sales Order", "SO-CV", company="CV. Lain")
		self.tolak(Izin, "", "pic@x", "create_order", qty=3, **{**args, "sales_order": "SO-CV"})

	def test_baris_custom_bersamaan_dijaga_indeks_unik(self):
		args = dict(jenis="Custom", sales_order="SO-1", sales_order_item="I-DIPAN", satuan="Unit", qty=3)
		self.db.race("Sales Order", lambda: self.api.create_order(client_key="bersamaan-1", **args))
		with self.assertRaises(pesanan_db.UniqueValidationError):
			self.call("pic@x", "create_order", **args)
		self.assertEqual(len(self.call("pic@x", "list_board")), 1)

	def test_ready_stock_tanpa_pelanggan_atau_sales_order(self):
		self.tolak(Ditolak, "tanpa Sales Order", "pic@x", "create_order", "Ready Stock", "Unit", 1, kategori="Dipan", model="Box", sales_order="SO-1")
		card = self.call("pic@x", "get_order", self.kartu())
		self.assertFalse(card["customer"] or card["sales_order"] or card["sales_order_item"])

	def test_jumlah_dan_kunci_tidak_valid_ditolak(self):
		pesanan = self.kartu()
		tugas = self.tugaskan(pesanan)
		baris = tugas["baris"][0]["baris"]
		for qty in (-1, 1.5, True, float("nan"), None, "x"):
			self.tolak(Ditolak, "", "andi@x", "report_result", pesanan, tugas["penugasan"], [{"baris": baris, "qty": qty}])
		for hasil in ([], [{"baris": baris, "qty": 0}], [{"baris": "lain", "qty": 1}], [{"baris": baris, "qty": 1}] * 2, "bukan json", {}):
			self.tolak(Ditolak, "", "andi@x", "report_result", pesanan, tugas["penugasan"], hasil)
		for key in ("pendek", "ada spasi di sini", "x" * 141):
			self.tolak(Ditolak, "client_key", "andi@x", "set_stage", pesanan, tugas["penugasan"], "Jahit", key=key)

	def test_kendala_dicatat_lalu_diselesaikan(self):
		pesanan = self.kartu()
		tugas = self.tugaskan(pesanan)["penugasan"]
		self.call("andi@x", "report_issue", pesanan, tugas, "Bahan", "Kain kurang 2 meter")
		self.assertTrue(self.call("pic@x", "list_board")[0]["ada_kendala"])
		card = self.call("pic@x", "resolve_issue", pesanan, tugas, catatan="Kain datang")
		self.assertFalse(card["ada_kendala"])
		self.assertEqual([r["aksi"] for r in card["riwayat"][:2]], ["Kendala selesai", "Lapor kendala"])


class KesiapanTests(Base):
	def setUp(self):
		super().setUp()
		self.kesiapan = importlib.import_module("inkasakti_theme.pesanan.kesiapan")

	def flag(self):
		return self.db.committed["Sales Order", "SO-1"].custom_ik_siap_kirim

	def siap(self, **kw):
		self.db.begin()
		return self.kesiapan.delivery_ready("SO-1", **kw)

	def custom(self, item, qty, satuan):
		return self.kartu(None, qty, satuan, jenis="Custom", model=None, sales_order="SO-1", sales_order_item=item)

	def penuhi(self, pesanan, qty):
		return self.terima(self.lapor(pesanan, self.tugaskan(pesanan, qty=qty), qty))

	def test_siap_kirim_hanya_setelah_semua_baris_diterima(self):
		self.db.committed["Sales Order", "SO-1"]["custom_ik_siap_kirim"] = 1
		self.assertIsNone(self.siap())
		self.db.committed["Sales Order Item", "I-SOFA2"]["custom_ik_spesifikasi"] = None  # kategori hanya dari item group
		dipan = self.custom("I-DIPAN", 3, "Unit")
		self.assertEqual(self.flag(), 0)
		self.penuhi(dipan, 3)
		self.assertIs(self.siap(), False)  # dua sofa belum punya kartu
		self.penuhi(self.custom("I-SOFA1", 1, "Set"), 1)
		self.assertEqual((self.flag(), self.siap()), (0, False))  # I-SOFA2 masih tanpa kartu
		card = self.penuhi(self.custom("I-SOFA2", 6, "Dudukan"), 6)
		self.assertIs(self.siap(), True)
		self.assertEqual(self.flag(), 1)
		self.call("likfaida@x", "cancel_receipt", card["penerimaan"][0]["name"], "Salah")
		self.assertEqual((self.flag(), self.siap(for_update=True)), (0, False))

	def test_pesanan_campuran_lolos_gerbang_tanpa_tanda_otomatis(self):
		for name in ("I-SOFA1", "I-SOFA2"):
			self.f.raw("Sales Order Item", name, parent="SO-1", parenttype="Sales Order", qty=1.0, custom_ik_spesifikasi='{"kategori": "Kasur"}')
		self.penuhi(self.custom("I-DIPAN", 3, "Unit"), 3)
		self.assertIs(self.siap(), True)
		self.assertEqual(self.flag(), 0)

	def test_jumlah_sales_order_dinaikkan_menahan_kirim(self):
		for name in ("I-SOFA1", "I-SOFA2"):
			del self.db.committed["Sales Order Item", name]
		naik = lambda qty: self.db.set_value("Sales Order Item", "I-DIPAN", "qty", qty)
		pesanan = self.custom("I-DIPAN", 3, "Unit")
		laporan = self.lapor(pesanan, self.tugaskan(pesanan), 3)
		self.db.race("Sales Order", lambda: naik(4.0))  # dinaikkan saat ACC menunggu kunci
		self.terima(laporan)
		self.assertEqual((self.flag(), self.siap()), (0, False))
		self.db.request(naik, 3.0)
		self.assertIs(self.siap(), True)
		self.db.request(naik, 5.0)
		self.assertIs(self.siap(for_update=True), False)

	def test_dudukan_tidak_dibandingkan_dengan_jumlah_sales_order(self):
		for name in ("I-DIPAN", "I-SOFA2"):
			del self.db.committed["Sales Order Item", name]
		self.db.request(self.db.set_value, "Sales Order Item", "I-SOFA1", "qty", 8.0)
		self.penuhi(self.custom("I-SOFA1", 6, "Dudukan"), 6)
		self.assertEqual((self.flag(), self.siap()), (1, True))

	def test_sync_membaca_tanda_terbaru_setelah_kunci(self):
		pesanan = self.custom("I-DIPAN", 3, "Unit")
		tugas = self.tugaskan(pesanan)["penugasan"]
		self.db.race("Sales Order", lambda: self.db.set_value("Sales Order", "SO-1", "custom_ik_siap_kirim", 1))
		self.call("pic@x", "withdraw_assignment", pesanan, tugas, "Ganti")
		self.assertEqual(self.flag(), 0)

	def test_sales_order_dengan_kartu_aktif_tidak_dapat_dibatalkan(self):
		batal = lambda **kw: self.db.request(self.kesiapan.validate_sales_order_cancel, D(name="SO-1", custom_ik_jenis_pesanan="Custom", **kw))
		batal()
		pesanan = self.custom("I-DIPAN", 3, "Unit")
		self.db.locks.clear()
		with self.assertRaisesRegex(Ditolak, "Batalkan kartu produksi terkait sebelum membatalkan Sales Order."):
			batal()
		self.assertEqual(self.db.locks, ["Sales Order", "Inkasakti Pesanan Produksi"])
		self.db.request(self.kesiapan.validate_sales_order_cancel, D(name="SO-1", custom_ik_jenis_pesanan="Standar"), "before_cancel")
		self.call("pic@x", "cancel_order", pesanan, "Pelanggan batal")
		batal()

	def test_sales_order_dikunci_sebelum_kartu(self):
		dipan = self.custom("I-DIPAN", 3, "Unit")
		laporan = self.lapor(dipan, self.tugaskan(dipan), 3)
		self.db.locks.clear()
		self.terima(laporan)
		self.assertLess(self.db.locks.index("Sales Order"), self.db.locks.index("Inkasakti Pesanan Produksi"))


class AksesTests(Base):
	def test_acc_hanya_penerima_hasil_dengan_role_atau_istimewa(self):
		pesanan = self.kartu(qty=5)
		tugas = self.tugaskan(pesanan, qty=5)
		laporan = self.lapor(pesanan, tugas, 5)
		one = [{"baris": tugas["baris"][0]["baris"], "qty": 1}]
		for user in ("pic@x", "andi@x", "akun@x", "lain@x", "Guest"):
			self.tolak(Izin, "", user, "accept_result", laporan, hasil=one)
		self.terima(laporan, one)
		self.terima(laporan, one, user="tester@x")
		self.terima(laporan, one, user="Administrator")
		log = [r for r in self.call("pic@x", "get_order", pesanan)["riwayat"] if r["aksi"] == "Terima hasil"]
		self.assertEqual([r["oleh"] for r in log], ["Administrator", "tester@x", "likfaida@x"])
		del self.db.committed["Has Role", "HR-likfaida@x"]
		self.tolak(Izin, "", "likfaida@x", "accept_result", laporan, hasil=one)
		self.f.raw("Inkasakti Pesanan Settings", "Inkasakti Pesanan Settings", penerima_hasil=None)
		self.tolak(Izin, "", "pic@x", "accept_result", laporan, hasil=one)

	def test_tukang_hanya_melihat_dan_mengubah_tugas_sendiri(self):
		pesanan = self.kartu(foto_data_url=jpeg())
		mine, other = self.tugaskan(pesanan, qty=2), self.tugaskan(pesanan, self.beni, 1)
		laporan = self.lapor(pesanan, mine, 1, foto_data_url=jpeg())
		cards = self.call("andi@x", "my_tasks")
		self.assertEqual([t["tukang"] for t in cards[0]["penugasan"]], [self.andi])
		self.assertFalse({"customer", "pic", "pic_nama", "status_upah"} & set(cards[0]))
		self.assertEqual(self.call("beni@x", "my_tasks")[0]["laporan"], [])
		hasil = [{"baris": mine["baris"][0]["baris"], "qty": 1}]
		self.tolak(Izin, "", "beni@x", "report_result", pesanan, mine["penugasan"], hasil)
		self.tolak(Izin, "", "beni@x", "set_stage", pesanan, mine["penugasan"], "Jahit")
		self.tolak(Izin, "", "beni@x", "resolve_issue", pesanan, mine["penugasan"])
		self.tolak(Ditolak, "tidak dikenal", "beni@x", "report_result", pesanan, other["penugasan"], hasil)
		for name, args in (("get_order", [pesanan]), ("list_board", []), ("list_tukang", []), ("list_reports", []), ("preview_recap", []),
				("list_recaps", []), ("list_manajer", [])):
			self.tolak(Izin, "", "andi@x", name, *args)
		werkzeug = D(Response=lambda data, mimetype: D(data=data, mimetype=mimetype, headers={}))
		with patch.dict(sys.modules, {"werkzeug.wrappers": werkzeug}):
			for user in ("andi@x", "pic@x"):
				photo = self.call(user, "get_photo", "laporan", laporan)
				self.assertEqual((photo.mimetype, photo.headers["X-Content-Type-Options"]), ("image/jpeg", "nosniff"))
			self.assertTrue(self.call("beni@x", "get_photo", "pesanan", pesanan).data)
			for user in ("beni@x", "lain@x", "akun@x", "Guest"):
				self.tolak(Izin, "", user, "get_photo", "laporan", laporan)
			self.tolak(Izin, "", "pic@x", "get_photo", "User", "andi@x")
		self.assertTrue(all(r.is_private for (kind, _), r in self.db.committed.items() if kind == "File"))

	def test_pic_aktif_dan_pengalihan(self):
		self.assertEqual([r["user"] for r in self.call("pic@x", "list_manajer")], ["likfaida@x", "pic@x"])
		pesanan = self.kartu(siap=False)
		self.tolak(Izin, "PIC lain", "likfaida@x", "set_material", pesanan, "Siap")
		for user in ("keluar@x", "tester@x", "andi@x", ""):
			self.tolak(Ditolak, "PIC aktif", "pic@x", "delegate_order", pesanan, user)
		card = self.call("likfaida@x", "delegate_order", pesanan, "likfaida@x", alasan="PIC cuti")
		self.assertEqual((card["pic"], card["riwayat"][0]["detail"]), ("likfaida@x", "pic@x ke likfaida@x. PIC cuti"))
		self.tolak(Izin, "PIC lain", "pic@x", "set_material", pesanan, "Siap")
		self.tolak(Ditolak, "PIC aktif", "tester@x", "create_order", "Ready Stock", "Unit", 1, kategori="Dipan", model="Box")

	def test_boot_dan_profil_tukang(self):
		self.assertEqual([k for k, v in self.call("andi@x", "get_boot")["roles"].items() if v], ["tukang"])
		self.assertEqual([k for k, v in self.call("likfaida@x", "get_boot")["roles"].items() if v], ["manajer", "penerima_hasil"])
		self.assertEqual(str(self.call("tester@x", "get_boot")["sabtu"]), "2027-01-09")
		for user in ("lain@x", "Guest"):
			self.tolak(Izin, "", user, "get_boot")
		self.tolak(Ditolak, "profil tukang lain", "pic@x", "save_tukang", "Andi 2", "andi@x")
		self.tolak(Ditolak, "Minta System Manager", "pic@x", "save_tukang", "Lain", "lain@x")
		self.tukang("Andi", "andi@x", name=self.andi, aktif=0)
		self.tolak(Izin, "belum terhubung", "andi@x", "my_tasks")


class UlangTests(Base):
	def twice(self, user, name, /, *args, **kw):
		key = f"ulang-{name}"
		first = self.call(user, name, *args, key=key, **kw)
		state = dict(self.db.committed)
		again = self.call(user, name, *args, key=key, **kw)
		self.assertEqual(first, again, name)
		self.assertEqual(state, self.db.committed, name)
		return first

	def test_setiap_mutasi_diulang_tanpa_efek_ganda(self):
		pesanan = self.kartu()
		tugas = self.twice("pic@x", "assign_order", pesanan, self.andi, 3, tarif=250000)["penugasan"][0]
		hasil = [{"baris": tugas["baris"][0]["baris"], "qty": 3}]
		laporan = self.twice("andi@x", "report_result", pesanan, tugas["penugasan"], hasil)["laporan"][0]["name"]
		self.twice("likfaida@x", "accept_result", laporan)
		rekap = self.twice("pic@x", "create_recap", "2027-01-09")
		self.twice("pic@x", "request_funds", rekap["name"])
		self.twice("akun@x", "record_funds", rekap["name"], 400000)
		paid = self.twice("pic@x", "pay_tukang", rekap["slip"][0]["name"], 300000)
		self.assertEqual((paid["dibayar"], len(paid["slip"][0]["pembayaran"])), (300000, 1))

	def test_kunci_milik_aksi_atau_pengguna_lain_ditolak(self):
		pesanan = self.kartu()
		self.call("pic@x", "delegate_order", pesanan, "pic@x", key="kunci-sama")
		self.tolak(Ditolak, "permintaan lain", "pic@x", "set_material", pesanan, "Siap", key="kunci-sama")
		self.tolak(Ditolak, "permintaan lain", "likfaida@x", "delegate_order", pesanan, "pic@x", key="kunci-sama")

	def test_permintaan_kembar_bersamaan_membaca_hasil_pertama(self):
		pesanan = self.kartu()
		laporan = self.lapor(pesanan, self.tugaskan(pesanan), 3)
		self.db.race("Inkasakti Pesanan Log", lambda: self.api.accept_result(laporan, "kembar-0001"))
		card = self.call("likfaida@x", "accept_result", laporan, key="kembar-0001")
		self.assertEqual((card["qty_diterima"], len(card["penerimaan"])), (3, 1))

	def test_kunci_gagal_dapat_dipakai_lagi(self):
		pesanan = self.kartu(siap=False)
		self.tolak(Ditolak, "bahan siap", "pic@x", "assign_order", pesanan, self.andi, 3, key="coba-lagi-1")
		self.call("pic@x", "set_material", pesanan, "Siap")
		self.assertEqual(self.call("pic@x", "assign_order", pesanan, self.andi, 3, key="coba-lagi-1")["status"], "Ditugaskan")

	def test_dua_acc_bersamaan_tidak_menerima_dua_kali(self):
		pesanan = self.kartu()
		laporan = self.lapor(pesanan, self.tugaskan(pesanan), 2)
		self.db.race("Inkasakti Pesanan Produksi", lambda: self.api.accept_result(laporan, "acc-pertama"))
		with self.assertRaisesRegex(Ditolak, "sudah diputuskan"):
			self.call("likfaida@x", "accept_result", laporan)
		self.assertEqual(self.call("pic@x", "get_order", pesanan)["qty_diterima"], 2)


if __name__ == "__main__":
	unittest.main()

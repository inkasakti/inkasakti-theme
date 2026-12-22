"""Pengaturan Pesanan: jadwal, aturan produksi, peran, tester aplikasi, dan ubah pengaturan dari /pesanan."""

import datetime as dt
import importlib
import unittest

from tests import pesanan_db
from tests.test_pesanan import Base as PesananBase, Ditolak, Izin, jpeg

DOCTYPE = "Inkasakti Pesanan Settings"


class PengaturanTests(PesananBase):
	def atur(self, user="pic@x", **values):
		return self.call(user, "update_settings", **values)

	def simpan(self, **values):
		"""Seperti System Manager menyimpan di Desk."""
		doc = self.db.committed[DOCTYPE, DOCTYPE]
		self.f.raw(DOCTYPE, DOCTYPE, **{**{k: v for k, v in doc.items() if k not in ("doctype", "name")}, **values})

	# --- jadwal ---

	def test_hari_pembayaran_dari_sabtu_ke_jumat(self):
		self.selesai()
		boot = self.call("pic@x", "get_boot")
		self.assertEqual((boot["hari_pembayaran"], str(boot["tanggal_rekap"]), boot["sabtu"]), ("Sabtu", "2027-01-09", boot["tanggal_rekap"]))
		self.assertEqual(str(boot["tanggal_rekap_terakhir"]), "2027-01-09")
		rekap = self.call("pic@x", "create_recap", "2027-01-09", key="rekap-sabtu")
		self.atur(hari_pembayaran="Jumat")
		self.assertEqual(self.call("pic@x", "create_recap", "2027-01-09", key="rekap-sabtu")["name"], rekap["name"])
		boot = self.call("pic@x", "get_boot")
		self.assertEqual((boot["hari_pembayaran"], str(boot["tanggal_rekap"]), str(boot["sabtu"])), ("Jumat", "2027-01-15", "2027-01-15"))
		self.assertEqual(str(boot["tanggal_rekap_terakhir"]), "2027-01-08")
		self.selesai()
		self.f.clock.now = dt.datetime(2027, 1, 15, 17, 0)
		self.tolak(Ditolak, "hari Jumat", "pic@x", "create_recap", "2027-01-09")
		self.assertEqual(self.call("pic@x", "create_recap", "2027-01-15")["total"], 500000)
		self.assertIn("Jumat 2027-01-15", [d.detail for (k, _), d in self.db.committed.items() if k == "Inkasakti Pesanan Log"][-1])

	def test_jam_tutup_wit_dan_perlakuan_terlambat(self):
		self.f.tz = 7  # situs di WIB; 17.00 WIT = 15.00 WIB
		self.atur(jam_tutup_rekap="17:00 WIT")
		self.f.clock.now = dt.datetime(2027, 1, 9, 14, 59)
		self.selesai()
		self.f.clock.now = dt.datetime(2027, 1, 9, 15, 0)
		self.selesai()
		self.assertEqual(self.call("pic@x", "preview_recap", "2027-01-09")["total"], 500000)
		self.atur(perlakuan_laporan_terlambat="Tetap Masuk Rekap Berjalan")
		self.assertEqual(self.call("pic@x", "preview_recap", "2027-01-09")["total"], 1000000)
		self.atur(perlakuan_laporan_terlambat="Masuk Periode Berikutnya")
		self.call("pic@x", "create_recap", "2027-01-09")
		self.assertEqual(self.call("pic@x", "preview_recap", "2027-01-16")["total"], 500000)

	def test_metode_bayar_sesuai_daftar(self):
		self.assertEqual(self.atur(daftar_metode_bayar=["QRIS", "Tunai"])["daftar_metode_bayar"], ["QRIS", "Tunai"])
		self.assertEqual(self.call("pic@x", "get_boot")["pilihan"]["metode_bayar"], ["QRIS", "Tunai"])
		self.selesai()
		rekap = self.call("pic@x", "create_recap", "2027-01-09")
		self.call("pic@x", "request_funds", rekap["name"])
		self.tolak(Ditolak, "Pilih: QRIS, Tunai", "akun@x", "record_funds", rekap["name"], 500000, metode="Transfer")
		self.call("akun@x", "record_funds", rekap["name"], 500000)
		slip = rekap["slip"][0]["name"]
		self.tolak(Ditolak, "Metode bayar tidak valid", "pic@x", "pay_tukang", slip, 1000, metode="Transfer")
		self.call("pic@x", "pay_tukang", slip, 1000)
		paid = self.call("pic@x", "pay_tukang", slip, 2000, metode="Tunai")
		self.assertEqual([p["metode"] for p in paid["slip"][0]["pembayaran"]], ["QRIS", "Tunai"])

	# --- produksi ---

	def test_tahap_kustom(self):
		self.atur(daftar_tahap_kerja="Antri, Rangka\nBusa,Rangka")
		self.assertEqual(self.call("pic@x", "get_boot")["pilihan"]["tahap"], ["Antri", "Rangka", "Busa"])
		pesanan = self.kartu()
		tugas = self.tugaskan(pesanan)
		self.assertEqual(tugas["tahap"], "Antri")
		self.tolak(Ditolak, "Tahap tidak valid", "andi@x", "set_stage", pesanan, tugas["penugasan"], "Potong")
		self.tolak(Ditolak, "sudah dimulai", "andi@x", "set_stage", pesanan, tugas["penugasan"], "Antri")
		# Mengganti nama tahap awal tidak membuat tugas yang belum mulai menjadi "Dikerjakan".
		self.atur(daftar_tahap_kerja=["Belum", "Rangka"])
		self.assertEqual(self.call("pic@x", "set_material", pesanan, "Siap")["status"], "Ditugaskan")
		card = self.call("andi@x", "set_stage", pesanan, tugas["penugasan"], "Rangka")
		self.assertEqual((card["status"], card["penugasan"][0]["tahap"]), ("Dikerjakan", "Rangka"))

	def test_wajib_foto(self):
		self.atur(wajib_foto_referensi=1, wajib_foto_hasil=1)
		args = dict(jenis="Ready Stock", kategori="Dipan", model="Dipan RS", satuan="Unit", qty=1)
		self.tolak(Ditolak, "Foto referensi wajib", "pic@x", "create_order", **args)
		pesanan = self.call("pic@x", "create_order", foto_data_url=jpeg(), **args)["name"]
		self.call("pic@x", "set_material", pesanan, "Siap")
		tugas = self.tugaskan(pesanan, qty=1)
		self.tolak(Ditolak, "Foto hasil wajib", "andi@x", "report_result", pesanan, tugas["penugasan"], [{"baris": tugas["baris"][0]["baris"], "qty": 1}])
		self.assertTrue(self.lapor(pesanan, tugas, 1, foto_data_url=jpeg()))

	def test_sofa_boleh_dibagi_lalu_aturan_dinyalakan_lagi(self):
		self.atur(satu_tukang_per_sofa=0)
		sofa = self.kartu("Sofa", 5, "Dudukan")
		first = self.tugaskan(sofa, qty=2)
		self.assertEqual(self.tugaskan(sofa, self.beni, 1)["tukang"], self.beni)
		self.call("andi@x", "set_stage", sofa, first["penugasan"], "Potong")
		self.atur(satu_tukang_per_sofa=1)
		self.tolak(Ditolak, "tukang yang sama", "pic@x", "withdraw_assignment", sofa, first["penugasan"], "Ganti")
		self.tolak(Ditolak, "tukang berbeda", "pic@x", "assign_order", sofa, self.andi, 2)
		self.atur(satu_tukang_per_sofa=0)
		card = self.call("pic@x", "withdraw_assignment", sofa, first["penugasan"], "Ganti")
		self.assertEqual((card["qty_ditugaskan"], card["qty_belum_ditugaskan"]), (1, 4))

	# --- akses ---

	def test_tester_aplikasi_tanpa_role_erp(self):
		self.tolak(Izin, "belum memiliki akses", "lain@x", "get_boot")
		self.simpan(pengguna_tester_aplikasi=[{"user": "lain@x"}])
		self.assertTrue(all(self.call("lain@x", "get_boot")["roles"].values()))
		pesanan = self.kartu()
		self.terima(self.lapor(pesanan, self.tugaskan(pesanan), 3), user="lain@x")
		self.assertEqual(self.f.get_roles("lain@x"), ["Employee"])
		self.assertNotIn("lain@x", [r["user"] for r in self.call("pic@x", "list_manajer")])
		self.simpan(pengguna_tester_aplikasi=[{"user": "Guest"}])
		self.tolak(Izin, "belum memiliki akses", "Guest", "get_boot")

	def test_tabel_peran_mengganti_role_bawaan(self):
		self.simpan(peran_manajer_pesanan=[{"role": "Employee"}], peran_accounting=[{"role": "Employee"}], penerima_hasil="lain@x")
		roles = self.call("lain@x", "get_boot")["roles"]
		self.assertEqual(roles, {"manajer": True, "penerima_hasil": True, "tukang": False, "accounting": True, "istimewa": False})
		self.assertEqual([r["user"] for r in self.call("lain@x", "list_manajer")], ["lain@x"])
		for user in ("pic@x", "likfaida@x", "akun@x"):
			self.tolak(Izin, "belum memiliki akses", user, "get_boot")
		self.assertTrue(self.call("andi@x", "get_boot")["roles"]["tukang"])

	def test_acc_tidak_terbuka_saat_penerima_kosong(self):
		pesanan = self.kartu()
		laporan = self.lapor(pesanan, self.tugaskan(pesanan), 3)
		self.simpan(penerima_hasil=None)
		for user in ("likfaida@x", "pic@x"):
			self.tolak(Izin, "penerima hasil", user, "accept_result", laporan)

	# --- update_settings ---

	def test_ubah_pengaturan_idempoten_dan_tercatat(self):
		before = self.call("pic@x", "get_boot")["pengaturan"]
		self.assertEqual(before["desk_settings_url"], "/app/inkasakti-pesanan-settings")
		self.assertEqual((before["penerima_hasil"], before["satu_tukang_per_sofa"], before["jam_tutup_rekap"]), ("likfaida@x", True, ""))
		payload = {"hari_pembayaran": "Kamis", "jam_tutup_rekap": "9.30", "perlakuan_laporan_terlambat": "", "wajib_foto_referensi": 1, "wajib_foto_hasil": 0,
			"satu_tukang_per_sofa": 0, "satuan_default_dipan": "Set", "daftar_tahap_kerja": '["Mulai", "Selesai"]', "daftar_metode_bayar": "Tunai, QRIS"}
		result = self.atur(key="ubah-0001", cmd="inkasakti_theme.pesanan.api.update_settings", **payload)
		self.assertEqual(result, {**before, "hari_pembayaran": "Kamis", "jam_tutup_rekap": "09:30", "wajib_foto_referensi": True, "satu_tukang_per_sofa": False,
			"satuan_default_dipan": "Set", "daftar_tahap_kerja": ["Mulai", "Selesai"], "daftar_metode_bayar": ["Tunai", "QRIS"]})
		saved = self.db.committed[DOCTYPE, DOCTYPE]
		self.assertEqual((saved.daftar_tahap_kerja, saved.jam_tutup_rekap), ("Mulai\nSelesai", "09:30:00"))
		self.atur(hari_pembayaran="Rabu", jam_tutup_rekap="")
		again = self.atur(key="ubah-0001", **payload)  # ulangan lama tidak menimpa perubahan yang lebih baru
		self.assertEqual((again["hari_pembayaran"], again["jam_tutup_rekap"], again["satuan_default_dipan"]), ("Rabu", "", "Set"))
		details = [d.detail for (k, _), d in self.db.committed.items() if k == "Inkasakti Pesanan Log" and d.aksi == "Ubah pengaturan"]
		self.assertEqual(len(details), 2)
		self.assertIn("hari_pembayaran: Kamis ke Rabu", details[1])
		self.assertNotIn("satuan_default_dipan", details[1])

	def test_ubah_pengaturan_menolak_akses_field_terlindung_dan_nilai_salah(self):
		for user in ("andi@x", "akun@x", "lain@x", "Guest"):
			self.tolak(Izin, "Manajer Pesanan", user, "update_settings", hari_pembayaran="Jumat")
		for field in ("penerima_hasil", "peran_manajer_pesanan", "peran_tukang", "peran_accounting", "pengguna_tester_aplikasi", "owner"):
			self.tolak(Izin, "System Manager", "pic@x", "update_settings", hari_pembayaran="Jumat", **{field: "pic@x"})
		for field, value, pesan in (
			("hari_pembayaran", "Friday", "Pilih: Senin"), ("jam_tutup_rekap", "25:00", "Contoh: 17:00"), ("jam_tutup_rekap", "sore", "Contoh: 17:00"),
			("satuan_default_dipan", "Buah", "Pilih: Set"), ("daftar_tahap_kerja", ["Mulai"], "minimal 2"), ("daftar_metode_bayar", [1], "tidak valid"),
			("daftar_metode_bayar", "[rusak", "tidak valid"), ("daftar_tahap_kerja", ["a", "b" * 141], "Tahap kerja"),
		):
			with self.subTest(field=field, value=value):
				self.tolak(Ditolak, pesan, "pic@x", "update_settings", **{field: value})

	def test_formulir_desk_memakai_validasi_yang_sama(self):
		controller = importlib.import_module("inkasakti_theme.inkasakti_theme.doctype.inkasakti_pesanan_settings.inkasakti_pesanan_settings")
		doc = controller.InkasaktiPesananSettings(penerima_hasil="likfaida@x", jam_tutup_rekap=dt.timedelta(hours=9), daftar_tahap_kerja=" A \n\nB,A", daftar_metode_bayar="")
		doc.validate()
		self.assertEqual((doc.jam_tutup_rekap, doc.daftar_tahap_kerja, doc.daftar_metode_bayar, doc.penerima_hasil), ("9:00:00".zfill(8), "A\nB", "Tunai\nTransfer", "likfaida@x"))
		doc.daftar_tahap_kerja = "A"
		with self.assertRaisesRegex(Ditolak, "minimal 2"):
			doc.validate()

	def test_csrf_untuk_tamu(self):
		self.assertEqual(self.call("Guest", "get_csrf_token"), "csrf")

	# --- pemasangan ---

	def test_seed_tidak_menimpa_dan_membiarkan_acc_serta_tester_kosong(self):
		install = importlib.import_module("inkasakti_theme.pesanan.install")
		del self.db.committed[DOCTYPE, DOCTYPE]
		new = pesanan_db.Doc({"doctype": DOCTYPE, "name": DOCTYPE})
		get_single = self.f.get_single
		self.f.get_single = lambda name: get_single(name) if (name, name) in self.db.committed else new
		for role in ("Manajer Pesanan", "Tukang Borongan", "Accounting Pesanan", "Accounts Manager"):
			self.f.raw("Role", role, role_name=role)
		self.db.request(install.run)
		doc = self.db.committed[DOCTYPE, DOCTYPE]
		self.assertEqual((doc.hari_pembayaran, doc.satu_tukang_per_sofa, doc.daftar_metode_bayar), ("Sabtu", 1, "Tunai\nTransfer"))
		self.assertEqual([r["role"] for r in doc.peran_accounting], ["Accounting Pesanan", "Accounts Manager"])
		for field in ("penerima_hasil", "pengguna_tester_aplikasi", "tanggal_mulai_antrean", "gudang_bahan", "gudang_barang_jadi"):
			self.assertFalse(doc.get(field), field)

		self.simpan(hari_pembayaran="Jumat", satu_tukang_per_sofa=0, daftar_metode_bayar="", peran_tukang=[{"role": "Employee"}])
		before = dict(self.db.committed[DOCTYPE, DOCTYPE])
		self.db.request(install.run)
		self.assertEqual(dict(self.db.committed[DOCTYPE, DOCTYPE]), before)

		# Single lama yang hanya berisi penerima hasil: kolom yang belum pernah disimpan tetap mendapat nilai awal.
		self.f.raw(DOCTYPE, DOCTYPE, penerima_hasil="likfaida@x")
		self.db.request(install.run)
		doc = self.db.committed[DOCTYPE, DOCTYPE]
		self.assertEqual((doc.penerima_hasil, doc.satu_tukang_per_sofa, doc.hari_pembayaran), ("likfaida@x", 1, "Sabtu"))

	def test_field_acc_dan_akses_hanya_untuk_system_manager(self):
		meta = pesanan_db.SCHEMA[DOCTYPE]
		locked = {f["fieldname"] for f in meta["fields"] if f.get("permlevel") == 1}
		self.assertEqual(locked, {"penerima_hasil", "peran_manajer_pesanan", "peran_tukang", "peran_accounting", "pengguna_tester_aplikasi"})
		self.assertEqual({(p["role"], p.get("permlevel", 0)) for p in meta["permissions"] if p.get("write")},
			{("System Manager", 0), ("System Manager", 1), ("Manajer Pesanan", 0)})
		options = {f["fieldname"]: f.get("options") for f in meta["fields"]}
		self.assertEqual((options["peran_tukang"], options["pengguna_tester_aplikasi"]), ("Inkasakti HR Role", "Inkasakti HR User"))
		tahap = next(f for f in pesanan_db.SCHEMA["Inkasakti Penugasan"]["fields"] if f["fieldname"] == "tahap")
		self.assertEqual((tahap["fieldtype"], tahap["default"]), ("Data", "Belum Mulai"))


class AturanTests(unittest.TestCase):
	def test_tanggal_rekap_semua_hari(self):
		pesanan_db.setup()
		rules = importlib.import_module("inkasakti_theme.pesanan.rules")
		sabtu = dt.date(2027, 1, 9)
		self.assertEqual(rules.sabtu_pekan(sabtu), sabtu)
		for i, hari in enumerate(rules.HARI):
			for offset in range(7):
				start = sabtu + dt.timedelta(days=offset)
				result = rules.tanggal_rekap(start, hari)
				self.assertEqual(result.weekday(), i)
				self.assertTrue(0 <= (result - start).days < 7)
				terakhir = rules.tanggal_rekap_terakhir(start, hari)
				self.assertEqual(terakhir.weekday(), i)
				self.assertTrue(0 <= (start - terakhir).days < 7)
		self.assertEqual(rules.tanggal_rekap_terakhir(sabtu), sabtu)
		self.assertEqual(rules.tanggal_rekap_terakhir(dt.date(2027, 1, 15)), sabtu)
		self.assertEqual(rules.tanggal_rekap_terakhir(sabtu, "Rabu"), dt.date(2027, 1, 6))


if __name__ == "__main__":
	unittest.main()

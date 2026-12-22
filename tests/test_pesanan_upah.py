"""Rekap Sabtu, dana Accounting, pembayaran per tukang, serta pemasangan dan skema DocType Pesanan."""

import ast
import datetime as dt
import importlib
import unittest

from tests import pesanan_db
from tests.helpers import APP, load_hooks
from tests.test_pesanan import Base as PesananBase, Ditolak, Izin


class UpahTests(PesananBase):
	def test_dua_dari_tiga_dipan_dibayar_lalu_satu_pada_sabtu_berikutnya(self):
		pesanan, tugas = self.selesai()
		card = self.call("pic@x", "get_order", pesanan)
		self.assertEqual((card["status"], card["qty_diterima"], card["qty_sisa"], card["status_upah"]), ("Dikerjakan", 2, 1, "Belum Dibayar"))
		first = self.call("pic@x", "create_recap", "2027-01-09")
		self.assertEqual((first["total"], [b["qty"] for b in first["slip"][0]["baris"]]), (500000, [2]))
		self.call("pic@x", "request_funds", first["name"])
		self.call("akun@x", "record_funds", first["name"], 500000, referensi="BKK-1")
		paid = self.call("pic@x", "pay_tukang", first["slip"][0]["name"], 500000)
		self.assertEqual((paid["status_dana"], paid["status_bayar"], paid["sisa_bayar"], paid["dana_dipegang"]), ("Diterima", "Lunas", 0, 0))
		self.assertEqual(self.call("pic@x", "get_order", pesanan)["status_upah"], "Dibayar")

		self.f.clock.now += dt.timedelta(days=3)
		done = self.terima(self.lapor(pesanan, tugas, 1))
		self.assertEqual((done["status"], done["qty_sisa"], done["status_upah"]), ("Hasil Diverifikasi", 0, "Sebagian"))
		self.f.clock.now = dt.datetime(2027, 1, 16, 17, 0)
		second = self.call("pic@x", "create_recap", "2027-01-16")
		self.assertEqual((second["total"], second["slip"][0]["baris"][0]["qty"]), (250000, 1))
		self.assertEqual(self.call("pic@x", "get_recap", first["name"])["total"], 500000)
		earned = self.call("andi@x", "my_earnings")
		self.assertEqual((earned["belum_direkap"], len(earned["slip"])), ([], 2))

	def test_ekstra_dibayar_terpisah_dan_kartu_menunggu_ekstra(self):
		pesanan = self.kartu("Sofa", 5, "Dudukan")
		tugas = self.tugaskan(pesanan, qty=5, tarif=100000, ekstra=[{"uraian": "Bantal", "satuan": "Buah", "qty": 2, "tarif": 15000}])
		pokok, ekstra = (b["baris"] for b in tugas["baris"])
		card = self.terima(self.lapor(pesanan, tugas, 5))
		self.assertEqual((card["qty_diterima"], card["status"]), (5, "Dikerjakan"))
		card = self.terima(self.lapor(pesanan, tugas, [{"baris": ekstra, "qty": 2}, {"baris": pokok, "qty": 0}]))
		self.assertEqual(card["status"], "Hasil Diverifikasi")
		rekap = self.call("pic@x", "create_recap", "2027-01-09")
		self.assertEqual([(b["jenis"], b["satuan"], b["qty"], b["jumlah"]) for b in rekap["slip"][0]["baris"]],
			[("Pokok", "Dudukan", 5, 500000), ("Ekstra", "Buah", 2, 30000)])
		self.assertEqual(rekap["total"], sum(b["jumlah"] for b in rekap["slip"][0]["baris"]))

	def test_dua_rekap_bersamaan_mengalokasikan_sekali(self):
		self.selesai()
		self.db.race("Inkasakti Penerimaan Hasil", lambda: self.api.create_recap("2027-01-09", "rekap-pertama"))
		with self.assertRaisesRegex(Ditolak, "Tidak ada hasil"):
			self.call("likfaida@x", "create_recap", "2027-01-09")
		self.assertEqual([r["total"] for r in self.call("pic@x", "list_recaps")], [500000])

	def test_hasil_yang_commit_saat_menunggu_kunci_tetap_lengkap(self):
		pesanan = self.kartu()
		laporan = self.lapor(pesanan, self.tugaskan(pesanan), 3)

		def acc():
			self.f.session.user = "likfaida@x"
			return self.api.accept_result(laporan, "acc-terlambat")

		self.db.race("Inkasakti Penerimaan Hasil", acc)
		rekap = self.call("pic@x", "create_recap", "2027-01-09")
		self.assertEqual((rekap["total"], rekap["slip"][0]["baris"][0]["qty"]), (750000, 3))

	def test_alokasi_ganda_ditolak_indeks_unik(self):
		self.selesai()
		self.call("pic@x", "create_recap", "2027-01-09")
		receipt = next(k for k in self.db.committed if k[0] == "Inkasakti Penerimaan Hasil")
		self.db.committed[receipt].update(status="Diterima", slip=None)
		with self.assertRaises(pesanan_db.UniqueValidationError):
			self.call("pic@x", "create_recap", "2027-01-09")

	def test_rekap_dibatalkan_lalu_dibuat_ulang(self):
		self.selesai()
		first = self.call("pic@x", "create_recap", "2027-01-09")
		self.call("pic@x", "request_funds", first["name"])
		batal = self.call("pic@x", "cancel_recap", first["name"], "Tarif salah")
		self.assertEqual((batal["status_dana"], batal["status_bayar"], batal["sisa_bayar"]), ("Dibatalkan", "Dibatalkan", 0))
		self.assertEqual(self.call("andi@x", "my_earnings")["total_belum_direkap"], 500000)
		second = self.call("pic@x", "create_recap", "2027-01-09")
		self.assertEqual(second["total"], 500000)
		self.tolak(Ditolak, "tidak sedang menunggu", "akun@x", "record_funds", first["name"], 1)
		self.tolak(Ditolak, "melebihi sisa", "pic@x", "pay_tukang", first["slip"][0]["name"], 1)
		self.call("pic@x", "request_funds", second["name"])
		self.call("akun@x", "record_funds", second["name"], 1000)
		self.tolak(Ditolak, "sudah menerima dana", "pic@x", "cancel_recap", second["name"], "x")

	def test_dana_dan_pembayaran_terpisah_dan_dibatasi(self):
		self.selesai()
		pesanan = self.kartu()
		self.terima(self.lapor(pesanan, self.tugaskan(pesanan, self.beni, tarif=100000), 3, user="beni@x"))
		rekap = self.call("pic@x", "create_recap", "2027-01-09")
		self.assertEqual([(s["tukang"], s["total"]) for s in rekap["slip"]], [(self.andi, 500000), (self.beni, 300000)])
		andi, beni = (s["name"] for s in rekap["slip"])
		self.tolak(Ditolak, "tidak sedang menunggu", "akun@x", "record_funds", rekap["name"], 1)
		asked = self.call("pic@x", "request_funds", rekap["name"])
		self.assertEqual((asked["status_dana"], asked["status_bayar"], asked["sisa_dana"]), ("Diajukan", "Belum Dibayar", 800000))
		self.tolak(Ditolak, "tinggal 0", "pic@x", "pay_tukang", andi, 500000)
		self.tolak(Izin, "", "pic@x", "record_funds", rekap["name"], 800000)
		self.tolak(Izin, "", "akun@x", "pay_tukang", andi, 1)
		self.tolak(Ditolak, "melebihi sisa pengajuan", "akun@x", "record_funds", rekap["name"], 800001)
		for bad in (0, -1, float("nan"), True):
			self.tolak(Ditolak, "", "akun@x", "record_funds", rekap["name"], bad)
		funded = self.call("akun@x", "record_funds", rekap["name"], 600000, referensi="BKK-7")
		self.assertEqual((funded["status_dana"], funded["dana"][0]["penerima"], funded["dana"][0]["oleh"], funded["dana"][0]["referensi"]),
			("Diterima Sebagian", "pic@x", "akun@x", "BKK-7"))
		self.call("pic@x", "pay_tukang", andi, 500000)
		self.tolak(Ditolak, "melebihi sisa upah", "pic@x", "pay_tukang", andi, 1)
		self.tolak(Ditolak, "tinggal 100000", "pic@x", "pay_tukang", beni, 300000)
		part = self.call("pic@x", "pay_tukang", beni, 100000, penerima="Istri Beni")
		self.assertEqual((part["status_bayar"], part["sisa_bayar"], part["slip"][1]["sisa"], part["slip"][1]["pembayaran"][0]["penerima"]),
			("Sebagian", 200000, 200000, "Istri Beni"))
		self.assertEqual(self.call("beni@x", "my_earnings")["slip"][0]["status_bayar"], "Sebagian")
		self.call("akun@x", "record_funds", rekap["name"], 200000)
		self.assertEqual(self.call("pic@x", "pay_tukang", beni, 200000)["status_bayar"], "Lunas")
		self.assertFalse({"Payment Entry", "Journal Entry", "GL Entry", "Stock Entry"} & {k[0] for k in self.db.committed})

	def test_tarif_kosong_ditahan_dan_snapshot_tidak_berubah(self):
		pesanan = self.kartu()
		tugas = self.tugaskan(pesanan, tarif=0)
		baris = tugas["baris"][0]["baris"]
		self.terima(self.lapor(pesanan, tugas, 1))
		preview = self.call("pic@x", "preview_recap")
		self.assertEqual((preview["total"], len(preview["tarif_kosong"])), (0, 1))
		self.tolak(Ditolak, "Tidak ada hasil", "pic@x", "create_recap", "2027-01-09")
		card = self.call("pic@x", "set_rates", pesanan, [{"baris": baris, "tarif": 200000}])
		self.assertEqual((card["penerimaan"][0]["total"], card["penerimaan"][0]["tarif_kosong"]), (200000, 0))
		self.call("pic@x", "set_rates", pesanan, [{"baris": baris, "tarif": 300000}])
		self.terima(self.lapor(pesanan, tugas, 1))
		self.assertEqual(self.call("pic@x", "preview_recap", "2027-01-09")["total"], 500000)

	def test_batas_sabtu_wit(self):
		self.f.tz = 7  # situs di WIB; batas tetap akhir Sabtu WIT, yaitu 22.00 WIB
		self.f.clock.now = dt.datetime(2027, 1, 9, 21, 59)
		self.selesai()
		self.f.clock.now = dt.datetime(2027, 1, 9, 22, 0)  # Minggu 00.00 WIT
		self.selesai()
		self.tolak(Ditolak, "hari Sabtu", "pic@x", "create_recap", "2027-01-08")
		self.tolak(Ditolak, "sesudahnya", "pic@x", "create_recap", "2027-01-16")
		self.assertEqual(self.call("pic@x", "create_recap", "2027-01-09")["total"], 500000)
		preview = self.call("pic@x", "preview_recap")
		self.assertEqual((str(preview["tanggal"]), preview["total"]), ("2027-01-16", 500000))


class PemasanganTests(PesananBase):
	def test_hook_dan_role_tanpa_memberi_akses(self):
		hooks = load_hooks()
		for jobs in (hooks.after_install, hooks.after_migrate):
			self.assertIn("inkasakti_theme.pesanan.install.run", jobs)
		install = importlib.import_module("inkasakti_theme.pesanan.install")
		before = [k for k in self.db.committed if k[0] == "Has Role"]
		self.db.request(install.run)
		self.db.request(install.run)
		roles = {doc.role_name: doc.desk_access for (kind, _), doc in self.db.committed.items() if kind == "Role"}
		self.assertEqual(roles, {"Manajer Pesanan": 1, "Accounting Pesanan": 1, "Tester Pesanan": 1, "Tukang Borongan": 0})
		self.assertEqual([k for k in self.db.committed if k[0] == "Has Role"], before)

	def test_doctype_konsisten_dan_hanya_dapat_dibaca_di_desk(self):
		words = ("Pesanan", "Tukang", "Penugasan", "Laporan", "Penerimaan", "Rekap", "Slip", "Mutasi", "Hasil")
		metas = [m for n, m in pesanan_db.SCHEMA.items() if n.startswith("Inkasakti ") and n.split()[1] in words]
		self.assertEqual(len(metas), 14)
		for meta in metas:
			fields = [f["fieldname"] for f in meta["fields"]]
			self.assertEqual((meta["field_order"], len(set(fields))), (fields, len(fields)), meta["name"])
			for f in meta["fields"]:
				if f["fieldtype"] in ("Link", "Table") and f["options"].startswith("Inkasakti"):
					self.assertIn(f["options"], pesanan_db.SCHEMA)
			if not meta.get("istable") and not meta.get("issingle"):
				self.assertFalse([p for p in meta["permissions"] if p.get("write") or p.get("create") or p.get("delete")], meta["name"])
			folder = APP / "inkasakti_theme/doctype" / meta["name"].lower().replace(" ", "_")
			self.assertIn(f"class {meta['name'].replace(' ', '')}(Document)", (folder / (folder.name + ".py")).read_text())

	def test_endpoint_menyatakan_metode_tipe_dan_kunci(self):
		contract = (APP / "pesanan/contract.md").read_text(encoding="utf8")
		names = set()
		for path in (APP / "pesanan").glob("*.py"):
			for node in ast.walk(ast.parse(path.read_text(encoding="utf8"))):
				if not isinstance(node, ast.FunctionDef) or not hasattr(self.api, node.name):
					continue
				rule = next((ast.dump(d) for d in node.decorator_list if "whitelist" in ast.dump(d)), None)
				if not rule:
					continue
				names.add(node.name)
				self.assertIn("methods", rule, node.name)
				self.assertTrue(all(a.annotation for a in node.args.args), node.name)
				self.assertEqual("client_key" in [a.arg for a in node.args.args], "POST" in rule, node.name)
				self.assertIn(f"`{node.name}`", contract)
		self.assertEqual(len(names), 34)


if __name__ == "__main__":
	unittest.main()

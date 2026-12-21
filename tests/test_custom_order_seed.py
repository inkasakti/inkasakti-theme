"""Data impor awal produk custom (docs/custom_order/import): konsisten antar berkas dan cocok dengan foto daftar harga."""

import csv
import unittest
from pathlib import Path

DIR = Path(__file__).resolve().parent.parent / "docs" / "custom_order" / "import"

SOFA_NAMES = [
	"Sofa Premium", "Sofa Princess", "Sofa Boss Profil", "Sofa Boss Bantal", "Sofa Boss Tinggi",
	"Sofa Boss Tangan Lebar", "Sofa Boss Tinggi baru", "Sofa Boss Merauke", "Sofa Jaguar", "Sofa Retro",
	"Sofa Retro Sacco", "Sofa Retro Informist", "Sofa Retro Daun", "Sofa Luxoria", "Sofa Slavina & New Slavina",
	"Sofa Kancing Standar", "Sofa Kerang", "Sofa Kancing 1000/Mahkota", "Sofa Mahkota Mini", "Sofa BRI",
	"Sofa Tangan Love", "Sofa Tangan Bantal", "Sofa Reclining Lama & Baru", "Sofa Reclining 2 Patahan",
	"Sofa Reclining Extra Dakron", "Sofa Reclining Dakron 2 Patahan", "Sofa Saudi Kancing", "Sofa Saudi Polos",
	"Sofa Stool Bamboo", "Sofa Stool/puff Full Kancing", "Sofa Stool Strip Tanpa Kaki", "Sofa Stool Kancing/Tanpa Kancing",
	"Meja Tanam uk 100x50", "Meja + 1 Laci Uk 100x50", "Meja Tanam uk 80x80", "Meja bulat diameter 50 cm",
	"Bantal Uk 40x40 Spon", "Bantal Uk 50x60 Spon", "Bantal Uk 40x40 Dakron", "Bantal Uk 50x60 Dakron", "Bantal Bulat Dakron",
]
SOFA_LISTS = [
	"Custom Sofa | Kimmy-Clio", "Custom Sofa | Hummer-Brentwood-Hylos", "Custom Sofa | Legacy", "Custom Sofa | Rivoli",
	"Custom Sofa | Austin", "Custom Sofa | Navaro-Retro", "Custom Sofa | Capella",
]
PRICE_LISTS = set(SOFA_LISTS) | {"Custom Dipan | Kimmy", "Custom Dipan | Upgrade"}


def read(name):
	with open(DIR / name, encoding="utf-8", newline="") as f:
		return list(csv.DictReader(f))


class SeedTest(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		cls.attrs = read("01_colour.csv")
		cls.bahan = read("02_item_bahan.csv")
		cls.model = read("03_item_model.csv")
		cls.lists = read("04_price_list.csv")
		cls.prices = read("05_item_price.csv")
		cls.price = {(r["item_code"], r["price_list"]): int(r["price_list_rate"]) for r in cls.prices}

	def attribute_values(self, attribute):
		return [r for r in self.attrs if r["attribute"] == attribute]

	def test_files_are_utf8_lf_without_bom(self):
		for path in DIR.glob("*.csv"):
			raw = path.read_bytes()
			self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), path.name)
			self.assertNotIn(b"\r", raw, path.name)

	def test_price_rows_reference_known_items_and_lists(self):
		items = {r["item_code"] for r in self.bahan + self.model}
		lists = {r["price_list_name"] for r in self.lists}
		self.assertEqual(lists, PRICE_LISTS)
		for r in self.prices:
			self.assertIn(r["item_code"], items)
			self.assertIn(r["price_list"], lists | {"Harga Jual Standar"})
			self.assertGreater(int(r["price_list_rate"]), 0)
		self.assertEqual(len(self.price), len(self.prices), "baris harga ganda")

	def test_price_lists_are_selling_idr(self):
		for r in self.lists:
			self.assertEqual((r["selling"], r["buying"], r["currency"], r["enabled"]), ("1", "0", "IDR", "1"))

	def test_spot_prices_from_photo(self):
		p = self.price
		self.assertEqual(p[("CS-SOFA-PREMIUM", "Custom Sofa | Kimmy-Clio")], 1357000)
		self.assertEqual(p[("CS-SOFA-PREMIUM", "Custom Sofa | Capella")], 1857000)
		self.assertEqual({k[1]: v for k, v in p.items() if k[0] == "CS-SOFA-PRINCESS"}, {"Custom Sofa | Kimmy-Clio": 2935000, "Custom Sofa | Legacy": 3756000})
		reclining = {k[1]: v for k, v in p.items() if k[0] == "CS-SOFA-RECLINING-LAMA-BARU"}
		self.assertEqual(reclining, {pl: 4558000 for pl in SOFA_LISTS[:5]})
		self.assertEqual(p[("CS-DIPAN-QUEEN-CROWN-160", "Custom Dipan | Kimmy")], 7150000)
		self.assertEqual(p[("CS-DIPAN-KING-CROWN-200", "Custom Dipan | Upgrade")], 11289000)
		self.assertEqual(p[("CS-AKS-BANTAL-40X40-SPON", "Custom Sofa | Kimmy-Clio")], 76000)
		self.assertEqual(p[("CS-AKS-BANTAL-BULAT-DAKRON", "Custom Sofa | Capella")], 202000)

	def test_tambahan_prices(self):
		p = self.price
		std = "Harga Jual Standar"
		self.assertEqual(p[("CS-TAMBAH-DUDUKAN-TUNGGAL", std)], 112000)
		self.assertEqual(p[("CS-TAMBAH-LACI", std)], 952000)
		self.assertEqual(p[("CS-TAMBAH-KOLAM", std)], 636000)
		bongkar = {k[0]: v for k, v in p.items() if k[0].startswith("CS-BONGKAR-PASANG-") and k[1] == std}
		self.assertEqual(bongkar, {"CS-BONGKAR-PASANG-90": 385000, "CS-BONGKAR-PASANG-120": 510000, "CS-BONGKAR-PASANG-160": 636000, "CS-BONGKAR-PASANG-180": 765000, "CS-BONGKAR-PASANG-200": 890000})

	def test_uncertain_values_are_marked(self):
		notes = {(r["item_code"], r["price_list"]): r["catatan"] for r in self.prices}
		self.assertTrue(notes[("CS-DIPAN-THRONE-120", "Custom Dipan | Upgrade")])
		self.assertTrue(notes[("CS-BONGKAR-PASANG-160", "Harga Jual Standar")])

	def test_sofa_rows_match_photo(self):
		sofa = [r for r in self.model if r["item_group"] in ("Custom | Sofa", "Custom | Sofa Aksesori")]
		self.assertEqual([r["item_name"] for r in sofa], SOFA_NAMES)
		self.assertEqual(sum(r["item_group"] == "Custom | Sofa" for r in sofa), 28)
		for r in sofa:
			prefix = "CS-SOFA-" if r["item_group"] == "Custom | Sofa" else "CS-AKS-"
			self.assertTrue(r["item_code"].startswith(prefix), r["item_code"])
			self.assertEqual(r["is_stock_item"], "0")
			self.assertTrue(any(k[0] == r["item_code"] for k in self.price), r["item_code"])
		self.assertEqual(len({r["item_code"] for r in sofa}), 41)

	def test_dipan_templates_and_size_variants(self):
		dipan = [r for r in self.model if r["item_group"] == "Custom | Dipan"]
		templates = [r for r in dipan if r["has_variants"] == "1"]
		variants = [r for r in dipan if r["variant_of"]]
		self.assertEqual(len(templates), 9)
		self.assertEqual(len(variants), 54)
		sizes = {r["attribute_value"] for r in self.attribute_values("Size")}
		self.assertEqual(sizes, {"90", "100", "120", "160", "180", "200"})
		for t in templates:
			self.assertEqual(t["attributes.attribute"], "Size")
			own = [v for v in variants if v["variant_of"] == t["item_code"]]
			self.assertEqual(sorted(int(v["attributes.attribute_value"]) for v in own), [90, 100, 120, 160, 180, 200])
			for v in own:
				self.assertEqual(v["attributes.attribute"], "Size")
				self.assertEqual(v["item_code"], f"{t['item_code']}-{v['attributes.attribute_value']}")
				for pl in ("Custom Dipan | Kimmy", "Custom Dipan | Upgrade"):
					self.assertIn((v["item_code"], pl), self.price)
		self.assertIn("CS-DIPAN-MOLISS", {t["item_code"] for t in templates})

	def test_bahan_templates_and_colours(self):
		templates = [r for r in self.bahan if not r["variant_of"]]
		self.assertEqual(len(templates), 11)
		for t in templates:
			self.assertEqual((t["has_variants"], t["attributes.attribute"], t["is_stock_item"]), ("1", "Colour", "1"))
			self.assertEqual(t["item_group"], "Kain & Kulit")
		colours = {r["attribute_value"] for r in self.attribute_values("Colour")}
		counts = {}
		for v in (r for r in self.bahan if r["variant_of"]):
			self.assertEqual((v["attributes.attribute"], v["is_stock_item"]), ("Colour", "1"))
			self.assertIn(v["attributes.attribute_value"], colours)
			counts[v["variant_of"]] = counts.get(v["variant_of"], 0) + 1
		self.assertNotIn("KAIN-KIMMY", counts)
		self.assertNotIn("KAIN-LEGACY", counts)
		self.assertEqual((counts["KULIT-HUMMER"], counts["KULIT-AUSTIN"], counts["KAIN-RIVOLI"], counts["KULIT-NAVARO"], counts["KULIT-CAPELLA"]), (42, 30, 22, 9, 8))

	def test_attribute_file_is_append_only(self):
		# Hanya nilai baru; tanpa ID baris anak agar impor tidak bisa mengganti tabel nilai di ERP.
		self.assertEqual(list(self.attrs[0]), ["attribute", "attribute_value", "abbr"])
		self.assertEqual({r["attribute"] for r in self.attrs}, {"Colour", "Size"})
		existing = {"red", "green", "blue", "black", "white", "extra small", "small", "medium", "large", "extra large"}
		existing_abbr = {"red", "gre", "blu", "bla", "whi", "xs", "s", "m", "l", "xl"}
		for attribute in ("Colour", "Size"):
			rows = self.attribute_values(attribute)
			for field, taken in (("attribute_value", existing), ("abbr", existing_abbr)):
				values = [r[field].lower() for r in rows]
				self.assertTrue(all(values), field)
				self.assertEqual(len(values), len(set(values)), f"{attribute} {field} ganda")
				self.assertFalse(set(values) & taken, f"{attribute} {field} bentrok dengan nilai lama ERP")

	def test_every_variant_value_is_in_attribute_file(self):
		new = {(r["attribute"], r["attribute_value"]) for r in self.attrs}
		for v in (r for r in self.bahan + self.model if r["variant_of"]):
			self.assertIn((v["attributes.attribute"], v["attributes.attribute_value"]), new, v["item_code"])


BED_LISTS = ["Custom Springbed | Motif", "Custom Springbed | Knitting", "Custom Springbed | Latex 1.5", "Custom Springbed | Latex 2.5", "Custom Dipan Springbed", "Custom Kasur"]
KAIN = BED_LISTS[:4]
# (kode, Motif, Knitting, Latex 1.5, Latex 2.5) dari spec bagian 3.
JS_PRICES = {
	"JS 1": (2198000, 2805000, None, None), "JS 2": (2400000, 3005000, None, None),
	"JS 3": (2798000, 3404000, 4384000, 4500000), "JS 4": (3917000, 4614000, 5709000, 6055000),
	"JS 5": (4597000, 5384000, 6595000, 7058000), "JS 6": (5184000, 6393000, None, None),
	"JS 7": (5716000, 6925000, None, None), "JS 8": (6876000, 8030000, None, None),
	"JS 9": (5155000, 6057000, 7268000, 7905000),
}
# ukuran: (Single Bed Motif, Confy, Standar, Standar tanpa sandaran)
DIPAN_SB = {
	90: (2639000, None, 2146000, 1698000), 100: (2960000, None, 2345000, 1894000),
	120: (3600000, 5264000, 2714000, 2266000), 160: (4719000, 6977000, 3548000, 3100000),
	180: (5356000, 7812000, 4119000, 3671000), 200: (5838000, 8683000, 4655000, 4207000),
}
DIPAN_SB_TEMPLATES = ["CS-DIPAN-SB-SINGLE-BED-MOTIF", "CS-DIPAN-SB-CONFY", "CS-DIPAN-SB-STANDAR", "CS-DIPAN-SB-STANDAR-TANPA-SANDARAN"]
# Kasur harga biru (kode ERP, kelas, harga); 29 baris foto dikurangi KASUR_TIDAK_DI_ERP.
KASUR_FOTO = [
	("JD 00", 140000), ("JD 01", 165000), ("JD 02", 230000), ("JD 03", 306000), ("JD 04", 436000), ("JD 06", 506000),
	("JD 07", 706000), ("JD 1575 BS", 377000), ("JD 1175 BS", 294000), ("JD 1250 BS", 400000), ("JD 1255 BS", 565000), ("JD 1150 BS", 314000),
	("JD 43", 347000), ("JD 44", 494000), ("JD 45", 530000), ("JD 46", 577000), ("JD 47", 812000), ("JD 49", 930000),
	("JD 1250 SPR", 459000), ("JD 1255 SPR", 683000), ("JD 50", 1295000), ("JD 51", 1025000), ("JD 52", 1470000),
	("JD 53", 1835000), ("JD 54", 1618000), ("JD 57", 1506000), ("JD 1000 SPR", 426000), ("JD 9020 SPR", 665000), ("JD 1005 SPR", 735000),
]
KASUR_TIDAK_DI_ERP = {"JD 1150 BS", "JD 57"}
FOTO_KE_ERP = {"JD 1175 BS": "JD 1175", "JD 1250 BS": "JD 1250", "JD 1255 BS": "JD 1255", "JD 51": "JD 51 SPR", "JD 52": "JD 52 SPR", "JD 53": "JD 53 SPR", "JD 54": "JD 54 SPR"}
ERP_JS_JD = {
	"JS 1", "JS 2", "JS 3", "JS 4", "JS 5", "JS 6", "JS 7", "JS 8", "JS 9",
	"JD 00", "JD 01", "JD 02", "JD 03", "JD 04", "JD 06", "JD 07", "JD 1000 HQ", "JD 1000 SPR", "JD 1005 HQ", "JD 1005 SPR",
	"JD 1175", "JD 1250", "JD 1250 HQ", "JD 1250 SPR", "JD 1255", "JD 1255 HQ", "JD 1255 SPR", "JD 1575 BS", "JD 2005 HQ",
	"JD 40", "JD 41", "JD 43", "JD 44", "JD 45", "JD 46", "JD 47", "JD 49", "JD 50", "JD 51 SPR", "JD 52 SPR", "JD 53 SPR", "JD 54 SPR",
	"JD 71 HQ", "JD 73 HQ", "JD 74 HQ", "JD 75 HQ", "JD 76 HQ", "JD 77 HQ", "JD 79 HQ", "JD 80 HQ", "JD 81 HQ", "JD 82 HQ", "JD 83 HQ", "JD 84 HQ",
	"JD 85", "JD 86", "JD 9020 HQ", "JD 9020 SPR",
}


class BedSeedTest(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		cls.lists = read("07_price_list_bed.csv")
		cls.items = read("08_item_bed.csv")
		cls.prices = read("09_item_price_bed.csv")
		cls.price = {(r["item_code"], r["price_list"]): int(r["price_list_rate"]) for r in cls.prices}

	def rows(self, *lists):
		return [r for r in self.prices if r["price_list"] in lists]

	def test_headers_match_existing_files(self):
		for new, old in (("07_price_list_bed.csv", "04_price_list.csv"), ("08_item_bed.csv", "03_item_model.csv"), ("09_item_price_bed.csv", "05_item_price.csv")):
			self.assertEqual(list(read(new)[0]), list(read(old)[0]), new)

	def test_price_lists(self):
		self.assertEqual([r["price_list_name"] for r in self.lists], BED_LISTS)
		for r in self.lists:
			self.assertEqual((r["selling"], r["buying"], r["currency"], r["enabled"]), ("1", "0", "IDR", "1"))

	def test_items(self):
		templates = [r for r in self.items if r["has_variants"] == "1"]
		self.assertEqual([t["item_code"] for t in templates], DIPAN_SB_TEMPLATES)
		variants = [r for r in self.items if r["variant_of"]]
		self.assertEqual(len(variants), 6 * 4 - 2)
		for t in templates:
			self.assertEqual((t["item_group"], t["stock_uom"], t["is_stock_item"], t["attributes.attribute"]), ("Custom | Dipan Springbed", "Pcs", "0", "Size"))
			own = sorted(int(v["attributes.attribute_value"]) for v in variants if v["variant_of"] == t["item_code"])
			self.assertEqual(own, [120, 160, 180, 200] if t["item_code"].endswith("CONFY") else [90, 100, 120, 160, 180, 200])
		for v in variants:
			self.assertEqual((v["item_group"], v["stock_uom"], v["is_stock_item"], v["attributes.attribute"], v["has_variants"]), ("Custom | Dipan Springbed", "Pcs", "0", "Size", "0"))
			self.assertEqual(v["item_code"], f"{v['variant_of']}-{v['attributes.attribute_value']}")
		extra = [r for r in self.items if r["item_group"] == "Custom | Tambahan"]
		self.assertEqual([r["item_code"] for r in extra], ["CS-TAMBAH-SANDARAN-KAYU", "CS-TAMBAH-KANCING", "CS-TAMBAH-SINGLE-BED-KNITTING"])
		for r in extra:
			self.assertEqual((r["stock_uom"], r["is_stock_item"], r["has_variants"], r["variant_of"]), ("Pcs", "0", "0", ""))
		self.assertEqual(len(self.items), 4 + 22 + 3)
		self.assertEqual(len({r["item_code"] for r in self.items}), len(self.items))

	def test_springbed_prices(self):
		rows = self.rows(*KAIN)
		self.assertEqual(len(rows), 26)
		for kode, harga in JS_PRICES.items():
			for pl, h in zip(KAIN, harga):
				if h is None:
					self.assertNotIn((kode, pl), self.price, (kode, pl))
				else:
					self.assertEqual(self.price[(kode, pl)], h, (kode, pl))
		self.assertEqual(self.price[("JS 3", "Custom Springbed | Latex 1.5")], 4384000)
		self.assertEqual(self.price[("JS 8", "Custom Springbed | Knitting")], 8030000)
		self.assertEqual({pl: sum(r["price_list"] == pl for r in rows) for pl in KAIN}, dict(zip(KAIN, (9, 9, 4, 4))))

	def test_dipan_springbed_prices(self):
		rows = self.rows("Custom Dipan Springbed")
		self.assertEqual(len(rows), 22)
		for ukuran, harga in DIPAN_SB.items():
			for t, h in zip(DIPAN_SB_TEMPLATES, harga):
				key = (f"{t}-{ukuran}", "Custom Dipan Springbed")
				if h is None:
					self.assertNotIn(key, self.price)
				else:
					self.assertEqual(self.price[key], h, key)
		self.assertEqual(self.price[("CS-DIPAN-SB-CONFY-200", "Custom Dipan Springbed")], 8683000)

	def test_tambahan_prices(self):
		std = "Harga Jual Standar"
		self.assertEqual(self.price[("CS-TAMBAH-SANDARAN-KAYU", std)], 636000)
		self.assertEqual(self.price[("CS-TAMBAH-KANCING", std)], 636000)
		self.assertEqual(self.price[("CS-TAMBAH-SINGLE-BED-KNITTING", std)], 560000)
		self.assertEqual(len(self.rows(std)), 3)

	def test_kasur_prices(self):
		erp = {FOTO_KE_ERP.get(k, k): h for k, h in KASUR_FOTO if k not in KASUR_TIDAK_DI_ERP}
		self.assertEqual(len(KASUR_FOTO), 29)
		self.assertEqual(len(erp), 27)
		self.assertEqual({r["item_code"]: int(r["price_list_rate"]) for r in self.rows("Custom Kasur")}, erp)
		self.assertEqual(self.price[("JD 03", "Custom Kasur")], 306000)
		self.assertEqual(self.price[("JD 50", "Custom Kasur")], 1295000)
		self.assertFalse([r for r in self.rows("Custom Kasur") if r["item_code"].endswith("HQ")])

	def test_item_codes_exist(self):
		known = {r["item_code"] for r in self.items} | ERP_JS_JD | {"CS-TAMBAH-SANDARAN-KAYU"}
		for r in self.prices:
			self.assertIn(r["item_code"], known, r["item_code"])
			self.assertIn(r["price_list"], set(BED_LISTS) | {"Harga Jual Standar"})
		self.assertEqual(len(self.price), len(self.prices), "baris harga ganda")
		self.assertEqual(len(self.prices), 26 + 22 + 3 + 27)


if __name__ == "__main__":
	unittest.main()

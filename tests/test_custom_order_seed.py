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
			self.assertEqual(t["item_group"], "Kulit" if t["item_code"].startswith("KULIT-") else "Kain")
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


if __name__ == "__main__":
	unittest.main()

import re
import unittest

from PIL import Image

from tests.helpers import PUBLIC

HRMS = PUBLIC / "hrms"
YELLOW = (0xFF, 0xBA, 0x01)
NIGHT = (0x16, 0x15, 0x0F)
SPLASH = [
	"640-1136", "750-1334", "828-1792", "1125-2436", "1136-640", "1170-2532", "1179-2556", "1242-2208", "1242-2688",
	"1284-2778", "1290-2796", "1334-750", "1536-2048", "1620-2160", "1668-2224", "1668-2388", "1792-828", "2048-1536",
	"2048-2732", "2160-1620", "2208-1242", "2224-1668", "2388-1668", "2436-1125", "2532-1170", "2556-1179", "2688-1242",
	"2732-2048", "2778-1284", "2796-1290",
]


def near(a, b, tol=8):
	return all(abs(x - y) <= tol for x, y in zip(a, b))


class IconsTest(unittest.TestCase):
	def test_square_icons(self):
		for name, size in {"icon-192.png": 192, "icon-512.png": 512, "apple-180.png": 180, "favicon-196.png": 196}.items():
			im = Image.open(HRMS / name)
			self.assertEqual(im.size, (size, size), name)
			rgb = im.convert("RGB")
			self.assertTrue(near(rgb.getpixel((2, 2)), NIGHT), f"{name} corner")
			w = size
			yellow = sum(1 for y in range(0, w, 4) for x in range(0, w, 4) if near(rgb.getpixel((x, y)), YELLOW, 20))
			self.assertGreater(yellow, 10, f"{name} shows the yellow mark")

	def test_all_splash_sizes(self):
		for wh in SPLASH:
			w, h = map(int, wh.split("-"))
			im = Image.open(HRMS / f"apple-splash-{wh}.jpg").convert("RGB")
			self.assertEqual(im.size, (w, h), wh)
			self.assertTrue(near(im.getpixel((3, 3)), NIGHT), f"{wh} corner")
			self.assertTrue(near(im.getpixel((w // 2, h // 2)), YELLOW, 12), f"{wh} centre")

	def test_no_stray_files(self):
		expected = {f"apple-splash-{wh}.jpg" for wh in SPLASH} | {"icon-192.png", "icon-512.png", "apple-180.png", "favicon-196.png", "badge-96.png", "manifest.webmanifest"}
		self.assertEqual({p.name for p in HRMS.iterdir()}, expected)


if __name__ == "__main__":
	unittest.main()

import base64
import importlib
import io
import unittest

from PIL import Image

from tests import frappe_stub
from tests.helpers import load_app_module


def img_b64(fmt="JPEG", size=(64, 64)):
	buf = io.BytesIO()
	Image.new("RGB", size, (200, 150, 20)).save(buf, fmt)
	return base64.b64encode(buf.getvalue()).decode()


class ImagesTest(unittest.TestCase):
	def setUp(self):
		frappe_stub.install()
		load_app_module("brand")
		self.images = importlib.import_module("inkasakti_theme.selfie.images")

	def test_jpeg(self):
		content, ext = self.images.decode(img_b64("JPEG"))
		self.assertEqual(ext, "jpg")
		self.assertTrue(content.startswith(b"\xff\xd8"))

	def test_png(self):
		self.assertEqual(self.images.decode(img_b64("PNG"))[1], "png")

	def test_data_url(self):
		self.assertEqual(self.images.decode("data:image/jpeg;base64," + img_b64("JPEG"))[1], "jpg")

	def test_gif_rejected(self):
		with self.assertRaises(frappe_stub.ValidationError):
			self.images.decode(img_b64("GIF"))

	def test_not_an_image(self):
		with self.assertRaises(frappe_stub.ValidationError):
			self.images.decode(base64.b64encode(b"hello world").decode())

	def test_broken_base64(self):
		with self.assertRaises(frappe_stub.ValidationError):
			self.images.decode("@@not-base64@@")

	def test_empty(self):
		with self.assertRaises(frappe_stub.ValidationError):
			self.images.decode("")

	def test_too_large(self):
		big = base64.b64encode(b"\xff\xd8" + b"0" * (5 * 1024 * 1024 + 1)).decode()
		with self.assertRaises(frappe_stub.ValidationError) as ctx:
			self.images.decode(big)
		self.assertIn("5 MB", str(ctx.exception))

	def test_sha256(self):
		self.assertEqual(len(self.images.sha256(b"abc")), 64)


if __name__ == "__main__":
	unittest.main()

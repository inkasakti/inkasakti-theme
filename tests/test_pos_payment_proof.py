"""Foto bukti transfer dari terminal (data URL) disimpan sebagai File privat yang terlampir di faktur."""

import base64
import importlib
import io
import unittest

from PIL import Image

from tests import frappe_stub
from tests.helpers import load_app_module


def data_url(fmt="JPEG"):
	buf = io.BytesIO()
	Image.new("RGB", (40, 30), (10, 120, 200)).save(buf, fmt)
	return f"data:image/{fmt.lower()};base64," + base64.b64encode(buf.getvalue()).decode()


def invoice(*payments):
	return frappe_stub._dict(name="ACC-SINV-0001", payments=[frappe_stub._dict(p) for p in payments])


class ProofTests(unittest.TestCase):
	def setUp(self):
		frappe_stub.install()
		load_app_module("brand")
		for mod in ("inkasakti_theme.pos_payment.proof", "inkasakti_theme.selfie.images"):
			import sys
			sys.modules.pop(mod, None)
		self.proof = importlib.import_module("inkasakti_theme.pos_payment.proof")
		self.images = importlib.import_module("inkasakti_theme.selfie.images")

	def test_data_url_replaced_by_file_url(self):
		inv = invoice({"mode_of_payment": "Transfer BCA", "amount": 100000, "custom_ik_bukti_transfer": data_url()})
		self.proof.store_proofs(inv)
		url = inv.payments[0].custom_ik_bukti_transfer
		self.assertTrue(url.startswith("/private/files/bukti-transfer-bca-"))
		self.assertTrue(url.endswith(".jpg"))
		f = frappe_stub.FakeDoc.inserted[-1]
		self.assertEqual((f.doctype, f.is_private, f.attached_to_doctype, f.attached_to_name), ("File", 1, "Sales Invoice", "ACC-SINV-0001"))

	def test_existing_url_untouched(self):
		inv = invoice({"mode_of_payment": "Transfer BCA", "custom_ik_bukti_transfer": "/private/files/bukti-lama.jpg"}, {"mode_of_payment": "Cash"})
		self.proof.store_proofs(inv)
		self.assertEqual(inv.payments[0].custom_ik_bukti_transfer, "/private/files/bukti-lama.jpg")
		self.assertEqual(frappe_stub.FakeDoc.inserted, [])

	def test_invalid_image_throws(self):
		inv = invoice({"mode_of_payment": "Transfer BCA", "custom_ik_bukti_transfer": "data:image/jpeg;base64," + base64.b64encode(b"bukan gambar").decode()})
		with self.assertRaises(frappe_stub.ValidationError) as ctx:
			self.proof.store_proofs(inv)
		self.assertIn("bukti transfer", str(ctx.exception))

	def test_is_data_url(self):
		self.assertTrue(self.proof.is_data_url("data:image/jpeg;base64,AAAA"))
		self.assertFalse(self.proof.is_data_url("/private/files/a.jpg"))
		self.assertFalse(self.proof.is_data_url(None))

	def test_selfie_messages_unchanged(self):
		with self.assertRaises(frappe_stub.ValidationError) as ctx:
			self.images.decode("")
		self.assertEqual(str(ctx.exception), "Foto swafoto kosong.")

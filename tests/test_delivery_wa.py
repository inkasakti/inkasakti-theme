import unittest
from urllib.parse import parse_qs, urlsplit

from inkasakti_theme.delivery.wa import build_wa_url, normalize_id_phone


class WhatsAppTests(unittest.TestCase):
	def test_normalize_id_phone_variants(self):
		for phone in ("0812-3456-7890", "+62 812 3456 7890", "6281234567890"):
			self.assertEqual(normalize_id_phone(phone), "6281234567890")
		for phone in (None, "", "abc", "0812", "081234567890 ext 2", "+1 81234567890"):
			self.assertEqual(normalize_id_phone(phone), "")

	def url(self, template, sisa, phone="081234567890"):
		return build_wa_url(phone, template, customer="Ani & Ana", nota="SO/1", alamat="Jl. Mawar #2", sisa=sisa)

	def test_build_wa_url_encodes_nota_alamat_and_sisa(self):
		template = "Halo {customer}, pesanan nota {nota} sedang kami kirim ke {alamat}.{sisa_info} Mohon konfirmasi ya."
		url = self.url(template, 1986000)
		self.assertTrue(url.startswith("https://wa.me/6281234567890?text="))
		message = parse_qs(urlsplit(url).query)["text"][0]
		self.assertIn("Ani & Ana, pesanan nota SO/1 sedang kami kirim ke Jl. Mawar #2.", message)
		self.assertIn("Rp1.986.000", message)
		paid = parse_qs(urlsplit(self.url(template, 0)).query)["text"][0]
		self.assertEqual(paid, "Halo Ani & Ana, pesanan nota SO/1 sedang kami kirim ke Jl. Mawar #2. Mohon konfirmasi ya.")
		self.assertEqual(self.url(template, 0, None), "")

	def test_partial_templates_substitute_only_known_placeholders(self):
		for template, expected in (("{sisa}", "Rp1.986.000"), ("Nota {nota}", "Nota SO/1"), ("Pesanan {lain}", "Pesanan {lain}")):
			self.assertEqual(parse_qs(urlsplit(self.url(template, 1986000)).query)["text"], [expected])

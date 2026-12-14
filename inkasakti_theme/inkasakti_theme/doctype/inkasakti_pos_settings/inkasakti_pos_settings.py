import frappe
from frappe.model.document import Document
from frappe.utils import cint, flt


class InkasaktiPOSSettings(Document):
	def validate(self):
		rows = self.get("metode_bayar") or []
		seen = set()
		for row in rows:
			if row.get("mode_of_payment") in seen:
				frappe.throw(f"Metode bayar {row.get('mode_of_payment')} tercantum dua kali.")
			seen.add(row.get("mode_of_payment"))
		charging = self.get("aktifkan_biaya") is None or cint(self.get("aktifkan_biaya"))
		if charging and any(flt(row.get("biaya_persen")) > 0 for row in rows) and not self.get("akun_biaya"):
			frappe.throw("Isi Akun Biaya di Inkasakti POS Settings.")

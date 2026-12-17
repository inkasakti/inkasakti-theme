"""Perakitan dokumen ERP untuk pesanan custom."""

import frappe
from frappe import _

from inkasakti_theme.custom_order import settings


def validate_perjanjian(doc, method=None):
	"""Pesanan custom di atas batas wajib bertanda perjanjian tertulis."""
	if doc.get("custom_ik_jenis_pesanan") != "Custom" or doc.get("custom_ik_perjanjian_tertulis"):
		return
	batas = settings.load().batas_perjanjian
	if (doc.get("grand_total") or 0) > batas:
		frappe.throw(_("Pesanan custom di atas Rp{0} wajib memiliki perjanjian tertulis.").format(f"{int(batas):,}".replace(",", ".")))

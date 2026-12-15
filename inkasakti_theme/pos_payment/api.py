"""Aturan bayar untuk terminal /posapp (dibaca saat layar bayar dibuka, disimpan terminal untuk dipakai offline)."""

import frappe

from inkasakti_theme.pos_payment import settings


@frappe.whitelist()
def get_payment_rules() -> dict:
	if frappe.session.user == "Guest" or not frappe.has_permission("POS Profile", "read"):
		raise frappe.PermissionError
	return {**settings.as_client(settings.load()), "cash": settings.cash_modes()}

"""Foto bukti transfer dari terminal: data URL di baris pembayaran → File privat terlampir di faktur."""

import re

import frappe

from inkasakti_theme.selfie.images import decode, sha256

FIELD = "custom_ik_bukti_transfer"


def is_data_url(value) -> bool:
	return isinstance(value, str) and value.startswith("data:")


def _slug(text: str) -> str:
	return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-") or "metode"


def store_proofs(invoice) -> None:
	for row in invoice.get("payments") or []:
		value = row.get(FIELD)
		if not is_data_url(value):
			continue
		content, ext = decode(value, label="bukti transfer")
		file_doc = frappe.get_doc({
			"doctype": "File",
			"file_name": f"bukti-{_slug(row.get('mode_of_payment'))}-{sha256(content)[:12]}.{ext}",
			"content": content,
			"is_private": 1,
			"attached_to_doctype": "Sales Invoice",
			"attached_to_name": invoice.get("name"),
		}).insert(ignore_permissions=True)
		setattr(row, FIELD, file_doc.file_url)

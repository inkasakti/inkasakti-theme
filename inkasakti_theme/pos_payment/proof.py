"""Foto bukti transfer dari terminal: data URL → File privat terlampir di faktur atau Payment Entry pelunasan."""

import re

import frappe

from inkasakti_theme.selfie.images import decode, sha256

FIELD = "custom_ik_bukti_transfer"


def is_data_url(value) -> bool:
	return isinstance(value, str) and value.startswith("data:")


def _slug(text: str) -> str:
	return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-") or "metode"


def store_proof(value: str, mode_of_payment: str, doctype: str, name: str) -> str:
	content, ext = decode(value, label="bukti transfer")
	return frappe.get_doc({
		"doctype": "File",
		"file_name": f"bukti-{_slug(mode_of_payment)}-{sha256(content)[:12]}.{ext}",
		"content": content,
		"is_private": 1,
		"attached_to_doctype": doctype,
		"attached_to_name": name,
	}).insert(ignore_permissions=True).file_url


def store_proofs(invoice) -> None:
	for row in invoice.get("payments") or []:
		if is_data_url(row.get(FIELD)):
			setattr(row, FIELD, store_proof(row.get(FIELD), row.get("mode_of_payment"), "Sales Invoice", invoice.get("name")))

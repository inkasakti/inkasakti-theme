"""Pemasangan pengiriman yang aman dijalankan kembali saat migrasi."""

import json

import frappe

from inkasakti_theme.delivery.settings import (
	DEFAULT_KEPALA_ROLES,
	DEFAULT_TIM_ROLES,
	DEFAULT_VERIFIKATOR_ROLES,
	DEFAULT_WA_TEMPLATE,
	DOCTYPE,
)
from inkasakti_theme.pos_payment.install import WORKSPACE, add_workspace_link


def run() -> None:
	ensure_roles()
	install_fields()
	seed_settings()
	add_workspace_shortcuts()


def ensure_roles() -> None:
	for role in ("Kepala Pengiriman", "Tim Pengiriman"):
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role}).insert(ignore_permissions=True)


def install_fields() -> None:
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields({
		"Vehicle": [
			dict(fieldname="custom_ik_bbm_barcode", label="Barcode BBM", fieldtype="Attach Image",
				insert_after="fuel_type", no_copy=1),
			dict(fieldname="custom_ik_bbm_catatan", label="Catatan BBM", fieldtype="Data",
				insert_after="custom_ik_bbm_barcode"),
		],
		"Sales Order": [
			dict(fieldname="custom_ik_siap_kirim", label="Siap kirim", fieldtype="Check",
				insert_after="order_type", default="0", no_copy=1, allow_on_submit=1),
		],
		"Payment Entry": [
			dict(fieldname="custom_ik_ekspedisi_stop", label="Tujuan ekspedisi", fieldtype="Data",
				insert_after="mode_of_payment", read_only=1, no_copy=1),
		],
	}, update=True)


def seed_settings() -> None:
	doc = frappe.get_single(DOCTYPE)
	# Bedakan nilai bawaan DocType dari nilai yang sengaja dikosongkan admin.
	saved = frappe.db.get_singles_dict(DOCTYPE)
	changed = False
	for field, value in (
		("wilayah_pencarian_alamat", "Kota Jayapura\nKabupaten Jayapura"),
		("batas_gratis_ongkir_sentani", "Kali Bambar"),
	):
		if field not in saved and not doc.get(field):
			setattr(doc, field, value)
			changed = True
	for field, roles in (
		("peran_kepala_pengiriman", DEFAULT_KEPALA_ROLES),
		("peran_tim_pengiriman", DEFAULT_TIM_ROLES),
		("peran_verifikator_bayar", DEFAULT_VERIFIKATOR_ROLES),
	):
		if doc.get(field):
			continue
		for role in roles:
			if frappe.db.exists("Role", role):
				doc.append(field, {"role": role})
				changed = True

	if "default_fuel_uom" not in saved and doc.get("default_fuel_uom") in (None, "", "Litre"):
		doc.default_fuel_uom = next((u for u in ("Litre", "Liter", "Pcs") if frappe.db.exists("UOM", u)), None)
		changed = True
	if "tanggal_mulai_antrean" not in saved and not doc.get("tanggal_mulai_antrean"):
		doc.tanggal_mulai_antrean = frappe.utils.today()
		changed = True
	if "template_pesan_wa" not in saved and not doc.get("template_pesan_wa"):
		doc.template_pesan_wa = DEFAULT_WA_TEMPLATE
		changed = True
	if changed:
		doc.save(ignore_permissions=True)


def add_workspace_shortcuts() -> None:
	add_workspace_link(doctype=DOCTYPE, block_id="ik-delivery-settings")
	add_workspace_link(doctype="Inkasakti Ekspedisi", block_id="ik-ekspedisi")
	if not frappe.db.exists("Workspace", WORKSPACE):
		return
	ws = frappe.get_doc("Workspace", WORKSPACE)
	if any(row.get("url") == "/delivery" for row in ws.get("shortcuts") or []):
		return
	label = "Pengiriman / Delivery"
	ws.append("shortcuts", {"type": "URL", "url": "/delivery", "label": label})
	content = json.loads(ws.get("content") or "[]")
	content.append({"id": "ik-delivery", "type": "shortcut", "data": {"shortcut_name": label, "col": 3}})
	ws.content = json.dumps(content)
	ws.save(ignore_permissions=True)

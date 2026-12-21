"""Field kustom, isi awal aturan, dan link di workspace Inkasakti. Aman dijalankan berulang (after_migrate)."""

import json

import frappe

from inkasakti_theme.pos_payment.settings import DOCTYPE

WORKSPACE = "Inkasakti"
# (metode, wajib foto, biaya %, minimal total) — hanya dipakai bila tabel masih kosong
DEFAULT_RULES = (
	("QRIS", 0, 1, 0),
	("Debit BCA", 0, 0, 0),
	("Debit", 0, 0.1, 5000000),
	("Transfer BCA", 1, 0, 0),
	("Transfer BRI", 1, 0, 0),
	("Transfer Mandiri", 1, 0, 0),
	("FIF Transfer", 1, 0, 0),
)


def run():
	install_fields()
	seed_rules()
	add_workspace_link()


def install_fields():
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	common = {"read_only": 1, "no_copy": 1}
	create_custom_fields({
		"Sales Invoice Payment": [
			dict(common, fieldname="custom_ik_porsi", label="Porsi Belanja", fieldtype="Currency", options="currency", insert_after="amount"),
			dict(common, fieldname="custom_ik_biaya", label="Biaya Metode", fieldtype="Currency", options="currency", insert_after="custom_ik_porsi"),
			dict(common, fieldname="custom_ik_bukti_transfer", label="Bukti Transfer", fieldtype="Attach Image", insert_after="custom_ik_biaya"),
		],
		"Sales Taxes and Charges": [
			dict(common, fieldname="custom_ik_biaya_metode", label="Biaya Metode Bayar", fieldtype="Link", options="Mode of Payment", insert_after="description"),
		],
	}, update=True)
	# Pelunasan piutang dari terminal (settle.py). Struk membaca custom_ik_biaya, jadi kolomnya selalu dibuat.
	create_custom_fields({
		"Payment Entry": [
			dict(common, fieldname="custom_kasir_bertugas", label="Kasir Bertugas", fieldtype="Data", insert_after="mode_of_payment"),
			dict(common, fieldname="custom_ik_biaya", label="Biaya Metode", fieldtype="Currency", options="paid_to_account_currency", insert_after="custom_kasir_bertugas"),
			dict(common, fieldname="custom_ik_bukti_transfer", label="Bukti Transfer", fieldtype="Attach Image", insert_after="custom_ik_biaya"),
		],
	}, update=True)
	# Shift milik easy_pos: Link-nya menunggu sampai app itu terpasang.
	if frappe.db.exists("DocType", "EP Opening Entry"):
		create_custom_fields({
			"Payment Entry": [
				dict(common, fieldname="custom_ep_opening_entry", label="EP Opening Entry", fieldtype="Link", options="EP Opening Entry", insert_after="custom_ik_bukti_transfer", search_index=1),
			],
		}, update=True)


def seed_rules():
	doc = frappe.get_single(DOCTYPE)
	if doc.get("metode_bayar"):
		return
	added = False
	for mode, foto, persen, minimal in DEFAULT_RULES:
		if frappe.db.exists("Mode of Payment", mode):
			doc.append("metode_bayar", {"mode_of_payment": mode, "wajib_foto_bukti": foto, "biaya_persen": persen, "minimal_total": minimal})
			added = True
	if added:
		# Akun Biaya belum ada saat migrate pertama; validasi akun berlaku lagi saat admin menyimpan dari desk.
		doc.flags.ignore_validate = True
		doc.save(ignore_permissions=True)


def add_workspace_link(doctype=DOCTYPE, block_id="ik-pos-settings", label=None):
	if not frappe.db.exists("Workspace", WORKSPACE):
		return
	ws = frappe.get_doc("Workspace", WORKSPACE)
	if any(s.get("link_to") == doctype for s in ws.get("shortcuts") or []):
		return
	shortcut_label = label or doctype
	ws.append("shortcuts", {"type": "DocType", "link_to": doctype, "label": shortcut_label})
	content = json.loads(ws.get("content") or "[]")
	content.append({"id": block_id, "type": "shortcut", "data": {"shortcut_name": shortcut_label, "col": 3}})
	ws.content = json.dumps(content)
	ws.save(ignore_permissions=True)

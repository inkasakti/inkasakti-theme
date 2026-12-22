"""Role aplikasi dan pintasan Pesanan. Aman dijalankan berulang (after_migrate); tidak memberi role ke pengguna mana pun."""

import json

import frappe

from inkasakti_theme.pesanan.settings import (
	BAWAAN,
	DOCTYPE,
	PERAN_BAWAAN,
	ROLE_ACCOUNTING,
	ROLE_MANAJER,
	ROLE_TESTER,
	ROLE_TUKANG,
)
from inkasakti_theme.pos_payment.install import WORKSPACE, add_workspace_link


def run() -> None:
	ensure_roles()
	seed_settings()
	add_workspace_link(doctype=DOCTYPE, block_id="ik-pesanan-settings")
	add_app_shortcut()


def ensure_roles() -> None:
	for role in (ROLE_MANAJER, ROLE_TUKANG, ROLE_ACCOUNTING, ROLE_TESTER):
		if not frappe.db.exists("Role", role):
			# Tanpa akses Desk: akun tukang cukup membuka /pesanan.
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": int(role != ROLE_TUKANG)}).insert(ignore_permissions=True)


def seed_settings() -> None:
	"""Isi nilai awal sekali. Penerima hasil dan tester tetap kosong sampai System Manager memilih orangnya."""
	doc = frappe.get_single(DOCTYPE)
	# Bedakan field yang belum pernah disimpan dari nilai yang sengaja dikosongkan atau dimatikan admin.
	saved = frappe.db.get_singles_dict(DOCTYPE)
	changed = False
	for field, value in BAWAAN.items():
		if value and field not in saved and not doc.get(field):
			doc.update({field: value})
			changed = True
	for field, roles in PERAN_BAWAAN.items():
		if doc.get(field):
			continue
		for role in roles:
			if frappe.db.exists("Role", role):
				doc.append(field, {"role": role})
				changed = True
	if changed:
		doc.save(ignore_permissions=True)


def add_app_shortcut() -> None:
	if not frappe.db.exists("Workspace", WORKSPACE):
		return
	ws = frappe.get_doc("Workspace", WORKSPACE)
	if any(row.get("url") == "/pesanan" for row in ws.get("shortcuts") or []):
		return
	label = "Pesanan"
	ws.append("shortcuts", {"type": "URL", "url": "/pesanan", "label": label})
	content = json.loads(ws.get("content") or "[]")
	content.append({"id": "ik-pesanan", "type": "shortcut", "data": {"shortcut_name": label, "col": 3}})
	ws.content = json.dumps(content)
	ws.save(ignore_permissions=True)

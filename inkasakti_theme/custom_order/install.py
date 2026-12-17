"""Field kustom, grup item, dan link workspace untuk pesanan custom. Aman dijalankan berulang (after_migrate)."""

import frappe

from inkasakti_theme.custom_order.settings import DOCTYPE
from inkasakti_theme.pos_payment.install import add_workspace_link

SUB_GROUPS = ("Sofa", "Sofa Aksesori", "Dipan", "Springbed", "Kasur", "Tambahan")


def run():
	install_fields()
	install_item_groups()
	add_workspace_link(doctype=DOCTYPE, block_id="ik-custom-settings")


def _header_fields(after):
	return [
		dict(fieldname="custom_ik_jenis_pesanan", label="Jenis Pesanan", fieldtype="Select", options="\nCustom\nReady Stock", insert_after=after),
		dict(fieldname="custom_ik_perjanjian_tertulis", label="Perjanjian Tertulis", fieldtype="Check", insert_after="custom_ik_jenis_pesanan"),
	]


def _item_fields():
	return [
		dict(fieldname="custom_ik_kain", label="Kain/Kulit", fieldtype="Link", options="Item", insert_after="description"),
		dict(fieldname="custom_ik_warna", label="Warna", fieldtype="Data", insert_after="custom_ik_kain"),
		dict(fieldname="custom_ik_ukuran", label="Ukuran", fieldtype="Data", insert_after="custom_ik_warna"),
		dict(fieldname="custom_ik_konfigurasi", label="Konfigurasi", fieldtype="Data", insert_after="custom_ik_ukuran"),
		dict(fieldname="custom_ik_tambahan", label="Tambahan", fieldtype="Small Text", insert_after="custom_ik_konfigurasi"),
		dict(fieldname="custom_ik_catatan_produksi", label="Catatan Produksi", fieldtype="Small Text", insert_after="custom_ik_tambahan"),
		dict(fieldname="custom_ik_spesifikasi", label="Spesifikasi", fieldtype="JSON", hidden=1, insert_after="custom_ik_catatan_produksi"),
	]


def install_fields():
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields({
		"Quotation": _header_fields("order_type"),
		"Sales Order": _header_fields("order_type") + [
			dict(fieldname="custom_ik_alasan_batal", label="Alasan Batal", fieldtype="Select", options="\nPelanggan\nPerusahaan", read_only=1, insert_after="custom_ik_perjanjian_tertulis"),
			dict(fieldname="custom_ik_batal_diproses", label="Pembatalan Diproses", fieldtype="Check", read_only=1, insert_after="custom_ik_alasan_batal"),
			dict(fieldname="custom_ik_client_key", label="Kunci Klien", fieldtype="Data", hidden=1, read_only=1, no_copy=1, search_index=1, insert_after="custom_ik_batal_diproses"),
		],
		"Quotation Item": _item_fields(),
		"Sales Order Item": _item_fields(),
	}, update=True)


def install_item_groups():
	groups = [("Kulit", "Raw Material", 0), ("Custom", "All Item Groups", 1)]
	groups += [(f"Custom | {n}", "Custom", 0) for n in SUB_GROUPS]
	for name, parent, is_group in groups:
		if frappe.db.exists("Item Group", name):
			continue
		if not frappe.db.exists("Item Group", parent):  # jangan menggagalkan bench migrate
			frappe.log_error(f"Grup item induk {parent} tidak ada; {name} dilewati.", "Inkasakti Custom: grup item")
			continue
		frappe.get_doc({"doctype": "Item Group", "item_group_name": name, "parent_item_group": parent, "is_group": is_group}).insert(ignore_permissions=True)

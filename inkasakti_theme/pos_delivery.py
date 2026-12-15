import frappe


def install_fields():
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	fields = []
	insert_after = "customer"
	for key, label, fieldtype, options in (
		("fulfillment", "Cara Pengambilan POS", "Select", "\nAmbil Sendiri\nDikirim"),
		("recipient", "Nama Penerima POS", "Data", None),
		("phone", "Nomor Kontak POS", "Data", None),
		("address", "Alamat Pengiriman POS", "Small Text", None),
	):
		fieldname = f"custom_ik_pos_{key}"
		fields.append({
			"fieldname": fieldname, "label": label, "fieldtype": fieldtype,
			"options": options, "insert_after": insert_after, "no_copy": 1, "print_hide": 1,
		})
		insert_after = fieldname
	create_custom_fields({"Sales Invoice": fields}, update=False)


def validate_before_submit(invoice, method=None):
	if not invoice.is_pos or not invoice.pos_profile or invoice.is_return:
		return

	if frappe.get_meta("Sales Invoice").get_field("custom_kasir_bertugas") and not invoice.get("custom_kasir_bertugas"):
		frappe.throw(frappe._("Pilih Kasir Bertugas sebelum checkout."))

	mode = invoice.get("custom_ik_pos_fulfillment")
	if mode not in ("Ambil Sendiri", "Dikirim"):
		frappe.throw("Pilih Ambil Sendiri atau Dikirim sebelum checkout.")

	for key, label in (("recipient", "Nama"), ("phone", "Nomor HP")):
		if not (invoice.get(f"custom_ik_pos_{key}") or "").strip():
			frappe.throw(f"{label} wajib diisi sebelum checkout.")
	if mode == "Ambil Sendiri":
		invoice.custom_ik_pos_address = ""
	elif not (invoice.get("custom_ik_pos_address") or "").strip():
		frappe.throw("Alamat pengiriman wajib diisi sebelum checkout.")

import frappe

FULFILLMENT = "custom_ik_pos_fulfillment"


def install_fields():
	"""Only the pickup/delivery choice lives on the invoice. Name, phone and address come from the Customer and its
	Address. The old custom_ik_pos_recipient/phone/address fields stay on existing sites for past invoices."""
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields({"Sales Invoice": [{
		"fieldname": FULFILLMENT, "label": "Cara Pengambilan POS", "fieldtype": "Select",
		"options": "\nAmbil Sendiri\nDikirim", "insert_after": "customer", "no_copy": 1, "print_hide": 1,
	}]}, update=False)


def _address_of(address, customer):
	return bool(address) and bool(frappe.db.exists("Dynamic Link", {
		"parenttype": "Address", "parent": address, "link_doctype": "Customer", "link_name": customer,
	}))


def validate_before_submit(invoice, method=None):
	if not invoice.is_pos or not invoice.pos_profile or invoice.is_return:
		return

	if frappe.get_meta("Sales Invoice").get_field("custom_kasir_bertugas") and not invoice.get("custom_kasir_bertugas"):
		frappe.throw(frappe._("Pilih Kasir Bertugas sebelum checkout."))

	mode = invoice.get(FULFILLMENT)
	if mode not in ("Ambil Sendiri", "Dikirim"):
		frappe.throw("Pilih Ambil Sendiri atau Dikirim sebelum checkout.")

	customer = invoice.get("customer")
	if not customer or customer == frappe.db.get_value("POS Profile", invoice.pos_profile, "customer"):
		frappe.throw("Pilih atau buat pelanggan sebelum checkout.")
	if not (frappe.db.get_value("Customer", customer, "mobile_no") or "").strip():
		frappe.throw("Nomor HP pelanggan wajib diisi di data pelanggan.")

	if mode == "Ambil Sendiri":
		invoice.shipping_address_name = ""
		invoice.shipping_address = ""
		return
	address = invoice.get("shipping_address_name") or invoice.get("customer_address")
	if not _address_of(address, customer):
		frappe.throw("Pesanan dikirim wajib memakai alamat pelanggan. Tambahkan alamat di data pelanggan.")

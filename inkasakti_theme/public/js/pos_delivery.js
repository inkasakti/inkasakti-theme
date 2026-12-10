(() => {
	const page = frappe.pages["point-of-sale"];
	const loadPage = page.on_page_load;
	const mode = "custom_ik_pos_fulfillment";
	const recipient = "custom_ik_pos_recipient";
	const phone = "custom_ik_pos_phone";
	const address = "custom_ik_pos_address";

	page.on_page_load = function (wrapper) {
		frappe.require("point-of-sale.bundle.js", () => {
			const controller = erpnext.PointOfSale.Controller.prototype;
			if (controller.save_and_checkout !== checkoutWithDelivery) {
				saveAndCheckout = controller.save_and_checkout;
				controller.save_and_checkout = checkoutWithDelivery;
			}
			loadPage.call(this, wrapper);
		});
	};

	let saveAndCheckout;
	function checkoutWithDelivery() {
		const pos = this;
		const invoice = pos.frm.doc;
		if (invoice.is_return || !invoice.pos_profile) {
			return saveAndCheckout.call(pos);
		}
		if (pos.deliveryDialog) return;

		let paymentStarted = false;
		const shippingField = (fieldname, label, fieldtype) => ({
			fieldname,
			label,
			fieldtype,
			default: invoice[fieldname] || "",
			depends_on: "eval:doc.custom_ik_pos_fulfillment === 'Dikirim'",
			mandatory_depends_on: "eval:doc.custom_ik_pos_fulfillment === 'Dikirim'",
		});
		const dialog = new frappe.ui.Dialog({
			title: "Pengambilan Pesanan",
			fields: [
				{
					fieldname: mode,
					label: "Cara pengambilan",
					fieldtype: "Select",
					options: ["", "Ambil Sendiri", "Dikirim"],
					default: invoice[mode] || "",
					reqd: 1,
				},
				shippingField(recipient, "Nama penerima", "Data"),
				shippingField(phone, "Nomor kontak", "Data"),
				shippingField(address, "Alamat pengiriman", "Small Text"),
			],
			primary_action_label: "Lanjut ke Pembayaran",
			async primary_action(values) {
				const shipping = Object.fromEntries(
					[recipient, phone, address].map((field) => [
						field, values[mode] === "Dikirim" ? (values[field] || "").trim() : "",
					]),
				);
				if (values[mode] === "Dikirim" && Object.values(shipping).some((value) => !value)) {
					frappe.msgprint("Isi nama penerima, nomor kontak, dan alamat pengiriman.");
					return;
				}
				await pos.frm.set_value({ [mode]: values[mode], ...shipping });
				paymentStarted = true;
				dialog.hide();
				await saveAndCheckout.call(pos);
			},
		});
		pos.deliveryDialog = dialog;
		dialog.$wrapper.one("hidden.bs.modal", () => {
			delete pos.deliveryDialog;
			if (!paymentStarted) pos.cart.toggle_checkout_btn(true);
		});
		dialog.show();
	}
})();

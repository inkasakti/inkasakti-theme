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
			if (frappe.boot.versions?.easy_pos && wrapper.page) {
				wrapper.page.add_inner_button("Terminal Inkasakti", () => window.location.assign("/posapp"));
			}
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
				{ fieldname: recipient, label: "Nama pengambil / penerima", fieldtype: "Data", reqd: 1, default: invoice[recipient] },
				{ fieldname: phone, label: "Nomor HP", fieldtype: "Data", reqd: 1, default: invoice[phone] },
				shippingField(address, "Alamat pengiriman", "Small Text"),
			],
			primary_action_label: "Lanjut ke Pembayaran",
			async primary_action(values) {
				const shipping = Object.fromEntries(
					[recipient, phone, address].map((field) => [
						field, field !== address || values[mode] === "Dikirim" ? (values[field] || "").trim() : "",
					]),
				);
				if (!shipping[recipient] || !shipping[phone] || (values[mode] === "Dikirim" && !shipping[address])) {
					frappe.msgprint("Isi nama dan nomor HP. Untuk pesanan kirim, isi juga alamat pengiriman.");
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

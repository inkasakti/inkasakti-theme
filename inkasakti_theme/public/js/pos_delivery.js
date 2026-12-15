(() => {
	const page = frappe.pages["point-of-sale"];
	const loadPage = page.on_page_load;
	const mode = "custom_ik_pos_fulfillment";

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
		// Name and phone come from the Customer; a delivery ships to one of its Address records.
		// inkasakti_theme/pos_delivery.py checks the same on submit, including the walk-in customer.
		const dialog = new frappe.ui.Dialog({
			title: "Pengambilan Pesanan",
			fields: [
				{
					fieldname: mode,
					label: "Dikirim ke alamat?",
					fieldtype: "Select",
					options: ["", "Ambil Sendiri", "Dikirim"],
					default: invoice[mode] || "",
					reqd: 1,
				},
				{
					fieldname: "shipping_address_name",
					label: "Alamat pengiriman pelanggan",
					fieldtype: "Link",
					options: "Address",
					default: invoice.shipping_address_name || invoice.customer_address || "",
					depends_on: "eval:doc.custom_ik_pos_fulfillment === 'Dikirim'",
					mandatory_depends_on: "eval:doc.custom_ik_pos_fulfillment === 'Dikirim'",
					get_query: () => ({
						query: "frappe.contacts.doctype.address.address.address_query",
						filters: { link_doctype: "Customer", link_name: invoice.customer },
					}),
				},
			],
			primary_action_label: "Lanjut ke Pembayaran",
			async primary_action(values) {
				const shipping = values[mode] === "Dikirim" ? values.shipping_address_name || "" : "";
				if (values[mode] === "Dikirim" && !shipping) {
					frappe.msgprint("Pilih alamat pengiriman pelanggan. Tambahkan dulu di data pelanggan jika belum ada.");
					return;
				}
				await pos.frm.set_value({ [mode]: values[mode], shipping_address_name: shipping });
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

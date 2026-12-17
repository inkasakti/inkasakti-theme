// Form Sales Order: tombol "Batalkan Pesanan Custom" (refund DP dan cancellation fee).
// Server (inkasakti_theme.custom_order.api.cancel_custom_order) memeriksa ulang izin, status, dan nominal; ini hanya menentukan tampilan.
frappe.ui.form.on("Sales Order", {
	refresh(frm) {
		const doc = frm.doc;
		if (doc.custom_ik_jenis_pesanan !== "Custom" || doc.docstatus !== 1 || doc.custom_ik_batal_diproses) return;
		if (!frappe.model.can_cancel("Sales Order")) return;
		frm.add_custom_button(__("Batalkan Pesanan Custom"), () => {
			const dialog = new frappe.ui.Dialog({
				title: __("Batalkan Pesanan Custom"),
				fields: [
					{
						fieldname: "penyebab",
						fieldtype: "Select",
						label: __("Penyebab"),
						options: ["Pelanggan", "Perusahaan"],
						reqd: 1,
						description: __("Kesalahan pelanggan: DP dikembalikan sebagian, sisanya menjadi cancellation fee. Kesalahan perusahaan: DP dikembalikan penuh."),
					},
					{ fieldname: "mode_of_payment", fieldtype: "Link", label: __("Metode Pembayaran Refund"), options: "Mode of Payment", reqd: 1 },
				],
				primary_action_label: __("Proses Pembatalan"),
				primary_action(values) {
					frappe.call({
						method: "inkasakti_theme.custom_order.api.cancel_custom_order",
						args: { sales_order: doc.name, penyebab: values.penyebab, mode_of_payment: values.mode_of_payment },
						freeze: true,
						callback: () => {
							dialog.hide();
							frm.reload_doc();
						},
					});
				},
			});
			dialog.show();
		});
	},
});

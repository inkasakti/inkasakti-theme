import axios from "./config";

// Struk Inkasakti (inkasakti_theme/pos_receipt.py): HTML struk dan setelan isinya.
const METHOD = "/api/method/inkasakti_theme.pos_receipt";

export const fetchReceipt = (name) =>
	axios.get(`${METHOD}.get_receipt`, { params: { name } }).then((response) => response.data.message);

const SETTLE = "/api/method/inkasakti_theme.pos_payment.settle";

export const fetchSettlement = (name) =>
	axios.get(`${SETTLE}.get_settlement`, { params: { name } }).then((response) => response.data.message);

export const postSettlement = (data) => axios.post(`${SETTLE}.settle`, data).then((response) => response.data.message);

export const fetchReceiptSettings = () =>
	axios.get(`${METHOD}.get_receipt_settings`).then((response) => response.data.message);

export const saveReceiptSettings = (settings) =>
	axios.post(`${METHOD}.save_receipt_settings`, { settings }).then((response) => response.data.message);

export const previewReceipt = (settings) =>
	axios.post(`${METHOD}.preview_receipt`, { settings }).then((response) => response.data.message);

export const receiptPdfUrl = (name) =>
	`/api/method/frappe.utils.print_format.download_pdf?${new URLSearchParams({
		doctype: "Sales Invoice",
		name,
		format: "Struk POS Inkasakti",
		no_letterhead: "1",
	})}`;

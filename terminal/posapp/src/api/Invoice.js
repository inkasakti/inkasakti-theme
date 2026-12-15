import { engineGet, enginePost } from "../engine";

export const fetchPrecisionSettings = async () => {
	try {
		const response = await engineGet("/api/method/easy_pos.api.pos.get_precision_settings");
		return response.data.message;
	} catch (error) {
		console.error(error);
	}
};

// Kept on the device: an offline sale without a cashier would be refused when it syncs.
const DUTY_CASHIERS_KEY = "ik-pos-duty-cashiers";
export const fetchDutyCashiers = async () => {
	try {
		const response = await engineGet("/api/method/easy_pos.api.pos.get_duty_cashiers");
		const names = response.data.message ?? [];
		localStorage.setItem(DUTY_CASHIERS_KEY, JSON.stringify(names));
		return names;
	} catch (error) {
		console.error(error);
		return JSON.parse(localStorage.getItem(DUTY_CASHIERS_KEY) || "[]");
	}
};

export const postDraftInvoice = async (invoice, opening_details, submit, coupon_code) => {
	try {
		const response = await enginePost("/api/method/easy_pos.api.pos.create_invoice", {
			invoice,
			opening_details,
			submit,
			coupon_code,
		});
		return response.data.message;
	} catch (error) {
		console.error(error);
	}
};

// Propagates (no swallow) so InvoicePay can show the server's frappe.throw
// message — e.g. ERPNext's party-account currency check or the loyalty guard.
export const postPaymentInvoice = async (invoice, opening_details, submit, coupon_code) => {
	const response = await enginePost("/api/method/easy_pos.api.pos.create_invoice", {
		invoice,
		opening_details,
		submit,
		coupon_code,
	});
	return response.data.message;
};

export const fetchDraftInvoices = async (pos_profile) => {
	try {
		const response = await engineGet("/api/method/frappe.desk.reportview.get_list", {
			params: {
				doctype: "Sales Invoice",
				filters: JSON.stringify({ docstatus: 0, pos_profile }),
				fields: JSON.stringify(["name", "customer", "grand_total"]),
				limit: 50,
				order_by: "modified desc",
			},
		});
		return response.data.message;
	} catch (error) {
		console.error(error);
	}
};

// The receipt format of the POS Profile an invoice was sold under, so a reprint
// matches the checkout receipt even when no shift is open on this terminal.
export const fetchProfilePrintFormat = async (posProfile) => {
	try {
		const response = await engineGet("/api/method/frappe.client.get_value", {
			params: { doctype: "POS Profile", filters: posProfile, fieldname: "print_format" },
		});
		return response.data.message?.print_format || "";
	} catch (error) {
		console.error(error);
		return "";
	}
};

export const fetchInvoice = async (name) => {
	try {
		const response = await engineGet("/api/method/frappe.client.get", {
			params: {
				doctype: "Sales Invoice",
				name,
			},
		});
		return response.data.message;
	} catch (error) {
		console.error(error);
	}
};

// Errors are intentionally left to propagate (no try/catch) so callers can
// surface the backend's frappe.throw message (e.g. validation errors) in the
// UI instead of it being swallowed here.
export const cancelInvoice = async (name) => {
	const response = await enginePost("/api/method/easy_pos.api.pos.cancel_sales_invoice", {
		name,
	});
	return response.data.message;
};

export const createCreditNote = async (name, items, taxes) => {
	const response = await enginePost("/api/method/easy_pos.api.pos.create_credit_note", {
		name,
		items,
		taxes,
	});
	return response.data.message;
};

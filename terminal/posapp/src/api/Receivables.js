import axios from "./config";

// Piutang Inkasakti: invoice belum lunas + DP pesanan custom (inkasakti_theme.pos_payment.receivables / custom_order.api).
const RECEIVABLES = "/api/method/inkasakti_theme.pos_payment.receivables";
const CUSTOM = "/api/method/inkasakti_theme.custom_order.api";

export const fetchReceivables = (params) =>
	axios.get(`${RECEIVABLES}.list_receivables`, { params }).then((response) => response.data.message);

export const fetchReceivablesSummary = () =>
	axios.get(`${RECEIVABLES}.get_summary`).then((response) => response.data.message);

export const fetchDpPaymentContext = (salesOrder) =>
	axios.get(`${CUSTOM}.get_dp_payment_context`, { params: { sales_order: salesOrder } }).then((response) => response.data.message);

export const postCustomDpPayment = (data) =>
	axios.post(`${CUSTOM}.pay_custom_dp`, data).then((response) => response.data.message);

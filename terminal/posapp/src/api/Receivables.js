import axios from "./config";
import { computeFees, nonCashExcess, requiresProof, roundHalfEven, totalFees } from "../utils/paymentRules.js";

// Piutang Inkasakti: invoice belum lunas + DP pesanan custom (inkasakti_theme.pos_payment.receivables / custom_order.api).
const RECEIVABLES = "/api/method/inkasakti_theme.pos_payment.receivables";
const CUSTOM = "/api/method/inkasakti_theme.custom_order.api";
const DELIVERY = "/api/method/inkasakti_theme.delivery.settlement";

export const fetchReceivables = (params) =>
	axios.get(`${RECEIVABLES}.list_receivables`, { params }).then((response) => response.data.message);

export const fetchReceivablesSummary = () =>
	axios.get(`${RECEIVABLES}.get_summary`).then((response) => response.data.message);

export const fetchDpPaymentContext = (salesOrder) =>
	axios.get(`${CUSTOM}.get_dp_payment_context`, { params: { sales_order: salesOrder } }).then((response) => response.data.message);

export const postCustomDpPayment = (data) =>
	axios.post(`${CUSTOM}.pay_custom_dp`, data).then((response) => response.data.message);

export const fetchDeliverySettlements = (params) =>
	axios.get(`${DELIVERY}.list_pending_settlements`, { params }).then((response) => response.data.message);

export const verifyDeliverySettlement = (data) =>
	axios.post(`${DELIVERY}.verify_settlement`, data).then((response) => response.data.message);

export const rejectDeliverySettlement = ({ stop_name, alasan }) =>
	axios.post(`${DELIVERY}.reject_settlement`, { stop_name, alasan: alasan.trim() }).then((response) => response.data.message);

export const canRejectDelivery = (reason) => Boolean(reason?.trim());

export const canPayDirectly = (row) => !row.delivery_pending_status && Boolean(row.can_settle || row.can_pay_dp);

export const deliveryPreview = (row, ctx, mode, amount, precision = 0) => {
	const remaining = Number(row.sisa_tagihan);
	const received = roundHalfEven(Math.max(0, Number(amount) || 0), row.reference_doctype === "Sales Order" ? 0 : 2);
	const principal = Math.min(received, remaining);
	const excess = nonCashExcess(remaining, [{ mode_of_payment: mode, amount: received }], ctx.cash);
	const payment = { mode_of_payment: mode, amount: principal };
	return {
		principal,
		excess,
		change: excess ? 0 : received - principal,
		fee: totalFees(computeFees(row.total_belanja ?? row.total_nota, [payment], ctx.payment_rules, precision)),
		missingProof: requiresProof(mode, ctx.payment_rules) && !row.proof_image_url,
	};
};

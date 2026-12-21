import test from "node:test";
import assert from "node:assert/strict";
import { registerHooks } from "node:module";

// Stub browser-only Axios config. Exercise the real POS fee rules and request payloads.
const hooks = registerHooks({
	resolve(specifier, context, next) {
		if (specifier === "./config" && context.parentURL.endsWith("/api/Receivables.js")) {
			return { shortCircuit: true, url: "data:text/javascript,export default {post: async (url, data) => ({data:{message:{url,data}}})}" };
		}
		return next(specifier, context);
	},
});
const api = await import("../../terminal/posapp/src/api/Receivables.js");
hooks.deregister();

const row = { total_nota: 1000000, sisa_tagihan: 400000, mode_of_payment: "QRIS", biaya_metode: 6000 };
const ctx = { cash: ["Cash"], payment_rules: [
	{ mode_of_payment: "QRIS", biaya_persen: 1 }, { mode_of_payment: "Transfer BCA", wajib_foto: true },
] };

test("delivery fee uses only the selected method and principal", () => {
	for (const mode of ["Cash", "Transfer BCA", "QRIS"]) {
		const result = api.deliveryPreview(row, ctx, mode, 200000);
		assert.equal(result.fee, mode === "QRIS" ? 2000 : 0);
		assert.equal(result.missingProof, mode === "Transfer BCA");
	}
	const cash = api.deliveryPreview(row, ctx, "Cash", 500000);
	assert.equal(cash.change, 100000);
	assert.equal(cash.principal, 400000);
	assert.equal(api.deliveryPreview({ ...row, reference_doctype: "Sales Order" }, ctx, "Cash", 400000.5).change, 0);
	assert.equal(api.deliveryPreview(row, ctx, "QRIS", 500000).excess, 100000);
	const threshold = { ...ctx, payment_rules: [{ mode_of_payment: "QRIS", biaya_persen: 1, minimal_total: 990000 }] };
	assert.equal(api.deliveryPreview({ ...row, total_belanja: 990000 }, threshold, "QRIS", 200000).fee, 0);
});

test("reject needs a nonblank reason and sends the trimmed reason", async () => {
	assert.equal(api.canRejectDelivery("   "), false);
	assert.equal(api.canRejectDelivery(" belum masuk "), true);
	const result = await api.rejectDeliverySettlement({ stop_name: "S1", alasan: " belum masuk " });
	assert.match(result.url, /delivery\.settlement\.reject_settlement$/);
	assert.deepEqual(result.data, { stop_name: "S1", alasan: "belum masuk" });
});

test("regular invoice and DP payments remain locked for every pending status", () => {
	for (const key of ["can_settle", "can_pay_dp"]) {
		assert.equal(api.canPayDirectly({ [key]: true, delivery_pending_status: "" }), true);
		assert.equal(api.canPayDirectly({ [key]: false }), false);
		for (const status of ["Tunai di Sopir", "Menunggu Verifikasi", "Perlu Tinjau"]) {
			assert.equal(api.canPayDirectly({ [key]: true, delivery_pending_status: status }), false);
		}
	}
});

// Aturan bayar dari cache perangkat tersedia seketika saat layar bayar dibuka (juga offline).
import test from "node:test";
import assert from "node:assert/strict";
import { parseCachedRules } from "../../terminal/posapp/src/utils/paymentRules.js";

test("cached rules are read synchronously", () => {
	const raw = JSON.stringify({ rules: [{ mode_of_payment: "QRIS", biaya_persen: 1 }] });
	assert.deepEqual(parseCachedRules(raw), { rules: [{ mode_of_payment: "QRIS", biaya_persen: 1 }], cached: true });
});

test("no or broken cache means not ready yet", () => {
	assert.deepEqual(parseCachedRules(null), { rules: [], cached: false });
	assert.deepEqual(parseCachedRules("{rusak"), { rules: [], cached: false });
});

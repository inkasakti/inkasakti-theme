// Rumus biaya dan bukti transfer di terminal (terminal/posapp/src/utils/paymentRules.js) — kasus sama dengan server.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { ROOT } from "./load.mjs";
import {
	computeFees,
	totalFees,
	requiresProof,
	missingProofs,
	nonCashExcess,
	buildPaymentPayload,
} from "../../terminal/posapp/src/utils/paymentRules.js";

const CASES = JSON.parse(fs.readFileSync(path.join(ROOT, "tests/fixtures/pos_fee_cases.json"), "utf8"));
const RULES = [
	{ mode_of_payment: "QRIS", wajib_foto: false, biaya_persen: 1, minimal_total: 0, keterangan: "" },
	{ mode_of_payment: "Transfer BCA", wajib_foto: true, biaya_persen: 0, minimal_total: 0, keterangan: "" },
];

test("fixture cases match server", () => {
	for (const c of CASES) {
		const got = computeFees(c.total_belanja, c.payments, c.rules, c.precision).map((l) => ({
			mode_of_payment: l.mode_of_payment,
			biaya: l.biaya,
		}));
		assert.deepEqual(got, c.expected, c.name);
	}
});

test("description and total", () => {
	const lines = computeFees(100000, [{ mode_of_payment: "QRIS", amount: 100000 }], RULES, 0);
	assert.equal(lines[0].description, "Biaya layanan QRIS 1%");
	assert.equal(lines[0].porsi, 100000);
	assert.equal(totalFees(lines), 1000);
	const custom = computeFees(100000, [{ mode_of_payment: "QRIS", amount: 100000 }], [{ ...RULES[0], keterangan: "Admin QRIS" }], 0);
	assert.equal(custom[0].description, "Admin QRIS");
});

test("missingProofs lists only transfer rows with amount", () => {
	assert.equal(requiresProof("Transfer BCA", RULES), true);
	assert.equal(requiresProof("Cash", RULES), false);
	const payments = [
		{ mode_of_payment: "Transfer BCA", amount: 50000 },
		{ mode_of_payment: "Cash", amount: 50000 },
	];
	assert.deepEqual(missingProofs(payments, RULES), ["Transfer BCA"]);
	assert.deepEqual(missingProofs([{ ...payments[0], custom_ik_bukti_transfer: "data:image/jpeg;base64,AA" }], RULES), []);
	assert.deepEqual(missingProofs([{ mode_of_payment: "Transfer BCA", amount: 0 }], RULES), []);
	assert.deepEqual(missingProofs([{ mode_of_payment: "Transfer BCA", amount: "" }], RULES), []);
});

test("buildPaymentPayload adds fee to amount", () => {
	const payments = [
		{ mode_of_payment: "Cash", amount: 50000 },
		{ mode_of_payment: "QRIS", amount: 100000 },
		{ mode_of_payment: "Transfer BCA", amount: 10000, custom_ik_bukti_transfer: "data:x" },
	];
	const lines = computeFees(160000, payments, RULES, 0);
	assert.deepEqual(buildPaymentPayload(payments, lines), [
		{ mode_of_payment: "Cash", amount: 50000, custom_ik_porsi: 50000, custom_ik_biaya: 0 },
		{ mode_of_payment: "QRIS", amount: 101000, custom_ik_porsi: 100000, custom_ik_biaya: 1000 },
		{ mode_of_payment: "Transfer BCA", amount: 10000, custom_ik_porsi: 10000, custom_ik_biaya: 0, custom_ik_bukti_transfer: "data:x" },
	]);
});

test("non-cash above the bill is excess, cash is change", () => {
	const pay = (qris, cash) => [{ mode_of_payment: "QRIS", amount: qris }, { mode_of_payment: "Cash", amount: cash }];
	assert.equal(nonCashExcess(129000, pay("150000", ""), ["Cash"]), 21000);
	assert.equal(nonCashExcess(129000, pay("129000", "50000"), ["Cash"]), 0);
	assert.equal(nonCashExcess(129000, pay("", "200000"), ["Cash"]), 0);
	assert.equal(nonCashExcess(129000, pay("150000", ""), undefined), 0);
});

// Util Piutang di terminal (terminal/posapp/src/utils/receivables.js).
import test from "node:test";
import assert from "node:assert/strict";
import { dueDays, dueDateState, paymentProgressPct, validateDpPayment } from "../../terminal/posapp/src/utils/receivables.js";

const TODAY = "2026-12-21";

test("dueDateState: paid and no-due-date short-circuit", () => {
	assert.equal(dueDateState("2020-01-01", TODAY, false), "paid");
	assert.equal(dueDateState("", TODAY, true), "none");
	assert.equal(dueDateState(null, TODAY, true), "none");
	assert.equal(dueDateState("bukan-tanggal", TODAY, true), "none");
});

test("dueDateState: overdue, due soon (<= 3 days inclusive), ok", () => {
	assert.equal(dueDateState("2026-12-20", TODAY, true), "overdue");
	assert.equal(dueDateState("2026-12-21", TODAY, true), "due_soon");
	assert.equal(dueDateState("2026-12-24", TODAY, true), "due_soon");
	assert.equal(dueDateState("2026-12-25", TODAY, true), "ok");
	assert.equal(dueDateState("2027-01-01T00:00:00", TODAY, true), "ok");
});

test("dueDays crosses month and year boundaries", () => {
	assert.equal(dueDays("2027-01-02", "2026-12-30"), 3);
	assert.equal(dueDays("2026-12-01", TODAY), -20);
	assert.equal(dueDays("", TODAY), null);
});

test("paymentProgressPct clamps to 0..100 and never rounds up to 100", () => {
	assert.equal(paymentProgressPct(0, 1000), 0);
	assert.equal(paymentProgressPct(500, 1000), 50);
	assert.equal(paymentProgressPct(999, 1000), 99);
	assert.equal(paymentProgressPct(1000, 1000), 100);
	assert.equal(paymentProgressPct(2000, 1000), 100);
	assert.equal(paymentProgressPct(-5, 1000), 0);
	assert.equal(paymentProgressPct(100, 0), 0);
	assert.equal(paymentProgressPct("abc", 1000), 0);
});

test("validateDpPayment: invalid, exceeds, ok in integer rupiah", () => {
	assert.equal(validateDpPayment("", 1000), "invalid");
	assert.equal(validateDpPayment(0, 1000), "invalid");
	assert.equal(validateDpPayment(-1, 1000), "invalid");
	assert.equal(validateDpPayment(null, 1000), "invalid");
	assert.equal(validateDpPayment("abc", 1000), "invalid");
	assert.equal(validateDpPayment(1001, 1000), "exceeds");
	assert.equal(validateDpPayment(1000, 1000), "");
	assert.equal(validateDpPayment("250000", 1000000), "");
	assert.equal(validateDpPayment(1000.4, 1000), "");
	assert.equal(validateDpPayment(1, 0), "exceeds");
});

import test from "node:test";
import assert from "node:assert/strict";
import { load, plain } from "./load.mjs";

const { ik_kasbon_core: K } = load("kasbon.js");

test("rupiah format and parsing", () => {
	assert.equal(K.rupiah(8000000), "Rp8.000.000");
	assert.equal(K.rupiah(0), "Rp0");
	assert.equal(K.parseAmount("Rp8.000.000"), 8000000);
	assert.equal(K.parseAmount(""), 0);
});

test("preview matches the server split", () => {
	assert.equal(K.preview(8000000, 8).text, "8 × Rp1.000.000 per bulan");
	assert.deepEqual(plain(K.preview(1000000, 3)), { each: 333333, last: 333334, text: "2 × Rp333.333, terakhir Rp333.334" });
	assert.equal(K.preview(500000, 1).text, "Dipotong sekali Rp500.000");
	assert.ok(K.preview(0, 1).error);
	assert.ok(K.preview(1000, 0).error);
	assert.ok(K.preview(1000, K.MAX + 1).error);
	assert.ok(K.preview(2, 3).error);
});

test("first deduction defaults to next month, across the year end", () => {
	assert.equal(K.nextMonth(new Date(2026, 11, 10)), "2027-01");
	assert.equal(K.nextMonth(new Date(2027, 0, 31)), "2027-02");
});

test("deductions start on the 28th payday", () => {
	assert.equal(K.PAYDAY, 28);
	assert.equal(K.paydayLabel("2027-01"), "28 Jan 2027");
	assert.equal(K.paydayLabel("2027-12"), "28 Des 2027");
	assert.equal(K.paydayLabel(""), "");
});

test("status labels", () => {
	assert.equal(K.statusLabel({ docstatus: 0 }).text, "Menunggu persetujuan");
	assert.equal(K.statusLabel({ docstatus: 1, status: "Ditolak" }).tone, "bad");
	assert.equal(K.statusLabel({ docstatus: 1, status: "Disetujui", repayment_status: "Lunas" }).text, "Lunas");
	assert.equal(K.statusLabel({ docstatus: 1, status: "Disetujui", repayment_status: "Belum lunas", outstanding_amount: 2000000 }).text, "Sisa Rp2.000.000");
});

test("intercepts only the new-advance quick link, and escapes user text", () => {
	const el = (match) => ({ closest: (sel) => (match && sel === 'a[href$="/employee-advances/new"]' ? {} : null) });
	assert.equal(K.shouldIntercept(el(true)), true);
	assert.equal(K.shouldIntercept(el(false)), false);
	assert.equal(K.shouldIntercept(null), false);
	assert.equal(K.esc('<img src=x onerror="a">'), "&lt;img src=x onerror=&quot;a&quot;&gt;");
});

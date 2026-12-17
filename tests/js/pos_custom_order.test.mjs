// Util halaman Custom di terminal (terminal/posapp/src/utils/customOrder.js). Harga tidak dihitung di klien.
import test from "node:test";
import assert from "node:assert/strict";
import { parseSets, bahanTabs, cartLineFromQuote, splitCart, dpMinimum, quotationOf, appendCustomLine, canMerge, isNamedCustomer, cartCustomerAction } from "../../terminal/posapp/src/utils/customOrder.js";

test("parseSets splits sets into seat counts", () => {
	assert.deepEqual(parseSets("221 211"), [[2, 2, 1], [2, 1, 1]]);
	assert.deepEqual(parseSets("  3  "), [[3]]);
	assert.deepEqual(parseSets(""), []);
	assert.deepEqual(parseSets("   "), []);
});

test("parseSets rejects anything but digits 1-9 and spaces", () => {
	for (const bad of ["22a", "20", "2-2", "2,1", "0"]) assert.throws(() => parseSets(bad), Error, bad);
});

const BAHAN = [
	{ item_code: "KAIN-PRINCESS", grup: "Kain" },
	{ item_code: "KAIN-HUMMER", grup: "Kain" },
	{ item_code: "KULIT-HUMMER", grup: "Kulit" },
];

test("bahanTabs disables unavailable bahan and empty tabs", () => {
	const tabs = bahanTabs(BAHAN, ["KAIN-PRINCESS"]);
	assert.deepEqual(tabs.map((t) => [t.grup, t.disabled]), [["Kain", false], ["Kulit", true]]);
	assert.deepEqual(tabs[0].items.map((i) => [i.item_code, i.disabled]), [["KAIN-PRINCESS", false], ["KAIN-HUMMER", true]]);
	assert.equal(tabs[1].items[0].disabled, true);
});

test("bahanTabs keeps both tabs when no bahan at all", () => {
	const tabs = bahanTabs([], []);
	assert.deepEqual(tabs.map((t) => [t.grup, t.disabled, t.items.length]), [["Kain", true, 0], ["Kulit", true, 0]]);
});

test("cartLineFromQuote uses server unit_total and carries the spec", () => {
	const quote = {
		item_code: "CS-SOFA-X",
		unit_total: 1234000,
		item_name: "Sofa X",
		spesifikasi: { kategori: "Sofa", konfigurasi: "2-2-1", qty: 1 },
	};
	const line = cartLineFromQuote(quote, 2);
	assert.equal(line.item_code, "CS-SOFA-X");
	assert.equal(line.rate, 1234000);
	assert.equal(line.qty, 2);
	assert.equal(line.meta.item_name, "Sofa X");
	assert.equal(line.meta.custom.konfigurasi, "2-2-1");
	assert.equal(line.meta.custom.qty, 2);
});

test("cartLineFromQuote falls back to item_code for the name", () => {
	assert.equal(cartLineFromQuote({ item_code: "A", unit_total: 1, spesifikasi: {} }, 1).meta.item_name, "A");
});

test("splitCart separates custom rows from ready stock", () => {
	const items = [{ item_code: "A", custom: { x: 1 } }, { item_code: "B" }, { item_code: "C", custom: { x: 2 } }];
	const { custom, ready } = splitCart(items);
	assert.deepEqual(custom.map((i) => i.item_code), ["A", "C"]);
	assert.deepEqual(ready.map((i) => i.item_code), ["B"]);
	assert.deepEqual(splitCart([]), { custom: [], ready: [] });
});

test("dpMinimum rounds up to whole rupiah", () => {
	assert.equal(dpMinimum(9723000, 50), 4861500);
	assert.equal(dpMinimum(9723001, 50), 4861501);
	assert.equal(dpMinimum(9723000, 33.33), 3240676);
	assert.equal(dpMinimum(1000000, 30), 300000); // 1000000*0.3 float-safe
	assert.equal(dpMinimum(0, 50), 0);
});

test("quotationOf returns the shared quotation or empty", () => {
	assert.equal(quotationOf([{ quotation: "Q1" }, { quotation: "Q1" }]), "Q1");
	assert.equal(quotationOf([{ quotation: "Q1" }, { quotation: "Q2" }]), "");
	assert.equal(quotationOf([{ quotation: "Q1" }, { quotation: "" }]), "");
	assert.equal(quotationOf([]), "");
});

test("appendCustomLine always appends a new row with a unique custom_line_id", () => {
	const line = { item_code: "CS-SOFA-X", rate: 1000, qty: 1, meta: { item_name: "X", custom: { konfigurasi: "2-2-1" }, quotation: "Q1" } };
	let items = appendCustomLine([], line, 1000, "id-1");
	items = appendCustomLine(items, line, 1000, "id-2"); // spesifikasi sama pun tidak digabung
	assert.equal(items.length, 2);
	assert.deepEqual(items.map((i) => i.custom_line_id), ["id-1", "id-2"]);
	assert.equal(items[0].custom.konfigurasi, "2-2-1");
	assert.equal(items[0].quotation, "Q1");
	assert.equal(items[0].amount, 1000);
});

test("appendCustomLine ignores a zero rate", () => {
	assert.deepEqual(appendCustomLine([], { item_code: "A", rate: 0, meta: {} }, 0, "x"), []);
});

test("canMerge never matches a custom row", () => {
	assert.equal(canMerge({ item_code: "A" }, "A"), true);
	assert.equal(canMerge({ item_code: "A", custom: { x: 1 } }, "A"), false);
	assert.equal(canMerge({ item_code: "A", has_serial_no: true }, "A"), false);
	assert.equal(canMerge({ item_code: "B" }, "A"), false);
});

test("isNamedCustomer rejects empty and walk-in", () => {
	assert.equal(isNamedCustomer("", "WALK"), false);
	assert.equal(isNamedCustomer("WALK", "WALK"), false);
	assert.equal(isNamedCustomer("Budi", "WALK"), true);
	assert.equal(isNamedCustomer("Budi", ""), true);
});

test("cartCustomerAction hands page customer to cart unless cart has another named customer", () => {
	assert.equal(cartCustomerAction("", "Budi", "WALK"), "set");
	assert.equal(cartCustomerAction("WALK", "Budi", "WALK"), "set");
	assert.equal(cartCustomerAction("Budi", "Budi", "WALK"), "keep");
	assert.equal(cartCustomerAction("Ani", "Budi", "WALK"), "conflict");
	assert.equal(cartCustomerAction("Ani", "", "WALK"), "keep");
	assert.equal(cartCustomerAction("", "", "WALK"), "keep");
});

// Util halaman Custom di terminal (terminal/posapp/src/utils/customOrder.js). Harga tidak dihitung di klien.
import test from "node:test";
import assert from "node:assert/strict";
import { parseSets, bahanTabs, cartLineFromQuote } from "../../terminal/posapp/src/utils/customOrder.js";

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

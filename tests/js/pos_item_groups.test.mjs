import assert from "node:assert/strict";
import test from "node:test";
import { expandItemGroups } from "../../terminal/posapp/src/utils/itemGroups.js";

const rows = [
	{ item_group: "Dipan Kayu", parent_item_group: "Dipan" },
	{ item_group: "Dipan", parent_item_group: "Ready Stock" },
	{ item_group: "Sofa", parent_item_group: "Ready Stock" },
	{ item_group: "Kain", parent_item_group: "Bahan Baku" },
];

test("includes nested profile groups when the root has no chip", () => {
	const visible = expandItemGroups(rows, ["Ready Stock"]);
	assert.deepEqual(rows.filter((row) => visible.has(row.item_group)), rows.slice(0, 3));
});

test("keeps a restricted profile within its own subtree", () => {
	assert.deepEqual([...expandItemGroups(rows, ["Dipan"])], ["Dipan", "Dipan Kayu"]);
});

test("falls back to exact matches for an old offline catalog", () => {
	assert.deepEqual([...expandItemGroups([{ item_group: "Dipan" }], ["Ready Stock"])], ["Ready Stock"]);
});

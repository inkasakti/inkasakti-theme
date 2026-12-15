import assert from "node:assert/strict";
import test from "node:test";
import { textToEscPos } from "../../terminal/posapp/src/utils/escpos.js";

test("prints receipt text with line breaks, safe characters and the cutter command", () => {
	const bytes = textToEscPos("Produk TéSt\r\nTotal\tRp 129.000\nSTATUS: LUNAS\x1B@\n");
	assert.deepEqual([...bytes.slice(0, 2)], [0x1b, 0x40]);
	assert.equal(new TextDecoder().decode(bytes.slice(2, -7)), "Produk TeSt\nTotal  Rp 129.000\nSTATUS: LUNAS@\n");
	assert.deepEqual([...bytes.slice(-7)], [0x1b, 0x64, 4, 0x1d, 0x56, 66, 0]);
});

test("keeps the entire text of a long receipt", () => {
	const receipt = "Barang Rp 1.000\n".repeat(9000);
	const bytes = textToEscPos(receipt);
	assert.equal(new TextDecoder().decode(bytes.slice(2, -7)), receipt);
});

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

test("fast mode keeps a small logo and centers the invoice note without rasterizing the receipt", () => {
	const logo = { data: new Uint8ClampedArray(96 * 72 * 4), width: 96, height: 72 };
	const bytes = textToEscPos([
		{ text: "TOTAL Rp 387.000" },
		{ text: "Catatan\nKirim sore", center: true },
		{ text: "Terima kasih", center: true },
	], logo);
	const raw = new TextDecoder().decode(bytes);
	assert.deepEqual([...bytes.slice(0, 13)], [27, 64, 27, 97, 1, 29, 118, 48, 0, 12, 0, 72, 0]);
	assert.ok(raw.includes("\x1ba\x00TOTAL Rp 387.000\n\x1ba\x01Catatan\nKirim sore\nTerima kasih\n"));
	assert.ok(bytes.length < 1000);
});

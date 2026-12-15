// Perintah ESC/POS dari gambar struk: kepala perintah, urutan bit, dan pemecahan gambar tinggi.
import test from "node:test";
import assert from "node:assert/strict";
import { imageToEscPos } from "../../terminal/posapp/src/utils/escpos.js";

const image = (width, height, dark) => {
	const data = new Uint8ClampedArray(width * height * 4).fill(255);
	for (const [x, y] of dark) data.set([0, 0, 0, 255], (y * width + x) * 4);
	return data;
};

test("dark pixels become set bits, left pixel first", () => {
	const bytes = [...imageToEscPos(image(16, 1, [[0, 0], [15, 0]]), 16, 1)];
	assert.deepEqual(bytes.slice(0, 2), [0x1b, 0x40]);
	assert.deepEqual(bytes.slice(2, 12), [0x1d, 0x76, 0x30, 0, 2, 0, 1, 0, 0x80, 0x01]);
});

test("transparent pixels stay white and tall images are sent in bands", () => {
	const bytes = imageToEscPos(new Uint8ClampedArray(8 * 250 * 4), 8, 250);
	assert.equal(bytes.length, 2 + (8 + 200) + (8 + 50) + 7);
	assert.equal(bytes[2 + 208 + 6], 50);
	assert.ok(bytes.slice(10, 210).every((b) => b === 0));
});

import assert from "node:assert/strict";
import test from "node:test";
import { writePrinterBytes } from "../../terminal/posapp/src/utils/receiptPrint.js";

const bytes = Uint8Array.from({ length: 47 }, (_, index) => index);

test("prefers acknowledged writes and delivers all bytes in ATT-safe chunks", async () => {
	const chunks = [];
	await writePrinterBytes({
		properties: { write: true, writeWithoutResponse: true },
		async writeValueWithResponse(chunk) { chunks.push([...chunk]); },
	}, bytes);
	assert.deepEqual(chunks.map((chunk) => chunk.length), [20, 20, 7]);
	assert.deepEqual(chunks.flat(), [...bytes]);
});

test("delivers the same bytes when the printer only accepts unacknowledged writes", async () => {
	const chunks = [];
	await writePrinterBytes({
		properties: { writeWithoutResponse: true },
		async writeValueWithoutResponse(chunk) { chunks.push([...chunk]); },
	}, bytes);
	assert.deepEqual(chunks.map((chunk) => chunk.length), [20, 20, 7]);
	assert.deepEqual(chunks.flat(), [...bytes]);
});

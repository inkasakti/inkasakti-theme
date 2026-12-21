import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { ROOT } from "./load.mjs";

const ENGINE = new URL("../../delivery_app/src/engine/offlineQueue.js", import.meta.url);
const Q = await import(ENGINE.href);

const RULES = [
	{ mode_of_payment: "QRIS", wajib_foto: 1, biaya_persen: 1, minimal_total: 1000000, keterangan: "" },
	{ mode_of_payment: "Transfer BCA", wajib_foto: 1, biaya_persen: 0, minimal_total: 0, keterangan: "" },
	{ mode_of_payment: "Cash", wajib_foto: 0, biaya_persen: 0, minimal_total: 0, keterangan: "" },
];

test("test_sort_outbox_puts_stop_actions_before_complete_trip", () => {
	const items = [
		{ id: 1, type: "complete_trip", ts: 1 },
		{ id: 2, type: "record_field_payment", ts: 2 },
		{ id: 3, type: "deliver_stop", ts: 5 },
		{ id: 4, type: "checklist", ts: 9 },
		{ id: 5, type: "deliver_stop", ts: 3 },
	];
	const order = Q.sortOutboxActions(items).map((i) => i.id);
	assert.deepEqual(order, [4, 5, 3, 2, 1]);
	assert.deepEqual(items.map((i) => i.id), [1, 2, 3, 4, 5], "input not mutated");
});

test("test_logout_blocked_when_outbox_nonempty_and_bbm_cached_offline", () => {
	assert.equal(Q.canLogout(1), false);
	assert.equal(Q.canLogout(0), true);
	assert.equal(Q.shouldPreserveOutboxOnAuthError(401), true);
	assert.equal(Q.shouldPreserveOutboxOnAuthError(403), true);
	assert.equal(Q.shouldPreserveOutboxOnAuthError(500), false);

	const blobs = [
		{ user: "a@x.id", vehicle: "VH-1", blob: "A" },
		{ user: "a@x.id", vehicle: "VH-2", blob: "B" },
		{ user: "b@x.id", vehicle: "VH-1", blob: "C" },
	];
	assert.equal(Q.findBbmBlob(blobs, "a@x.id", "VH-1").blob, "A");
	assert.equal(Q.findBbmBlob(blobs, "b@x.id", "VH-1").blob, "C");
	assert.equal(Q.findBbmBlob(blobs, "a@x.id", "VH-9"), null);
});

test("test_field_payment_preview_zero_fee_for_cash_and_transfer_one_pct_for_qris", () => {
	// DP via QRIS earlier does not matter: only the delivery mode decides the fee.
	const cash = Q.computeFieldPaymentPreview(3972000, 1986000, "Cash", RULES);
	assert.deepEqual(cash, { principal: 1986000, fee: 0, totalCustomerPays: 1986000, wajibFoto: false });
	const tf = Q.computeFieldPaymentPreview(3972000, 1986000, "Transfer BCA", RULES);
	assert.deepEqual(tf, { principal: 1986000, fee: 0, totalCustomerPays: 1986000, wajibFoto: true });
	const qris = Q.computeFieldPaymentPreview(3972000, 1986000, "QRIS", RULES);
	assert.deepEqual(qris, { principal: 1986000, fee: 19860, totalCustomerPays: 2005860, wajibFoto: true });
	// below minimal_total: no fee
	assert.equal(Q.computeFieldPaymentPreview(900000, 500000, "QRIS", RULES).fee, 0);
	// unknown mode / empty
	assert.equal(Q.computeFieldPaymentPreview(3972000, 100, "Lain", RULES).fee, 0);
	assert.equal(Q.computeFieldPaymentPreview(3972000, 0, "QRIS", RULES).totalCustomerPays, 0);
});

test("banker's rounding to integer rupiah", () => {
	const rules = [{ mode_of_payment: "QRIS", wajib_foto: 0, biaya_persen: 1, minimal_total: 0 }];
	assert.equal(Q.computeFieldPaymentPreview(1, 250, "QRIS", rules).fee, 2); // 2.5 -> 2
	assert.equal(Q.computeFieldPaymentPreview(1, 350, "QRIS", rules).fee, 4); // 3.5 -> 4
	assert.equal(Q.computeFieldPaymentPreview(1, 349, "QRIS", rules).fee, 3); // 3.49 -> 3
	assert.equal(Q.roundHalfEven(0.5), 0);
	assert.equal(Q.roundHalfEven(1.5), 2);
});

test("replay stops on auth error and keeps the outbox, complete_trip waits for stop actions", async () => {
	const items = [
		{ id: 1, type: "deliver_stop", ts: 1, trip: "T1" },
		{ id: 2, type: "record_field_payment", ts: 2, trip: "T1" },
		{ id: 3, type: "complete_trip", ts: 3, trip: "T1" },
	];
	const sent = [];
	const done = [];
	const res = await Q.replayOutbox(items, {
		send: async (it) => {
			sent.push(it.id);
			if (it.id === 2) throw { response: { status: 417 } };
		},
		onDone: async (it) => done.push(it.id),
	});
	assert.deepEqual(sent, [1, 2], "complete_trip skipped while payment failed");
	assert.deepEqual(done, [1]);
	assert.equal(res.halted, null);
	assert.equal(res.failed.length, 1);

	const auth = await Q.replayOutbox(items, {
		send: async () => {
			throw { response: { status: 401 } };
		},
		onDone: async () => assert.fail("nothing done on auth error"),
	});
	assert.equal(auth.halted, "auth");

	const net = await Q.replayOutbox(items, {
		send: async () => {
			throw new Error("Network Error");
		},
		onDone: async () => assert.fail("nothing done offline"),
	});
	assert.equal(net.halted, "network");
});

test("applyActionToTrip patches stop locally for offline UI", () => {
	const trip = { status: "Dalam Perjalanan", stops: [{ name: "S1", status_kirim: "Menunggu", sisa_tagihan: 100, total_nota: 200 }] };
	const delivered = Q.applyActionToTrip(trip, { type: "deliver_stop", payload: { stop_name: "S1", status_kirim: "Terkirim", nama_penerima: "Ibu" } });
	assert.equal(delivered.stops[0].status_kirim, "Terkirim");
	assert.equal(delivered.stops[0].nama_penerima, "Ibu");
	assert.equal(trip.stops[0].status_kirim, "Menunggu", "no mutation");
	const paid = Q.applyActionToTrip(delivered, { type: "record_field_payment", payload: { stop_name: "S1", metode: "Cash", nominal: 100 } });
	assert.equal(paid.stops[0].status_verifikasi_bayar, "Tunai di Sopir");
	assert.equal(Q.cashHeldTotal(paid), 100);
	assert.equal(Q.applyActionToTrip(paid, { type: "complete_trip", payload: {} }).status, "Selesai");
});

test("no raw colour literals in delivery_app/src", () => {
	const RAW = /#[0-9a-fA-F]{3,8}\b|\brgba?\(/;
	const src = path.join(ROOT, "delivery_app/src");
	const offenders = [];
	const walk = (dir) => {
		for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
			const p = path.join(dir, e.name);
			if (e.isDirectory()) walk(p);
			else if (/\.(css|js|jsx)$/.test(e.name) && RAW.test(fs.readFileSync(p, "utf8"))) offenders.push(path.relative(ROOT, p));
		}
	};
	walk(src);
	assert.deepEqual(offenders, []);
});

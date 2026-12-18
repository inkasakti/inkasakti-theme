import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { load, PUBLIC, plain } from "./load.mjs";

const { ik_selfie_core: C } = load("selfie_core.js");
const camera = fs.readFileSync(path.join(PUBLIC, "js", "selfie_camera.js"), "utf8");

test("labels and success messages are Indonesian", () => {
	assert.equal(C.nextLabel("IN"), "Check-in");
	assert.equal(C.nextLabel("OUT"), "Check-out");
	assert.equal(C.successMessage("IN"), "Check-in berhasil");
	assert.equal(C.successMessage("OUT"), "Check-out berhasil");
});

test("camera errors explain what to do", () => {
	assert.match(C.messageFor({ name: "NotAllowedError" }), /Izinkan akses kamera/);
	assert.match(C.messageFor({ name: "NotFoundError" }), /tidak menemukan kamera/i);
	assert.match(C.messageFor({ name: "NotReadableError" }), /dipakai aplikasi lain/);
	assert.match(C.messageFor(new Error("x")), /Kamera tidak bisa dibuka/);
});

test("server messages are read from Frappe responses", () => {
	const data = { _server_messages: JSON.stringify([JSON.stringify({ message: "<b>Foto ini sudah pernah dipakai.</b>" })]) };
	assert.deepEqual(JSON.parse(JSON.stringify(C.serverMessages(data))), ["Foto ini sudah pernah dipakai."]);
	assert.deepEqual(JSON.parse(JSON.stringify(C.serverMessages({ exception: "x" }))), []);
});

test("face guidance texts are Indonesian", () => {
	for (const key of ["noFace", "manyFaces", "outside", "closer", "eyes", "straight", "still", "blurry"]) {
		assert.ok(C.TEXT[key] && !/[A-Z][a-z]+ your/.test(C.TEXT[key]), key);
	}
});

test("camera screen only uses the live front camera", () => {
	assert.ok(!/type=["']file["']/.test(camera), "no file input");
	assert.ok(!/capture=/.test(camera), "no capture attribute");
	assert.match(camera, /facingMode:\s*\{\s*ideal:\s*"user"\s*\}/);
	assert.match(camera, /getUserMedia/);
	assert.ok(!/HandLandmarker|hand_landmarker/.test(camera), "hand model not used");
	assert.match(camera, /inkasakti_theme\.selfie\.api\.start/);
	assert.match(camera, /inkasakti_theme\.selfie\.api\.submit/);
	assert.match(camera, /window\.ik_selfie = \{ open, close \}/, "the HR app opens the camera itself");
	assert.ok(!/stopImmediatePropagation/.test(camera), "no longer takes over another app's button");
});

// ---------- office radius (1.2.0) ----------
const OFFICE = { lat: -2.559865, lon: 140.714109, radius: 350 };

test("distance matches the server's haversine", () => {
	assert.ok(Math.abs(C.distance(0, 0, 0.001, 0) - 111.19) < 0.1);
	assert.ok(C.distance(OFFICE.lat, OFFICE.lon, -2.55992, 140.71406) < 20);
});

test("distance labels use metres then km with a decimal comma", () => {
	assert.equal(C.distanceLabel(120.4), "120 m");
	assert.equal(C.distanceLabel(3249), "3,2 km");
	assert.equal(C.distanceLabel(null), "lokasi tidak terbaca");
});

test("zone: inside, outside, no GPS, no office", () => {
	assert.equal(C.zone(OFFICE, -2.55992, 140.71406).inside, true);
	const far = C.zone(OFFICE, -2.531, 140.7);
	assert.equal(far.inside, false);
	assert.ok(far.distance > 3000);
	assert.deepEqual(plain(C.zone(OFFICE, null, null)), { inside: false, distance: null });
	assert.deepEqual(plain(C.zone(null, null, null)), { inside: true, distance: null });
});

test("location line shown under the photo", () => {
	assert.equal(C.locationText(C.zone(OFFICE, -2.55992, 140.71406)), "Di area kantor · 8 m");
	assert.equal(C.locationText({ inside: false, distance: 3249 }), "Di luar area kantor · 3,2 km");
	assert.equal(C.locationText({ inside: false, distance: null }), "Lokasi tidak terbaca");
	assert.equal(C.locationText({ inside: true, distance: null }), "");
});

test("outside the office: reason and note are required before sending", () => {
	assert.deepEqual(plain(C.REASONS), ["Perjalanan dinas", "Kerja lapangan"]);
	assert.equal(C.canSend({ inside: true }), true);
	assert.equal(C.canSend({ inside: false }), false);
	assert.equal(C.canSend({ inside: false, reason: "Kerja lapangan", note: "  " }), false);
	assert.equal(C.canSend({ inside: false, reason: "Liburan", note: "x" }), false);
	assert.equal(C.canSend({ inside: false, reason: "Kerja lapangan", note: "x".repeat(141) }), false);
	assert.equal(C.canSend({ inside: false, reason: "Perjalanan dinas", note: "Kunjungan Sentani" }), true);
});

test("pending check-ins get a different success message", () => {
	assert.equal(C.successMessage("IN", "Menunggu persetujuan"), "Absen terkirim, menunggu persetujuan atasan");
	assert.equal(C.successMessage("IN", "Di area kantor"), "Check-in berhasil");
});

test("smaller face oval: half the previous area", () => {
	assert.match(camera, /const CIRCLE_RX = 0\.24;/);
	assert.match(camera, /const CIRCLE_RY = 0\.32;/);
	assert.match(camera, /const MIN_FACE_HEIGHT = 0\.2;/);
	const css = fs.readFileSync(path.join(PUBLIC, "css", "spa", "selfie.css"), "utf8");
	assert.match(css, /\.ik-cam-oval \{[^}]*width: 48%; height: 64%;/);
});

test("camera sends reason and note and shows the reason picker", () => {
	assert.match(camera, /reason: state\.reason/);
	assert.match(camera, /note: state\.note/);
	assert.match(camera, /ik-cam-reason/);
	assert.match(camera, /ik-cam-late/);
	assert.match(camera, /late_reason:/);
	assert.match(camera, /late_note:/);
});

test("late checkout requires a reason, and a note when Lainnya is picked", () => {
	assert.deepEqual(plain(C.LATE_CHECKOUT_REASONS), ["Lembur", "Lupa check-out", "Pekerjaan belum selesai", "Lainnya"]);
	assert.equal(C.canSendLateCheckout({ lateCheckout: false }), true);
	assert.equal(C.canSendLateCheckout({ lateCheckout: true }), false);
	assert.equal(C.canSendLateCheckout({ lateCheckout: true, lateReason: "Lupa check-out" }), true);
	assert.equal(C.canSendLateCheckout({ lateCheckout: true, lateReason: "Lainnya", lateNote: "  " }), false);
	assert.equal(C.canSendLateCheckout({ lateCheckout: true, lateReason: "Lainnya", lateNote: "Rapat malam" }), true);
	assert.equal(C.canSendLateCheckout({ lateCheckout: true, lateReason: "Lainnya", lateNote: "x".repeat(141) }), false);
});

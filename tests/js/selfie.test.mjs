import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { load, PUBLIC } from "./load.mjs";

const { ik_selfie_core: C } = load("selfie_core.js");
const camera = fs.readFileSync(path.join(PUBLIC, "js", "selfie_camera.js"), "utf8");

const el = (inside) => ({ closest: (sel) => (inside && sel === "#open-checkin-modal" ? {} : null) });

test("intercepts only the HR app check-in button", () => {
	assert.equal(C.shouldIntercept(el(true)), true);
	assert.equal(C.shouldIntercept(el(false)), false);
	assert.equal(C.shouldIntercept(null), false);
	assert.equal(C.shouldIntercept({}), false);
});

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
	assert.match(camera, /addEventListener\("click",[\s\S]*?true\)/, "listens in capture phase");
	assert.match(camera, /stopImmediatePropagation/);
});

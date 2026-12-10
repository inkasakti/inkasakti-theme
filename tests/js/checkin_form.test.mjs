import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { load, PUBLIC, plain } from "./load.mjs";

const { ik_checkin_form: F } = load("employee_checkin.js");
const doc = (over = {}) => ({ ik_location_status: "Menunggu persetujuan", ik_approver: "boss@x.id", ...over });

test("indicator colour per location status", () => {
	assert.deepEqual(plain(F.indicator("Di area kantor")), ["Di area kantor", "green"]);
	assert.deepEqual(plain(F.indicator("Disetujui")), ["Disetujui", "green"]);
	assert.deepEqual(plain(F.indicator("Menunggu persetujuan")), ["Menunggu persetujuan", "orange"]);
	assert.deepEqual(plain(F.indicator("Ditolak")), ["Ditolak", "red"]);
	assert.equal(F.indicator(""), null);
	assert.equal(F.indicator(undefined), null);
});

test("approve/reject buttons only for pending and for a reviewer", () => {
	assert.equal(F.mayReview(doc(), { user: "boss@x.id", roles: [] }), true);
	assert.equal(F.mayReview(doc(), { user: "hr@x.id", roles: ["HR Manager"] }), true);
	assert.equal(F.mayReview(doc(), { user: "Administrator", roles: [] }), true);
	assert.equal(F.mayReview(doc(), { user: "someone@x.id", roles: ["Employee"] }), false);
	assert.equal(F.mayReview(doc({ ik_location_status: "Disetujui" }), { user: "boss@x.id", roles: [] }), false);
});

test("calls the review endpoint", () => {
	assert.equal(F.METHOD, "inkasakti_theme.selfie.approval.review");
});

test("registers a refresh handler when Frappe is present", () => {
	const handlers = {};
	const sandbox = { window: {}, frappe: { ui: { form: { on: (dt, h) => (handlers[dt] = h) } } }, __: (s) => s };
	vm.createContext(sandbox);
	vm.runInContext(fs.readFileSync(path.join(PUBLIC, "js", "employee_checkin.js"), "utf8"), sandbox);
	assert.equal(typeof handlers["Employee Checkin"].refresh, "function");
});

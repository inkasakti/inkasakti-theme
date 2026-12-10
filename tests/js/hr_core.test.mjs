import { test } from "node:test";
import assert from "node:assert/strict";
import * as C from "../../inkasakti_theme/public/hr/core.js";
import { ICONS } from "../../inkasakti_theme/public/hr/icons.js";

test("route", () => {
	assert.deepEqual(C.route("/hrms"), { name: "" });
	assert.deepEqual(C.route("/hrms/"), { name: "" });
	assert.deepEqual(C.route("/hrms/absen"), { name: "absen" });
	assert.deepEqual(C.route("/hrms/leave-application/new"), { legacy: true });
});

test("dates and clock", () => {
	assert.equal(C.longDate("2026-12-10"), "Kamis, 10 Desember 2026");
	assert.equal(C.clock("2026-12-10 07:58:12.5"), "07.58");
	assert.equal(C.clock("2026-12-10"), "");
	assert.equal(C.initials("Claudya Putri Ayu"), "CA");
	assert.equal(C.initials(""), "?");
});

test("today card entries", () => {
	assert.equal(C.entry(null).text, "Belum");
	assert.equal(C.entry({ time: "2026-12-10 08:01:00", status: "Di area kantor" }).tone, "ok");
	assert.equal(C.entry({ time: "2026-12-10 08:01:00", status: C.PENDING }).tone, "wait");
	assert.equal(C.entry({ time: "2026-12-10 08:01:00", status: C.REJECTED }).tone, "bad");
	assert.equal(C.doneText({ log_type: "OUT", status: C.PENDING }).title, "Check-out terkirim");
	assert.equal(C.doneText({ log_type: "IN", status: "Di area kantor" }).title, "Check-in berhasil");
});

test("theme and badge", () => {
	assert.equal(C.theme("auto", true), "dark");
	assert.equal(C.theme("light", true), "light");
	assert.equal(C.theme(null, false), "light");
	assert.equal(C.badge(0), "");
	assert.equal(C.badge(120), "99+");
});

test("menu: every icon exists, legacy links open the old app", () => {
	for (const m of [...C.MENU, ...C.MORE]) {
		assert.ok(ICONS[m.icon], m.icon);
		if (m.href) assert.match(m.href, /^\/hrms\/.+\?v1=1$/);
	}
	assert.equal(C.MENU.length, 8);
});

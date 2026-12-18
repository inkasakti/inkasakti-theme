import { test } from "node:test";
import assert from "node:assert/strict";
import * as C from "../../inkasakti_theme/public/hr/core.js";
import { ICONS } from "../../inkasakti_theme/public/hr/icons.js";

test("route", () => {
	assert.deepEqual(C.route("/hrms"), { name: "" });
	assert.deepEqual(C.route("/hrms/"), { name: "" });
	assert.deepEqual(C.route("/hrms/absen"), { name: "absen" });
	assert.deepEqual(C.route("/hrms/slip"), { name: "slip" });
	assert.deepEqual(C.route("/hrms/leave-application/new"), { name: "" }); // old HRMS paths land on home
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
	assert.deepEqual(C.entry(null, { leave: "Cuti Tahunan" }), { time: "--.--", text: "Cuti", tone: "info", tag: "Cuti Tahunan", tagTone: "info" });
	assert.equal(C.entry({ time: "2026-12-10 08:01:00", status: "Di area kantor" }).tone, "ok");
	assert.equal(C.entry({ time: "2026-12-10 09:01:00", status: "Di area kantor", tag: "Terlambat" }).tagTone, "bad");
	assert.equal(C.entry({ time: "2026-12-10 13:00:00", status: "Di area kantor", tag: "Pulang cepat" }).tagTone, "wait");
	assert.equal(C.entry({ time: "2026-12-10 17:00:00", status: "Di area kantor", tag: "Lewat jam kerja" }).tagTone, "wait");
	assert.equal(C.entry({ time: "2026-12-10 16:30:00", status: "Di area kantor", tag: "Tepat waktu" }).tagTone, "ok");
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

test("menu: flat list, every item opens a v2 screen, no Lainnya", () => {
	assert.equal(C.MORE, undefined);
	assert.equal(C.MENU.some((m) => m.id === "lainnya"), false);
	for (const m of C.MENU) {
		assert.ok(ICONS[m.icon], m.icon);
		assert.ok(m.action || C.ROUTES.includes(m.to), m.id);
		assert.equal(m.href, undefined);
	}
	assert.equal(C.MENU.length, 10);
});

test("forms", () => {
	for (const kind of Object.keys(C.FORMS)) assert.ok(C.ROUTES.includes(kind), kind);
	const d = C.blankForm("cuti");
	assert.equal(d.from_date, "");
	assert.equal(d.to_date, "");
	assert.equal(C.missing("cuti", d), "Jenis cuti");
	d.leave_type = "Sick Leave";
	assert.equal(C.missing("cuti", d), "Mulai");
	d.from_date = "2026-12-20";
	assert.equal(C.missing("cuti", d), "Sampai");
	d.to_date = "2026-12-20";
	assert.equal(C.missing("cuti", d), "");
	d.to_date = "2026-12-19";
	assert.equal(C.missing("cuti", d), "Sampai");
	assert.equal(C.missing("reimburse", { ...C.blankForm("reimburse"), expense_type: "Food", amount: 5000 }), "");
	assert.equal(C.parseMoney("Rp 1.250.000"), 1250000);
	assert.equal(C.rupiah(1250000), "Rp 1.250.000");
});

test("calendar", () => {
	const w = C.weeks("2026-12");
	assert.equal(w[0][0], null); // 1 Dec 2026 is a Tuesday, Monday first
	assert.equal(w[0][1], "2026-12-01");
	assert.ok(w.every((row) => row.length === 7));
	assert.equal(C.shiftMonth("2026-01", -1), "2025-12");
	assert.equal(C.monthLabel("2026-12"), "Desember 2026");
	assert.equal(C.span("2026-12-03|2026-12-05"), "3 Des - 5 Des 2026");
	assert.equal(C.dayMark({ in: "x", late: true }), "late");
	assert.equal(C.dayMark({ leave: "Sick", in: "x" }), "leave");
	assert.equal(C.dayMark({ holiday: "Natal" }), "holiday");
	assert.equal(C.pinDigits("24-04-89x"), "240489");
});

test("HR icons come from Frappe's Lucide sprite", () => {
	for (const [key, html] of Object.entries(ICONS)) {
		assert.match(html, /<use href="\/assets\/frappe\/icons\/lucide\/icons\.svg#icon-[a-z-]+"><\/use>/, key);
		assert.ok(!/<path/.test(html), key);
	}
});

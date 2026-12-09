import test from "node:test";
import assert from "node:assert/strict";
import { load, allow, plain } from "./load.mjs";

const w = load("config.js", "icons.js", "home.js");
const H = w.ik_home;
const items = [
	{ label: "A", route: "/desk/a", doctype: "Sales Invoice", perm: "read" },
	{ label: "B", route: "/desk/b/new", doctype: "Sales Order", perm: "create" },
	{ label: "C", route: "/helpdesk", doctype: "HD Ticket", app: "helpdesk" },
];

test("filter hides items the user cannot read", () => {
	const out = H.filter(items, allow({ can_read: (d) => d !== "Sales Invoice" }));
	assert.deepEqual(plain(out.map((i) => i.label)), ["B", "C"]);
});

test("filter uses can_create for perm create", () => {
	const out = H.filter(items, allow({ can_create: () => false }));
	assert.deepEqual(plain(out.map((i) => i.label)), ["A", "C"]);
});

test("requires app", () => {
	const out = H.filter(items, allow({ has_app: (a) => a !== "helpdesk" }));
	assert.deepEqual(plain(out.map((i) => i.label)), ["A", "B"]);
});

test("menu group disappears when none of its links are readable", () => {
	const html = H.sidebar_html(w.ik_config, allow({ can_read: (d) => !["BOM", "Work Order", "Job Card", "Production Plan"].includes(d) }));
	assert.ok(!html.includes(">Manufacturing<"));
	assert.ok(html.includes(">Sales<"));
});

test("sidebar uses img when sidebar_logo set, mark plus name when null", () => {
	const withLogo = H.sidebar_html(w.ik_config, allow());
	assert.ok(withLogo.includes(`src="${w.ik_config.BRAND.sidebar_logo}"`));
	assert.ok(withLogo.includes('alt="Inkasakti"'));
	const cfg = { ...w.ik_config, BRAND: { ...w.ik_config.BRAND, sidebar_logo: null } };
	const fallback = H.sidebar_html(cfg, allow());
	assert.ok(fallback.includes(`src="${cfg.BRAND.mark}"`));
	assert.ok(fallback.includes(">Inkasakti<"));
});

test("dashboard item carries the pillar marker", () => {
	assert.match(H.sidebar_html(w.ik_config, allow()), /class="ik-item ik-pillar active"/);
});

test("escapes labels", () => {
	const cfg = { ...w.ik_config, MENU: [{ title: "<b>x</b>", icon: "box", links: [{ label: "<i>y</i>", route: "/desk/x", doctype: "X" }] }] };
	const html = H.sidebar_html(cfg, allow());
	assert.ok(!html.includes("<b>x</b>") && html.includes("&lt;b&gt;x&lt;/b&gt;"));
	assert.ok(html.includes("&lt;i&gt;y&lt;/i&gt;"));
});

test("today placeholder in filters becomes a date", () => {
	const f = H.resolve_filters({ attendance_date: "today", status: "Present" }, "2026-12-09");
	assert.deepEqual(plain(f), { attendance_date: "2026-12-09", status: "Present" });
});

test("nothing is drawn in dark mode", () => {
	assert.equal(H.should_render("dark"), false);
	assert.equal(H.should_render("light"), true);
	assert.equal(H.should_render(undefined), true);
});

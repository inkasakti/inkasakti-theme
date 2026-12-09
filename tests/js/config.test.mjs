import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { load, PUBLIC, plain } from "./load.mjs";

const { ik_config: C } = load("config.js");

test("every menu link and figure has label, route and doctype", () => {
	const links = C.MENU.flatMap((g) => g.links);
	for (const item of [...links, ...C.FIGURES, ...C.SHORTCUTS]) {
		assert.ok(item.label, JSON.stringify(item));
		assert.match(item.route, /^\//, item.label);
		assert.ok(item.doctype, item.label);
	}
});

test("no FizMoh-only entries", () => {
	const text = JSON.stringify(C);
	for (const word of ["fizmoh", "Cafe", "Gratuity", "WPS", "Document gallery", "document-gallery"]) {
		assert.ok(!text.toLowerCase().includes(word.toLowerCase()), word);
	}
});

test("Manufacturing menu has BOM, Work Order, Job Card", () => {
	const group = C.MENU.find((g) => g.title === "Manufacturing");
	assert.ok(group);
	const doctypes = group.links.map((l) => l.doctype);
	for (const d of ["BOM", "Work Order", "Job Card"]) assert.ok(doctypes.includes(d), d);
});

test("figures use the three tones in spec order", () => {
	assert.deepEqual(plain(C.FIGURES.map((f) => f.doctype)), ["Sales Order", "Work Order", "Attendance", "Sales Invoice"]);
	assert.deepEqual(plain(C.FIGURES.map((f) => f.tone)), ["yellow", "night", "plain", "plain"]);
});

test("no module defines colour", () => {
	for (const [name, m] of Object.entries(C.MODULES)) {
		assert.equal(m.colour, undefined, name);
		assert.equal(m.color, undefined, name);
	}
	assert.ok(C.MODULES.Manufacturing);
	for (const target of Object.values(C.ALIAS)) assert.ok(C.MODULES[target], target);
});

test("BRAND.sidebar_logo points to an existing file under public/brand", () => {
	assert.match(C.BRAND.sidebar_logo, /^\/assets\/inkasakti_theme\/brand\//);
	const file = path.join(PUBLIC, C.BRAND.sidebar_logo.replace("/assets/inkasakti_theme/", ""));
	assert.ok(fs.existsSync(file), file);
});

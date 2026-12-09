import test from "node:test";
import assert from "node:assert/strict";
import { load, allow } from "./load.mjs";

const w = load("config.js", "icons.js", "home.js", "modules.js");
const M = w.ik_module;

test("build returns null for unknown module", () => {
	assert.equal(M.build("Not a workspace", allow()), null);
});

test("build resolves workspace names through ALIAS", () => {
	const html = M.build("Selling", allow());
	assert.ok(html.includes('data-module="Selling"'));
	assert.ok(html.includes(">Quotations<"));
});

test("build for Manufacturing lists BOM figure", () => {
	const html = M.build("Manufacturing", allow());
	assert.ok(html.includes(">Bills of materials<"));
	assert.ok(html.includes('href="/desk/bom?is_active=1"'));
});

test("no inline style attribute in output", () => {
	for (const name of Object.keys(w.ik_config.ALIAS)) {
		const html = M.build(name, allow()) || "";
		assert.ok(!/style=/.test(html), name);
	}
});

test("unreadable doctypes are filtered out", () => {
	const html = M.build("Manufacturing", allow({ can_read: (d) => d !== "BOM", can_create: (d) => d !== "BOM" }));
	assert.ok(!html.includes(">Bills of materials<"));
	assert.ok(!html.includes("New BOM"));
	assert.ok(html.includes("Work orders in progress"));
});

test("action links: create goes to /new, route wins, list otherwise", () => {
	const html = M.build("Manufacturing", allow());
	assert.ok(html.includes('href="/desk/work-order/new"'));
	assert.ok(M.build("POS", allow()).includes('href="/pos"'));
});

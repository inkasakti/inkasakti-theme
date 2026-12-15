import test from "node:test";
import assert from "node:assert/strict";
import { load } from "./load.mjs";

const H = load("home.js").ik_home;
const user = { id: "a@x", first_name: "<b>Ana</b>", initials: "AN", greeting: "Good morning", date: "Kamis" };

test("greeting links to the Inkasakti workspace and escapes names", () => {
	const html = H.home_html(user);
	assert.ok(html.includes('href="/desk/inkasakti"'));
	assert.ok(!html.includes("<b>Ana</b>") && html.includes("&lt;b&gt;Ana&lt;/b&gt;"));
	assert.ok(!html.includes("ik-figure") && !html.includes("ik-side"), "figures and menu are the workspace now");
});

test("nothing is drawn in dark mode", () => {
	assert.equal(H.should_render("dark"), false);
	assert.equal(H.should_render("light"), true);
	assert.equal(H.should_render(undefined), true);
});

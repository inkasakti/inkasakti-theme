import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import * as Push from "../../inkasakti_theme/public/hr/push.js";
import { PUBLIC } from "./load.mjs";

test("push helpers are safe without browser globals", () => {
	assert.equal(Push.PROJECT, "hrms");
	assert.equal(Push.TOKEN_KEY, "firebase_token_hrms");
	assert.equal(Push.supported(), false);
	assert.equal(Push.isEnabled(), false);
});

test("push-sw always uses Inkasakti icon instead of HRMS payload icon", () => {
	const sw = fs.readFileSync(path.join(PUBLIC, "hr", "push-sw.js"), "utf8");
	assert.match(sw, /const icon = "\/assets\/inkasakti_theme\/hrms\/icon-192\.png";/);
	assert.ok(!sw.includes("notif.icon"));
	assert.ok(!sw.includes("notification_icon"));
});

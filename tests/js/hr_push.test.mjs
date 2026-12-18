import { test } from "node:test";
import assert from "node:assert/strict";
import * as Push from "../../inkasakti_theme/public/hr/push.js";

test("push helpers are safe without browser globals", () => {
	assert.equal(Push.PROJECT, "hrms");
	assert.equal(Push.TOKEN_KEY, "firebase_token_hrms");
	assert.equal(Push.supported(), false);
	assert.equal(Push.isEnabled(), false);
});

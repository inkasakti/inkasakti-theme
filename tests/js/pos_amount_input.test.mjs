// Kolom nominal POS: titik ribuan muncul saat mengetik, angkanya tetap sama.
import test from "node:test";
import assert from "node:assert/strict";
import { amountToText, caretAfterGrouping, groupTypedAmount, parseTypedAmount } from "../../terminal/posapp/src/utils/number.js";
import { MOBILE_QUERY } from "../../terminal/posapp/src/utils/breakpoints.js";

const IDR = "#.###,##";

test("groups while typing and reads the same number back", () => {
	for (const [typed, text, value] of [
		["1500000", "1.500.000", 1500000],
		["1.5000", "15.000", 15000],
		["05", "5", 5],
		["765087,5", "765.087,5", 765087.5],
		["12,", "12,", 12],
		[",5", "0,5", 0.5],
		["", "", ""],
		["abc", "", ""],
		["-500", "500", 500],
	]) {
		assert.equal(groupTypedAmount(typed, IDR), text, typed);
		assert.equal(parseTypedAmount(text, IDR), value, typed);
	}
	assert.equal(groupTypedAmount("1500000.5", "#,###.##"), "1,500,000.5");
	assert.equal(groupTypedAmount("-500", IDR, true), "-500");
	assert.equal(parseTypedAmount("-1.500", IDR), -1500);
});

test("stored amounts are shown grouped", () => {
	assert.equal(amountToText(7268162.5, IDR), "7.268.162,5");
	assert.equal(amountToText(0, IDR), "0");
	assert.equal(amountToText("", IDR), "");
	assert.equal(amountToText(null, IDR), "");
});

test("the caret stays behind the digit just typed", () => {
	// "1.500|.000" + "7" typed -> "1.5007|.000" -> "15.007|.000"
	assert.equal(caretAfterGrouping("1.5007.000", 6, "15.007.000", IDR), 6);
	assert.equal(caretAfterGrouping("1000", 4, "1.000", IDR), 5);
	assert.equal(caretAfterGrouping("21.000", 1, "21.000", IDR), 1);
});

test("a landscape tablet with its keyboard open keeps the tablet layout", () => {
	assert.match(MOBILE_QUERY, /\(max-width: 959\.98px\) and \(max-height: 500px\) and \(orientation: landscape\)/);
});

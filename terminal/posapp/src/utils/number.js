// Mirrors Frappe's flt(value, precision) rounding — exponential notation
// avoids the classic (0.1 + 0.2).toFixed(2) style float artifacts that plain
// multiply/Math.round/divide can introduce.
export const flt = (value, precision = 2) => {
	const num = typeof value === "number" ? value : parseFloat(value);
	if (Number.isNaN(num)) return 0;
	return Number(`${Math.round(Number(`${num}e${precision}`))}e-${precision}`);
};

// Currency amounts (rate, amount, discount, totals) — round to the site's
// Currency Precision (posSessionStore.currencyPrecision).
export const roundCurrency = (value, precision) => flt(value, precision);

// Float fields (qty, discount percentage) — round to Float Precision
// (posSessionStore.floatPrecision).
export const roundQty = (value, precision) => flt(value, precision);

// Frappe's Number Format options (Currency.number_format / System Settings) ->
// separators, mirroring frappe's own get_number_format_info. Digit grouping
// follows the currency itself (e.g. INR's lakh/crore "#,##,###.##" vs USD's
// "#,###.##" vs EUR's "#.###,##"), never a hardcoded locale.
const NUMBER_FORMATS = {
	"#,###.##": { decimal: ".", group: "," },
	"#.###,##": { decimal: ",", group: "." },
	"# ###.##": { decimal: ".", group: " " },
	"# ###,##": { decimal: ",", group: " " },
	"#'###.##": { decimal: ".", group: "'" },
	"#, ###.##": { decimal: ".", group: ", " },
	"#,##,###.##": { decimal: ".", group: ",", indian: true },
	"#,###.###": { decimal: ".", group: "," },
	"#.###": { decimal: ",", group: "." },
	"#,###": { decimal: ".", group: "," },
	"#.########": { decimal: ".", group: "" },
};
export const DEFAULT_NUMBER_FORMAT = "#,###.##";

export const numberFormatInfo = (numberFormat) =>
	NUMBER_FORMATS[numberFormat] || NUMBER_FORMATS[DEFAULT_NUMBER_FORMAT];

export const groupDigits = (digits, { group, indian }) => {
	if (!group || digits.length <= 3) return digits;
	if (indian) {
		const head = digits.slice(0, -3).replace(/\B(?=(\d{2})+(?!\d))/g, group);
		return `${head}${group}${digits.slice(-3)}`;
	}
	return digits.replace(/\B(?=(\d{3})+(?!\d))/g, group);
};

// Text of an amount field while it is being typed: digits grouped as the currency
// writes them ("1500000" -> "1.500.000"), a half-typed decimal ("1.500,") kept.
export const groupTypedAmount = (text, numberFormat, allowNegative = false) => {
	const info = numberFormatInfo(numberFormat);
	const negative = allowNegative && text.trim().startsWith("-");
	const [whole, ...rest] = text.split(info.decimal);
	const digits = whole.replace(/\D/g, "").replace(/^0+(?=\d)/, "");
	const decimals = rest.length ? info.decimal + rest.join("").replace(/\D/g, "") : "";
	if (!digits && !decimals) return negative ? "-" : "";
	return `${negative ? "-" : ""}${groupDigits(digits || "0", info)}${decimals}`;
};

// "" for an empty field, otherwise the number the text stands for.
export const parseTypedAmount = (text, numberFormat) => {
	if (!/\d/.test(text)) return "";
	const { decimal } = numberFormatInfo(numberFormat);
	const [whole, fraction = ""] = text.split(decimal);
	return Number(`${whole.replace(/[^\d-]/g, "")}.${fraction || 0}`);
};

export const amountToText = (value, numberFormat) =>
	value === "" || value === null || value === undefined || Number.isNaN(Number(value))
		? ""
		: groupTypedAmount(String(value).replace(".", numberFormatInfo(numberFormat).decimal), numberFormat, true);

// Where the caret goes after regrouping: behind the same number of digits/decimals as before.
export const caretAfterGrouping = (before, caret, after, numberFormat) => {
	const { decimal } = numberFormatInfo(numberFormat);
	const counts = (char) => /\d/.test(char) || char === decimal;
	let right = [...before.slice(caret)].filter(counts).length;
	let position = after.length;
	while (position > 0 && right > 0) {
		position -= 1;
		if (counts(after[position])) right -= 1;
	}
	// Never behind a separator: backspace there would delete only the dot, which comes right back.
	while (position > 0 && !counts(after[position - 1])) position -= 1;
	return position;
};

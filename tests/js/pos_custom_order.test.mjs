// Util halaman Custom di terminal (terminal/posapp/src/utils/customOrder.js). Harga tidak dihitung di klien.
import test from "node:test";
import assert from "node:assert/strict";
import { parseSets, bahanTabs, formatStockQty, visibleColours, cartLineFromQuote, splitCart, dpMinimum, quotationOf, appendCustomLine, canMerge, isNamedCustomer, cartCustomerAction, specsFromForm, kainAvailable, dipanAvailable, sofaTotalSeats, laciAllowed, pruneToppings, groupByKelompok } from "../../terminal/posapp/src/utils/customOrder.js";

test("parseSets splits sets into seat counts", () => {
	assert.deepEqual(parseSets("221 211"), [[2, 2, 1], [2, 1, 1]]);
	assert.deepEqual(parseSets("  3  "), [[3]]);
	assert.deepEqual(parseSets(""), []);
	assert.deepEqual(parseSets("   "), []);
});

test("parseSets rejects anything but digits 1-9 and spaces", () => {
	for (const bad of ["22a", "20", "2-2", "2,1", "0"]) assert.throws(() => parseSets(bad), Error, bad);
});

const BAHAN = [
	{ item_code: "KAIN-PRINCESS", grup: "Kain" },
	{ item_code: "KAIN-HUMMER", grup: "Kain" },
	{ item_code: "KULIT-HUMMER", grup: "Kulit" },
];

test("bahanTabs disables unavailable bahan and empty tabs", () => {
	const tabs = bahanTabs(BAHAN, ["KAIN-PRINCESS"]);
	assert.deepEqual(tabs.map((t) => [t.grup, t.disabled]), [["Kain", false], ["Kulit", true]]);
	assert.deepEqual(tabs[0].items.map((i) => [i.item_code, i.disabled]), [["KAIN-PRINCESS", false], ["KAIN-HUMMER", true]]);
	assert.equal(tabs[1].items[0].disabled, true);
});

test("bahanTabs keeps both tabs when no bahan at all", () => {
	const tabs = bahanTabs([], []);
	assert.deepEqual(tabs.map((t) => [t.grup, t.disabled, t.items.length]), [["Kain", true, 0], ["Kulit", true, 0]]);
});

test("bahanTabs disables priced bahan with stok_tersedia false", () => {
	const bahan = [
		{ item_code: "K1", grup: "Kain", stok_tersedia: false },
		{ item_code: "L1", grup: "Kulit", stok_tersedia: true },
		{ item_code: "L2", grup: "Kulit", stok_tersedia: false },
	];
	const tabs = bahanTabs(bahan, ["K1", "L1", "L2"]);
	assert.deepEqual(tabs.map((t) => [t.grup, t.disabled]), [["Kain", true], ["Kulit", false]]);
	assert.deepEqual(tabs[0].items.map((i) => [i.item_code, i.outOfStock, i.disabled]), [["K1", true, true]]);
	assert.deepEqual(tabs[1].items.map((i) => [i.item_code, i.outOfStock, i.disabled]), [["L1", false, false], ["L2", true, true]]);
});

test("formatStockQty formats id-ID quantities and shortens Meter", () => {
	assert.equal(formatStockQty(9984), "9.984 m");
	assert.equal(formatStockQty(12.5, "meter"), "12,5 m");
	assert.equal(formatStockQty(3, "Roll"), "3 Roll");
	assert.equal(formatStockQty(null, "Meter"), "");
	assert.equal(formatStockQty(Number.NaN, "Meter"), "");
});

test("visibleColours hides out-of-stock unless toggled, searching, or all empty", () => {
	const warna = [
		{ item_code: "A", colour: "Merah", tersedia: true },
		{ item_code: "B", colour: "Biru", tersedia: false },
	];
	assert.deepEqual(visibleColours(warna).map((w) => w.item_code), ["A"]);
	assert.deepEqual(visibleColours(warna, "", true).map((w) => w.item_code), ["A", "B"]);
	assert.deepEqual(visibleColours(warna, "bir").map((w) => w.item_code), ["B"]);
	const allEmpty = [{ item_code: "B", colour: "Biru", tersedia: false }];
	assert.deepEqual(visibleColours(allEmpty).map((w) => w.item_code), ["B"]);
});

test("specsFromForm rejects out-of-stock bahan and colour", () => {
	const catalog = {
		models: [{ item_code: "JS-A", jenis: "dudukan" }],
		bahan: [
			{ item_code: "KAIN-HABIS", stok_tersedia: false, warna: [] },
			{ item_code: "KAIN-OK", stok_tersedia: true, warna: [{ colour: "Merah", tersedia: true }, { colour: "Biru", tersedia: false }] },
		],
	};
	assert.deepEqual(specsFromForm({ ...SOFA_FORM, bahan: "KAIN-HABIS" }, catalog).specs, []);
	assert.deepEqual(specsFromForm({ ...SOFA_FORM, bahan: "KAIN-OK", warna: "Biru" }, catalog).specs, []);
	assert.equal(specsFromForm({ ...SOFA_FORM, bahan: "KAIN-OK", warna: "Merah" }, catalog).specs.length, 1);
});

test("cartLineFromQuote uses server unit_total and carries the spec", () => {
	const quote = {
		item_code: "CS-SOFA-X",
		unit_total: 1234000,
		item_name: "Sofa X",
		spesifikasi: { kategori: "Sofa", konfigurasi: "2-2-1", qty: 1 },
	};
	const line = cartLineFromQuote(quote, 2);
	assert.equal(line.item_code, "CS-SOFA-X");
	assert.equal(line.rate, 1234000);
	assert.equal(line.qty, 2);
	assert.equal(line.meta.item_name, "Sofa X");
	assert.equal(line.meta.custom.konfigurasi, "2-2-1");
	assert.equal(line.meta.custom.qty, 2);
});

test("cartLineFromQuote falls back to item_code for the name", () => {
	assert.equal(cartLineFromQuote({ item_code: "A", unit_total: 1, spesifikasi: {} }, 1).meta.item_name, "A");
});

test("splitCart separates custom rows from ready stock", () => {
	const items = [{ item_code: "A", custom: { x: 1 } }, { item_code: "B" }, { item_code: "C", custom: { x: 2 } }];
	const { custom, ready } = splitCart(items);
	assert.deepEqual(custom.map((i) => i.item_code), ["A", "C"]);
	assert.deepEqual(ready.map((i) => i.item_code), ["B"]);
	assert.deepEqual(splitCart([]), { custom: [], ready: [] });
});

test("dpMinimum rounds up to whole rupiah", () => {
	assert.equal(dpMinimum(9723000, 50), 4861500);
	assert.equal(dpMinimum(9723001, 50), 4861501);
	assert.equal(dpMinimum(9723000, 33.33), 3240676);
	assert.equal(dpMinimum(1000000, 30), 300000); // 1000000*0.3 float-safe
	assert.equal(dpMinimum(0, 50), 0);
});

test("quotationOf returns the shared quotation or empty", () => {
	assert.equal(quotationOf([{ quotation: "Q1" }, { quotation: "Q1" }]), "Q1");
	assert.equal(quotationOf([{ quotation: "Q1" }, { quotation: "Q2" }]), "");
	assert.equal(quotationOf([{ quotation: "Q1" }, { quotation: "" }]), "");
	assert.equal(quotationOf([]), "");
});

test("appendCustomLine always appends a new row with a unique custom_line_id", () => {
	const line = { item_code: "CS-SOFA-X", rate: 1000, qty: 1, meta: { item_name: "X", custom: { konfigurasi: "2-2-1" }, quotation: "Q1" } };
	let items = appendCustomLine([], line, 1000, "id-1");
	items = appendCustomLine(items, line, 1000, "id-2"); // spesifikasi sama pun tidak digabung
	assert.equal(items.length, 2);
	assert.deepEqual(items.map((i) => i.custom_line_id), ["id-1", "id-2"]);
	assert.equal(items[0].custom.konfigurasi, "2-2-1");
	assert.equal(items[0].quotation, "Q1");
	assert.equal(items[0].amount, 1000);
});

test("appendCustomLine ignores a zero rate", () => {
	assert.deepEqual(appendCustomLine([], { item_code: "A", rate: 0, meta: {} }, 0, "x"), []);
});

test("canMerge never matches a custom row", () => {
	assert.equal(canMerge({ item_code: "A" }, "A"), true);
	assert.equal(canMerge({ item_code: "A", custom: { x: 1 } }, "A"), false);
	assert.equal(canMerge({ item_code: "A", has_serial_no: true }, "A"), false);
	assert.equal(canMerge({ item_code: "B" }, "A"), false);
});

test("isNamedCustomer rejects empty and walk-in", () => {
	assert.equal(isNamedCustomer("", "WALK"), false);
	assert.equal(isNamedCustomer("WALK", "WALK"), false);
	assert.equal(isNamedCustomer("Budi", "WALK"), true);
	assert.equal(isNamedCustomer("Budi", ""), true);
});

test("cartCustomerAction hands page customer to cart unless cart has another named customer", () => {
	assert.equal(cartCustomerAction("", "Budi", "WALK"), "set");
	assert.equal(cartCustomerAction("WALK", "Budi", "WALK"), "set");
	assert.equal(cartCustomerAction("Budi", "Budi", "WALK"), "keep");
	assert.equal(cartCustomerAction("Ani", "Budi", "WALK"), "conflict");
	assert.equal(cartCustomerAction("Ani", "", "WALK"), "keep");
	assert.equal(cartCustomerAction("", "", "WALK"), "keep");
});

const SOFA_CATALOG = {
	models: [{ item_code: "JS-A", jenis: "dudukan" }, { item_code: "DP-A", jenis: "dipan" }, { item_code: "AK-A", jenis: "aksesori" }],
	bahan: [{ item_code: "KAIN-X", warna: [{ colour: "Merah" }] }, { item_code: "KAIN-Y", warna: [] }],
};
const SOFA_FORM = { kategori: "Sofa", model: "JS-A", bahan: "KAIN-Y", warna: "", sets: "221", tunggal: 0, qty: 1 };

test("specsFromForm sofa unchanged", () => {
	const { specs } = specsFromForm(SOFA_FORM, SOFA_CATALOG);
	assert.deepEqual(specs, [{ kategori: "Sofa", model: "JS-A", bahan: "KAIN-Y", warna: "", qty: 1, sets: [[2, 2, 1]], tunggal: 0 }]);
	assert.deepEqual(specsFromForm({ ...SOFA_FORM, sets: "22a" }, SOFA_CATALOG).specs, []);
	assert.ok(specsFromForm({ ...SOFA_FORM, sets: "22a" }, SOFA_CATALOG).setsError);
	assert.deepEqual(specsFromForm({ ...SOFA_FORM, bahan: "KAIN-X" }, SOFA_CATALOG).specs, []);
	assert.deepEqual(specsFromForm({ ...SOFA_FORM, sets: "" }, SOFA_CATALOG).specs, []);
	assert.deepEqual(specsFromForm({ ...SOFA_FORM, kategori: "Sofa" }, null).specs, []);
});

const SB_FORM = { kategori: "Springbed", kain: "Motif", lebar: "120", twin: false, dipan: "CS-DIPAN-SB-STANDAR", laci: 1, kolam: false, sandaran_kayu: false, kancing: false, single_bed_knitting: false, qty: 2 };

test("specsFromForm springbed + dipan", () => {
	const { specs } = specsFromForm(SB_FORM, {});
	assert.equal(specs.length, 2);
	assert.deepEqual(specs[0], { kategori: "Springbed", kain: "Motif", lebar: 120, twin: false, qty: 2 });
	assert.equal(specs[1].kategori, "Dipan Springbed");
	assert.equal(specs[1].model, "CS-DIPAN-SB-STANDAR");
	assert.equal(specs[1].lebar, 120);
	assert.equal(specs[1].qty, 2);
	assert.equal(specs[1].laci, 1);
	assert.equal(specs[1].springbed, "");
});

const SB_CATALOG = { ukuran: [90, 120, 200], ukuran_twin: [90, 120], dipan: [{ item_code: "CS-DIPAN-SB-CONFY", ukuran: [120] }, { item_code: "CS-DIPAN-SB-STANDAR", ukuran: [90, 120] }] };

test("dipanAvailable by base size", () => {
	const [confy, standar] = SB_CATALOG.dipan;
	assert.equal(dipanAvailable(confy, SB_CATALOG, "90"), false);
	assert.equal(dipanAvailable(confy, SB_CATALOG, "100"), true);
	assert.equal(dipanAvailable(standar, SB_CATALOG, "90"), true);
	assert.equal(dipanAvailable(confy, SB_CATALOG, ""), true);
	assert.equal(dipanAvailable(confy, SB_CATALOG, "250"), false);
});

test("specsFromForm drops dipan unpriced for width", () => {
	assert.equal(specsFromForm({ ...SB_FORM, dipan: "CS-DIPAN-SB-CONFY", lebar: "90" }, SB_CATALOG).specs.length, 1);
	assert.equal(specsFromForm({ ...SB_FORM, dipan: "CS-DIPAN-SB-CONFY", lebar: "120" }, SB_CATALOG).specs.length, 2);
});

test("specsFromForm twin drops dipan", () => {
	assert.equal(specsFromForm({ ...SB_FORM, twin: true }, {}).specs.length, 1);
});

test("specsFromForm springbed needs kain and width", () => {
	assert.deepEqual(specsFromForm({ ...SB_FORM, kain: "" }, {}).specs, []);
	assert.deepEqual(specsFromForm({ ...SB_FORM, lebar: "" }, {}).specs, []);
	assert.equal(specsFromForm({ ...SB_FORM, dipan: "" }, {}).specs.length, 1);
});

test("specsFromForm kasur", () => {
	assert.deepEqual(specsFromForm({ kategori: "Kasur", item: "JD 03", qty: 1 }, {}).specs, [{ kategori: "Kasur", item: "JD 03", qty: 1 }]);
	assert.deepEqual(specsFromForm({ kategori: "Kasur", item: "", qty: 1 }, {}).specs, []);
});

const SB_CAT = { ukuran: [90, 100, 120, 160, 200], ukuran_twin: [90, 100, 120] };
const LATEX = { nama: "Latex 1.5", ukuran: [120, 160, 200], ukuran_twin: [] };

test("kainAvailable rounds width up to the standard size", () => {
	assert.equal(kainAvailable(LATEX, SB_CAT, "", false), true);
	assert.equal(kainAvailable(LATEX, SB_CAT, 95, false), false);
	assert.equal(kainAvailable(LATEX, SB_CAT, 110, false), true);
	assert.equal(kainAvailable(LATEX, SB_CAT, 120, false), true);
	assert.equal(kainAvailable(LATEX, SB_CAT, 250, false), true);
});

test("kainAvailable twin", () => {
	const motif = { nama: "Motif", ukuran: [90], ukuran_twin: [100, 120] };
	assert.equal(kainAvailable(motif, SB_CAT, 100, true), true);
	assert.equal(kainAvailable(motif, SB_CAT, 90, true), false);
	assert.equal(kainAvailable(motif, SB_CAT, 130, true), false);
	assert.equal(kainAvailable(LATEX, SB_CAT, 100, true), false);
});

test("sofaTotalSeats sums sets and single seats", () => {
	assert.equal(sofaTotalSeats("221 211", 0), 9);
	assert.equal(sofaTotalSeats("221", 2), 7);
	assert.equal(sofaTotalSeats("", 3), 3);
	assert.equal(sofaTotalSeats("221", "2"), 7);
});

test("sofaTotalSeats ignores tunggal when not allowed and returns 0 for invalid sets", () => {
	assert.equal(sofaTotalSeats("221", 2, false), 5);
	assert.equal(sofaTotalSeats("22a", 2), 0);
	assert.equal(sofaTotalSeats("20", 2, false), 0);
});

test("sofa dudukan always sends qty 1", () => {
	const { specs } = specsFromForm({ ...SOFA_FORM, qty: 4 }, SOFA_CATALOG);
	assert.equal(specs[0].qty, 1);
});

test("dudukan_tunggal false forces tunggal 0", () => {
	const catalog = { ...SOFA_CATALOG, models: [{ item_code: "JS-A", jenis: "dudukan", dudukan_tunggal: false }] };
	assert.equal(specsFromForm({ ...SOFA_FORM, tunggal: 3 }, catalog).specs[0].tunggal, 0);
	assert.equal(specsFromForm({ ...SOFA_FORM, tunggal: 3 }, SOFA_CATALOG).specs[0].tunggal, 3);
	assert.deepEqual(specsFromForm({ ...SOFA_FORM, sets: "", tunggal: 3 }, catalog).specs, []);
});

const TOP_CATALOG = {
	...SOFA_CATALOG,
	tambahan_produk: [
		{ item_code: "BTL-1", kelompok: "Bantal", bahan_tersedia: ["KAIN-Y"], harga_per_bahan: { "KAIN-Y": 100000 } },
		{ item_code: "MJ-1", kelompok: "Meja", bahan_tersedia: ["KAIN-Z"], harga_per_bahan: { "KAIN-Z": 500000 } },
		{ item_code: "BTL-2", kelompok: "Bantal", bahan_tersedia: ["KAIN-Y"], harga_per_bahan: { "KAIN-Y": 80000 } },
	],
};

test("sofa toppings add Tambahan specs with the same bahan and warna", () => {
	const form = { ...SOFA_FORM, toppings: { "BTL-1": 2, "BTL-2": 0, "MJ-1": 1, "NOPE": 1 } };
	const { specs } = specsFromForm(form, TOP_CATALOG);
	assert.equal(specs.length, 2);
	assert.equal(specs[0].kategori, "Sofa");
	assert.deepEqual(specs[1], { kategori: "Tambahan", model: "BTL-1", bahan: "KAIN-Y", warna: "", qty: 2 });
});

test("toppings only apply to Sofa and need a sofa spec", () => {
	assert.equal(specsFromForm({ ...SOFA_FORM, sets: "", toppings: { "BTL-1": 1 } }, TOP_CATALOG).specs.length, 0);
	const dipan = { kategori: "Dipan", model: "DP-A", bahan: "KAIN-Y", warna: "", lebar: 120, qty: 1, toppings: { "BTL-1": 1 } };
	assert.equal(specsFromForm(dipan, TOP_CATALOG).specs.length, 1);
});

test("pruneToppings drops items unavailable for the new bahan", () => {
	assert.deepEqual(pruneToppings({ "BTL-1": 2, "MJ-1": 1, "BTL-2": 0 }, TOP_CATALOG, "KAIN-Y"), { "BTL-1": 2 });
	assert.deepEqual(pruneToppings({ "BTL-1": 2 }, TOP_CATALOG, "KAIN-Z"), {});
	assert.deepEqual(pruneToppings(undefined, TOP_CATALOG, "KAIN-Y"), {});
});

test("standalone Tambahan spec uses qty", () => {
	const catalog = { models: [{ item_code: "BTL-1", jenis: "aksesori", bahan_tersedia: ["KAIN-Y"] }], bahan: SOFA_CATALOG.bahan };
	const form = { kategori: "Tambahan", model: "BTL-1", bahan: "KAIN-Y", warna: "", qty: 3 };
	assert.deepEqual(specsFromForm(form, catalog).specs, [{ kategori: "Tambahan", model: "BTL-1", bahan: "KAIN-Y", warna: "", qty: 3 }]);
	assert.deepEqual(specsFromForm({ ...form, bahan: "KAIN-X" }, catalog).specs, []);
});

test("springbed kain guard when the catalog lists kain", () => {
	const catalog = { ...SB_CAT, kain: [LATEX, { nama: "Motif", ukuran: [90], ukuran_twin: [] }], dipan: [] };
	const form = { ...SB_FORM, dipan: "", twin: false };
	assert.equal(specsFromForm({ ...form, kain: "Latex 1.5", lebar: "120" }, catalog).specs.length, 1);
	assert.deepEqual(specsFromForm({ ...form, kain: "Latex 1.5", lebar: "95" }, catalog).specs, []);
	assert.deepEqual(specsFromForm({ ...form, kain: "Hilang", lebar: "120" }, catalog).specs, []);
});

test("laciAllowed limits leather to the allowed list", () => {
	const catalog = { bahan: [{ item_code: "K-A", grup: "Kain" }, { item_code: "L-A", grup: "Kulit" }, { item_code: "L-B", grup: "Kulit" }], laci_kulit_bahan: ["L-A"] };
	assert.equal(laciAllowed(catalog, "K-A"), true);
	assert.equal(laciAllowed(catalog, "L-A"), true);
	assert.equal(laciAllowed(catalog, "L-B"), false);
	assert.equal(laciAllowed({ ...catalog, laci_kulit_bahan: undefined }, "L-A"), false);
});

test("specsFromForm dipan zeroes laci on leather without drawers", () => {
	const catalog = {
		models: [{ item_code: "DP-A", jenis: "dipan" }],
		bahan: [{ item_code: "L-B", grup: "Kulit", warna: [] }],
		laci_kulit_bahan: [],
	};
	const form = { kategori: "Dipan", model: "DP-A", bahan: "L-B", warna: "", lebar: 120, laci: 2, qty: 1 };
	assert.equal(specsFromForm(form, catalog).specs[0].laci, 0);
});

test("groupByKelompok keeps catalog order and falls back for missing groups", () => {
	const groups = groupByKelompok([{ n: 1, kelompok: "Bantal" }, { n: 2, kelompok: "Meja" }, { n: 3 }, { n: 4, kelompok: "Bantal" }], "Lainnya");
	assert.deepEqual(groups.map(([k, rows]) => [k, rows.map((r) => r.n)]), [["Bantal", [1, 4]], ["Meja", [2]], ["Lainnya", [3]]]);
});

import { test } from "node:test";
import assert from "node:assert/strict";
import * as C from "../../inkasakti_theme/public/pesanan/core.js";
import * as api from "../../inkasakti_theme/public/pesanan/api.js";

test("availableModes, defaultMode, defaultTab, and parseRoute", () => {
	assert.deepEqual(C.availableModes({ manajer: true, tukang: false, accounting: false }), ["manajer"]);
	assert.deepEqual(C.availableModes({ manajer: false, tukang: true, accounting: false }), ["tukang"]);
	assert.deepEqual(C.availableModes({ manajer: false, tukang: false, accounting: true }), ["accounting"]);
	assert.deepEqual(C.availableModes({ istimewa: true }), ["manajer", "tukang", "accounting"]);

	assert.equal(C.defaultMode({ tukang: true }), "tukang");
	assert.equal(C.defaultTab({ manajer: true }), "papan");
	assert.equal(C.defaultTab({ tukang: true }), "tugas");
	assert.equal(C.defaultTab({ accounting: true }), "rekap");

	assert.equal(C.parseRoute("#acc", { manajer: true }, "manajer"), "acc");
	assert.equal(C.parseRoute("/pesanan/rekap", { accounting: true }, "accounting"), "rekap");
	// Tukang cannot access manager-only tabs
	assert.equal(C.parseRoute("#papan", { tukang: true }, "tukang"), "tugas");
	assert.equal(C.parseRoute("#upah", { tukang: true }, "tukang"), "upah");
	assert.equal(C.parseRoute("#unknown", { manajer: true }, "manajer"), "papan");
});

test("resolveSettings reads dynamic operational settings with safe fallbacks", () => {
	const defaults = C.resolveSettings({});
	assert.equal(defaults.hariPembayaran, "Sabtu");
	assert.deepEqual(defaults.tahapOpsi, ["Belum Mulai", "Potong", "Jahit", "Perakitan"]);
	assert.deepEqual(defaults.metodeBayarOpsi, ["Tunai", "Transfer"]);
	assert.equal(defaults.wajibFotoReferensi, false);
	assert.equal(defaults.wajibFotoHasil, false);
	assert.equal(defaults.satuTukangPerSofa, true);
	assert.equal(defaults.satuanDefaultSofaPromo, "Set");
	assert.equal(defaults.satuanDefaultSofaCustom, "Dudukan");
	assert.equal(defaults.satuanDefaultDipan, "Unit");
	assert.equal(defaults.deskSettingsUrl, "/app/inkasakti-pesanan-settings");

	const custom = C.resolveSettings({
		pengaturan: {
			hari_pembayaran: "Jumat",
			jam_tutup_rekap: "16:30 WIT",
			perlakuan_laporan_terlambat: "Tahan Manual",
			daftar_tahap_kerja: ["Belum Mulai", "Rangka", "Finishing"],
			daftar_metode_bayar: ["Transfer BCA", "Kas Kecil"],
			wajib_foto_referensi: 1,
			wajib_foto_hasil: true,
			satu_tukang_per_sofa: 0,
			satuan_default_sofa_promo: "Unit",
			satuan_default_sofa_custom: "Set",
			satuan_default_dipan: "Set",
			desk_settings_url: "/app/inkasakti-pesanan-settings",
		},
	});
	assert.equal(custom.hariPembayaran, "Jumat");
	assert.equal(custom.jamTutupRekap, "16:30 WIT");
	assert.equal(custom.perlakuanTerlambat, "Tahan Manual");
	assert.deepEqual(custom.tahapOpsi, ["Belum Mulai", "Rangka", "Finishing"]);
	assert.deepEqual(custom.metodeBayarOpsi, ["Transfer BCA", "Kas Kecil"]);
	assert.equal(custom.wajibFotoReferensi, true);
	assert.equal(custom.wajibFotoHasil, true);
	assert.equal(custom.satuTukangPerSofa, false);
	assert.equal(custom.satuanDefaultSofaPromo, "Unit");
	assert.equal(custom.satuanDefaultSofaCustom, "Set");
	assert.equal(custom.satuanDefaultDipan, "Set");

	// Rejects non-local desk_settings_url
	const evil = C.resolveSettings({ pengaturan: { desk_settings_url: "https://evil.example" } });
	assert.equal(evil.deskSettingsUrl, "/app/inkasakti-pesanan-settings");
});

test("defaultSatuanFor resolves all 3 combinations with default and custom settings", () => {
	const defaults = C.resolveSettings({});
	assert.equal(C.defaultSatuanFor({ jenis: "Ready Stock", kategori: "Sofa" }, defaults), "Set");
	assert.equal(C.defaultSatuanFor({ jenis: "Custom", kategori: "Sofa" }, defaults), "Dudukan");
	assert.equal(C.defaultSatuanFor({ jenis: "Custom", kategori: "Dipan" }, defaults), "Unit");
	assert.equal(C.defaultSatuanFor({ jenis: "Ready Stock", kategori: "Dipan" }, defaults), "Unit");

	const custom = C.resolveSettings({
		pengaturan: {
			satuan_default_sofa_promo: "Dudukan",
			satuan_default_sofa_custom: "Set",
			satuan_default_dipan: "Set",
		},
	});
	assert.equal(C.defaultSatuanFor({ jenis: "Ready Stock", kategori: "Sofa" }, custom), "Dudukan");
	assert.equal(C.defaultSatuanFor({ jenis: "Custom", kategori: "Sofa" }, custom), "Set");
	assert.equal(C.defaultSatuanFor({ jenis: "Ready Stock", kategori: "Dipan" }, custom), "Set");
});

test("latestPayoutDate returns latest payout day <= hariIni for any weekday", () => {
	// 2026-04-11 is Saturday
	assert.equal(C.latestPayoutDate("2026-04-11", "Sabtu"), "2026-04-11");
	assert.equal(C.latestPayoutDate("2026-04-12", "Sabtu"), "2026-04-11");
	assert.equal(C.latestPayoutDate("2026-04-10", "Sabtu"), "2026-04-04");
	// Non-Saturday payout days
	assert.equal(C.latestPayoutDate("2026-04-10", "Jumat"), "2026-04-10");
	assert.equal(C.latestPayoutDate("2026-04-09", "Jumat"), "2026-04-03");
	assert.equal(C.latestPayoutDate("2026-04-11", "Senin"), "2026-04-06");
	// Year boundary rollover (2026-01-01 is Thursday)
	assert.equal(C.latestPayoutDate("2026-01-01", "Sabtu"), "2025-12-27");
	assert.equal(C.latestPayoutDate("", "Sabtu"), "");
});

test("makeClientKey satisfies contract charset and length", () => {
	const seen = new Set();
	for (let i = 0; i < 20; i++) {
		const k = C.makeClientKey("assign order!@#");
		assert.ok(k.length >= 8 && k.length <= 140, k);
		assert.match(k, /^[A-Za-z0-9_-]+$/);
		assert.ok(!seen.has(k));
		seen.add(k);
	}
});

test("formatRupiah, formatDate, and formatDateTime", () => {
	assert.equal(C.formatRupiah(0), "Rp 0");
	assert.equal(C.formatRupiah(500000), "Rp 500.000");
	assert.equal(C.formatRupiah(1250000), "Rp 1.250.000");
	assert.equal(C.formatRupiah(-75000), "-Rp 75.000");
	assert.equal(C.formatRupiah(null), "Rp 0");

	assert.equal(C.formatDate("2027-01-09"), "9 Jan 2027");
	assert.equal(C.formatDate(""), "-");
	assert.equal(C.formatDateTime("2027-01-09 14:35:20"), "9 Jan 2027, 14.35");
	assert.equal(C.formatDateTime("2027-01-09"), "9 Jan 2027");
});

test("safeLocalUrl accepts local paths and rejects unsafe schemes", () => {
	assert.equal(C.safeLocalUrl("/delivery"), "/delivery");
	assert.equal(C.safeLocalUrl("/api/method/inkasakti_theme.pesanan.api.get_photo?doctype=pesanan&name=PSN-1"), "/api/method/inkasakti_theme.pesanan.api.get_photo?doctype=pesanan&name=PSN-1");
	assert.equal(C.safeLocalUrl("//evil.com/x"), "");
	assert.equal(C.safeLocalUrl("/\\host"), "");
	assert.equal(C.safeLocalUrl("/a\\b"), "");
	assert.equal(C.safeLocalUrl("https://evil.com/x"), "");
	assert.equal(C.safeLocalUrl("javascript:alert(1)"), "");
	assert.equal(C.safeLocalUrl("/ok\nEvil: 1"), "");
	assert.equal(C.safeLocalUrl(""), "");
	assert.equal(C.safeLocalUrl(null), "");
});

test("extractError parses Frappe _server_messages cleanly", () => {
	const payload = {
		_server_messages: JSON.stringify([
			JSON.stringify({ message: "<b>Tandai bahan siap</b> sebelum menugaskan." }),
		]),
	};
	assert.equal(C.extractError(payload, 417), "Tandai bahan siap sebelum menugaskan.");
	assert.equal(C.extractError({}, 403), "Anda tidak memiliki akses untuk tindakan ini.");
	assert.equal(C.extractError({}, 417), "Isian ditolak server. Periksa kembali data Anda.");
	assert.equal(C.extractError({}, 500), "Terjadi gangguan di server. Coba lagi sebentar.");
	assert.equal(C.isCapacityOverflowError("Beban Budi menjadi 4 Set, melebihi kapasitas 3. Konfirmasi untuk melanjutkan."), true);
	assert.equal(C.isCapacityOverflowError("Tarif tidak valid."), false);
});

test("status tone helpers never return yellow or warning", () => {
	const allowed = new Set(["neutral", "info", "success", "danger"]);
	for (const s of ["Antrean", "Ditugaskan", "Dikerjakan", "Dilaporkan Selesai", "Hasil Diverifikasi", "Dibatalkan"]) {
		assert.ok(allowed.has(C.cardStatusTone(s)), s);
	}
	for (const s of ["Menunggu", "Diterima", "Diterima Sebagian", "Dikembalikan"]) {
		assert.ok(allowed.has(C.reportStatusTone(s)), s);
	}
	for (const s of ["Diterima", "Masuk Rekap", "Dibayar", "Dibatalkan"]) {
		assert.ok(allowed.has(C.receiptStatusTone(s)), s);
	}
	for (const s of ["Belum Ada", "Belum Dibayar", "Sebagian", "Dibayar"]) {
		assert.ok(allowed.has(C.wageStatusTone(s)), s);
	}
	for (const s of ["Draf", "Diajukan", "Diterima Sebagian", "Diterima", "Dibatalkan"]) {
		assert.ok(allowed.has(C.rekapDanaTone(s)), s);
	}
	for (const s of ["Belum Dibayar", "Sebagian", "Lunas", "Dibatalkan"]) {
		assert.ok(allowed.has(C.rekapBayarTone(s)), s);
	}
	for (const s of ["Belum Dicek", "Siap", "Kurang"]) {
		assert.ok(allowed.has(C.bahanStatusTone(s)), s);
	}
	assert.equal(C.cardStatusTone("Hasil Diverifikasi"), "success");
	assert.equal(C.bahanStatusTone("Kurang"), "danger");
});

test("formatLoadLines keeps Set, Dudukan, Unit, Buah strictly separate", () => {
	const res = C.formatLoadLines({
		tugas_aktif: 2,
		beban: [
			{ satuan: "Unit", sisa: 1, kapasitas: 4 },
			{ satuan: "Set", sisa: 2, kapasitas: 3 },
			{ satuan: "Buah", sisa: 2, kapasitas: null },
		],
	});
	assert.deepEqual(res.lines.map((l) => l.text), ["2/3 Set", "1/4 Unit", "2 Buah"]);
	assert.equal(res.penuh, false);
	assert.equal(res.hampirKosong, false);

	const idle = C.formatLoadLines({
		tugas_aktif: 1,
		beban: [{ satuan: "Set", sisa: 1, kapasitas: 4 }, { satuan: "Dudukan", sisa: 0, kapasitas: 6 }],
	});
	assert.equal(idle.hampirKosong, true);
	assert.equal(idle.penuh, false);

	const full = C.formatLoadLines({
		tugas_aktif: 3,
		beban: [{ satuan: "Set", sisa: 3, kapasitas: 3 }],
	});
	assert.equal(full.penuh, true);
	assert.equal(full.hampirKosong, false);
});

test("validateReportQty and validateAcceptQty enforce integer bounds and partial support", () => {
	const baris = [
		{ baris: "b1", uraian: "Dipan Jati", satuan: "Unit", qty_sisa: 3 },
		{ baris: "b2", uraian: "Bantal", satuan: "Buah", qty_sisa: 2 },
	];
	assert.deepEqual(C.validateReportQty(baris, { b1: 2, b2: 0 }), { ok: true, hasil: [{ baris: "b1", qty: 2 }] });
	assert.equal(C.validateReportQty(baris, { b1: 0, b2: 0 }).ok, false);
	assert.equal(C.validateReportQty(baris, { b1: 4, b2: 0 }).ok, false);
	assert.equal(C.validateReportQty(baris, { b1: 1.5, b2: 0 }).ok, false);

	const laporan = {
		hasil: [
			{ baris: "b1", uraian: "Dipan Jati", satuan: "Unit", qty: 3, qty_diterima: 1, qty_dikembalikan: 0 },
		],
	};
	assert.deepEqual(C.validateAcceptQty(laporan, { b1: 2 }), { ok: true, hasil: [{ baris: "b1", qty: 2 }] });
	assert.equal(C.validateAcceptQty(laporan, { b1: 3 }).ok, false);
	assert.equal(C.validateAcceptQty(laporan, { b1: 0 }).ok, false);
});

test("validatePayTukang checks sisa, danaDipegang, penerima, metode", () => {
	assert.equal(C.validatePayTukang({ jumlah: 200000, sisa: 500000, danaDipegang: 300000, penerima: "Budi", metode: "Tunai" }).ok, true);
	assert.equal(C.validatePayTukang({ jumlah: 400000, sisa: 500000, danaDipegang: 300000, penerima: "Budi", metode: "Tunai" }).ok, false);
	assert.equal(C.validatePayTukang({ jumlah: 600000, sisa: 500000, danaDipegang: 700000, penerima: "Budi", metode: "Tunai" }).ok, false);
	assert.equal(C.validatePayTukang({ jumlah: 100000, sisa: 500000, danaDipegang: 500000, penerima: "", metode: "Tunai" }).ok, false);
	assert.equal(C.validatePayTukang({ jumlah: 0, sisa: 500000, danaDipegang: 500000, penerima: "Budi", metode: "Tunai" }).ok, false);
});

test("validateOrderForm handles Custom, Ready Stock, Dudukan, PIC, and mandatory photo", () => {
	assert.equal(C.validateOrderForm({
		jenis: "Custom", sales_order: "SO-1", sales_order_item: "SOI-1", satuan: "Set", qty: 2,
	}, { sourceQty: 1 }).ok, false);

	assert.equal(C.validateOrderForm({
		jenis: "Custom", sales_order: "SO-1", sales_order_item: "SOI-1", satuan: "Dudukan", qty: 5,
	}, { sourceQty: 1 }).ok, true);

	assert.equal(C.validateOrderForm({
		jenis: "Ready Stock", kategori: "Dipan", model: "Dipan Minimalis", satuan: "Unit", qty: 2,
	}, { requirePic: true }).ok, false);

	assert.equal(C.validateOrderForm({
		jenis: "Ready Stock", kategori: "Dipan", model: "Dipan Minimalis", satuan: "Unit", qty: 2, pic: "mgr@x",
	}, { requirePic: true, wajibFotoReferensi: true }).ok, false);

	assert.equal(C.validateOrderForm({
		jenis: "Ready Stock", kategori: "Dipan", model: "Dipan Minimalis", satuan: "Unit", qty: 2, pic: "mgr@x", foto_data_url: "data:image/png;base64,AAA",
	}, { requirePic: true, wajibFotoReferensi: true }).ok, true);
});

test("api client_key reuses only on matching signature and preserves empty status in listReports", async () => {
	const origFetch = globalThis.fetch;
	const calls = [];
	try {
		globalThis.fetch = async (url, init) => {
			calls.push({ url, init, body: init?.body ? JSON.parse(init.body) : null });
			if (calls.length === 1) throw new Error("timeout");
			return { ok: true, status: 200, json: async () => ({ message: [] }) };
		};

		// Network error keeps client_key for identical payload retry
		await assert.rejects(() => api.updateSettings({ hari_pembayaran: "Jumat" }));
		await api.updateSettings({ hari_pembayaran: "Jumat" });
		assert.equal(calls[0].body.client_key, calls[1].body.client_key);

		// After 2xx success, identical payload gets a fresh client_key
		await api.updateSettings({ hari_pembayaran: "Jumat" });
		assert.notEqual(calls[1].body.client_key, calls[2].body.client_key);

		// Different signature gets a fresh key even without prior clear
		const k1 = api.getOrCreateClientKey("sig_test", "p", '{"a":1}');
		const k2 = api.getOrCreateClientKey("sig_test", "p", '{"a":1}');
		const k3 = api.getOrCreateClientKey("sig_test", "p", '{"a":2}');
		assert.equal(k1, k2);
		assert.notEqual(k1, k3);
		api.resetClientKey("sig_test");

		// listReports("") keeps status= in query string
		await api.listReports("");
		const lastUrl = calls[calls.length - 1].url;
		assert.match(lastUrl, /[?&]status=(?:&|$)/);
	} finally {
		globalThis.fetch = origFetch;
	}
});

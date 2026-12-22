// Pure logic for Pesanan Inkasakti: routing, formatting, validation, tones, and load summaries.
// Zero DOM globals so Node tests import directly.

export const TABS = ["papan", "acc", "rekap", "tugas", "upah", "akun"];
export const KANBAN_COLUMNS = ["Antrean", "Ditugaskan", "Dikerjakan", "Dilaporkan Selesai", "Hasil Diverifikasi"];
export const SATUAN_ORDER = ["Set", "Dudukan", "Unit", "Buah"];

export const DEFAULT_SETTINGS = {
	hari_pembayaran: "Sabtu",
	jam_tutup_rekap: "",
	perlakuan_laporan_terlambat: "Masuk Periode Berikutnya",
	daftar_tahap_kerja: ["Belum Mulai", "Potong", "Jahit", "Perakitan"],
	daftar_metode_bayar: ["Tunai", "Transfer"],
	wajib_foto_referensi: false,
	wajib_foto_hasil: false,
	satu_tukang_per_sofa: true,
	satuan_default_sofa_promo: "Set",
	satuan_default_sofa_custom: "Dudukan",
	satuan_default_dipan: "Unit",
	desk_settings_url: "/app/inkasakti-pesanan-settings",
};

const BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"];
const HARI_TO_DOW = { Minggu: 0, Senin: 1, Selasa: 2, Rabu: 3, Kamis: 4, Jumat: 5, Sabtu: 6 };

function asList(value, fallback) {
	if (Array.isArray(value) && value.length) {
		const cleaned = value.map((v) => String(v ?? "").trim()).filter(Boolean);
		if (cleaned.length) return cleaned;
	}
	if (typeof value === "string" && value.trim()) {
		const cleaned = value.split(/[\n,]/).map((v) => v.trim()).filter(Boolean);
		if (cleaned.length) return cleaned;
	}
	return [...fallback];
}

export function resolveSettings(boot = {}) {
	const cfg = boot?.pengaturan || {};
	const pilihan = boot?.pilihan || {};
	return {
		hariPembayaran: String(cfg.hari_pembayaran || DEFAULT_SETTINGS.hari_pembayaran).trim() || DEFAULT_SETTINGS.hari_pembayaran,
		jamTutupRekap: String(cfg.jam_tutup_rekap || "").trim(),
		perlakuanTerlambat: String(cfg.perlakuan_laporan_terlambat || DEFAULT_SETTINGS.perlakuan_laporan_terlambat).trim(),
		tahapOpsi: asList(pilihan.tahap || cfg.daftar_tahap_kerja, DEFAULT_SETTINGS.daftar_tahap_kerja),
		metodeBayarOpsi: asList(cfg.daftar_metode_bayar || pilihan.metode_bayar, DEFAULT_SETTINGS.daftar_metode_bayar),
		wajibFotoReferensi: Boolean(cfg.wajib_foto_referensi),
		wajibFotoHasil: Boolean(cfg.wajib_foto_hasil),
		satuTukangPerSofa: cfg.satu_tukang_per_sofa !== false && cfg.satu_tukang_per_sofa !== 0,
		satuanDefaultSofaPromo: String(cfg.satuan_default_sofa_promo || DEFAULT_SETTINGS.satuan_default_sofa_promo).trim() || "Set",
		satuanDefaultSofaCustom: String(cfg.satuan_default_sofa_custom || DEFAULT_SETTINGS.satuan_default_sofa_custom).trim() || "Dudukan",
		satuanDefaultDipan: String(cfg.satuan_default_dipan || DEFAULT_SETTINGS.satuan_default_dipan).trim() || "Unit",
		deskSettingsUrl: safeLocalUrl(cfg.desk_settings_url) || DEFAULT_SETTINGS.desk_settings_url,
	};
}

export function defaultSatuanFor({ jenis = "Custom", kategori = "Sofa" } = {}, settings = {}) {
	if (kategori === "Dipan") {
		return settings.satuanDefaultDipan || DEFAULT_SETTINGS.satuan_default_dipan;
	}
	if (jenis === "Custom") {
		return settings.satuanDefaultSofaCustom || DEFAULT_SETTINGS.satuan_default_sofa_custom;
	}
	return settings.satuanDefaultSofaPromo || DEFAULT_SETTINGS.satuan_default_sofa_promo;
}

export function latestPayoutDate(hariIni, hariPembayaran = DEFAULT_SETTINGS.hari_pembayaran) {
	const match = String(hariIni || "").match(/^(\d{4})-(\d{2})-(\d{2})/);
	if (!match) return "";
	const date = new Date(Date.UTC(Number(match[1]), Number(match[2]) - 1, Number(match[3])));
	if (Number.isNaN(date.getTime())) return "";
	const target = HARI_TO_DOW[String(hariPembayaran || "").trim()] ?? 6;
	const diff = (date.getUTCDay() - target + 7) % 7;
	date.setUTCDate(date.getUTCDate() - diff);
	const y = date.getUTCFullYear();
	const m = String(date.getUTCMonth() + 1).padStart(2, "0");
	const d = String(date.getUTCDate()).padStart(2, "0");
	return `${y}-${m}-${d}`;
}

export function availableModes(roles = {}) {
	const modes = [];
	if (roles.manajer || roles.istimewa) modes.push("manajer");
	if (roles.tukang || roles.istimewa) modes.push("tukang");
	if (roles.accounting || roles.istimewa) modes.push("accounting");
	return modes;
}

export function defaultMode(roles = {}) {
	return availableModes(roles)[0] || "";
}

export function tabsForMode(mode, roles = {}) {
	if (mode === "manajer" && (roles.manajer || roles.istimewa)) {
		return [
			{ id: "papan", label: "Papan", icon: "layout-grid" },
			{ id: "acc", label: "ACC", icon: "check-circle" },
			{ id: "rekap", label: "Rekap", icon: "wallet" },
			{ id: "akun", label: "Akun", icon: "user" },
		];
	}
	if (mode === "tukang" && (roles.tukang || roles.istimewa)) {
		return [
			{ id: "tugas", label: "Tugas Saya", icon: "hammer" },
			{ id: "upah", label: "Upah Saya", icon: "banknote" },
			{ id: "akun", label: "Akun", icon: "user" },
		];
	}
	if (mode === "accounting" && (roles.accounting || roles.istimewa)) {
		return [
			{ id: "rekap", label: "Rekap & Dana", icon: "wallet" },
			{ id: "akun", label: "Akun", icon: "user" },
		];
	}
	return [{ id: "akun", label: "Akun", icon: "user" }];
}

export function defaultTab(roles = {}, mode = null) {
	const activeMode = mode || defaultMode(roles);
	return tabsForMode(activeMode, roles)[0]?.id || "akun";
}

export function parseRoute(input = "", roles = {}, mode = null) {
	const activeMode = mode || defaultMode(roles);
	const allowed = new Set(tabsForMode(activeMode, roles).map((t) => t.id));
	const raw = String(input || "").trim().replace(/^#/, "").replace(/^\/+/, "");
	const parts = raw.split("/").filter(Boolean);
	const candidate = parts[0] === "pesanan" ? parts[1] || "" : parts[0] || "";
	if (TABS.includes(candidate) && allowed.has(candidate)) return candidate;
	return defaultTab(roles, activeMode);
}

export function makeClientKey(prefix = "psn") {
	const clean = String(prefix || "psn").replace(/[^A-Za-z0-9_-]/g, "").slice(0, 32) || "psn";
	let body = "";
	if (globalThis.crypto && typeof globalThis.crypto.randomUUID === "function") {
		body = globalThis.crypto.randomUUID().replace(/[^A-Za-z0-9_-]/g, "");
	} else {
		const rand = Math.random().toString(36).slice(2) + Math.random().toString(36).slice(2);
		body = `${Date.now().toString(36)}_${rand}`;
	}
	const key = `${clean}_${body}`.replace(/[^A-Za-z0-9_-]/g, "");
	return (key.length < 8 ? `${key}00000000` : key).slice(0, 140);
}

export function formatRupiah(value) {
	const num = Number(value);
	if (!Number.isFinite(num)) return "Rp 0";
	const neg = num < 0;
	const rounded = Math.round(Math.abs(num));
	const formatted = String(rounded).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
	return `${neg ? "-" : ""}Rp ${formatted}`;
}

export function formatDate(value) {
	if (!value) return "-";
	const match = String(value).match(/^(\d{4})-(\d{2})-(\d{2})/);
	if (!match) return String(value);
	const month = BULAN[Number(match[2]) - 1];
	if (!month) return String(value);
	return `${Number(match[3])} ${month} ${match[1]}`;
}

export function formatDateTime(value) {
	if (!value) return "-";
	const text = String(value);
	const datePart = formatDate(text);
	const timeMatch = text.match(/[ T](\d{2}):(\d{2})/);
	if (!timeMatch) return datePart;
	return `${datePart}, ${timeMatch[1]}.${timeMatch[2]}`;
}

export function safeLocalUrl(url) {
	if (typeof url !== "string") return "";
	const trimmed = url.trim();
	if (!trimmed.startsWith("/") || trimmed.startsWith("//")) return "";
	if (trimmed.includes("\\") || /[\r\n\t\0]/.test(trimmed)) return "";
	return trimmed;
}

function stripTags(text) {
	return String(text || "").replace(/<[^>]*>/g, " ").replace(/\s+/g, " ").trim();
}

export function extractError(payload, status = 0) {
	if (payload && typeof payload === "object") {
		if (payload._server_messages) {
			try {
				const list = typeof payload._server_messages === "string"
					? JSON.parse(payload._server_messages)
					: payload._server_messages;
				if (Array.isArray(list)) {
					const messages = list.map((item) => {
						if (typeof item === "string") {
							try {
								const parsed = JSON.parse(item);
								return stripTags(parsed?.message || item);
							} catch {
								return stripTags(item);
							}
						}
						return stripTags(item?.message || "");
					}).filter(Boolean);
					if (messages.length) return messages.join(" ");
				}
			} catch {
				const raw = stripTags(payload._server_messages);
				if (raw) return raw;
			}
		}
		if (typeof payload.message === "string" && payload.message.trim()) {
			return stripTags(payload.message);
		}
		if (typeof payload.exc === "string" && payload.exc.trim()) {
			const lines = payload.exc.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
			const last = lines[lines.length - 1];
			if (last) return stripTags(last.replace(/^[\w.]+:\s*/, ""));
		}
		if (typeof payload.exception === "string" && payload.exception.trim()) {
			return stripTags(payload.exception.replace(/^[\w.]+:\s*/, ""));
		}
	}
	if (status === 401 || status === 403) return "Anda tidak memiliki akses untuk tindakan ini.";
	if (status === 404) return "Data atau layanan tidak ditemukan.";
	if (status === 417) return "Isian ditolak server. Periksa kembali data Anda.";
	if (status >= 500) return "Terjadi gangguan di server. Coba lagi sebentar.";
	return "Tidak bisa terhubung ke server. Coba lagi.";
}

export function isCapacityOverflowError(message) {
	const text = String(message || "").toLowerCase();
	return text.includes("kapasitas") && (text.includes("melebihi") || text.includes("konfirmasi"));
}

// Status tones: strictly neutral | info | success | danger (NEVER yellow).
export function cardStatusTone(status) {
	switch (status) {
		case "Hasil Diverifikasi": return "success";
		case "Dibatalkan": return "danger";
		case "Ditugaskan":
		case "Dikerjakan":
		case "Dilaporkan Selesai": return "info";
		default: return "neutral";
	}
}

export function reportStatusTone(status) {
	switch (status) {
		case "Diterima": return "success";
		case "Dikembalikan": return "danger";
		case "Menunggu":
		case "Diterima Sebagian": return "info";
		default: return "neutral";
	}
}

export function receiptStatusTone(status) {
	switch (status) {
		case "Dibayar": return "success";
		case "Dibatalkan": return "danger";
		case "Diterima":
		case "Masuk Rekap": return "info";
		default: return "neutral";
	}
}

export function wageStatusTone(status) {
	switch (status) {
		case "Dibayar": return "success";
		case "Sebagian": return "info";
		default: return "neutral";
	}
}

export function rekapDanaTone(status) {
	switch (status) {
		case "Diterima": return "success";
		case "Dibatalkan": return "danger";
		case "Diajukan":
		case "Diterima Sebagian": return "info";
		default: return "neutral";
	}
}

export function rekapBayarTone(status) {
	switch (status) {
		case "Lunas": return "success";
		case "Dibatalkan": return "danger";
		case "Sebagian": return "info";
		default: return "neutral";
	}
}

export function bahanStatusTone(status) {
	switch (status) {
		case "Siap": return "success";
		case "Kurang": return "danger";
		default: return "neutral";
	}
}

// Keeps Set, Dudukan, Unit, Buah strictly separate. Never sums across different satuan.
export function formatLoadLines(tukang = {}) {
	const raw = Array.isArray(tukang.beban) ? tukang.beban : [];
	const order = new Map(SATUAN_ORDER.map((s, i) => [s, i]));
	const sorted = [...raw].sort((a, b) => (order.get(a.satuan) ?? 99) - (order.get(b.satuan) ?? 99));
	const lines = sorted.map((row) => {
		const sisa = Number(row.sisa || 0);
		const kapasitas = row.kapasitas == null || row.kapasitas === "" ? null : Number(row.kapasitas);
		const ratio = kapasitas && kapasitas > 0 ? sisa / kapasitas : null;
		const penuh = kapasitas !== null && kapasitas > 0 && sisa >= kapasitas;
		const hampirKosong = kapasitas !== null && kapasitas > 0 ? sisa <= Math.floor(kapasitas * 0.34) : sisa === 0;
		const text = kapasitas !== null ? `${sisa}/${kapasitas} ${row.satuan}` : `${sisa} ${row.satuan}`;
		return { satuan: row.satuan, sisa, kapasitas, text, ratio, penuh, hampirKosong };
	});
	const penuh = lines.some((l) => l.penuh);
	const totalActive = Number(tukang.tugas_aktif || 0);
	const hampirKosong = !penuh && (totalActive === 0 || (lines.length > 0 && lines.every((l) => l.hampirKosong)));
	return { lines, hampirKosong, penuh };
}

function parseIntStrict(value) {
	if (value === "" || value === null || value === undefined) return 0;
	const num = Number(value);
	if (!Number.isInteger(num)) return NaN;
	return num;
}

export function validateReportQty(baris = [], qtyMap = {}) {
	const hasil = [];
	for (const row of baris) {
		const raw = qtyMap[row.baris];
		const qty = parseIntStrict(raw);
		if (Number.isNaN(qty) || qty < 0) {
			return { ok: false, error: `Jumlah untuk ${row.uraian || row.baris} harus bilangan bulat positif.` };
		}
		const max = Number(row.qty_sisa || 0);
		if (qty > max) {
			return { ok: false, error: `Jumlah ${row.uraian || row.baris} melebihi sisa (${max} ${row.satuan}).` };
		}
		if (qty > 0) hasil.push({ baris: row.baris, qty });
	}
	if (!hasil.length) {
		return { ok: false, error: "Isi minimal satu jumlah hasil yang dilaporkan." };
	}
	return { ok: true, hasil };
}

export function validateAcceptQty(laporan = {}, qtyMap = {}) {
	const rows = Array.isArray(laporan.hasil) ? laporan.hasil : [];
	const hasil = [];
	for (const row of rows) {
		const sisa = Math.max(0, Number(row.qty || 0) - Number(row.qty_diterima || 0) - Number(row.qty_dikembalikan || 0));
		const qty = parseIntStrict(qtyMap[row.baris]);
		if (Number.isNaN(qty) || qty < 0) {
			return { ok: false, error: `Jumlah diterima untuk ${row.uraian || row.baris} harus bilangan bulat.` };
		}
		if (qty > sisa) {
			return { ok: false, error: `Jumlah diterima ${row.uraian || row.baris} melebihi sisa laporan (${sisa} ${row.satuan}).` };
		}
		if (qty > 0) hasil.push({ baris: row.baris, qty });
	}
	if (!hasil.length) {
		return { ok: false, error: "Isi minimal satu jumlah hasil yang diterima." };
	}
	return { ok: true, hasil };
}

export function validatePayTukang({ jumlah, sisa, danaDipegang, penerima, metode } = {}) {
	const amount = Number(jumlah);
	if (!Number.isFinite(amount) || amount <= 0) {
		return { ok: false, error: "Jumlah pembayaran harus lebih dari 0." };
	}
	if (amount > Number(sisa || 0)) {
		return { ok: false, error: `Pembayaran melebihi sisa upah (${formatRupiah(sisa)}).` };
	}
	if (amount > Number(danaDipegang || 0)) {
		return { ok: false, error: `Pembayaran melebihi dana yang dipegang (${formatRupiah(danaDipegang)}).` };
	}
	if (!String(penerima || "").trim()) {
		return { ok: false, error: "Isi nama penerima pembayaran." };
	}
	if (metode !== undefined && !String(metode || "").trim()) {
		return { ok: false, error: "Pilih metode pembayaran." };
	}
	return { ok: true, jumlah: amount };
}

export function validateOrderForm(form = {}, opts = {}) {
	const jenis = form.jenis;
	if (jenis !== "Custom" && jenis !== "Ready Stock") {
		return { ok: false, error: "Pilih jenis pesanan (Custom atau Ready Stock)." };
	}
	if (!SATUAN_ORDER.includes(form.satuan)) {
		return { ok: false, error: "Pilih satuan yang valid." };
	}
	const qty = parseIntStrict(form.qty);
	if (Number.isNaN(qty) || qty <= 0) {
		return { ok: false, error: "Jumlah harus bilangan bulat lebih dari 0." };
	}
	if (jenis === "Custom") {
		if (!String(form.sales_order || "").trim() || !String(form.sales_order_item || "").trim()) {
			return { ok: false, error: "Pilih baris Sales Order untuk pesanan custom." };
		}
		if (form.satuan !== "Dudukan" && opts.sourceQty != null && Number(opts.sourceQty) > 0 && qty !== Number(opts.sourceQty)) {
			return { ok: false, error: `Untuk satuan ${form.satuan}, jumlah harus sama dengan pesanan (${opts.sourceQty}).` };
		}
	} else {
		if (form.kategori !== "Sofa" && form.kategori !== "Dipan") {
			return { ok: false, error: "Pilih kategori (Sofa atau Dipan)." };
		}
		if (!String(form.model || "").trim()) {
			return { ok: false, error: "Isi nama model untuk Ready Stock." };
		}
	}
	if (opts.requirePic && !String(form.pic || "").trim()) {
		return { ok: false, error: "Pilih PIC aktif dengan role Manajer Pesanan." };
	}
	if (opts.wajibFotoReferensi && !String(form.foto_data_url || "").trim()) {
		return { ok: false, error: "Foto referensi wajib dilampirkan sesuai pengaturan." };
	}
	return { ok: true, qty };
}

// API client for Pesanan Inkasakti.
// Uses Frappe session cookies, CSRF token header, cache-busted GETs, and idempotent client_key reuse on retries.
import { extractError, makeClientKey } from "./core.js";

const API_BASE = "/api/method/inkasakti_theme.pesanan.api.";
const SOURCES_BASE = "/api/method/inkasakti_theme.pesanan.sources.";
const MAX_PHOTO_BYTES = 5 * 1024 * 1024;
const ALLOWED_MIME = new Set(["image/jpeg", "image/png"]);

const pendingKeys = new Map();

export function getCsrf() {
	return (typeof window !== "undefined" && window.csrf_token) || "";
}

export function setCsrf(token) {
	if (typeof window !== "undefined" && token) {
		window.csrf_token = token;
	}
}

function canonicalize(value) {
	if (Array.isArray(value)) return value.map(canonicalize);
	if (value && typeof value === "object") {
		const sorted = {};
		for (const k of Object.keys(value).sort()) {
			if (value[k] !== undefined) sorted[k] = canonicalize(value[k]);
		}
		return sorted;
	}
	return value;
}

function payloadSignature(payload = {}) {
	const copy = {};
	for (const [k, v] of Object.entries(payload || {})) {
		if (k !== "client_key" && v !== undefined) copy[k] = v;
	}
	return JSON.stringify(canonicalize(copy));
}

export function resetClientKey(actionKey) {
	if (actionKey) pendingKeys.delete(actionKey);
}

export function getOrCreateClientKey(actionKey, prefix = "psn", signature = "") {
	if (!actionKey) return makeClientKey(prefix);
	const entry = pendingKeys.get(actionKey);
	if (entry && entry.signature === signature) {
		return entry.key;
	}
	const key = makeClientKey(prefix);
	pendingKeys.set(actionKey, { key, signature });
	return key;
}

async function request(url, { method = "GET", params = null, body = null, keepEmptyKeys = [] } = {}) {
	let target = url;
	if (method === "GET") {
		const qs = new URLSearchParams();
		const keepSet = keepEmptyKeys.length ? new Set(keepEmptyKeys) : null;
		if (params) {
			for (const [k, v] of Object.entries(params)) {
				if (v === undefined || v === null) continue;
				if (v === "" && !(keepSet && keepSet.has(k))) continue;
				qs.set(k, String(v));
			}
		}
		qs.set("_", String(Date.now()));
		target = `${url}?${qs.toString()}`;
	}
	const headers = { Accept: "application/json" };
	if (method === "POST") {
		headers["Content-Type"] = "application/json";
		headers["X-Frappe-CSRF-Token"] = getCsrf();
	}
	let response;
	try {
		response = await fetch(target, {
			method,
			credentials: "same-origin",
			headers,
			body: method === "POST" ? JSON.stringify(body || {}) : undefined,
		});
	} catch {
		const err = new Error("Tidak bisa terhubung ke server. Periksa koneksi lalu coba lagi.");
		err.status = 0;
		err.network = true;
		throw err;
	}
	const payload = await response.json().catch(() => ({}));
	if (!response.ok) {
		const err = new Error(extractError(payload, response.status));
		err.status = response.status;
		err.payload = payload;
		throw err;
	}
	return payload.message;
}

function getApi(fn, params, opts = {}) {
	return request(API_BASE + fn, { method: "GET", params, ...opts });
}

function getSource(fn, params, opts = {}) {
	return request(SOURCES_BASE + fn, { method: "GET", params, ...opts });
}

async function postApi(fn, payload = {}, { actionKey = null, prefix = fn } = {}) {
	const signature = payloadSignature(payload);
	const key = payload.client_key || getOrCreateClientKey(actionKey, prefix, signature);
	try {
		const result = await request(API_BASE + fn, {
			method: "POST",
			body: { ...payload, client_key: key },
		});
		if (actionKey) pendingKeys.delete(actionKey);
		return result;
	} catch (err) {
		// Server rejected the request cleanly: clear key so subsequent submits get a fresh client_key.
		// Network/5xx/408 timeout: keep key so retrying the exact same payload is idempotent.
		if (actionKey && err.status && err.status >= 400 && err.status < 500 && err.status !== 408) {
			pendingKeys.delete(actionKey);
		}
		throw err;
	}
}

// --- Auth & CSRF ---

export async function refreshCsrf() {
	try {
		const res = await getApi("get_csrf_token");
		const token = typeof res === "string" ? res : res?.csrf_token;
		if (token) {
			setCsrf(token);
			return token;
		}
	} catch {
		// Fallback before Phase 2 adds get_csrf_token: read token from get_boot.
	}
	try {
		const boot = await getApi("get_boot");
		if (boot?.csrf_token) {
			setCsrf(boot.csrf_token);
			return boot.csrf_token;
		}
	} catch {
		// Caller handles auth state.
	}
	return getCsrf();
}

export async function login(usr, pwd) {
	await request("/api/method/login", { method: "POST", body: { usr, pwd } });
	await refreshCsrf();
}

export async function logout() {
	await request("/api/method/logout", { method: "POST", body: {} });
}

export function fileToDataUrl(file) {
	return new Promise((resolve, reject) => {
		if (!file) {
			reject(new Error("Pilih berkas gambar terlebih dahulu."));
			return;
		}
		if (!ALLOWED_MIME.has(file.type)) {
			reject(new Error("Format foto harus JPEG atau PNG."));
			return;
		}
		if (file.size > MAX_PHOTO_BYTES) {
			reject(new Error("Ukuran foto maksimal 5 MB."));
			return;
		}
		const reader = new FileReader();
		reader.onload = () => resolve(String(reader.result || ""));
		reader.onerror = () => reject(new Error("Gagal membaca berkas gambar."));
		reader.readAsDataURL(file);
	});
}

// --- GET endpoints ---

export async function getBoot() {
	const data = await getApi("get_boot");
	if (data?.csrf_token) setCsrf(data.csrf_token);
	return data;
}

export const listManajer = () => getApi("list_manajer");
export const listTukang = (includeInactive = 0) => getApi("list_tukang", { include_inactive: includeInactive ? 1 : 0 });
export const listBoard = (filters = {}) => getApi("list_board", filters);
export const getOrder = (pesanan) => getApi("get_order", { pesanan });
export const myTasks = (includeDone = 0) => getApi("my_tasks", { include_done: includeDone ? 1 : 0 });
export const myEarnings = () => getApi("my_earnings");
export const listReports = (status = "Menunggu") =>
	getApi("list_reports", { status }, { keepEmptyKeys: ["status"] });
export const previewRecap = (tanggal = "") => getApi("preview_recap", tanggal ? { tanggal } : {});
export const listRecaps = (limitStart = 0, limitPageLength = 20) =>
	getApi("list_recaps", { limit_start: limitStart, limit_page_length: limitPageLength });
export const getRecap = (rekap) => getApi("get_recap", { rekap });

// --- Sources GET endpoints ---

export const sourceCustomLines = (params = {}) => getSource("custom_lines", params);
export const sourceMaterials = (params = {}) => getSource("materials", params);
export const sourceReadyStockModels = (params = {}) => getSource("ready_stock_models", params);

// --- POST endpoints (all include client_key) ---

export const createOrder = (payload, opts) => postApi("create_order", payload, { actionKey: "create_order", ...opts });
export const delegateOrder = (payload, opts) => postApi("delegate_order", payload, { actionKey: `delegate:${payload.pesanan}`, ...opts });
export const setMaterial = (payload, opts) => postApi("set_material", payload, { actionKey: `material:${payload.pesanan}`, ...opts });
export const assignOrder = (payload, opts) => postApi("assign_order", payload, { actionKey: `assign:${payload.pesanan}`, ...opts });
export const withdrawAssignment = (payload, opts) =>
	postApi("withdraw_assignment", payload, { actionKey: `withdraw:${payload.pesanan}:${payload.penugasan}`, ...opts });
export const setRates = (payload, opts) => postApi("set_rates", payload, { actionKey: `rates:${payload.pesanan}`, ...opts });
export const cancelOrder = (payload, opts) => postApi("cancel_order", payload, { actionKey: `cancel:${payload.pesanan}`, ...opts });
export const saveTukang = (payload, opts) => postApi("save_tukang", payload, { actionKey: `tukang:${payload.name || "new"}`, ...opts });
export const setStage = (payload, opts) =>
	postApi("set_stage", payload, { actionKey: `stage:${payload.pesanan}:${payload.penugasan}:${payload.tahap}`, ...opts });
export const reportIssue = (payload, opts) =>
	postApi("report_issue", payload, { actionKey: `issue:${payload.pesanan}:${payload.penugasan}`, ...opts });
export const resolveIssue = (payload, opts) =>
	postApi("resolve_issue", payload, { actionKey: `resolve:${payload.pesanan}:${payload.penugasan}`, ...opts });
export const reportResult = (payload, opts) =>
	postApi("report_result", payload, { actionKey: `report:${payload.pesanan}:${payload.penugasan}`, ...opts });
export const acceptResult = (payload, opts) =>
	postApi("accept_result", payload, { actionKey: `accept:${payload.laporan}`, ...opts });
export const returnReport = (payload, opts) =>
	postApi("return_report", payload, { actionKey: `return:${payload.laporan}`, ...opts });
export const cancelReceipt = (payload, opts) =>
	postApi("cancel_receipt", payload, { actionKey: `cancel_receipt:${payload.penerimaan}`, ...opts });
export const createRecap = (payload, opts) =>
	postApi("create_recap", payload, { actionKey: `create_recap:${payload.tanggal}`, ...opts });
export const cancelRecap = (payload, opts) =>
	postApi("cancel_recap", payload, { actionKey: `cancel_recap:${payload.rekap}`, ...opts });
export const requestFunds = (payload, opts) =>
	postApi("request_funds", payload, { actionKey: `request_funds:${payload.rekap}`, ...opts });
export const recordFunds = (payload, opts) =>
	postApi("record_funds", payload, { actionKey: `record_funds:${payload.rekap}`, ...opts });
export const payTukang = (payload, opts) =>
	postApi("pay_tukang", payload, { actionKey: `pay_tukang:${payload.slip}`, ...opts });
export const updateSettings = (payload, opts) =>
	postApi("update_settings", payload, { actionKey: "update_settings", ...opts });

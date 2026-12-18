// Web push registration for Inkasakti HR PWA using Frappe's Push Notification Relay contract (project "hrms").
export const PROJECT = "hrms";
export const TOKEN_KEY = "firebase_token_hrms";

const FIREBASE_CDN = "https://www.gstatic.com/firebasejs/11.0.2";
const SW_PATH = "/hrms/push-sw.js";
const SW_SCOPE = "/hrms";
const ICON_PATH = "/assets/inkasakti_theme/hrms/icon-192.png";
const BADGE_PATH = "/assets/inkasakti_theme/hrms/badge-96.png";

let messagingPromise = null;
let listenerBound = false;
let currentHandler = null;

const boot = () => (typeof window !== "undefined" && window.ik_boot) || {};
const relayUrl = () => String(boot().push_relay_url || "").replace(/\/+$/, "");

export function supported() {
	if (typeof window === "undefined" || typeof navigator === "undefined") return false;
	return Boolean(relayUrl() && "Notification" in window && "serviceWorker" in navigator && "PushManager" in window);
}

export function isEnabled() {
	if (typeof localStorage === "undefined" || typeof Notification === "undefined") return false;
	return Notification.permission === "granted" && Boolean(localStorage.getItem(TOKEN_KEY));
}

export function init(onMessage) {
	currentHandler = onMessage || null;
	if (!supported() || !isEnabled()) return;
	ensureMessaging().catch(() => {});
}

export async function enable() {
	if (!supported()) throw new Error("Browser ini belum mendukung notifikasi push.");
	const perm = await Notification.requestPermission();
	if (perm === "denied") throw new Error("Izin notifikasi diblokir. Aktifkan di pengaturan browser.");
	if (perm !== "granted") return false;

	const { messaging, mod, vapidKey, registration } = await ensureMessaging();
	const token = await mod.getToken(messaging, { vapidKey, serviceWorkerRegistration: registration });
	if (!token) throw new Error("Gagal mendapatkan token notifikasi.");

	const prev = localStorage.getItem(TOKEN_KEY);
	if (prev && prev !== token) await callFrappe("unsubscribe", prev).catch(() => {});
	const res = await callFrappe("subscribe", token);
	if (!res.ok) throw new Error("Gagal mendaftarkan notifikasi ke server.");
	localStorage.setItem(TOKEN_KEY, token);
	await registration.showNotification("Notifikasi aktif", {
		body: "Notifikasi Inkasakti HR siap muncul di sini.",
		icon: ICON_PATH,
		badge: BADGE_PATH,
		silent: false,
		vibrate: [200, 100, 200],
		data: { url: "/hrms/notifikasi" },
	}).catch(() => {});
	return true;
}

export async function disable() {
	const token = typeof localStorage !== "undefined" ? localStorage.getItem(TOKEN_KEY) : null;
	if (token) await callFrappe("unsubscribe", token).catch(() => {});
	if (messagingPromise) {
		try {
			const { messaging, mod } = await messagingPromise;
			await mod.deleteToken(messaging);
		} catch (_) {
			// ignore token delete failure when clearing local state
		}
	}
	if (typeof localStorage !== "undefined") localStorage.removeItem(TOKEN_KEY);
}

async function ensureMessaging() {
	if (!messagingPromise) messagingPromise = loadMessaging().catch((err) => { messagingPromise = null; throw err; });
	const ctx = await messagingPromise;
	if (!listenerBound) {
		listenerBound = true;
		navigator.serviceWorker.addEventListener("message", (event) => {
			if (event.data && event.data.type === "ik-push" && currentHandler) currentHandler(event.data);
		});
	}
	return ctx;
}

async function loadMessaging() {
	const cfgRes = await fetch(`${relayUrl()}/api/method/notification_relay.api.get_config?project_name=${PROJECT}`);
	if (!cfgRes.ok) throw new Error("Gagal memuat konfigurasi notifikasi.");
	const data = await cfgRes.json();
	if (!data.config || !data.vapid_public_key) throw new Error("Konfigurasi notifikasi belum lengkap.");

	const regs = await navigator.serviceWorker.getRegistrations();
	for (const r of regs) {
		const url = (r.active || r.installing || r.waiting || {}).scriptURL || "";
		if (url.includes("/assets/inkasakti_theme/hr/push-sw.js")) await r.unregister().catch(() => {});
	}

	const registration = await waitActive(await navigator.serviceWorker.register(SW_PATH, { type: "classic", scope: SW_SCOPE }));
	registration.update().catch(() => {});

	const [{ initializeApp, getApps }, mod] = await Promise.all([
		import(`${FIREBASE_CDN}/firebase-app.js`),
		import(`${FIREBASE_CDN}/firebase-messaging.js`),
	]);
	if (!(await mod.isSupported())) throw new Error("Perangkat ini tidak mendukung notifikasi FCM.");
	const app = getApps().length ? getApps()[0] : initializeApp(data.config);
	return { messaging: mod.getMessaging(app), mod, vapidKey: data.vapid_public_key, registration };
}

function waitActive(reg) {
	if (reg.active) return Promise.resolve(reg);
	const worker = reg.installing || reg.waiting;
	if (!worker) return Promise.resolve(reg);
	return new Promise((resolve) => {
		const done = () => { if (worker.state === "activated" || worker.state === "redundant") resolve(reg); };
		worker.addEventListener("statechange", done);
		done();
	});
}

function callFrappe(action, token) {
	const qs = new URLSearchParams({ fcm_token: token, project_name: PROJECT });
	return fetch(`/api/method/frappe.push_notification.${action}?${qs}`, {
		method: "GET",
		headers: { Accept: "application/json" },
	});
}

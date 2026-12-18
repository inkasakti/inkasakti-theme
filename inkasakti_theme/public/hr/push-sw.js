// Native Web Push service worker for Inkasakti HR PWA (no external importScripts on wake-up).
self.addEventListener("install", () => {
	self.skipWaiting();
});

self.addEventListener("activate", (event) => {
	event.waitUntil(self.clients.claim());
});

self.addEventListener("push", (event) => {
	let raw = {};
	try {
		raw = event.data ? event.data.json() : {};
	} catch (_) {
		raw = { data: { body: event.data ? event.data.text() : "" } };
	}
	const data = raw.data || {};
	const notif = raw.notification || {};
	const title = notif.title || data.title || "Notifikasi";
	const body = notif.body || data.body || "";
	const icon = notif.icon || data.notification_icon || "/assets/inkasakti_theme/hrms/icon-192.png";
	const badge = "/assets/inkasakti_theme/hrms/badge-96.png";
	const url = data.click_action || (raw.fcmOptions && raw.fcmOptions.link) || "/hrms/notifikasi";

	event.waitUntil(
		Promise.all([
			self.registration.showNotification(title, { body, icon, badge, silent: false, vibrate: [200, 100, 200], data: { url } }),
			self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((list) => {
				for (const client of list) client.postMessage({ type: "ik-push", data: { title, body, url } });
			}),
		])
	);
});

self.addEventListener("notificationclick", (event) => {
	event.notification.close();
	const url = (event.notification.data && event.notification.data.url) || "/hrms/notifikasi";
	event.waitUntil(
		self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((list) => {
			for (const client of list) {
				if (client.url.startsWith(self.location.origin) && "focus" in client) {
					if ("navigate" in client) client.navigate(url);
					return client.focus();
				}
			}
			return self.clients.openWindow(url);
		})
	);
});

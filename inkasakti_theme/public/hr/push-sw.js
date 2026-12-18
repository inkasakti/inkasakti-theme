/* global firebase */
// Background FCM handler for Inkasakti HR PWA. Receives data-only payloads from the push relay.
importScripts("https://www.gstatic.com/firebasejs/11.0.2/firebase-app-compat.js");
importScripts("https://www.gstatic.com/firebasejs/11.0.2/firebase-messaging-compat.js");

const rawConfig = new URL(self.location.href).searchParams.get("config");
if (rawConfig) {
	try {
		firebase.initializeApp(JSON.parse(rawConfig));
		firebase.messaging().onBackgroundMessage((payload) => {
			const data = (payload && payload.data) || {};
			self.registration.showNotification(data.title || "Notifikasi", {
				body: data.body || "",
				icon: data.notification_icon || "/assets/inkasakti_theme/hrms/favicon-196.png",
				data: { url: data.click_action || "/hrms/notifikasi" },
			});
		});
	} catch (err) {
		console.error("Failed to initialize FCM service worker", err);
	}
}

self.addEventListener("notificationclick", (event) => {
	event.notification.close();
	const url = (event.notification.data && event.notification.data.url) || "/hrms/notifikasi";
	event.waitUntil(
		self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((list) => {
			for (const client of list) {
				if (client.url.startsWith(self.location.origin) && "focus" in client) {
					client.navigate(url);
					return client.focus();
				}
			}
			return self.clients.openWindow(url);
		})
	);
});

import path from "path";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { VitePWA } from "vite-plugin-pwa";

const ASSETS = "/assets/inkasakti_theme/delivery/";

export default defineConfig({
	plugins: [
		react(),
		VitePWA({
			strategies: "generateSW",
			registerType: "prompt",
			injectRegister: false,
			devOptions: { enabled: false },
			// Static public/manifest.webmanifest, linked from index.html (same reason as terminal/posapp).
			manifest: false,
			workbox: {
				cleanupOutdatedCaches: true,
				clientsClaim: true,
				// sw.js is re-served from /api/method/inkasakti_theme.delivery.pwa.service_worker with
				// Service-Worker-Allowed: /delivery/, so precache URLs must be absolute asset paths.
				inlineWorkboxRuntime: true,
				modifyURLPrefix: { "": ASSETS },
				navigateFallback: `${ASSETS}index.html`,
				runtimeCaching: [
					{
						urlPattern: ({ url }) =>
							url.origin === self.location.origin &&
							/^\/assets\/inkasakti_theme\/(css\/tokens\.css|fonts\/archivo-[^/]+\.woff2|brand\/(mark\.svg|logo-horizontal-on-dark\.png))$/.test(url.pathname),
						handler: "StaleWhileRevalidate",
						options: { cacheName: "inkasakti-delivery-brand" },
					},
					// Auth is cookie based; API answers are never cached (offline data lives in Dexie).
					{ urlPattern: /\/api\//, handler: "NetworkOnly" },
				],
			},
		}),
	],
	server: {
		port: 8081,
		host: "0.0.0.0",
		proxy: { "^/(app|api|assets|files|private|login)": { target: "http://127.0.0.1:8000", ws: true, changeOrigin: true, secure: false } },
	},
	resolve: { alias: { "@": path.resolve(__dirname, "src") } },
	build: { outDir: "../inkasakti_theme/public/delivery", emptyOutDir: true, target: "es2020" },
});

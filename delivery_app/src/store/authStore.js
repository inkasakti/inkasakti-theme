import { create } from "zustand";
import * as api from "../api/delivery";
import { isNetworkError, messageOf, refreshCsrf } from "../api/client";
import { canLogout, shouldPreserveOutboxOnAuthError } from "../engine/offlineQueue";
import { clearUserData, getMeta, outboxCount, setMeta } from "../db";

const LAST_USER = "delivery-last-user";

// status: loading | authed | anon | expired (cookie died, queue kept, same account must sign in again)
export const useAuth = create((set, get) => ({
	status: "loading",
	boot: null,
	expectedUser: null,

	init: async () => {
		const last = localStorage.getItem(LAST_USER);
		try {
			await refreshCsrf().catch(() => {});
			const boot = await api.getBoot();
			await setMeta(`boot:${boot.user}`, boot);
			localStorage.setItem(LAST_USER, boot.user);
			set({ status: "authed", boot, expectedUser: null });
		} catch (error) {
			if (isNetworkError(error)) {
				const cached = last ? await getMeta(`boot:${last}`) : null;
				set(cached ? { status: "authed", boot: cached } : { status: "anon", boot: null });
			} else if (shouldPreserveOutboxOnAuthError(error.response.status)) {
				set({ status: last && (await outboxCount(last)) > 0 ? "expired" : "anon", boot: null, expectedUser: last });
			} else {
				set({ status: "anon", boot: null });
			}
		}
	},

	login: async (usr, pwd) => {
		const last = localStorage.getItem(LAST_USER);
		// Another account would strand the previous account's queued photos and cash notes.
		if (last && usr.trim().toLowerCase() !== last.toLowerCase() && (await outboxCount(last)) > 0) {
			throw new Error(`Antrean offline milik ${last} belum terkirim. Masuk dengan akun itu dulu.`);
		}
		try {
			await api.login(usr, pwd);
			await refreshCsrf();
		} catch (error) {
			throw new Error(error?.response?.status === 401 ? "Email atau kata sandi salah." : messageOf(error));
		}
		await get().init();
	},

	logout: async () => {
		const { boot } = get();
		if (!canLogout(await outboxCount(boot.user))) throw new Error("Masih ada data menunggu sinkron. Sambungkan internet dan sinkronkan dulu.");
		await api.logout();
		await clearUserData(boot.user);
		localStorage.removeItem(LAST_USER);
		set({ status: "anon", boot: null, expectedUser: null });
	},

	markExpired: () => set({ status: "expired", expectedUser: get().boot?.user ?? localStorage.getItem(LAST_USER) }),
}));

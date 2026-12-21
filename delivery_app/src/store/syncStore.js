import { create } from "zustand";
import { flushOutbox } from "../engine/sync";
import { outboxCount, outboxFor } from "../db";
import { useAuth } from "./authStore";

export const useSync = create((set, get) => ({
	online: navigator.onLine,
	pending: 0,
	photos: 0,
	syncing: false,
	lastError: "",
	tick: 0, // bumps after every flush so pages reload their trips

	setOnline: (online) => set({ online }),

	refresh: async () => {
		const user = useAuth.getState().boot?.user;
		if (!user) return set({ pending: 0, photos: 0 });
		const items = await outboxFor(user);
		set({ pending: items.length, photos: items.filter((i) => i.payload?.foto_data_url).length });
	},

	sync: async () => {
		const user = useAuth.getState().boot?.user;
		if (!user || get().syncing || !navigator.onLine) return;
		set({ syncing: true, lastError: "" });
		try {
			const result = await flushOutbox(user);
			if (result.halted === "auth") useAuth.getState().markExpired();
			const failed = result.failed.length;
			set({ lastError: failed ? `${failed} aksi ditolak server dan tetap disimpan.` : "", tick: get().tick + 1 });
		} finally {
			set({ syncing: false });
			await get().refresh();
		}
	},

	count: async (user) => outboxCount(user),
}));

export const watchConnectivity = () => {
	const on = () => {
		useSync.getState().setOnline(true);
		useSync.getState().sync();
	};
	const off = () => useSync.getState().setOnline(false);
	window.addEventListener("online", on);
	window.addEventListener("offline", off);
	return () => {
		window.removeEventListener("online", on);
		window.removeEventListener("offline", off);
	};
};

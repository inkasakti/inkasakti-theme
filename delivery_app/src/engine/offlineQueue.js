// Pure offline logic. No DOM, no Dexie, no axios: imported directly by tests/js/delivery_offline.test.mjs.

const RANK = { checklist: 0, deliver_stop: 1, record_field_payment: 2, complete_trip: 3 };
const rank = (item) => RANK[item.type] ?? 1;

export const OUTBOX_TYPES = Object.keys(RANK);

// Stop actions first, complete_trip last; inside one rank oldest first.
export const sortOutboxActions = (items) =>
	[...items].sort((a, b) => rank(a) - rank(b) || (a.ts ?? 0) - (b.ts ?? 0) || (a.id ?? 0) - (b.id ?? 0));

export const canLogout = (outboxCount) => outboxCount === 0;

// A dead cookie must never wipe queued photos or cash notes.
export const shouldPreserveOutboxOnAuthError = (statusCode) => statusCode === 401 || statusCode === 403;

export const findBbmBlob = (blobs, user, vehicle) => blobs.find((b) => b.user === user && b.vehicle === vehicle) ?? null;

// Banker's rounding to integer. The 1e-9 guard absorbs float noise such as 2.4999999999.
export const roundHalfEven = (value) => {
	const floor = Math.floor(value);
	const diff = value - floor;
	if (Math.abs(diff - 0.5) < 1e-9) return floor % 2 === 0 ? floor : floor + 1;
	return Math.round(value);
};

const feeApplies = (rule, totalBelanja) => !!rule && (rule.biaya_persen || 0) > 0 && (!rule.minimal_total || totalBelanja > rule.minimal_total);

// Fee follows only the delivery payment's own mode (mirror of delivery.rules.compute_delivery_fee).
export const computeFieldPaymentPreview = (totalBelanja, nominal, modeOfPayment, paymentRules) => {
	const principal = Number(nominal) || 0;
	const rule = (paymentRules || []).find((r) => r.mode_of_payment === modeOfPayment);
	const fee = principal > 0 && feeApplies(rule, Number(totalBelanja) || 0) ? roundHalfEven((principal * rule.biaya_persen) / 100) : 0;
	return { principal, fee, totalCustomerPays: principal > 0 ? principal + fee : 0, wajibFoto: !!rule?.wajib_foto };
};

const statusOf = (error) => error?.response?.status ?? null;

// Replay in order. `send(item)` throws axios-style errors. Auth/network errors halt and keep every item;
// other errors keep that item (with its error) and move on, but never run complete_trip of a trip that still has leftovers.
export const replayOutbox = async (items, { send, onDone, onFail }) => {
	const failedTrips = new Set();
	const failed = [];
	for (const item of sortOutboxActions(items)) {
		if (item.type === "complete_trip" && failedTrips.has(item.trip)) continue;
		try {
			await send(item);
			await onDone?.(item);
		} catch (error) {
			const status = statusOf(error);
			if (shouldPreserveOutboxOnAuthError(status)) return { halted: "auth", failed };
			if (status === null) return { halted: "network", failed };
			failedTrips.add(item.trip);
			failed.push({ item, status });
			await onFail?.(item, error);
		}
	}
	return { halted: null, failed };
};

const patchStop = (trip, stopName, patch) => ({
	...trip,
	stops: (trip.stops || []).map((s) => (s.name === stopName ? { ...s, ...patch, _pending: true } : s)),
});

// Optimistic local view of a queued action, shown until the server confirms.
export const applyActionToTrip = (trip, { type, payload }) => {
	if (type === "checklist") return patchStop(trip, payload.stop_name, { barang_cocok: payload.barang_cocok, barang_dimuat: payload.barang_dimuat });
	if (type === "deliver_stop") {
		return patchStop(trip, payload.stop_name, {
			status_kirim: payload.status_kirim,
			nama_penerima: payload.nama_penerima ?? "",
			catatan_kirim: payload.catatan_kirim ?? "",
		});
	}
	if (type === "record_field_payment") {
		const state = payload.metode === "Cash" ? "Tunai di Sopir" : payload.metode === "Transfer" ? "Menunggu Verifikasi" : "Belum Ditagih";
		return patchStop(trip, payload.stop_name, {
			metode_bayar_lapangan: payload.metode,
			mode_of_payment: payload.mode_of_payment ?? "",
			nominal_lapangan: payload.nominal ?? 0,
			biaya_metode: payload.biaya_metode ?? 0,
			status_verifikasi_bayar: state,
		});
	}
	if (type === "complete_trip") return { ...trip, status: "Selesai", _pending: true };
	return trip;
};

export const cashHeldTotal = (trip) =>
	(trip.stops || [])
		.filter((s) => s.status_verifikasi_bayar === "Tunai di Sopir")
		.reduce((sum, s) => sum + (Number(s.nominal_lapangan) || 0) + (Number(s.biaya_metode) || 0), 0);

export const newClientKey = () =>
	globalThis.crypto?.randomUUID?.() ?? `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;

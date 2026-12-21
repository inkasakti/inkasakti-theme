import { getTrip, listFleet, listTrips } from "../api/delivery";
import { cacheBbmBlob, db, loadTrips, outboxFor, saveTrips, saveVehicles } from "../db";

const LIVE = ["Draft", "Siap Berangkat", "Dalam Perjalanan"];

// Pull active trips (full detail) and fleet into Dexie, caching every BBM barcode image on the way.
export const refreshTrips = async (user, mineOnly) => {
	const summaries = await listTrips("active", mineOnly ? 1 : 0);
	const pendingTrips = new Set((await outboxFor(user)).map((i) => i.trip));
	const keep = [];
	for (const s of summaries) {
		if (pendingTrips.has(s.name)) continue; // never overwrite a trip that still has queued local edits
		const full = await getTrip(s.name);
		keep.push(full);
		await cacheBbmBlob(user, { ...full.vehicle_info, name: full.vehicle });
	}
	await saveTrips(user, keep);
	// drop cached trips that are no longer active on the server
	const live = new Set(summaries.map((s) => s.name));
	for (const t of await loadTrips(user)) if (!live.has(t.name) && !pendingTrips.has(t.name) && LIVE.includes(t.status)) await db.trips.delete([user, t.name]);
};

// Recent completed trips (summaries come newest first): kept for printing the manifest, unverified cash and payment resubmits.
const DONE_LIMIT = 20;
export const refreshCompleted = async (user, mineOnly) => {
	const summaries = (await listTrips("Selesai", mineOnly ? 1 : 0)).slice(0, DONE_LIMIT);
	const pendingTrips = new Set((await outboxFor(user)).map((i) => i.trip));
	const keep = [];
	for (const s of summaries) {
		if (pendingTrips.has(s.name)) continue;
		const full = await getTrip(s.name);
		keep.push(full);
		await cacheBbmBlob(user, { ...full.vehicle_info, name: full.vehicle });
	}
	await saveTrips(user, keep);
	const recent = new Set(summaries.map((s) => s.name));
	for (const t of await loadTrips(user)) if (t.status === "Selesai" && !recent.has(t.name) && !pendingTrips.has(t.name)) await db.trips.delete([user, t.name]);
};

export const refreshFleet = async (user) => {
	const fleet = await listFleet();
	await saveVehicles(user, fleet.vehicles || []);
	for (const v of fleet.vehicles || []) await cacheBbmBlob(user, v);
	return fleet;
};

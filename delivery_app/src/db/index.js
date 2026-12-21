import Dexie from "dexie";
import { findBbmBlob } from "../engine/offlineQueue";
import { fetchBlob } from "../api/delivery";

// Everything is keyed by `user` so an expired session never drops queued photos, cash notes or BBM barcodes.
export const db = new Dexie("inkasakti-delivery");
db.version(1).stores({
	trips: "[user+name], user",
	vehicles: "[user+name], user",
	bbmBlobs: "[user+vehicle], user",
	outboxQueue: "++id, user, trip, type, ts",
	meta: "&key",
});

export const saveTrips = (user, trips) =>
	db.transaction("rw", db.trips, async () => {
		for (const t of trips) await db.trips.put({ ...t, user });
	});
export const loadTrips = (user) => db.trips.where("user").equals(user).toArray();
export const loadTrip = (user, name) => db.trips.get([user, name]);

export const saveVehicles = (user, vehicles) =>
	db.transaction("rw", db.vehicles, async () => {
		await db.vehicles.where("user").equals(user).delete();
		for (const v of vehicles) await db.vehicles.put({ ...v, user });
	});
export const loadVehicles = (user) => db.vehicles.where("user").equals(user).toArray();

export const getMeta = async (key) => (await db.meta.get(key))?.value;
export const setMeta = (key, value) => db.meta.put({ key, value });

export const outboxFor = (user) => db.outboxQueue.where("user").equals(user).toArray();
export const outboxCount = (user) => db.outboxQueue.where("user").equals(user).count();

export const clearUserData = (user) =>
	db.transaction("rw", [db.trips, db.vehicles, db.bbmBlobs, db.meta], async () => {
		for (const t of [db.trips, db.vehicles, db.bbmBlobs]) await t.where("user").equals(user).delete();
		await db.meta.delete(`boot:${user}`);
	});

// Proactively cache the barcode image whenever a vehicle shows up (trips or fleet load), so the SPBU works offline.
export const cacheBbmBlob = async (user, vehicle) => {
	const url = vehicle?.bbm_barcode_api_url || vehicle?.bbm_barcode;
	const name = vehicle?.name || vehicle?.vehicle;
	if (!url || !name) return;
	const existing = await db.bbmBlobs.get([user, name]);
	if (existing && existing.url === url) return;
	try {
		await db.bbmBlobs.put({ user, vehicle: name, url, blob: await fetchBlob(url), fetchedAt: Date.now() });
	} catch {
		/* offline: keep whatever is cached */
	}
};

export const readBbmBlob = async (user, vehicle) => findBbmBlob(await db.bbmBlobs.where("user").equals(user).toArray(), user, vehicle);

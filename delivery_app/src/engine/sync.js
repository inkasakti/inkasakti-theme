import { db, outboxFor, outboxCount, saveTrips, loadTrip } from "../db";
import { sendAction, getTrip } from "../api/delivery";
import { applyActionToTrip, newClientKey, replayOutbox, sortOutboxActions } from "./offlineQueue";

// Queue an action and show its effect locally right away.
export const enqueue = async (user, type, trip, payload) => {
	const item = { user, type, trip, payload, client_key: newClientKey(), ts: Date.now(), attempts: 0 };
	await db.outboxQueue.add(item);
	const cached = await loadTrip(user, trip);
	if (cached) await saveTrips(user, [applyActionToTrip(cached, item)]);
	return item;
};

// Run the queue. Resolves { halted: null | "auth" | "network", failed, remaining }.
export const flushOutbox = async (user) => {
	const items = sortOutboxActions(await outboxFor(user));
	const touched = new Set(items.map((i) => i.trip));
	const result = await replayOutbox(items, {
		send: sendAction,
		onDone: (item) => db.outboxQueue.delete(item.id),
		onFail: (item, error) =>
			db.outboxQueue.update(item.id, { attempts: (item.attempts || 0) + 1, error: error?.response?.data?.exc_type || `HTTP ${error?.response?.status}` }),
	});
	if (result.halted !== "network") {
		for (const name of touched) {
			try {
				await saveTrips(user, [await getTrip(name)]);
			} catch {
				/* stays on the optimistic copy */
			}
		}
	}
	return { ...result, remaining: await outboxCount(user) };
};

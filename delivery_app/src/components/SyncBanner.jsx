import { useSync } from "../store/syncStore";

export default function SyncBanner() {
	const { online, pending, photos, syncing, lastError, sync } = useSync();
	if (online && !pending && !lastError) return null;
	const parts = [];
	if (!online) parts.push("Offline. Data tersimpan di HP.");
	if (pending) parts.push(`${pending} aksi menunggu sinkron${photos ? ` (${photos} dengan foto)` : ""}.`);
	if (lastError) parts.push(lastError);
	return (
		<div className="sync-banner no-print" role="status">
			<span>{parts.join(" ")}</span>
			{online && pending > 0 && (
				<button type="button" className="btn btn-small" onClick={sync} disabled={syncing}>
					{syncing ? "Menyinkronkan…" : "Sinkronkan sekarang"}
				</button>
			)}
		</div>
	);
}

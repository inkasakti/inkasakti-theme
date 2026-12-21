import { useCallback, useEffect, useMemo, useState } from "react";
import { useParams } from "react-router-dom";
import * as api from "../api/delivery";
import { messageOf } from "../api/client";
import { loadTrip, saveTrips } from "../db";
import { cacheBbmBlob } from "../db";
import { enqueue } from "../engine/sync";
import { cashHeldTotal } from "../engine/offlineQueue";
import { PRE_DEPART, progress, rp, TERMINAL } from "../format";
import { useAuth } from "../store/authStore";
import { useSync } from "../store/syncStore";
import BbmBarcodeModal from "../components/BbmBarcodeModal";
import DeliveryPhotoModal from "../components/DeliveryPhotoModal";
import FieldPaymentModal from "../components/FieldPaymentModal";
import PrintManifest from "../components/PrintManifest";
import StopCard from "../components/StopCard";
import { Chip, Icon, Notice } from "../components/ui";

export default function TripDetailPage() {
	const { name } = useParams();
	const boot = useAuth((s) => s.boot);
	const { online, tick, refresh, sync } = useSync();
	const [trip, setTrip] = useState(null);
	const [modal, setModal] = useState(null); // {kind, stop}
	const [error, setError] = useState("");
	const [busy, setBusy] = useState(false);

	const reload = useCallback(async () => {
		setTrip((await loadTrip(boot.user, name)) ?? null);
	}, [boot.user, name]);

	useEffect(() => {
		reload();
		if (!online) return;
		api
			.getTrip(name)
			.then(async (t) => {
				await saveTrips(boot.user, [t]);
				await cacheBbmBlob(boot.user, { ...t.vehicle_info, name: t.vehicle });
				reload();
			})
			.catch(() => {});
	}, [name, boot.user, online, tick, reload]);

	// Every field action goes through the outbox, then flushes at once when online.
	const act = async (type, payload) => {
		setError("");
		await enqueue(boot.user, type, name, payload);
		await reload();
		await refresh();
		if (navigator.onLine) await sync();
		setModal(null);
	};

	const server = async (fn) => {
		setBusy(true);
		setError("");
		try {
			await fn();
			const t = await api.getTrip(name);
			await saveTrips(boot.user, [t]);
			await reload();
		} catch (e) {
			setError(messageOf(e));
		} finally {
			setBusy(false);
		}
	};

	const pending = useMemo(() => (trip ? !!trip._pending || (trip.stops || []).some((s) => s._pending) : false), [trip]);
	if (!trip) return <p className="muted">Memuat trip…</p>;

	const stops = trip.stops || [];
	const p = progress(trip);
	const pre = PRE_DEPART.includes(trip.status);
	const wajib = boot.settings.wajib_mengetahui;
	const approved = !!trip.mengetahui_user;
	const allCocok = stops.length > 0 && stops.every((s) => s.barang_cocok);
	const departBlock = !online ? "Berangkat butuh internet." : wajib && !approved ? "Menunggu persetujuan Mengetahui." : !allCocok ? "Centang barang cocok di semua nota." : "";
	const allDone = stops.length > 0 && stops.every((s) => TERMINAL.includes(s.status_kirim));
	const vehicle = { name: trip.vehicle, license_plate: trip.plat_nomor, ...trip.vehicle_info };
	const held = cashHeldTotal(trip);

	return (
		<>
			<div className="no-print">
				<div className="stop-head">
					<h1 className="page-title num">{trip.name}</h1>
					<Chip tone="info">{trip.status}</Chip>
				</div>
				<section className="card summary">
					<p>
						<span className="num">{trip.plat_nomor}</span> · Sopir {trip.driver_nama}
						{trip.helper_nama ? ` · Helper ${trip.helper_nama}` : ""}
					</p>
					<p className="muted">Mengetahui: {approved ? `${trip.mengetahui_nama} ✓` : "belum disetujui"}</p>
					<div className="chips">
						<Chip>
							Selesai <span className="num">{p.done}/{p.total}</span>
						</Chip>
						{held > 0 && (
							<Chip tone="info">
								Tunai di sopir <span className="num">{rp(held)}</span>
							</Chip>
						)}
						{pending && <Chip tone="info">Menunggu sinkron</Chip>}
					</div>
					<div className="row">
						<button type="button" className="btn" onClick={() => setModal({ kind: "bbm" })}>
							<Icon name="qr" /> Barcode BBM
						</button>
						<button type="button" className="btn" onClick={() => window.print()}>
							<Icon name="print" /> Cetak lembar ekspedisi
						</button>
						{boot.roles.kepala && pre && !approved && (
							<button type="button" className="btn" disabled={!online || busy} onClick={() => server(() => api.approveTrip(name))}>
								<Icon name="check" /> Setujui (Mengetahui)
							</button>
						)}
					</div>
				</section>

				{error && <Notice tone="danger">{error}</Notice>}

				{stops.map((s, i) => (
					<StopCard
						key={s.name}
						trip={trip}
						stop={s}
						index={i}
						onChecklist={(stop, patch) =>
							act("checklist", { stop_name: stop.name, barang_cocok: stop.barang_cocok ? 1 : 0, barang_dimuat: stop.barang_dimuat ? 1 : 0, ...patch })
						}
						onDeliver={(stop) => setModal({ kind: "deliver", stop })}
						onPay={(stop) => setModal({ kind: "pay", stop })}
					/>
				))}

				{pre && (
					<div className="cta">
						{departBlock && <p className="muted">{departBlock}</p>}
						<button type="button" className="btn btn-primary" disabled={!!departBlock || busy} onClick={() => server(() => api.departTrip(name))}>
							Berangkat
						</button>
					</div>
				)}
				{trip.status === "Dalam Perjalanan" && (
					<div className="cta">
						{!allDone && <p className="muted">Tandai semua nota sebagai terkirim atau gagal kirim dulu.</p>}
						<button type="button" className="btn btn-primary" disabled={!allDone || busy} onClick={() => act("complete_trip", {})}>
							Pulang ke pabrik
						</button>
					</div>
				)}
			</div>

			<PrintManifest trip={trip} />

			{modal?.kind === "deliver" && (
				<DeliveryPhotoModal
					stop={modal.stop}
					wajibFoto={boot.settings.wajib_foto_kirim}
					onClose={() => setModal(null)}
					onSubmit={(body) => act("deliver_stop", { stop_name: modal.stop.name, ...body })}
				/>
			)}
			{modal?.kind === "pay" && (
				<FieldPaymentModal stop={modal.stop} boot={boot} onClose={() => setModal(null)} onSubmit={(body) => act("record_field_payment", { stop_name: modal.stop.name, ...body })} />
			)}
			{modal?.kind === "bbm" && <BbmBarcodeModal vehicles={[vehicle]} initial={vehicle.name} onClose={() => setModal(null)} />}
		</>
	);
}

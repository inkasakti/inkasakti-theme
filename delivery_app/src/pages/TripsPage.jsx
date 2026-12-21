import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { loadTrips } from "../db";
import { refreshTrips } from "../engine/prefetch";
import { cashHeldTotal } from "../engine/offlineQueue";
import { dateLabel, progress, rp } from "../format";
import { useAuth } from "../store/authStore";
import { useSync } from "../store/syncStore";
import { Chip, Icon, Notice } from "../components/ui";

const TONE = { Draft: "neutral", "Siap Berangkat": "info", "Dalam Perjalanan": "success" };

export default function TripsPage() {
	const boot = useAuth((s) => s.boot);
	const { online, tick } = useSync();
	const [trips, setTrips] = useState(null);
	const [error, setError] = useState("");

	const load = useCallback(async () => {
		setTrips((await loadTrips(boot.user)).filter((t) => ["Draft", "Siap Berangkat", "Dalam Perjalanan"].includes(t.status)));
	}, [boot.user]);

	useEffect(() => {
		load();
		if (!online) return;
		refreshTrips(boot.user, !boot.roles.kepala)
			.then(load)
			.catch(() => setError("Daftar trip belum bisa dimuat dari server."));
	}, [boot, online, tick, load]);

	return (
		<>
			<h1 className="page-title">Trip aktif</h1>
			{error && <Notice tone="danger">{error}</Notice>}
			{trips && trips.length === 0 && (
				<div className="card empty">
					<Icon name="truck" size={32} />
					<p>Belum ada trip aktif.</p>
					{boot.roles.kepala && <Link to="/antrean">Buat ekspedisi dari antrean</Link>}
				</div>
			)}
			{(trips || []).map((t) => {
				const p = progress(t);
				const held = cashHeldTotal(t);
				return (
					<Link key={t.name} to={`/trip/${t.name}`} className="card trip-card">
						<div className="stop-head">
							<h2 className="num">{t.name}</h2>
							<Chip tone={TONE[t.status]}>{t.status}</Chip>
						</div>
						<p>
							<span className="num">{t.plat_nomor}</span> · Sopir {t.driver_nama}
							{t.helper_nama ? ` · Helper ${t.helper_nama}` : ""}
						</p>
						<p className="muted">
							{dateLabel(t.tanggal)} · Mengetahui: {t.mengetahui_nama || "belum"}
						</p>
						<div className="chips">
							<Chip>
								Selesai <span className="num">{p.done}/{p.total}</span>
							</Chip>
							{held > 0 && <Chip tone="info">Tunai di sopir <span className="num">{rp(held)}</span></Chip>}
						</div>
					</Link>
				);
			})}
		</>
	);
}

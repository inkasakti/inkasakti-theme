import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { loadTrips } from "../db";
import { refreshCompleted, refreshTrips } from "../engine/prefetch";
import { cashHeldTotal } from "../engine/offlineQueue";
import { dateLabel, progress, rp } from "../format";
import { useAuth } from "../store/authStore";
import { useSync } from "../store/syncStore";
import { Chip, Icon, Notice } from "../components/ui";

const TONE = { Draft: "neutral", "Siap Berangkat": "info", "Dalam Perjalanan": "success" };
const VIEWS = [["active", "Aktif"], ["done", "Selesai"]];
const ACTIVE = ["Draft", "Siap Berangkat", "Dalam Perjalanan"];

export default function TripsPage() {
	const boot = useAuth((s) => s.boot);
	const { online, tick } = useSync();
	const [trips, setTrips] = useState(null);
	const [error, setError] = useState("");
	const [view, setView] = useState("active");
	const done = view === "done";

	const load = useCallback(async () => {
		const all = await loadTrips(boot.user);
		setTrips(done ? all.filter((t) => t.status === "Selesai").sort((a, b) => `${b.tanggal}${b.name}`.localeCompare(`${a.tanggal}${a.name}`)) : all.filter((t) => ACTIVE.includes(t.status)));
	}, [boot.user, done]);

	useEffect(() => {
		load();
		if (!online) return;
		(done ? refreshCompleted : refreshTrips)(boot.user, !boot.roles.kepala)
			.then(load)
			.catch(() => setError("Daftar trip belum bisa dimuat dari server."));
	}, [boot, online, tick, load, done]);

	return (
		<>
			<h1 className="page-title">{done ? "Trip selesai" : "Trip aktif"}</h1>
			<div className="segmented" role="tablist" aria-label="Daftar trip">
				{VIEWS.map(([key, label]) => (
					<button key={key} type="button" role="tab" aria-selected={view === key} className={view === key ? "on" : ""} onClick={() => { setError(""); setTrips(null); setView(key); }}>
						{label}
					</button>
				))}
			</div>
			{error && <Notice tone="danger">{error}</Notice>}
			{trips && trips.length === 0 && (
				<div className="card empty">
					<Icon name="truck" size={32} />
					<p>{done ? "Belum ada trip selesai." : "Belum ada trip aktif."}</p>
					{!done && boot.roles.kepala && <Link to="/antrean">Buat ekspedisi dari antrean</Link>}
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

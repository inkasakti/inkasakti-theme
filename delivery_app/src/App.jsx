import { useEffect, useState } from "react";
import { BrowserRouter, Navigate, Outlet, Route, Routes } from "react-router-dom";
import { Workbox } from "workbox-window";
import BbmBarcodeModal from "./components/BbmBarcodeModal";
import BottomNav from "./components/BottomNav";
import SyncBanner from "./components/SyncBanner";
import { Icon } from "./components/ui";
import { loadTrips, loadVehicles } from "./db";
import AccountPage from "./pages/AccountPage";
import FleetPage from "./pages/FleetPage";
import LoginPage from "./pages/LoginPage";
import QueuePage from "./pages/QueuePage";
import TripDetailPage from "./pages/TripDetailPage";
import TripsPage from "./pages/TripsPage";
import { useAuth } from "./store/authStore";
import { useSync, watchConnectivity } from "./store/syncStore";

const SW_URL = "/api/method/inkasakti_theme.delivery.pwa.service_worker";

function UpdateBanner() {
	const [wb, setWb] = useState(null);
	useEffect(() => {
		if (!("serviceWorker" in navigator) || import.meta.env.DEV) return;
		const w = new Workbox(SW_URL, { scope: "/delivery/" });
		w.addEventListener("waiting", () => setWb(w));
		w.addEventListener("controlling", () => window.location.reload());
		w.register();
	}, []);
	if (!wb) return null;
	return (
		<div className="sync-banner no-print" role="status">
			<span>Pembaruan aplikasi tersedia.</span>
			<button type="button" className="btn btn-small" onClick={() => wb.messageSkipWaiting()}>
				Muat ulang
			</button>
		</div>
	);
}

function Shell() {
	const boot = useAuth((s) => s.boot);
	const online = useSync((s) => s.online);
	const [bbm, setBbm] = useState(null);

	const openBbm = async () => {
		const byName = new Map((await loadVehicles(boot.user)).map((v) => [v.name, v]));
		for (const t of await loadTrips(boot.user)) if (t.vehicle) byName.set(t.vehicle, { ...byName.get(t.vehicle), name: t.vehicle, license_plate: t.plat_nomor, ...t.vehicle_info });
		setBbm([...byName.values()]);
	};

	return (
		<div className="shell">
			<header className="app-header no-print">
				<strong>Inkasakti Delivery</strong>
				<span className={`status-pill ${online ? "on" : ""}`}>
					{!online && <Icon name="wifiOff" size={14} />} {online ? "Online" : "Offline"}
				</span>
				<button type="button" className="btn btn-dark" onClick={openBbm}>
					<Icon name="qr" size={18} /> BBM
				</button>
			</header>
			<SyncBanner />
			<UpdateBanner />
			<main className="content">
				<Outlet />
			</main>
			<BottomNav isKepala={boot.roles.kepala} />
			{bbm && <BbmBarcodeModal vehicles={bbm} onClose={() => setBbm(null)} />}
		</div>
	);
}

export default function App() {
	const { status, boot, init } = useAuth();
	const { refresh, sync } = useSync();

	useEffect(() => {
		init();
		return watchConnectivity();
	}, [init]);
	useEffect(() => {
		if (status !== "authed") return;
		refresh().then(sync);
	}, [status, refresh, sync]);

	if (status === "loading") return <p className="boot muted">Memuat…</p>;
	if (status !== "authed") return <LoginPage />;

	return (
		<BrowserRouter basename="/delivery">
			<Routes>
				<Route element={<Shell />}>
					<Route index element={<TripsPage />} />
					<Route path="trip/:name" element={<TripDetailPage />} />
					<Route path="antrean" element={boot.roles.kepala ? <QueuePage /> : <Navigate to="/" replace />} />
					<Route path="armada" element={<FleetPage />} />
					<Route path="akun" element={<AccountPage />} />
					<Route path="*" element={<Navigate to="/" replace />} />
				</Route>
			</Routes>
		</BrowserRouter>
	);
}

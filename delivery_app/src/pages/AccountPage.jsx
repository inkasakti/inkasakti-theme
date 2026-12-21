import { useState } from "react";
import { canLogout } from "../engine/offlineQueue";
import { useAuth } from "../store/authStore";
import { useSync } from "../store/syncStore";
import { Notice } from "../components/ui";

export default function AccountPage() {
	const { boot, logout } = useAuth();
	const { pending, photos, online, sync, syncing } = useSync();
	const [dark, setDark] = useState(document.documentElement.getAttribute("data-theme") === "dark");
	const [error, setError] = useState("");
	const roles = Object.entries({ "Kepala pengiriman": boot.roles.kepala, "Tim pengiriman": boot.roles.tim, Verifikator: boot.roles.verifikator }).filter(([, on]) => on);

	const toggleTheme = () => {
		const next = dark ? "light" : "dark";
		localStorage.setItem("delivery-theme", next);
		document.documentElement.setAttribute("data-theme", next);
		setDark(!dark);
	};
	const out = async () => {
		setError("");
		try {
			await logout();
		} catch (e) {
			setError(e.message);
		}
	};

	return (
		<>
			<h1 className="page-title">Akun</h1>
			<section className="card">
				<h2>{boot.full_name}</h2>
				<p className="muted">{boot.user}</p>
				<p className="muted">{boot.company}</p>
				<p>Peran aktif: {roles.length ? roles.map(([r]) => r).join(", ") : "tidak ada"}</p>
			</section>
			<section className="card row-between">
				<span>Mode gelap</span>
				<button type="button" role="switch" aria-checked={dark} className={`switch ${dark ? "on" : ""}`} onClick={toggleTheme} aria-label="Mode gelap">
					<span />
				</button>
			</section>
			<section className="card">
				<h2>Antrean offline</h2>
				<p className="num">
					{pending ? `${pending} aksi menunggu sinkron${photos ? `, ${photos} dengan foto` : ""}.` : "Kosong. Semua data sudah tersinkron."}
				</p>
				{pending > 0 && (
					<button type="button" className="btn" onClick={sync} disabled={!online || syncing}>
						Sinkronkan sekarang
					</button>
				)}
			</section>
			{error && <Notice tone="danger">{error}</Notice>}
			<button type="button" className="btn btn-danger" onClick={out} disabled={!canLogout(pending)}>
				Keluar
			</button>
			{!canLogout(pending) && <p className="muted">Keluar terkunci sampai antrean offline kosong.</p>}
		</>
	);
}

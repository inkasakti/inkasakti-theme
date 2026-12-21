import { useEffect, useState } from "react";
import { cacheBbmBlob, readBbmBlob } from "../db";
import { useAuth } from "../store/authStore";
import { Modal, Notice } from "./ui";

// Full screen on a forced white card (stays white in dark mode) so the SPBU scanner reads it.
export default function BbmBarcodeModal({ vehicles, initial, onClose }) {
	const user = useAuth((s) => s.boot.user);
	const [name, setName] = useState(initial || vehicles[0]?.name);
	const [src, setSrc] = useState("");
	const [state, setState] = useState("loading");
	const v = vehicles.find((x) => x.name === name);

	useEffect(() => {
		let url = "";
		let alive = true;
		(async () => {
			if (!v) return setState("none");
			let row = await readBbmBlob(user, v.name);
			if (!row && navigator.onLine) {
				await cacheBbmBlob(user, v);
				row = await readBbmBlob(user, v.name);
			}
			if (!alive) return;
			if (row) {
				url = URL.createObjectURL(row.blob);
				setSrc(url);
				setState("ok");
			} else setState(v.bbm_barcode || v.bbm_barcode_api_url ? "offline" : "none");
		})();
		return () => {
			alive = false;
			if (url) URL.revokeObjectURL(url);
		};
	}, [user, v]);

	return (
		<Modal title="Barcode BBM" onClose={onClose} full className="bbm">
			{vehicles.length > 1 && (
				<select className="bbm-select" value={name} onChange={(e) => setName(e.target.value)} aria-label="Pilih kendaraan">
					{vehicles.map((x) => (
						<option key={x.name} value={x.name}>
							{x.license_plate}
						</option>
					))}
				</select>
			)}
			<div className="bbm-card">
				<p className="bbm-plate num">{v?.license_plate || "-"}</p>
				<p className="bbm-meta">{[v?.make, v?.model, v?.fuel_type].filter(Boolean).join(" · ")}</p>
				{state === "ok" && <img className="bbm-img" src={src} alt={`Barcode BBM ${v.license_plate}`} />}
				{state === "loading" && <p className="bbm-meta">Memuat gambar…</p>}
				{state === "offline" && <Notice tone="danger">Gambar belum tersimpan di HP. Buka sekali saat ada sinyal.</Notice>}
				{state === "none" && <Notice tone="info">Kendaraan ini belum punya barcode BBM.</Notice>}
				{v?.bbm_catatan && <p className="bbm-meta">{v.bbm_catatan}</p>}
			</div>
		</Modal>
	);
}

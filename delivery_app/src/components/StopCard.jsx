import { canPay, PRE_DEPART, rp } from "../format";
import { Chip, Icon } from "./ui";

const SEND_TONE = { Terkirim: "success", "Gagal Kirim": "danger", Diantar: "info" };
const PAY_TONE = { Terverifikasi: "success", Ditolak: "danger", "Perlu Tinjau": "danger", "Menunggu Verifikasi": "info", "Tunai di Sopir": "info" };

export default function StopCard({ trip, stop, index, onChecklist, onDeliver, onPay }) {
	const pre = PRE_DEPART.includes(trip.status);
	const enRoute = trip.status === "Dalam Perjalanan";
	const lunas = Number(stop.sisa_tagihan) <= 0;
	const sendDone = ["Terkirim", "Gagal Kirim"].includes(stop.status_kirim);
	return (
		<article className="card stop">
			<header className="stop-head">
				<div>
					<h3>
						{index + 1}. {stop.customer_name}
					</h3>
					<p className="muted num">{stop.reference_name}</p>
				</div>
				<Chip tone={lunas ? "success" : "neutral"}>{lunas ? "Lunas" : `Sisa ${rp(stop.sisa_tagihan)}`}</Chip>
			</header>
			<p className="stop-addr">
				<Icon name="map" size={16} /> {stop.alamat || "Alamat belum diisi"}
			</p>
			{stop.ringkasan_barang && <p className="muted">{stop.ringkasan_barang}</p>}
			<div className="chips">
				<Chip tone={SEND_TONE[stop.status_kirim] || "neutral"}>{stop.status_kirim || "Menunggu"}</Chip>
				{stop.status_verifikasi_bayar && !["Tidak Perlu", ""].includes(stop.status_verifikasi_bayar) && (
					<Chip tone={PAY_TONE[stop.status_verifikasi_bayar] || "neutral"}>{stop.status_verifikasi_bayar}</Chip>
				)}
				{stop._pending && <Chip tone="info">Menunggu sinkron</Chip>}
			</div>
			{stop.catatan_verifikasi && <p className="muted">{stop.catatan_verifikasi}</p>}

			{pre && (
				<div className="checks">
					<label className="check">
						<input type="checkbox" checked={!!stop.barang_cocok} onChange={(e) => onChecklist(stop, { barang_cocok: e.target.checked ? 1 : 0 })} />
						<span>Barang cocok dengan nota</span>
					</label>
					<label className="check">
						<input type="checkbox" checked={!!stop.barang_dimuat} onChange={(e) => onChecklist(stop, { barang_dimuat: e.target.checked ? 1 : 0 })} />
						<span>Sudah diangkat dan diikat</span>
					</label>
				</div>
			)}

			<div className="row stop-actions">
				{stop.wa_url && (
					<a className="btn" href={stop.wa_url} target="_blank" rel="noreferrer">
						<Icon name="chat" /> Chat WA
					</a>
				)}
				{stop.tel_url && (
					<a className="btn" href={stop.tel_url}>
						<Icon name="phone" /> Telepon
					</a>
				)}
				{enRoute && !sendDone && (
					<button type="button" className="btn" onClick={() => onDeliver(stop)}>
						<Icon name="camera" /> Foto &amp; konfirmasi kirim
					</button>
				)}
				{canPay(trip, stop) && (
					<button type="button" className="btn" onClick={() => onPay(stop)}>
						Catat pelunasan
					</button>
				)}
			</div>
		</article>
	);
}

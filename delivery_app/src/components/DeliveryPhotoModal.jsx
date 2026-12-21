import { useState } from "react";
import { Field, Modal, Notice } from "./ui";
import PhotoPicker from "./PhotoPicker";

export default function DeliveryPhotoModal({ stop, wajibFoto, onSubmit, onClose }) {
	const [status, setStatus] = useState("Terkirim");
	const [penerima, setPenerima] = useState(stop.nama_penerima || "");
	const [catatan, setCatatan] = useState("");
	const [foto, setFoto] = useState("");
	const [error, setError] = useState("");
	const [busy, setBusy] = useState(false);

	const submit = async () => {
		if (status === "Terkirim" && !penerima.trim()) return setError("Isi nama penerima.");
		if (status === "Terkirim" && wajibFoto && !foto) return setError("Foto pengiriman wajib.");
		if (status === "Gagal Kirim" && !catatan.trim()) return setError("Isi alasan gagal kirim.");
		setBusy(true);
		await onSubmit({ status_kirim: status, nama_penerima: penerima.trim(), catatan_kirim: catatan.trim(), foto_data_url: foto || null });
	};

	return (
		<Modal
			title="Foto & konfirmasi kirim"
			onClose={onClose}
			footer={
				<button type="button" className="btn btn-primary" onClick={submit} disabled={busy}>
					{status === "Terkirim" ? "Simpan terkirim" : "Simpan gagal kirim"}
				</button>
			}
		>
			<p className="muted">
				{stop.customer_name} · {stop.reference_name}
			</p>
			<div className="segmented" role="radiogroup" aria-label="Hasil pengiriman">
				{["Terkirim", "Gagal Kirim"].map((s) => (
					<button key={s} type="button" role="radio" aria-checked={status === s} className={status === s ? "on" : ""} onClick={() => setStatus(s)}>
						{s}
					</button>
				))}
			</div>
			{status === "Terkirim" && (
				<Field label="Nama penerima">
					<input value={penerima} onChange={(e) => setPenerima(e.target.value)} autoComplete="off" />
				</Field>
			)}
			<Field label={status === "Terkirim" ? "Catatan (opsional)" : "Alasan gagal kirim"}>
				<textarea rows={2} value={catatan} onChange={(e) => setCatatan(e.target.value)} />
			</Field>
			<Field label={status === "Terkirim" && wajibFoto ? "Foto pengiriman (wajib)" : "Foto pengiriman"}>
				<PhotoPicker value={foto} onChange={setFoto} />
			</Field>
			{error && <Notice tone="danger">{error}</Notice>}
		</Modal>
	);
}

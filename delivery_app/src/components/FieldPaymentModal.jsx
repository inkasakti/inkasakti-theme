import { useMemo, useState } from "react";
import { computeFieldPaymentPreview } from "../engine/offlineQueue";
import { digits, grouped, rp } from "../format";
import { Field, Modal, Notice } from "./ui";
import PhotoPicker from "./PhotoPicker";

const METODE = ["Cash", "Transfer", "Tidak Ada"];
const LABEL = { Cash: "Tunai", Transfer: "Transfer / QRIS", "Tidak Ada": "Belum bayar" };

export default function FieldPaymentModal({ stop, boot, onSubmit, onClose }) {
	const sisa = Number(stop.sisa_tagihan) || 0;
	const [metode, setMetode] = useState("Cash");
	const modes = useMemo(() => {
		const all = boot.modes_of_payment || [];
		return metode === "Cash" ? all.filter((m) => m.type === "Cash") : all.filter((m) => m.type !== "Cash");
	}, [boot, metode]);
	const [mode, setMode] = useState("");
	const [nominal, setNominal] = useState(String(sisa));
	const [catatan, setCatatan] = useState("");
	const [foto, setFoto] = useState("");
	const [error, setError] = useState("");
	const [busy, setBusy] = useState(false);

	const effectiveMode = mode && modes.some((m) => m.name === mode) ? mode : modes[0]?.name || "";
	const pokok = metode === "Tidak Ada" ? 0 : Number(digits(nominal));
	const preview = computeFieldPaymentPreview(stop.total_nota, pokok, effectiveMode, boot.payment_rules);
	const needFoto = metode === "Transfer" || (metode !== "Tidak Ada" && preview.wajibFoto);

	const submit = async () => {
		if (metode !== "Tidak Ada") {
			if (pokok <= 0) return setError("Isi nominal pokok.");
			if (pokok > sisa) return setError(`Nominal melebihi sisa tagihan ${rp(sisa)}.`);
			if (metode === "Transfer" && !effectiveMode) return setError("Pilih metode transfer.");
			if (needFoto && !foto) return setError("Foto bukti bayar wajib.");
		} else if (!catatan.trim()) return setError("Isi catatan penagihan.");
		setBusy(true);
		await onSubmit({
			metode,
			nominal: pokok,
			biaya_metode: preview.fee,
			mode_of_payment: metode === "Tidak Ada" ? null : effectiveMode || null,
			foto_data_url: foto || null,
			catatan: catatan.trim(),
		});
	};

	return (
		<Modal
			title="Catat pelunasan"
			onClose={onClose}
			footer={
				<button type="button" className="btn btn-primary" onClick={submit} disabled={busy}>
					Simpan pelunasan
				</button>
			}
		>
			<p className="muted">
				{stop.customer_name} · {stop.reference_name} · sisa <span className="num">{rp(sisa)}</span>
			</p>
			<div className="segmented" role="radiogroup" aria-label="Cara bayar">
				{METODE.map((m) => (
					<button key={m} type="button" role="radio" aria-checked={metode === m} className={metode === m ? "on" : ""} onClick={() => setMetode(m)}>
						{LABEL[m]}
					</button>
				))}
			</div>
			{metode !== "Tidak Ada" && (
				<>
					{metode === "Transfer" && (
						<Field label="Metode transfer">
							<select value={effectiveMode} onChange={(e) => setMode(e.target.value)}>
								{modes.map((m) => (
									<option key={m.name} value={m.name}>
										{m.name}
									</option>
								))}
							</select>
						</Field>
					)}
					<Field label="Nominal pokok (Rp)">
						<input className="num" inputMode="numeric" value={grouped(nominal)} onChange={(e) => setNominal(digits(e.target.value))} />
					</Field>
					<dl className="breakdown num">
						<div>
							<dt>Pokok</dt>
							<dd>{rp(preview.principal)}</dd>
						</div>
						<div>
							<dt>Biaya metode</dt>
							<dd>{rp(preview.fee)}</dd>
						</div>
						<div className="total">
							<dt>Total dibayar pelanggan</dt>
							<dd>{rp(preview.totalCustomerPays)}</dd>
						</div>
					</dl>
					{metode === "Transfer" && (
						<Field label="Foto bukti transfer (wajib)">
							<PhotoPicker value={foto} onChange={setFoto} cameraLabel="Foto bukti" gallery />
						</Field>
					)}
					{metode === "Cash" && needFoto && (
						<Field label="Foto bukti (wajib)">
							<PhotoPicker value={foto} onChange={setFoto} cameraLabel="Foto bukti" gallery />
						</Field>
					)}
				</>
			)}
			<Field label={metode === "Tidak Ada" ? "Catatan penagihan" : "Catatan (opsional)"}>
				<textarea rows={2} value={catatan} onChange={(e) => setCatatan(e.target.value)} />
			</Field>
			{error && <Notice tone="danger">{error}</Notice>}
		</Modal>
	);
}

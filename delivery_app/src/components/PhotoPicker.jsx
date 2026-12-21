import { useRef, useState } from "react";
import { compressImage } from "../engine/imageCompress";
import { Icon } from "./ui";

// Camera or gallery (transfer proofs often arrive through WhatsApp). Result is a compressed JPEG data URL.
export default function PhotoPicker({ value, onChange, cameraLabel = "Ambil foto", gallery = false }) {
	const cam = useRef(null);
	const gal = useRef(null);
	const [busy, setBusy] = useState(false);
	const pick = async (e) => {
		const file = e.target.files?.[0];
		e.target.value = "";
		if (!file) return;
		setBusy(true);
		try {
			onChange(await compressImage(file));
		} finally {
			setBusy(false);
		}
	};
	return (
		<div className="photo-picker">
			{value && <img src={value} alt="Foto terpilih" className="photo-preview" />}
			<div className="row">
				<button type="button" className="btn" onClick={() => cam.current.click()} disabled={busy}>
					<Icon name="camera" /> {busy ? "Memproses…" : value ? "Ulangi foto" : cameraLabel}
				</button>
				{gallery && (
					<button type="button" className="btn" onClick={() => gal.current.click()} disabled={busy}>
						Pilih dari galeri
					</button>
				)}
			</div>
			<input ref={cam} type="file" accept="image/*" capture="environment" hidden onChange={pick} />
			<input ref={gal} type="file" accept="image/*" hidden onChange={pick} />
		</div>
	);
}

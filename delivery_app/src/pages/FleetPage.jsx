import { useCallback, useEffect, useState } from "react";
import * as api from "../api/delivery";
import { messageOf } from "../api/client";
import { loadVehicles } from "../db";
import { refreshFleet } from "../engine/prefetch";
import { useAuth } from "../store/authStore";
import { useSync } from "../store/syncStore";
import BbmBarcodeModal from "../components/BbmBarcodeModal";
import PhotoPicker from "../components/PhotoPicker";
import { Field, Icon, Modal, Notice } from "../components/ui";

const FUEL = ["Petrol", "Diesel", "Natural Gas", "Electric"];

function VehicleForm({ initial, onSaved, onClose }) {
	const [f, setF] = useState({ license_plate: "", make: "", model: "", fuel_type: "Diesel", bbm_catatan: "", ...initial });
	const [foto, setFoto] = useState("");
	const [error, setError] = useState("");
	const [busy, setBusy] = useState(false);
	const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
	const save = async () => {
		if (!f.license_plate.trim() || !f.make.trim() || !f.model.trim()) return setError("Isi plat nomor, merk, dan model.");
		setBusy(true);
		try {
			await api.saveVehicle({ name: initial?.name, license_plate: f.license_plate.trim(), make: f.make.trim(), model: f.model.trim(), fuel_type: f.fuel_type, bbm_catatan: f.bbm_catatan, ...(foto ? { bbm_barcode_data_url: foto } : {}) });
			onSaved();
		} catch (e) {
			setError(messageOf(e));
			setBusy(false);
		}
	};
	return (
		<Modal title={initial ? "Ubah kendaraan" : "Tambah kendaraan"} onClose={onClose} footer={<button type="button" className="btn btn-primary" onClick={save} disabled={busy}>Simpan kendaraan</button>}>
			<Field label="Plat nomor"><input className="num" value={f.license_plate} onChange={set("license_plate")} /></Field>
			<Field label="Merk"><input value={f.make} onChange={set("make")} /></Field>
			<Field label="Model"><input value={f.model} onChange={set("model")} /></Field>
			<Field label="Jenis BBM">
				<select value={f.fuel_type} onChange={set("fuel_type")}>
					{FUEL.map((x) => <option key={x}>{x}</option>)}
				</select>
			</Field>
			<Field label="Catatan BBM (opsional)"><input value={f.bbm_catatan || ""} onChange={set("bbm_catatan")} /></Field>
			<Field label="Gambar barcode BBM"><PhotoPicker value={foto} onChange={setFoto} cameraLabel="Foto barcode" gallery /></Field>
			{error && <Notice tone="danger">{error}</Notice>}
		</Modal>
	);
}

function DriverForm({ employees, onSaved, onClose }) {
	const [employee, setEmployee] = useState("");
	const [full_name, setName] = useState("");
	const [cell_number, setCell] = useState("");
	const [error, setError] = useState("");
	const save = async () => {
		if (!employee && !full_name.trim()) return setError("Pilih karyawan atau isi nama.");
		try {
			await api.saveDriver(employee ? { employee } : { full_name: full_name.trim(), cell_number });
			onSaved();
		} catch (e) {
			setError(messageOf(e));
		}
	};
	return (
		<Modal title="Tambah sopir" onClose={onClose} footer={<button type="button" className="btn btn-primary" onClick={save}>Simpan sopir</button>}>
			<Field label="Dari karyawan aktif">
				<select value={employee} onChange={(e) => setEmployee(e.target.value)}>
					<option value="">Input manual</option>
					{employees.map((x) => <option key={x.name} value={x.name}>{x.employee_name}{x.department ? ` · ${x.department}` : ""}</option>)}
				</select>
			</Field>
			{!employee && (
				<>
					<Field label="Nama sopir"><input value={full_name} onChange={(e) => setName(e.target.value)} /></Field>
					<Field label="Nomor HP"><input className="num" inputMode="tel" value={cell_number} onChange={(e) => setCell(e.target.value)} /></Field>
				</>
			)}
			{error && <Notice tone="danger">{error}</Notice>}
		</Modal>
	);
}

export default function FleetPage() {
	const boot = useAuth((s) => s.boot);
	const { online, tick } = useSync();
	const [fleet, setFleet] = useState({ vehicles: [], drivers: [], employees: [] });
	const [modal, setModal] = useState(null);
	const [error, setError] = useState("");

	const load = useCallback(async () => {
		const cached = await loadVehicles(boot.user);
		setFleet((f) => ({ ...f, vehicles: cached }));
		if (!navigator.onLine) return;
		try {
			setFleet(await refreshFleet(boot.user));
		} catch (e) {
			setError(messageOf(e));
		}
	}, [boot.user]);
	useEffect(() => {
		load();
	}, [load, online, tick]);

	const done = () => {
		setModal(null);
		load();
	};
	const kepala = boot.roles.kepala;

	return (
		<>
			<div className="stop-head">
				<h1 className="page-title">Armada dan BBM</h1>
				{kepala && online && (
					<button type="button" className="btn btn-small" onClick={() => setModal({ kind: "vehicle" })}>
						<Icon name="plus" size={16} /> Kendaraan
					</button>
				)}
			</div>
			{error && <Notice tone="danger">{error}</Notice>}
			{fleet.vehicles.length === 0 && <p className="muted">Belum ada kendaraan.</p>}
			{fleet.vehicles.map((v) => (
				<article key={v.name} className="card">
					<div className="stop-head">
						<div>
							<h2 className="num">{v.license_plate}</h2>
							<p className="muted">{[v.make, v.model, v.fuel_type].filter(Boolean).join(" · ")}</p>
						</div>
					</div>
					<div className="row">
						<button type="button" className="btn" onClick={() => setModal({ kind: "bbm", name: v.name })}>
							<Icon name="qr" /> Barcode BBM
						</button>
						{kepala && online && (
							<button type="button" className="btn" onClick={() => setModal({ kind: "vehicle", initial: v })}>
								Ubah
							</button>
						)}
					</div>
				</article>
			))}

			{kepala && (
				<>
					<div className="stop-head">
						<h2 className="section-title">Sopir</h2>
						{online && (
							<button type="button" className="btn btn-small" onClick={() => setModal({ kind: "driver" })}>
								<Icon name="plus" size={16} /> Sopir
							</button>
						)}
					</div>
					{fleet.drivers.map((d) => (
						<article key={d.name} className="card row-between">
							<span>{d.full_name}</span>
							<span className="muted num">{d.cell_number}</span>
						</article>
					))}
				</>
			)}

			{modal?.kind === "bbm" && <BbmBarcodeModal vehicles={fleet.vehicles} initial={modal.name} onClose={() => setModal(null)} />}
			{modal?.kind === "vehicle" && <VehicleForm initial={modal.initial} onSaved={done} onClose={() => setModal(null)} />}
			{modal?.kind === "driver" && <DriverForm employees={fleet.employees} onSaved={done} onClose={() => setModal(null)} />}
		</>
	);
}

import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import * as api from "../api/delivery";
import { messageOf } from "../api/client";
import { refreshFleet } from "../engine/prefetch";
import { rp, today } from "../format";
import { useAuth } from "../store/authStore";
import { useSync } from "../store/syncStore";
import { Field, Notice } from "../components/ui";

const keyOf = (n) => `${n.reference_doctype}:${n.name}`;
const tag = (list, doctype) => (list || []).map((n) => ({ ...n, reference_doctype: n.reference_doctype || n.doctype || doctype }));
const addrText = (a) => (typeof a === "string" ? a : a?.alamat || a?.address || a?.name || "");

export default function QueuePage() {
	const user = useAuth((s) => s.boot.user);
	const online = useSync((s) => s.online);
	const nav = useNavigate();
	const [tab, setTab] = useState("ready");
	const [search, setSearch] = useState("");
	const [queue, setQueue] = useState({ invoices: [], custom: [], unready: [] });
	const [fleet, setFleet] = useState({ vehicles: [], drivers: [], employees: [] });
	const [picked, setPicked] = useState({}); // key -> {n, alamat, no_hp}
	const [form, setForm] = useState({ tanggal: today(), driver: "", helper: "", vehicle: "", catatan: "" });
	const [error, setError] = useState("");
	const [busy, setBusy] = useState(false);

	const load = async () => {
		try {
			const q = await api.listQueue(search, 1);
			setQueue({ invoices: tag(q.ready_invoices, "Sales Invoice"), custom: tag(q.ready_custom, "Sales Order"), unready: tag(q.unready_custom, "Sales Order") });
		} catch (e) {
			setError(messageOf(e));
		}
	};
	useEffect(() => {
		if (!online) return;
		load();
		// eslint-disable-next-line react-hooks/exhaustive-deps
	}, [online, search]);
	useEffect(() => {
		if (online) refreshFleet(user).then(setFleet).catch(() => {});
	}, [online, user]);

	const list = tab === "ready" ? queue.invoices : queue.custom;
	const selected = Object.values(picked);
	const toggle = (n) =>
		setPicked((cur) => {
			const k = keyOf(n);
			if (cur[k]) {
				const { [k]: _gone, ...rest } = cur;
				return rest;
			}
			const first = n.addresses?.[0];
			return { ...cur, [k]: { n, alamat: n.alamat || addrText(first) || "", no_hp: n.no_hp || n.mobile_no || "" } };
		});
	const edit = (n, patch) => setPicked((cur) => ({ ...cur, [keyOf(n)]: { ...cur[keyOf(n)], ...patch } }));

	const ready = async (n, value) => {
		try {
			await api.setCustomReady(n.name, value);
			await load();
		} catch (e) {
			setError(messageOf(e));
		}
	};

	const missing = useMemo(
		() => (!form.helper ? "Pilih helper." : !form.driver ? "Pilih sopir." : !form.vehicle ? "Pilih kendaraan." : !selected.length ? "Pilih minimal satu nota." : selected.some((s) => !s.alamat.trim()) ? "Lengkapi alamat semua nota." : ""),
		[form, selected],
	);

	const create = async () => {
		setBusy(true);
		setError("");
		try {
			const res = await api.createTrip({
				...form,
				helper: form.helper || null,
				stops: selected.map((s, i) => ({ reference_doctype: s.n.reference_doctype, reference_name: s.n.name, urutan: i + 1, no_hp: s.no_hp, alamat: s.alamat })),
			});
			nav(`/trip/${res.name || res.trip || res}`);
		} catch (e) {
			setError(messageOf(e));
			setBusy(false);
		}
	};

	if (!online) return <Notice tone="info">Antrean hanya bisa dibuka saat online.</Notice>;

	return (
		<>
			<h1 className="page-title">Antrean nota</h1>
			<div className="segmented" role="tablist">
				{[["ready", "Ready stock"], ["custom", "Custom"]].map(([k, label]) => (
					<button key={k} type="button" role="tab" aria-selected={tab === k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}>
						{label}
					</button>
				))}
			</div>
			<input className="search" type="search" placeholder="Cari nota atau pelanggan" value={search} onChange={(e) => setSearch(e.target.value)} aria-label="Cari nota" />
			{error && <Notice tone="danger">{error}</Notice>}

			{list.length === 0 && <p className="muted">Tidak ada nota siap kirim.</p>}
			{list.map((n) => {
				const sel = picked[keyOf(n)];
				return (
					<article key={keyOf(n)} className={`card queue-item ${sel ? "selected" : ""}`}>
						<label className="check">
							<input type="checkbox" checked={!!sel} onChange={() => toggle(n)} />
							<span>
								<strong>{n.customer_name || n.customer}</strong> · <span className="num">{n.name}</span>
							</span>
						</label>
						{tab === "custom" && (
							<button type="button" className="btn btn-small" onClick={() => ready(n, 0)}>
								Cabut siap kirim
							</button>
						)}
						<p className="muted num">
							Total {rp(n.grand_total ?? n.total_nota)} · Sisa {rp(n.sisa ?? n.sisa_tagihan ?? n.outstanding_amount)}
						</p>
						{sel && (
							<div className="queue-edit">
								{n.addresses?.length > 1 && (
									<Field label="Pilih alamat">
										<select value={sel.alamat} onChange={(e) => edit(n, { alamat: e.target.value })}>
											{n.addresses.map((a) => (
												<option key={addrText(a)} value={addrText(a)}>
													{addrText(a)}
												</option>
											))}
										</select>
									</Field>
								)}
								<Field label="Alamat kirim">
									<textarea rows={2} value={sel.alamat} onChange={(e) => edit(n, { alamat: e.target.value })} />
								</Field>
								<Field label="Nomor HP pelanggan">
									<input className="num" inputMode="tel" value={sel.no_hp} onChange={(e) => edit(n, { no_hp: e.target.value })} />
								</Field>
							</div>
						)}
					</article>
				);
			})}

			{tab === "custom" && queue.unready.length > 0 && (
				<>
					<h2 className="section-title">Custom belum siap kirim</h2>
					{queue.unready.map((n) => (
						<article key={keyOf(n)} className="card queue-item row-between">
							<span>
								<strong>{n.customer_name || n.customer}</strong> · <span className="num">{n.name}</span>
							</span>
							<button type="button" className="btn btn-small" onClick={() => ready(n, 1)}>
								Tandai siap kirim
							</button>
						</article>
					))}
				</>
			)}

			<section className="card form-card">
				<h2 className="section-title">Buat ekspedisi</h2>
				<Field label="Tanggal">
					<input type="date" value={form.tanggal} onChange={(e) => setForm({ ...form, tanggal: e.target.value })} />
				</Field>
				<Field label="Helper (penanggung jawab pengiriman)">
					<select value={form.helper} onChange={(e) => setForm({ ...form, helper: e.target.value })}>
						<option value="">Pilih helper</option>
						{fleet.employees.map((d) => (
							<option key={d.name} value={d.name}>
								{d.employee_name}
							</option>
						))}
					</select>
				</Field>
				<Field label="Sopir (menyetir &amp; bantu bongkar)">
					<select value={form.driver} onChange={(e) => setForm({ ...form, driver: e.target.value })}>
						<option value="">Pilih sopir</option>
						{fleet.drivers.filter((d) => !d.status || d.status === "Active").map((d) => (
							<option key={d.name} value={d.name}>
								{d.full_name}
							</option>
						))}
					</select>
				</Field>
				<Field label="Kendaraan">
					<select value={form.vehicle} onChange={(e) => setForm({ ...form, vehicle: e.target.value })}>
						<option value="">Pilih kendaraan</option>
						{fleet.vehicles.map((v) => (
							<option key={v.name} value={v.name}>
								{v.license_plate}
							</option>
						))}
					</select>
				</Field>
				<Field label="Catatan (opsional)">
					<textarea rows={2} value={form.catatan} onChange={(e) => setForm({ ...form, catatan: e.target.value })} />
				</Field>
				{missing && <p className="muted">{missing}</p>}
				<button type="button" className="btn btn-primary" disabled={!!missing || busy} onClick={create}>
					Buat ekspedisi ({selected.length} nota)
				</button>
			</section>
		</>
	);
}

import { dateLabel, rp } from "../format";

// Paper EKSPEDISI sheet: Nomor Nota | DP | Sisa | Lunas, then Mengetahui / Sopir / Helper signatures. Visible only in print.
export default function PrintManifest({ trip }) {
	const lunasCell = (s) => (Number(s.sisa_tagihan) <= 0 ? "Lunas" : Number(s.nominal_lapangan) > 0 ? rp(s.nominal_lapangan) : "");
	return (
		<section className="print-manifest" aria-hidden="true">
			<h1>Ekspedisi</h1>
			<dl className="pm-meta">
				<div>
					<dt>No. ekspedisi</dt>
					<dd className="num">{trip.name}</dd>
				</div>
				<div>
					<dt>Tanggal</dt>
					<dd>{dateLabel(trip.tanggal)}</dd>
				</div>
				<div>
					<dt>Mobil</dt>
					<dd className="num">{trip.plat_nomor}</dd>
				</div>
				<div>
					<dt>Sopir</dt>
					<dd>{trip.driver_nama}</dd>
				</div>
				<div>
					<dt>Helper</dt>
					<dd>{trip.helper_nama || "-"}</dd>
				</div>
			</dl>
			<table>
				<thead>
					<tr>
						<th>No.</th>
						<th>Nomor nota</th>
						<th>Pelanggan dan alamat</th>
						<th>DP</th>
						<th>Sisa</th>
						<th>Lunas</th>
					</tr>
				</thead>
				<tbody>
					{(trip.stops || []).map((s, i) => (
						<tr key={s.name || i}>
							<td className="num">{i + 1}</td>
							<td className="num">{s.reference_name}</td>
							<td>
								{s.customer_name}
								<br />
								{s.alamat}
							</td>
							<td className="num">{rp(s.dp_terbayar)}</td>
							<td className="num">{rp(s.sisa_tagihan)}</td>
							<td className="num">{lunasCell(s)}</td>
						</tr>
					))}
				</tbody>
			</table>
			<div className="pm-sign">
				{[
					["Mengetahui", trip.mengetahui_nama],
					["Sopir", trip.driver_nama],
					["Helper", trip.helper_nama],
				].map(([role, who]) => (
					<div key={role}>
						<p>{role}</p>
						<span className="pm-line" />
						<p className="pm-who">{who || ""}</p>
					</div>
				))}
			</div>
		</section>
	);
}

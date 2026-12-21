const nf = new Intl.NumberFormat("id-ID", { maximumFractionDigits: 0 });
export const rp = (n) => `Rp${nf.format(Math.round(Number(n) || 0))}`;
export const digits = (s) => String(s ?? "").replace(/\D/g, "");
export const grouped = (s) => (digits(s) ? nf.format(Number(digits(s))) : "");
export const today = () => new Date().toISOString().slice(0, 10);
export const dateLabel = (d) => (d ? new Date(d).toLocaleDateString("id-ID", { day: "numeric", month: "short", year: "numeric" }) : "");

export const TERMINAL = ["Terkirim", "Gagal Kirim"];
export const PRE_DEPART = ["Draft", "Siap Berangkat"];
export const progress = (trip) => {
	const stops = trip.stops || [];
	return { done: stops.filter((s) => TERMINAL.includes(s.status_kirim)).length, total: stops.length };
};
// Which stops may still receive a field payment (resubmit allowed after Ditolak / Belum Ditagih, even when trip is Selesai).
export const canPay = (trip, stop) =>
	trip.status !== "Dibatalkan" &&
	Number(stop.sisa_tagihan) > 0 &&
	stop.status_kirim !== "Gagal Kirim" &&
	["Dalam Perjalanan", "Selesai"].includes(trip.status) &&
	!["Tunai di Sopir", "Menunggu Verifikasi", "Perlu Tinjau", "Terverifikasi"].includes(stop.status_verifikasi_bayar);

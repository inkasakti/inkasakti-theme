// Murni (tanpa React/zustand): aturan tampilan Piutang & DP custom. Server tetap sumber kebenaran jumlah.
const DUE_SOON_DAYS = 3;
const DAY_MS = 86400000;

const dayNumber = (iso) => {
	const [y, m, d] = String(iso).slice(0, 10).split("-").map(Number);
	return Math.round(Date.UTC(y, m - 1, d) / DAY_MS);
};

// Selisih hari jatuh tempo dari hari ini (negatif = lewat); null bila tanggal kosong atau tidak valid.
export const dueDays = (dueDate, todayIso) => {
	if (!dueDate || !todayIso) return null;
	const days = dayNumber(dueDate) - dayNumber(todayIso);
	return Number.isFinite(days) ? days : null;
};

// "paid" | "none" (tanpa jatuh tempo) | "overdue" | "due_soon" (<= 3 hari, termasuk hari ini) | "ok"
export const dueDateState = (dueDate, todayIso, isUnpaid) => {
	if (!isUnpaid) return "paid";
	const days = dueDays(dueDate, todayIso);
	if (days === null) return "none";
	if (days < 0) return "overdue";
	return days <= DUE_SOON_DAYS ? "due_soon" : "ok";
};

// Persen terbayar, bulat 0..100; 100 hanya bila benar-benar lunas (tidak dibulatkan naik).
export const paymentProgressPct = (paid, total) => {
	const t = Number(total);
	const p = Number(paid);
	if (!(t > 0) || !(p > 0)) return 0;
	return p >= t ? 100 : Math.min(99, Math.floor((p / t) * 100));
};

// "" bila sah; "invalid" bila kosong/nol/negatif/bukan angka; "exceeds" bila melebihi sisa. Rupiah bulat.
export const validateDpPayment = (amount, remaining) => {
	const value = amount === "" || amount == null ? NaN : Math.round(Number(amount));
	if (!Number.isFinite(value) || value <= 0) return "invalid";
	return value > Math.round(Number(remaining) || 0) ? "exceeds" : "";
};

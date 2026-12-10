// Pure helpers of the HR v2 app: no DOM, no Vue, no fetch, so Node tests can import this file directly.
// Text is Indonesian: every employee account uses Indonesian.

export const BASE = "/hrms";
export const ROUTES = ["", "absen", "rekap", "aktivitas", "profil", "notifikasi"];
export const PENDING = "Menunggu persetujuan";
export const REJECTED = "Ditolak";

const DAYS = ["Minggu", "Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu"];
const MONTHS = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November", "Desember"];

// screens not built yet open in the old HRMS app: ?v1=1 makes /hrms serve it (inkasakti_theme/hr/shell.py)
export const legacy = (path) => `${BASE}/${path}?v1=1`;

export const MENU = [
	{ id: "cuti", label: "Cuti", icon: "leave", href: legacy("dashboard/leaves") },
	{ id: "reimburse", label: "Reimburse", icon: "receipt", href: legacy("dashboard/expense-claims") },
	{ id: "kasbon", label: "Kasbon", icon: "wallet", action: "kasbon" },
	{ id: "slip", label: "Slip gaji", icon: "payslip", href: legacy("dashboard/salary-slips") },
	{ id: "kalender", label: "Kalender", icon: "calendar", href: legacy("dashboard/leaves") },
	{ id: "koreksi", label: "Koreksi absen", icon: "fix", href: legacy("attendance-requests/new") },
	{ id: "shift", label: "Tukar shift", icon: "swap", href: legacy("shift-requests/new") },
	{ id: "lainnya", label: "Lainnya", icon: "more", action: "more" },
];
export const MORE = [{ id: "cuti-pengganti", label: "Cuti pengganti", icon: "leave", href: legacy("compensatory-leave-requests/new") }];

export function route(pathname) {
	const rest = String(pathname || "").replace(/\/+$/, "");
	if (rest !== BASE && !rest.startsWith(BASE + "/")) return { name: "" };
	const name = rest.slice(BASE.length + 1);
	return ROUTES.includes(name) ? { name } : { legacy: true };
}

const pad = (n) => String(n).padStart(2, "0");
const parse = (s) => {
	const m = /^(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}):(\d{2}))?/.exec(String(s || ""));
	return m ? { y: +m[1], mo: +m[2], d: +m[3], h: m[4], mi: m[5] } : null;
};

// "2026-12-10 07:58:12" -> "07.58" (Indonesian time uses a dot)
export function clock(value) {
	const p = parse(value);
	return p && p.h ? `${p.h}.${p.mi}` : "";
}

export function nowClock(date) {
	return `${pad(date.getHours())}.${pad(date.getMinutes())}`;
}

// "2026-12-10" -> "Rabu, 10 Desember 2026"
export function longDate(value) {
	const p = parse(value);
	if (!p) return "";
	const day = new Date(p.y, p.mo - 1, p.d).getDay();
	return `${DAYS[day]}, ${p.d} ${MONTHS[p.mo - 1]} ${p.y}`;
}

export function initials(name) {
	const parts = String(name || "").trim().split(/\s+/).filter(Boolean);
	return ((parts[0] || "?")[0] + (parts.length > 1 ? parts[parts.length - 1][0] : "")).toUpperCase();
}

// one side (masuk / pulang) of the today card
export function entry(log) {
	if (!log) return { time: "--.--", text: "Belum", tone: "idle" };
	const time = clock(log.time);
	if (log.status === PENDING) return { time, text: "Menunggu persetujuan", tone: "wait" };
	if (log.status === REJECTED) return { time, text: "Ditolak", tone: "bad" };
	return { time, text: "Tercatat", tone: "ok" };
}

export const actionLabel = (next) => (next === "OUT" ? "Check-out" : "Check-in");

export function doneText(result) {
	const label = actionLabel(result && result.log_type);
	if (result && result.status === PENDING) return { title: `${label} terkirim`, body: "Anda di luar area kantor. Absen dihitung setelah disetujui atasan." };
	return { title: `${label} berhasil`, body: "Absen Anda sudah tercatat." };
}

// "light" | "dark" | "auto" -> the data-ik-theme value
export const THEME_KEY = "ik-hr-theme";
export function theme(pref, prefersDark) {
	if (pref === "dark" || pref === "light") return pref;
	return prefersDark ? "dark" : "light";
}

export const badge = (n) => (n > 99 ? "99+" : n > 0 ? String(n) : "");

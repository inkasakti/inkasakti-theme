// Pure helpers of the HR v2 app: no DOM, no Vue, no fetch, so Node tests can import this file directly.
// Text is Indonesian: every employee account uses Indonesian.

export const BASE = "/hrms";
export const ROUTES = ["", "absen", "rekap", "aktivitas", "profil", "notifikasi", "cuti", "reimburse", "slip", "koreksi", "shift", "pengganti", "persetujuan", "tim"];
export const PENDING = "Menunggu persetujuan";
export const REJECTED = "Ditolak";

const DAYS = ["Minggu", "Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu"];
const MONTHS = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November", "Desember"];

export const MENU = [
	{ id: "izin", label: "Izin & lupa absen", icon: "leave", action: "izin" },
	{ id: "cuti", label: "Cuti", icon: "leave", to: "cuti" },
	{ id: "reimburse", label: "Reimburse", icon: "receipt", to: "reimburse" },
	{ id: "kasbon", label: "Kasbon", icon: "wallet", action: "kasbon" },
	{ id: "slip", label: "Slip gaji", icon: "payslip", to: "slip" },
	{ id: "kalender", label: "Kalender", icon: "calendar", to: "rekap" },
	{ id: "koreksi", label: "Koreksi absen", icon: "fix", to: "koreksi" },
	{ id: "shift", label: "Tukar shift", icon: "swap", to: "shift" },
	{ id: "pengganti", label: "Cuti pengganti", icon: "leave", to: "pengganti" },
	{ id: "persetujuan", label: "Persetujuan", icon: "check", to: "persetujuan" },
	{ id: "tim", label: "Absen tim", icon: "user", to: "tim", manager: true },
];

export const isoDay = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`; // local date, not UTC
const today = () => isoDay(new Date());

// request forms: one definition per kind, drawn by the RequestPage component
export const FORMS = {
	cuti: {
		title: "Cuti", button: "Ajukan cuti", intro: "Pilih jenis cuti dan tanggalnya. Atasan Anda menyetujui lewat app ini.",
		fields: [
			{ key: "leave_type", label: "Jenis cuti", type: "select", from: "leave_types" },
			{ key: "from_date", label: "Mulai", type: "date" },
			{ key: "to_date", label: "Sampai", type: "date" },
			{ key: "half_day", label: "Setengah hari", type: "check" },
			{ key: "note", label: "Keterangan", type: "textarea", optional: true },
		],
	},
	reimburse: {
		title: "Reimburse", button: "Ajukan reimburse", intro: "Isi biaya yang Anda bayar sendiri untuk kantor, lalu lampirkan foto struknya.",
		fields: [
			{ key: "expense_type", label: "Jenis biaya", type: "select", from: "expense_types" },
			{ key: "expense_date", label: "Tanggal struk", type: "date" },
			{ key: "amount", label: "Jumlah (Rp)", type: "money" },
			{ key: "note", label: "Keterangan", type: "textarea", optional: true },
			{ key: "receipt", label: "Foto struk", type: "file", optional: true },
		],
	},
	koreksi: {
		title: "Koreksi absen", button: "Ajukan koreksi", intro: "Lupa absen atau bertugas di luar kantor? Ajukan koreksi agar hari itu dihitung hadir.",
		fields: [
			{ key: "reason", label: "Alasan", type: "select", from: "attendance_reasons" },
			{ key: "from_date", label: "Mulai", type: "date" },
			{ key: "to_date", label: "Sampai", type: "date" },
			{ key: "note", label: "Penjelasan", type: "textarea" },
		],
	},
	shift: {
		title: "Tukar shift", button: "Ajukan tukar shift", intro: "Minta jadwal shift lain untuk tanggal tertentu.",
		fields: [
			{ key: "shift_type", label: "Shift yang diminta", type: "select", from: "shift_types" },
			{ key: "from_date", label: "Mulai", type: "date" },
			{ key: "to_date", label: "Sampai", type: "date" },
		],
	},
	pengganti: {
		title: "Cuti pengganti", button: "Ajukan cuti pengganti",
		intro: "Bekerja di hari libur atau akhir pekan? Ajukan cuti pengganti. Setelah disetujui, Anda mendapat jatah cuti sebanyak hari kerja itu.",
		fields: [
			{ key: "from_date", label: "Kerja di hari libur mulai", type: "date" },
			{ key: "to_date", label: "Sampai", type: "date" },
			{ key: "note", label: "Pekerjaan yang dilakukan", type: "textarea" },
		],
	},
};

export function blankForm(kind) {
	const out = {};
	for (const f of FORMS[kind].fields) {
		if (f.type === "check") out[f.key] = false;
		else if (f.type === "date") out[f.key] = f.key === "from_date" || f.key === "to_date" ? "" : today();
		else out[f.key] = "";
	}
	return out;
}

// the first required field left empty, or "" when the form can be sent
export function missing(kind, data) {
	const f = FORMS[kind].fields.find((f) => !f.optional && f.type !== "check" && !String(data[f.key] ?? "").trim());
	if (f) return f.label;
	if (data.from_date && data.to_date && data.to_date < data.from_date) return "Sampai";
	return "";
}

export const rupiah = (n) => "Rp " + Math.round(Number(n) || 0).toLocaleString("id-ID");
export const parseMoney = (s) => Number(String(s || "").replace(/[^0-9]/g, "")) || 0;

export function route(pathname) {
	const rest = String(pathname || "").replace(/\/+$/, "");
	if (rest !== BASE && !rest.startsWith(BASE + "/")) return { name: "" };
	const name = rest.slice(BASE.length + 1);
	return { name: ROUTES.includes(name) ? name : "" }; // old HRMS paths land on the home screen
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

const TAG_TONE = { Terlambat: "bad", "Pulang cepat": "wait", "Lewat jam kerja": "wait", "Tepat waktu": "ok" };

// one side (masuk / pulang) of the today card
export function entry(log, opts) {
	if (!log) {
		if (opts && opts.leave) return { time: "--.--", text: "Cuti", tone: "info", tag: opts.leave, tagTone: "info" };
		return { time: "--.--", text: "Belum", tone: "idle", tag: "", tagTone: "" };
	}
	const time = clock(log.time);
	const tag = log.tag || "";
	const tagTone = TAG_TONE[tag] || "";
	if (log.status === PENDING) return { time, text: "Menunggu persetujuan", tone: "wait", tag, tagTone };
	if (log.status === REJECTED) return { time, text: "Ditolak", tone: "bad", tag: "", tagTone: "" };
	return { time, text: "Tercatat", tone: "ok", tag, tagTone };
}

export const actionLabel = (next) => (next === "OUT" ? "Check-out" : "Check-in");

export function doneText(result) {
	const label = (result && result.break_event) || actionLabel(result && result.log_type);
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

// "2026-12-03|2026-12-05" -> "3 Des - 5 Des 2026"; one day -> "3 Desember 2026"
export function span(sub) {
	const [a, b] = String(sub || "").split("|");
	const pa = parse(a), pb = parse(b);
	if (!pa) return sub || "";
	const short = (p) => `${p.d} ${MONTHS[p.mo - 1].slice(0, 3)}`;
	if (!pb || b === a) return `${pa.d} ${MONTHS[pa.mo - 1]} ${pa.y}`;
	return `${short(pa)} - ${short(pb)} ${pb.y}`;
}

export function monthLabel(ym) {
	const [y, m] = String(ym).split("-").map(Number);
	return `${MONTHS[m - 1]} ${y}`;
}

export function shiftMonth(ym, delta) {
	const [y, m] = String(ym).split("-").map(Number);
	const d = new Date(y, m - 1 + delta, 1);
	return `${d.getFullYear()}-${pad(d.getMonth() + 1)}`;
}

// weeks of a month for the calendar, Monday first; null pads the edges
export function weeks(ym) {
	const [y, m] = String(ym).split("-").map(Number);
	const first = (new Date(y, m - 1, 1).getDay() + 6) % 7;
	const count = new Date(y, m, 0).getDate();
	const cells = Array(first).fill(null);
	for (let d = 1; d <= count; d++) cells.push(`${y}-${pad(m)}-${pad(d)}`);
	while (cells.length % 7) cells.push(null);
	const out = [];
	for (let i = 0; i < cells.length; i += 7) out.push(cells.slice(i, i + 7));
	return out;
}

// the mark a calendar day gets, most important first
export function dayMark(day) {
	if (!day) return "";
	if (day.leave) return "leave";
	if (day.in) return day.wait ? "wait" : day.late ? "late" : "in";
	if (day.holiday) return "holiday";
	return "";
}

export const TEAM_STATES = { in: "Hadir", late: "Terlambat", wait: "Luar area", leave: "Cuti", absent: "Belum absen" };

export const PIN_LENGTH = 6;
export const pinDigits = (s) => String(s || "").replace(/\D/g, "").slice(0, PIN_LENGTH);

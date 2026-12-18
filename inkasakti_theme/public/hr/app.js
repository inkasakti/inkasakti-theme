// Inkasakti HR v2: the mobile app served at /hrms by inkasakti_theme/hr/shell.py. Data and rules stay in HRMS;
// this file only draws the screens. Vue comes from public/vendor/vue through the import map in shell.py.
// Signed-out users get the HRMS sign-in page (public/js/hrms_login.js), so every screen here has a user.
import { createApp, reactive, computed, onMounted, onUnmounted } from "vue";
import * as C from "./core.js";
import { ICONS } from "./icons.js";
import * as Push from "./push.js";

const M = "/api/method/inkasakti_theme.hr.";

function message(data) {
	const list = window.ik_selfie_core ? window.ik_selfie_core.serverMessages(data) : [];
	return list[0] || "Tidak bisa terhubung ke server. Coba lagi.";
}

async function call(method, body) {
	const url = method.startsWith("/") ? method : M + method;
	const r = await fetch(url, {
		method: body ? "POST" : "GET",
		headers: { "Content-Type": "application/json", Accept: "application/json", "X-Frappe-CSRF-Token": window.csrf_token || "" },
		body: body ? JSON.stringify(body) : undefined,
	});
	const data = await r.json().catch(() => ({}));
	if (!r.ok) throw new Error(message(data));
	return data.message;
}
const get = (method, params) => call(params ? `${M}${method}?${new URLSearchParams(params)}` : method);

async function upload(file, doctype, docname) {
	const form = new FormData();
	form.append("file", file, file.name);
	form.append("is_private", "1");
	form.append("doctype", doctype);
	form.append("docname", docname);
	const r = await fetch("/api/method/upload_file", { method: "POST", headers: { "X-Frappe-CSRF-Token": window.csrf_token || "" }, body: form });
	if (!r.ok) throw new Error(message(await r.json().catch(() => ({}))));
}

const state = reactive({ route: C.route(location.pathname), today: null, error: "", done: null, toast: "", theme: localStorage.getItem(C.THEME_KEY) || "auto" });
const dark = window.matchMedia("(prefers-color-scheme: dark)");
const applyTheme = () => (document.documentElement.dataset.ikTheme = C.theme(state.theme, dark.matches));
dark.addEventListener("change", applyTheme);
applyTheme();

const path = (name) => (name ? `${C.BASE}/${name}` : C.BASE);
function go(name) {
	history.pushState({}, "", path(name));
	state.route = { name };
	window.scrollTo(0, 0);
}
window.addEventListener("popstate", () => (state.route = C.route(location.pathname)));
// an old HRMS path (bookmark, notification link) shows the home screen under a clean address
if (location.pathname.replace(/\/+$/, "") !== path(state.route.name)) history.replaceState({}, "", path(state.route.name));

let toastTimer;
function toast(text) {
	state.toast = text;
	clearTimeout(toastTimer);
	toastTimer = setTimeout(() => (state.toast = ""), 3500);
}

async function loadToday() {
	try {
		state.today = await call("api.today");
		state.error = "";
	} catch (e) {
		state.error = e.message;
	}
}

// filter chips built from the kinds present in a list of rows
const chipsOf = (rows) => [{ id: "", label: "Semua" }, ...[...new Map((rows || []).map((r) => [r.kind, r.kind_label])).entries()].map(([id, label]) => ({ id, label }))];

const Icon = { props: ["name"], template: `<span class="ik-hr-icon" v-html="svg"></span>`, computed: { svg() { return ICONS[this.name] || ""; } } };

const Bar = {
	components: { Icon },
	props: { title: String, back: { type: Boolean, default: true } },
	template: `<header class="ik-hr-bar"><button v-if="back" type="button" @click="home" aria-label="Kembali"><Icon name="back"/></button><h1>{{ title }}</h1><slot/></header>`,
	methods: { home: () => go("") },
};

const Rows = {
	props: ["rows", "empty", "who"],
	template: `<p v-if="!rows" class="ik-hr-empty">Memuat...</p>
	<p v-else-if="!rows.length" class="ik-hr-empty">{{ empty }}</p>
	<ul v-else class="ik-hr-rows">
		<li v-for="r in rows" :key="r.kind + r.name">
			<div class="ik-hr-row-main">
				<p class="ik-hr-row-title">{{ who ? r.employee_name : r.title }}</p>
				<p class="ik-hr-row-sub">{{ line(r) }}</p>
				<p v-if="r.note" class="ik-hr-row-note">{{ r.note }}</p>
			</div>
			<span class="ik-hr-status" :class="'is-' + r.tone">{{ r.status }}</span>
			<slot :row="r"/>
		</li>
	</ul>`,
	methods: {
		line(r) {
			const parts = [];
			if (this.who) parts.push(`${r.kind_label}: ${r.title}`);
			if (r.sub && r.sub.includes("|")) parts.push(C.span(r.sub));
			else if (r.kind === "absen" && r.sub) parts.push(`${C.longDate(r.sub)}, ${C.clock(r.sub)}`);
			else parts.push(C.longDate(r.date));
			if (r.value) parts.push(r.kind === "cuti" ? `${r.value} hari` : C.rupiah(r.value));
			return parts.join(" · ");
		},
	},
};

const Home = {
	components: { Icon },
	template: `<div>
		<header class="ik-hr-head">
			<div class="ik-hr-avatar" aria-hidden="true"><img v-if="t && t.image" :src="t.image" alt="">{{ t && !t.image ? initials : "" }}</div>
			<div class="ik-hr-hello"><p>Halo,</p><h1>{{ t ? t.employee_name : "..." }}</h1><p v-if="t && t.designation">{{ t.designation }}</p></div>
			<button class="ik-hr-bell" type="button" @click="go('notifikasi')" :aria-label="'Notifikasi' + (badge ? ', ' + badge + ' belum dibaca' : '')">
				<Icon name="bell"/><span v-if="badge" class="ik-hr-badge">{{ badge }}</span>
			</button>
		</header>
		<section class="ik-hr-today" aria-label="Absen hari ini">
			<p class="ik-hr-date">{{ t ? longDate : "" }}</p>
			<p v-if="error" class="ik-hr-error" role="alert">{{ error }} <button type="button" @click="reload">Muat ulang</button></p>
			<div class="ik-hr-times">
				<div v-for="s in sides" :key="s.label" :class="'is-' + s.tone">
					<p>{{ s.label }}</p>
					<strong>{{ s.time }}</strong>
					<span class="ik-hr-entry-meta"><span>{{ s.text }}</span><small v-if="s.tag" class="ik-hr-entry-tag" :class="'is-' + s.tagTone">{{ s.tag }}</small></span>
				</div>
			</div>
			<p v-if="t && t.missed_checkout" class="ik-hr-missed">Belum check-out pada {{ formatDate(t.missed_checkout) }}.</p>
			<button class="ik-hr-primary" type="button" @click="go('absen')"><Icon name="scan"/>{{ action }} sekarang</button>
		</section>
		<button v-if="t && t.approvals" type="button" class="ik-hr-notice" @click="go('persetujuan')">
			<span class="ik-hr-tile"><Icon name="check"/></span>
			<span><strong>{{ t.approvals }} pengajuan menunggu Anda</strong><small>Cuti, reimburse, kasbon, dan absen tim</small></span>
			<Icon name="chevron"/>
		</button>
		<nav class="ik-hr-grid" aria-label="Menu">
			<button v-for="m in menu" :key="m.id" type="button" @click="open(m)"><span class="ik-hr-tile"><Icon :name="m.icon"/></span>{{ m.label }}</button>
		</nav>
	</div>`,
	setup() {
		const t = computed(() => state.today);
		return {
			t, go,
			formatDate: C.longDate,
			menu: computed(() => C.MENU.filter((m) => !m.manager || (t.value && t.value.is_manager))),
			error: computed(() => state.error),
			initials: computed(() => C.initials(t.value && t.value.employee_name)),
			longDate: computed(() => C.longDate(t.value && t.value.date)),
			badge: computed(() => C.badge(t.value ? t.value.unread : 0)),
			action: computed(() => C.actionLabel(t.value && t.value.next_action)),
			sides: computed(() => [
				{ label: "Masuk", ...C.entry(t.value && t.value.check_in, { leave: t.value && t.value.leave }) },
				{ label: "Pulang", ...C.entry(t.value && t.value.check_out, { leave: t.value && !t.value.check_in ? t.value.leave : null }) },
			]),
			reload: loadToday,
			open(m) {
				if (m.to) return go(m.to);
				if (m.action === "izin") return window.location.assign("/izin-karyawan");
				if (m.action === "kasbon" && window.ik_kasbon) window.ik_kasbon.open();
			},
		};
	},
};

const Absen = {
	components: { Icon },
	template: `<main class="ik-hr-page ik-hr-absen">
		<template v-if="done">
			<span class="ik-hr-done" :class="{ 'is-wait': waiting }"><Icon :name="waiting ? 'clock' : 'check'"/></span>
			<h1>{{ doneText.title }}</h1>
			<p class="ik-hr-clock">{{ doneClock }}</p>
			<p>{{ doneText.body }}</p>
			<button class="ik-hr-primary" type="button" @click="back">Kembali ke beranda</button>
		</template>
		<template v-else>
			<p>{{ longDate }}</p>
			<p class="ik-hr-clock" aria-live="off">{{ now }}</p>
			<h1>{{ action }}</h1>
			<p>Ambil swafoto di area kantor. Di luar area, absen menunggu persetujuan atasan.</p>
			<p v-if="lateCheckout" class="ik-hr-missed">Anda melewati jam kerja ({{ shiftEnd }}). Pilih alasan setelah mengambil swafoto.</p>
			<button class="ik-hr-primary" type="button" @click="open"><Icon name="scan"/>Ambil swafoto</button>
			<section v-for="s in breaks" :key="s.event" class="ik-hr-card">
				<h2>{{ s.event }} &middot; {{ s.schedule }}</h2>
				<p v-if="s.time">{{ clock(s.time) }} &middot; {{ s.status }}</p>
				<p v-else-if="s.permit">{{ s.permit }} disetujui</p>
				<button v-else-if="s.available" type="button" class="ik-hr-primary" @click="breakPhoto(s.event)">Swafoto {{ s.event.toLowerCase() }}</button>
				<p v-else>Belum tercatat</p>
			</section>
		</template>
	</main>`,
	setup() {
		const tick = reactive({ now: C.nowClock(new Date()) });
		let timer;
		const onDone = (e) => {
			state.done = e.detail;
			loadToday();
		};
		onMounted(() => {
			timer = setInterval(() => {
				const now = C.nowClock(new Date());
				if (now.slice(0, 2) !== tick.now.slice(0, 2)) loadToday();
				tick.now = now;
			}, 1000);
			window.addEventListener("ik-selfie-done", onDone);
		});
		onUnmounted(() => {
			clearInterval(timer);
			window.removeEventListener("ik-selfie-done", onDone);
		});
		return {
			now: computed(() => tick.now),
			done: computed(() => state.done),
			waiting: computed(() => state.done && state.done.status === C.PENDING),
			doneText: computed(() => C.doneText(state.done)),
			doneClock: computed(() => C.clock(state.done && state.done.time)),
			longDate: computed(() => C.longDate(state.today && state.today.date)),
			action: computed(() => C.actionLabel(state.today && state.today.next_action)),
			lateCheckout: computed(() => Boolean(state.today && state.today.late_checkout)),
			shiftEnd: computed(() => (state.today && state.today.shift_end) || "16.30"),
			breaks: computed(() => state.today?.breaks || []), clock: C.clock,
			breakPhoto: (event) => window.ik_selfie?.open(false, event),
			open: () => window.ik_selfie && window.ik_selfie.open(),
			back() {
				state.done = null;
				go("");
			},
		};
	},
};

// one screen per request kind (cuti, reimburse, koreksi, shift, pengganti): form on top, my requests below
const RequestPage = {
	components: { Bar, Rows },
	props: ["kind"],
	template: `<main class="ik-hr-page">
		<Bar :title="form.title"/>
		<p class="ik-hr-intro">{{ form.intro }}</p>
		<section v-if="kind === 'cuti' && opts && opts.balance.length" class="ik-hr-balance" aria-label="Sisa cuti">
			<div v-for="b in opts.balance" :key="b.leave_type"><strong>{{ b.left }}</strong><span>{{ b.leave_type }}</span><small>sisa dari {{ b.total }} hari</small></div>
		</section>
		<p v-else-if="kind === 'cuti' && opts" class="ik-hr-note">Jatah cuti Anda belum diisi HR. Sementara hanya cuti tanpa gaji yang bisa diajukan.</p>
		<button v-if="!showForm" type="button" class="ik-hr-primary" @click="showForm = true">{{ form.button }}</button>
		<form v-else class="ik-hr-card ik-hr-form" @submit.prevent="send" novalidate>
			<template v-for="f in form.fields" :key="f.key">
				<label v-if="f.type === 'check'" class="ik-hr-check"><input type="checkbox" v-model="data[f.key]">{{ f.label }}</label>
				<label v-else>{{ f.label }}<span v-if="f.optional" class="ik-hr-opt"> (boleh kosong)</span>
					<select v-if="f.type === 'select'" v-model="data[f.key]"><option value="" disabled>Pilih</option><option v-for="o in choices(f)" :key="o" :value="o">{{ o }}</option></select>
					<input v-else-if="f.type === 'date'" type="date" v-model="data[f.key]" :min="dateMin(f)" :disabled="dateDisabled(f)" @change="onDate(f.key)">
					<input v-else-if="f.type === 'money'" inputmode="numeric" :value="money" @input="setMoney($event, f.key)" placeholder="0">
					<input v-else-if="f.type === 'file'" type="file" accept="image/*,application/pdf" @change="file = $event.target.files[0]">
					<textarea v-else v-model="data[f.key]" rows="3" maxlength="500"></textarea>
				</label>
			</template>
			<p v-if="opts && opts.approver" class="ik-hr-note">Disetujui oleh {{ opts.approver }}.</p>
			<p v-if="error" class="ik-hr-error" role="alert">{{ error }}</p>
			<div class="ik-hr-actions">
				<button type="button" class="ik-hr-ghost" @click="reset">Batal</button>
				<button class="ik-hr-primary" :disabled="busy">{{ busy ? "Mengirim..." : "Kirim" }}</button>
			</div>
		</form>
		<h2 class="ik-hr-section">Pengajuan saya</h2>
		<Rows :rows="rows" empty="Belum ada pengajuan."/>
	</main>`,
	data: () => ({ opts: null, rows: null, data: {}, file: null, error: "", busy: false, showForm: false }),
	computed: {
		form() { return C.FORMS[this.kind]; },
		money() { return this.data.amount ? Number(this.data.amount).toLocaleString("id-ID") : ""; },
	},
	watch: { kind: { immediate: true, handler() { this.reset(); this.load(); } } },
	methods: {
		reset() {
			this.data = C.blankForm(this.kind);
			this.file = null;
			this.error = "";
			this.showForm = false;
		},
		choices(f) { return (this.opts && this.opts[f.from]) || []; },
		dateMin(f) { return f.key === "to_date" ? this.data.from_date || null : null; },
		dateDisabled(f) { return f.key === "to_date" && this.form.fields.some((x) => x.key === "from_date") && !this.data.from_date; },
		onDate(key) {
			if (key === "from_date" && (!this.data.from_date || (this.data.to_date && this.data.to_date < this.data.from_date))) {
				this.data.to_date = "";
			}
		},
		setMoney(e, key) {
			this.data[key] = C.parseMoney(e.target.value) || "";
			e.target.value = this.money;
		},
		async load() {
			this.rows = null;
			try {
				[this.opts, this.rows] = await Promise.all([this.opts || get("requests.options"), get("requests.mine", { kind: this.kind })]);
			} catch (e) {
				this.error = e.message;
				this.rows = [];
			}
		},
		async send() {
			if (this.data.from_date && this.data.to_date && this.data.to_date < this.data.from_date) {
				return (this.error = "Tanggal sampai tidak boleh sebelum tanggal mulai.");
			}
			const gap = C.missing(this.kind, this.data);
			if (gap) return (this.error = `Isi dulu: ${gap}.`);
			this.busy = true;
			this.error = "";
			try {
				const { name } = await call("requests.submit", { kind: this.kind, data: this.data });
				if (this.file) await upload(this.file, "Expense Claim", name).catch(() => toast("Pengajuan terkirim, tetapi foto struk gagal diunggah."));
				toast(`${this.form.title} terkirim. Menunggu persetujuan.`);
				this.reset();
				this.load();
			} catch (e) {
				this.error = e.message;
			}
			this.busy = false;
		},
	},
};

const Slip = {
	components: { Bar, Icon },
	template: `<main class="ik-hr-page">
		<Bar :title="detail ? 'Slip ' + period(detail) : 'Slip gaji'"/>
		<p v-if="error" class="ik-hr-error" role="alert">{{ error }}</p>
		<p v-if="locked === null" class="ik-hr-empty">Memuat...</p>
		<section v-else-if="locked" class="ik-hr-pin">
			<span class="ik-hr-done"><Icon name="lock"/></span>
			<h2>Masukkan PIN</h2>
			<p>PIN adalah tanggal lahir Anda: tanggal, bulan, tahun, masing-masing 2 angka. Contoh: lahir 24 April 1989, PIN 240489.</p>
			<div class="ik-hr-dots" aria-hidden="true"><span v-for="i in 6" :key="i" :class="{ 'is-on': pin.length >= i }"></span></div>
			<div class="ik-hr-keys">
				<button v-for="(k, i) in keys" :key="i" type="button" :disabled="busy || !k" :aria-label="k === '<' ? 'Hapus' : k" @click="press(k)">
					<Icon v-if="k === '<'" name="back"/><template v-else>{{ k }}</template>
				</button>
			</div>
		</section>
		<template v-else-if="detail">
			<section class="ik-hr-card ik-hr-net"><p>Gaji bersih</p><strong>{{ rp(detail.net_pay) }}</strong><span>{{ detail.payment_days }} dari {{ detail.working_days }} hari kerja</span></section>
			<section v-for="g in groups" :key="g.title" class="ik-hr-card">
				<h2>{{ g.title }}</h2>
				<dl class="ik-hr-money">
					<template v-for="r in g.rows" :key="r.component"><dt>{{ r.component }}</dt><dd>{{ rp(r.amount) }}</dd></template>
					<dt class="is-total">Total</dt><dd class="is-total">{{ rp(g.total) }}</dd>
				</dl>
			</section>
			<a class="ik-hr-primary" :href="pdf(detail.name)">Unduh PDF</a>
			<button type="button" class="ik-hr-ghost" @click="detail = null">Semua slip</button>
		</template>
		<template v-else>
			<p v-if="!slips.length" class="ik-hr-empty">Belum ada slip gaji. Slip muncul setelah HR memproses gaji bulanan.</p>
			<ul v-else class="ik-hr-rows">
				<li v-for="s in slips" :key="s.name"><button type="button" class="ik-hr-row-link" @click="open(s.name)">
					<span class="ik-hr-row-main"><span class="ik-hr-row-title">{{ period(s) }}</span><span class="ik-hr-row-sub">Gaji bersih {{ rp(s.net_pay) }}</span></span><Icon name="chevron"/>
				</button></li>
			</ul>
		</template>
	</main>`,
	data: () => ({ locked: null, slips: [], detail: null, pin: "", busy: false, error: "", keys: ["1", "2", "3", "4", "5", "6", "7", "8", "9", "", "0", "<"] }),
	computed: {
		groups() {
			const d = this.detail;
			return [{ title: "Pendapatan", rows: d.earnings, total: d.gross_pay }, { title: "Potongan", rows: d.deductions, total: d.total_deduction }];
		},
	},
	async mounted() {
		try {
			const r = await get("payslip.slips");
			this.locked = r.locked;
			this.slips = r.slips || [];
		} catch (e) {
			this.error = e.message;
		}
		window.addEventListener("keydown", this.key);
	},
	unmounted() { window.removeEventListener("keydown", this.key); },
	methods: {
		rp: C.rupiah,
		period: (s) => C.monthLabel(String(s.start_date).slice(0, 7)),
		pdf: (name) => `${M}payslip.pdf?${new URLSearchParams({ name })}`,
		key(e) {
			if (!this.locked || this.busy) return;
			if (/^\d$/.test(e.key)) this.press(e.key);
			if (e.key === "Backspace") this.press("<");
		},
		async press(k) {
			this.pin = C.pinDigits(k === "<" ? this.pin.slice(0, -1) : this.pin + k);
			if (this.pin.length < C.PIN_LENGTH) return;
			this.busy = true;
			this.error = "";
			try {
				const r = await call("payslip.unlock", { pin: this.pin });
				this.locked = false;
				this.slips = r.slips;
			} catch (e) {
				this.error = e.message;
			}
			this.pin = "";
			this.busy = false;
		},
		async open(name) {
			this.error = "";
			try {
				this.detail = await get("payslip.slip", { name });
				window.scrollTo(0, 0);
			} catch (e) {
				this.error = e.message;
				if (/PIN/.test(e.message)) this.locked = true;
			}
		},
	},
};

const Persetujuan = {
	components: { Bar, Rows },
	template: `<main class="ik-hr-page">
		<Bar title="Persetujuan"/>
		<div v-if="rows && rows.length" class="ik-hr-chips" role="group" aria-label="Saring">
			<button v-for="c in chips" :key="c.id" type="button" :aria-pressed="filter === c.id" @click="filter = c.id">{{ c.label }}</button>
		</div>
		<p v-if="error" class="ik-hr-error" role="alert">{{ error }}</p>
		<Rows :rows="shown" :who="true" empty="Tidak ada pengajuan yang menunggu Anda.">
			<template #default="{ row }">
				<div class="ik-hr-decide">
					<button type="button" class="ik-hr-ghost" :disabled="busy === row.name" @click="decide(row, 'reject')">Tolak</button>
					<button type="button" class="ik-hr-primary" :disabled="busy === row.name" @click="decide(row, 'approve')">Setujui</button>
				</div>
			</template>
		</Rows>
	</main>`,
	data: () => ({ rows: null, filter: "", error: "", busy: "" }),
	computed: {
		chips() { return chipsOf(this.rows); },
		shown() { return this.rows && this.rows.filter((r) => !this.filter || r.kind === this.filter); },
	},
	async mounted() {
		try {
			this.rows = await get("requests.pending");
		} catch (e) {
			this.error = e.message;
			this.rows = [];
		}
	},
	methods: {
		async decide(row, decision) {
			if (decision === "reject" && !window.confirm(`Tolak ${row.kind_label.toLowerCase()} ${row.employee_name}?`)) return;
			this.busy = row.name;
			this.error = "";
			try {
				await call("requests.decide", { kind: row.kind, name: row.name, decision });
				this.rows = this.rows.filter((r) => r !== row);
				toast(decision === "approve" ? `${row.kind_label} ${row.employee_name} disetujui.` : `${row.kind_label} ${row.employee_name} ditolak.`);
				loadToday();
			} catch (e) {
				this.error = e.message;
			}
			this.busy = "";
		},
	},
};

const TEAM_TONE = { in: "ok", late: "bad", wait: "wait", leave: "info", absent: "idle" };

const Tim = {
	components: { Bar },
	template: `<main class="ik-hr-page">
		<Bar title="Absen tim hari ini"/>
		<p v-if="error" class="ik-hr-error" role="alert">{{ error }}</p>
		<template v-if="data">
			<div class="ik-hr-chips" role="group" aria-label="Saring">
				<button type="button" :aria-pressed="!filter" @click="filter = ''">Semua {{ data.people.length }}</button>
				<button v-for="s in counts" :key="s.id" type="button" :aria-pressed="filter === s.id" @click="filter = s.id">{{ s.label }} {{ s.n }}</button>
			</div>
			<ul class="ik-hr-rows">
				<li v-for="p in shown" :key="p.employee">
					<div class="ik-hr-avatar is-sm" aria-hidden="true"><img v-if="p.image" :src="p.image" alt="">{{ p.image ? "" : initials(p.employee_name) }}</div>
					<div class="ik-hr-row-main"><p class="ik-hr-row-title">{{ p.employee_name }}</p><p class="ik-hr-row-sub">{{ line(p) }}</p></div>
					<span class="ik-hr-status" :class="'is-' + tone[p.state]">{{ states[p.state] }}</span>
				</li>
			</ul>
		</template>
		<p v-else-if="!error" class="ik-hr-empty">Memuat...</p>
	</main>`,
	data: () => ({ data: null, error: "", filter: "", states: C.TEAM_STATES, tone: TEAM_TONE }),
	computed: {
		counts() {
			const people = (this.data && this.data.people) || [];
			return Object.entries(C.TEAM_STATES).map(([id, label]) => ({ id, label, n: people.filter((p) => p.state === id).length }));
		},
		shown() { return this.data.people.filter((p) => !this.filter || p.state === this.filter); },
	},
	async mounted() {
		try {
			this.data = await get("month.team");
		} catch (e) {
			this.error = e.message;
		}
	},
	methods: {
		initials: C.initials,
		line(p) {
			if (p.state === "leave") return p.leave;
			if (!p.in) return p.designation || p.department || "";
			return `Masuk ${C.clock(p.in)}` + (p.out ? ` · Pulang ${C.clock(p.out)}` : "");
		},
	},
};

const Aktivitas = {
	components: { Bar, Rows },
	template: `<main class="ik-hr-page">
		<Bar title="Aktivitas" :back="false"/>
		<div v-if="rows && rows.length" class="ik-hr-chips" role="group" aria-label="Saring">
			<button v-for="c in chips" :key="c.id" type="button" :aria-pressed="filter === c.id" @click="filter = c.id">{{ c.label }}</button>
		</div>
		<p v-if="error" class="ik-hr-error" role="alert">{{ error }}</p>
		<Rows :rows="shown" empty="Belum ada aktivitas. Absen dan pengajuan Anda akan muncul di sini."/>
	</main>`,
	data: () => ({ rows: null, filter: "", error: "" }),
	computed: {
		chips() { return chipsOf(this.rows); },
		shown() { return this.rows && this.rows.filter((r) => !this.filter || r.kind === this.filter); },
	},
	async mounted() {
		try {
			this.rows = await get("month.activity");
		} catch (e) {
			this.error = e.message;
			this.rows = [];
		}
	},
};

const Rekap = {
	components: { Bar, Icon },
	template: `<main class="ik-hr-page">
		<Bar title="Rekap & kalender" :back="false"/>
		<div class="ik-hr-month">
			<button type="button" @click="move(-1)" aria-label="Bulan sebelumnya"><Icon name="back"/></button>
			<h2>{{ label }}</h2>
			<button type="button" @click="move(1)" aria-label="Bulan berikutnya"><Icon name="chevron"/></button>
		</div>
		<p v-if="error" class="ik-hr-error" role="alert">{{ error }}</p>
		<template v-if="data">
			<div class="ik-hr-stats">
				<div class="is-in"><strong>{{ data.stats.present }}</strong><span>Hadir</span></div>
				<div class="is-late"><strong>{{ data.stats.late }}</strong><span>Terlambat</span></div>
				<div class="is-leave"><strong>{{ data.stats.leave }}</strong><span>Cuti</span></div>
				<div class="is-wait"><strong>{{ data.stats.waiting }}</strong><span>Luar area</span></div>
			</div>
			<p v-if="data.stats.reimburse" class="ik-hr-note">Reimburse disetujui bulan ini: {{ rp(data.stats.reimburse) }}</p>
			<table class="ik-hr-cal">
				<thead><tr><th v-for="d in heads" :key="d" scope="col">{{ d }}</th></tr></thead>
				<tbody><tr v-for="(w, i) in grid" :key="i">
					<td v-for="(d, j) in w" :key="j">
						<button v-if="d" type="button" :class="['is-' + mark(d), { 'is-today': d === today, 'is-picked': d === picked }]" @click="picked = d" :aria-label="aria(d)" :aria-pressed="d === picked">{{ Number(d.slice(8)) }}</button>
					</td>
				</tr></tbody>
			</table>
			<ul class="ik-hr-legend"><li class="is-in">Hadir</li><li class="is-late">Terlambat</li><li class="is-leave">Cuti</li><li class="is-holiday">Libur</li></ul>
			<section v-if="picked" class="ik-hr-card ik-hr-day">
				<h2>{{ longDate(picked) }}</h2>
				<p v-for="l in lines(picked)" :key="l">{{ l }}</p>
			</section>
		</template>
	</main>`,
	data: () => {
		const today = C.isoDay(new Date());
		return { ym: today.slice(0, 7), data: null, error: "", picked: today, today, heads: ["Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min"] };
	},
	computed: {
		label() { return C.monthLabel(this.ym); },
		grid() { return C.weeks(this.ym); },
	},
	mounted() { this.load(); },
	methods: {
		rp: C.rupiah,
		longDate: C.longDate,
		day(d) { return (this.data && this.data.days[d]) || null; },
		mark(d) { return C.dayMark(this.day(d)) || "none"; },
		lines(d) {
			const x = this.day(d);
			if (!x) return ["Tidak ada catatan."];
			const out = [];
			if (x.holiday) out.push(x.holiday);
			if (x.leave) out.push(`Cuti: ${x.leave}`);
			if (x.in) out.push(`Masuk ${C.clock(x.in)}${x.late ? " (terlambat)" : ""}${x.wait ? ", menunggu persetujuan" : ""}`);
			for (const b of x.breaks || []) out.push(b.event + " " + C.clock(b.time) + " \u00b7 " + b.status);
			if (x.out) out.push(`Pulang ${C.clock(x.out)}`);
			else if (x.in && d < this.today) out.push("Pulang: Tidak check-out");
			return out;
		},
		aria(d) { return `${C.longDate(d)}: ${this.lines(d).join(", ")}`; },
		move(n) {
			this.ym = C.shiftMonth(this.ym, n);
			this.picked = this.today.startsWith(this.ym) ? this.today : null;
			this.load();
		},
		async load() {
			this.error = "";
			this.data = null;
			try {
				this.data = await get("month.month", { ym: this.ym });
			} catch (e) {
				this.error = e.message;
			}
		},
	},
};

const Notifikasi = {
	components: { Bar },
	template: `<main class="ik-hr-page">
		<Bar title="Notifikasi">
			<button v-if="rows && rows.length" type="button" class="ik-hr-bar-action" :disabled="clearing" @click="clearAll">Hapus semua</button>
		</Bar>
		<p v-if="error" class="ik-hr-error" role="alert">{{ error }}</p>
		<p v-else-if="rows && !rows.length" class="ik-hr-empty">Belum ada notifikasi. Kabar persetujuan absen, cuti, dan kasbon muncul di sini.</p>
		<ul v-else-if="rows" class="ik-hr-list">
			<li v-for="r in rows" :key="r.name" :class="{ 'is-unread': !r.read }"><p>{{ r.subject }}</p><span>{{ when(r.creation) }}</span></li>
		</ul>
		<p v-else class="ik-hr-empty">Memuat...</p>
	</main>`,
	data: () => ({ rows: null, error: "", clearing: false }),
	async mounted() {
		try {
			this.rows = await call("api.notifications");
			if (this.rows.some((r) => !r.read)) {
				await call("api.mark_notifications_read", {});
				this.rows.forEach((r) => { r.read = 1; });
			}
			loadToday();
		} catch (e) {
			this.error = e.message;
		}
	},
	methods: {
		when: (v) => `${C.longDate(v)}, ${C.clock(v)}`,
		async clearAll() {
			if (!confirm("Hapus semua notifikasi?")) return;
			this.clearing = true;
			try {
				await call("api.clear_notifications", {});
				this.rows = [];
				loadToday();
				toast("Semua notifikasi dihapus.");
			} catch (e) {
				toast(e.message || "Gagal menghapus notifikasi.");
			} finally {
				this.clearing = false;
			}
		},
	},
};

const Profil = {
	components: { Bar, Icon },
	template: `<main class="ik-hr-page">
		<Bar title="Profil" :back="false"/>
		<p v-if="error" class="ik-hr-error" role="alert">{{ error }}</p>
		<section v-if="p" class="ik-hr-card ik-hr-me">
			<div class="ik-hr-avatar" aria-hidden="true"><img v-if="p.image" :src="p.image" alt="">{{ p.image ? "" : initials }}</div>
			<div><h2>{{ p.employee_name }}</h2><p>{{ p.designation || p.name }}</p></div>
		</section>
		<dl v-if="p" class="ik-hr-card ik-hr-facts">
			<template v-for="f in facts" :key="f[0]"><dt>{{ f[0] }}</dt><dd>{{ f[1] || "-" }}</dd></template>
		</dl>
		<section class="ik-hr-card ik-hr-settings">
			<label class="ik-hr-toggle"><Icon name="bell"/>Notifikasi
				<input type="checkbox" role="switch" :checked="pushOn" :disabled="pushBusy || !pushSupported" :aria-label="pushOn ? 'Matikan notifikasi' : 'Aktifkan notifikasi'" @change="togglePush">
			</label>
			<label><Icon name="moon"/>Mode gelap
				<select v-model="theme"><option value="auto">Ikuti HP</option><option value="light">Mati</option><option value="dark">Nyala</option></select>
			</label>
			<button type="button" @click="openPw"><Icon name="lock"/>Ganti password<Icon name="chevron"/></button>
			<button type="button" @click="logout"><Icon name="logout"/>Keluar</button>
		</section>
		<div v-if="pwOpen" class="ik-hr-sheet" @click.self="closePw" @keydown.esc="closePw">
			<div role="dialog" aria-modal="true" aria-labelledby="ik-pw-title">
				<h2 id="ik-pw-title">Ganti password</h2>
				<form class="ik-hr-form" @submit.prevent="savePw" novalidate>
					<label>Password lama<input type="password" v-model="pw.old" autocomplete="current-password" required></label>
					<label>Password baru<input type="password" v-model="pw.next" autocomplete="new-password" required></label>
					<label>Konfirmasi password baru<input type="password" v-model="pw.confirm" autocomplete="new-password" required></label>
					<p v-if="pwError" class="ik-hr-error" role="alert">{{ pwError }}</p>
					<div class="ik-hr-actions">
						<button type="button" class="ik-hr-ghost" :disabled="pwBusy" @click="closePw">Batal</button>
						<button type="submit" class="ik-hr-primary" :disabled="pwBusy">{{ pwBusy ? "Menyimpan..." : "Simpan" }}</button>
					</div>
				</form>
			</div>
		</div>
	</main>`,
	data: () => ({ p: null, error: "", pushSupported: Push.supported(), pushOn: Push.isEnabled(), pushBusy: false, pwOpen: false, pwBusy: false, pwError: "", pw: { old: "", next: "", confirm: "" } }),
	computed: {
		initials() { return C.initials(this.p && this.p.employee_name); },
		facts() {
			const p = this.p;
			return [["ID karyawan", p.name], ["Departemen", p.department], ["Atasan", p.reports_to], ["Mulai bekerja", C.longDate(p.date_of_joining)], ["Email", p.company_email || p.user], ["No. HP", p.cell_number]];
		},
		theme: {
			get: () => state.theme,
			set(v) {
				state.theme = v;
				localStorage.setItem(C.THEME_KEY, v);
				applyTheme();
			},
		},
	},
	async mounted() {
		try {
			this.p = await call("api.profile");
		} catch (e) {
			this.error = e.message;
		}
	},
	methods: {
		async togglePush(event) {
			const want = event.target.checked;
			this.pushBusy = true;
			try {
				if (want) {
					const ok = await Push.enable();
					this.pushOn = Boolean(ok);
					event.target.checked = this.pushOn;
					if (ok) toast("Notifikasi aktif.");
				} else {
					await Push.disable();
					this.pushOn = false;
					toast("Notifikasi dimatikan.");
				}
			} catch (e) {
				event.target.checked = this.pushOn;
				toast(e.message || "Gagal mengubah notifikasi.");
			} finally {
				this.pushBusy = false;
			}
		},
		openPw() {
			this.pw = { old: "", next: "", confirm: "" };
			this.pwError = "";
			this.pwOpen = true;
		},
		closePw() {
			if (this.pwBusy) return;
			this.pwOpen = false;
			this.pwError = "";
		},
		async savePw() {
			if (!this.pw.old || !this.pw.next || !this.pw.confirm) return (this.pwError = "Lengkapi semua kolom password.");
			if (this.pw.next !== this.pw.confirm) return (this.pwError = "Konfirmasi password baru tidak cocok.");
			this.pwBusy = true;
			this.pwError = "";
			try {
				const res = await call("api.change_password", { old_password: this.pw.old, new_password: this.pw.next });
				if (res && res.csrf_token) window.csrf_token = res.csrf_token;
				this.pwOpen = false;
				this.pw = { old: "", next: "", confirm: "" };
				toast("Password berhasil diubah.");
			} catch (e) {
				this.pwError = e.message;
			} finally {
				this.pwBusy = false;
			}
		},
		async logout() {
			await Push.disable().catch(() => {});
			await call("/api/method/logout", {}).catch(() => {});
			location.href = C.BASE;
		},
	},
};

const TABS = [
	{ name: "", label: "Beranda", icon: "home" },
	{ name: "rekap", label: "Rekap", icon: "chart" },
	{ name: "absen", label: "Absen", icon: "scan", main: true },
	{ name: "aktivitas", label: "Aktivitas", icon: "activity" },
	{ name: "profil", label: "Profil", icon: "user" },
];
const SCREENS = { "": Home, absen: Absen, rekap: Rekap, aktivitas: Aktivitas, profil: Profil, notifikasi: Notifikasi, slip: Slip, persetujuan: Persetujuan, tim: Tim };

const App = {
	components: { Icon, RequestPage },
	template: `<RequestPage v-if="form" :kind="name"/>
	<component v-else :is="screen"/>
	<p v-if="toastText" class="ik-hr-toast" role="status">{{ toastText }}</p>
	<nav class="ik-hr-tabs" aria-label="Navigasi utama">
		<a v-for="t in tabs" :key="t.name" :href="href(t.name)" :class="{ 'is-main': t.main }" :aria-current="name === t.name ? 'page' : null" @click.prevent="go(t.name)">
			<span><Icon :name="t.icon"/></span>{{ t.label }}
		</a>
	</nav>`,
	setup() {
		loadToday();
		Push.init((payload) => {
			const d = (payload && payload.data) || {};
			const text = [d.title, d.body].filter(Boolean).join(": ");
			if (text) toast(text);
			loadToday();
		});
		const name = computed(() => state.route.name);
		return {
			tabs: TABS, go, name, href: path,
			form: computed(() => Boolean(C.FORMS[name.value])),
			screen: computed(() => SCREENS[name.value] || Home),
			toastText: computed(() => state.toast),
		};
	},
};

createApp(App).mount("#app");

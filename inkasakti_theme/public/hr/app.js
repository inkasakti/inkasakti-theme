// Inkasakti HR v2: the mobile app served at /hrms by inkasakti_theme/hr/shell.py. Data and rules stay in HRMS;
// this file only draws the screens. Vue comes from public/vendor/vue through the import map in shell.py.
import { createApp, reactive, computed, onMounted, onUnmounted } from "vue";
import * as C from "./core.js";
import { ICONS } from "./icons.js";

const boot = window.ik_boot || {};
const API = "/api/method/inkasakti_theme.hr.api.";

async function call(method, body) {
	const r = await fetch(method.startsWith("/") ? method : API + method, {
		method: body ? "POST" : "GET",
		headers: { "Content-Type": "application/json", Accept: "application/json", "X-Frappe-CSRF-Token": window.csrf_token || "" },
		body: body ? JSON.stringify(body) : undefined,
	});
	const data = await r.json().catch(() => ({}));
	if (!r.ok) throw new Error((window.ik_selfie_core && window.ik_selfie_core.serverMessages(data)[0]) || "Tidak bisa terhubung ke server. Coba lagi.");
	return data.message;
}

const state = reactive({ route: C.route(location.pathname), today: null, error: "", done: null, more: false, theme: localStorage.getItem(C.THEME_KEY) || "auto" });
const dark = window.matchMedia("(prefers-color-scheme: dark)");
const applyTheme = () => (document.documentElement.dataset.ikTheme = C.theme(state.theme, dark.matches));
dark.addEventListener("change", applyTheme);
applyTheme();

function go(name) {
	history.pushState({}, "", name ? `${C.BASE}/${name}` : C.BASE);
	state.route = { name };
	window.scrollTo(0, 0);
}
window.addEventListener("popstate", () => (state.route = C.route(location.pathname)));

async function loadToday() {
	try {
		state.today = await call("today");
		state.error = "";
	} catch (e) {
		state.error = e.message;
	}
}

const Icon = { props: ["name"], template: `<span class="ik-hr-icon" v-html="svg"></span>`, computed: { svg() { return ICONS[this.name] || ""; } } };

const Login = {
	template: `<main class="ik-hr-login">
		<img src="/assets/inkasakti_theme/hrms/icon-192.png" alt="" width="64" height="64">
		<h1>Inkasakti HR</h1>
		<form @submit.prevent="submit">
			<label>Email<input v-model.trim="usr" type="email" autocomplete="username" required></label>
			<label>Password<input v-model="pwd" type="password" autocomplete="current-password" required></label>
			<p v-if="error" class="ik-hr-error" role="alert">{{ error }}</p>
			<button class="ik-hr-primary" :disabled="busy">{{ busy ? "Masuk..." : "Masuk" }}</button>
		</form>
		<a href="/login#forgot">Lupa password?</a>
	</main>`,
	data: () => ({ usr: "", pwd: "", error: "", busy: false }),
	methods: {
		async submit() {
			this.busy = true;
			this.error = "";
			try {
				await call("/api/method/login", { usr: this.usr, pwd: this.pwd });
				location.reload();
			} catch {
				this.error = "Email atau password salah.";
				this.busy = false;
			}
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
				<div v-for="s in sides" :key="s.label" :class="'is-' + s.tone"><p>{{ s.label }}</p><strong>{{ s.time }}</strong><span>{{ s.text }}</span></div>
			</div>
			<button class="ik-hr-primary" type="button" @click="go('absen')"><Icon name="scan"/>{{ action }} sekarang</button>
		</section>
		<nav class="ik-hr-grid" aria-label="Menu">
			<component :is="m.href ? 'a' : 'button'" v-for="m in menu" :key="m.id" :href="m.href" :type="m.href ? null : 'button'" @click="m.action && act(m.action)">
				<span class="ik-hr-tile"><Icon :name="m.icon"/></span>{{ m.label }}
			</component>
		</nav>
		<div v-if="more" class="ik-hr-sheet" @click.self="more = false">
			<div role="dialog" aria-modal="true" aria-label="Menu lainnya">
				<a v-for="m in moreMenu" :key="m.id" :href="m.href"><span class="ik-hr-tile"><Icon :name="m.icon"/></span>{{ m.label }}<Icon name="chevron"/></a>
				<button type="button" class="ik-hr-ghost" @click="more = false">Tutup</button>
			</div>
		</div>
	</div>`,
	setup() {
		const t = computed(() => state.today);
		return {
			t, go, menu: C.MENU, moreMenu: C.MORE,
			error: computed(() => state.error),
			more: computed({ get: () => state.more, set: (v) => (state.more = v) }),
			initials: computed(() => C.initials(t.value && t.value.employee_name)),
			longDate: computed(() => C.longDate(t.value && t.value.date)),
			badge: computed(() => C.badge(t.value ? t.value.unread : 0)),
			action: computed(() => C.actionLabel(t.value && t.value.next_action)),
			sides: computed(() => [
				{ label: "Masuk", ...C.entry(t.value && t.value.check_in) },
				{ label: "Pulang", ...C.entry(t.value && t.value.check_out) },
			]),
			reload: loadToday,
			act(a) {
				if (a === "more") state.more = true;
				if (a === "kasbon" && window.ik_kasbon) window.ik_kasbon.open();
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
			<button class="ik-hr-primary" type="button" @click="open"><Icon name="scan"/>Ambil swafoto</button>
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
			timer = setInterval(() => (tick.now = C.nowClock(new Date())), 1000);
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
			open: () => window.ik_selfie && window.ik_selfie.open(),
			back() {
				state.done = null;
				go("");
			},
		};
	},
};

const Soon = {
	props: ["title"],
	template: `<main class="ik-hr-page"><h1>{{ title }}</h1><p>Layar ini hadir di tahap berikutnya. Sementara, buka lewat app lama.</p>
		<a class="ik-hr-ghost" href="${C.legacy("home")}">Buka app lama</a></main>`,
};

const Notifikasi = {
	components: { Icon },
	template: `<main class="ik-hr-page">
		<header class="ik-hr-bar"><button type="button" @click="go('')" aria-label="Kembali"><Icon name="back"/></button><h1>Notifikasi</h1></header>
		<p v-if="error" class="ik-hr-error" role="alert">{{ error }}</p>
		<p v-else-if="rows && !rows.length" class="ik-hr-empty">Belum ada notifikasi. Kabar persetujuan absen, cuti, dan kasbon muncul di sini.</p>
		<ul v-else-if="rows" class="ik-hr-list">
			<li v-for="r in rows" :key="r.name" :class="{ 'is-unread': !r.read }"><p>{{ r.subject }}</p><span>{{ when(r.creation) }}</span></li>
		</ul>
		<p v-else class="ik-hr-empty">Memuat...</p>
	</main>`,
	data: () => ({ rows: null, error: "" }),
	async mounted() {
		try {
			this.rows = await call("notifications");
			if (this.rows.some((r) => !r.read)) await call("/api/method/hrms.api.mark_all_notifications_as_read", {});
			loadToday();
		} catch (e) {
			this.error = e.message;
		}
	},
	methods: { go, when: (v) => `${C.longDate(v)}, ${C.clock(v)}` },
};

const Profil = {
	components: { Icon },
	template: `<main class="ik-hr-page">
		<header class="ik-hr-bar"><h1>Profil</h1></header>
		<p v-if="error" class="ik-hr-error" role="alert">{{ error }}</p>
		<section v-if="p" class="ik-hr-card ik-hr-me">
			<div class="ik-hr-avatar" aria-hidden="true"><img v-if="p.image" :src="p.image" alt="">{{ p.image ? "" : initials }}</div>
			<div><h2>{{ p.employee_name }}</h2><p>{{ p.designation || p.name }}</p></div>
		</section>
		<dl v-if="p" class="ik-hr-card ik-hr-facts">
			<template v-for="f in facts" :key="f[0]"><dt>{{ f[0] }}</dt><dd>{{ f[1] || "-" }}</dd></template>
		</dl>
		<section class="ik-hr-card ik-hr-settings">
			<label><Icon name="moon"/>Mode gelap
				<select v-model="theme"><option value="auto">Ikuti HP</option><option value="light">Mati</option><option value="dark">Nyala</option></select>
			</label>
			<a href="/update-password"><Icon name="lock"/>Ganti password<Icon name="chevron"/></a>
			<button type="button" @click="logout"><Icon name="logout"/>Keluar</button>
		</section>
	</main>`,
	data: () => ({ p: null, error: "" }),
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
			this.p = await call("profile");
		} catch (e) {
			this.error = e.message;
		}
	},
	methods: {
		async logout() {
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

const App = {
	components: { Icon, Login, Home, Absen, Soon, Notifikasi, Profil },
	template: `<Login v-if="guest"/>
	<template v-else>
		<Home v-if="name === ''"/>
		<Absen v-else-if="name === 'absen'"/>
		<Notifikasi v-else-if="name === 'notifikasi'"/>
		<Profil v-else-if="name === 'profil'"/>
		<Soon v-else-if="name === 'rekap'" title="Rekap"/>
		<Soon v-else title="Aktivitas"/>
		<nav class="ik-hr-tabs" aria-label="Navigasi utama">
			<a v-for="t in tabs" :key="t.name" :href="href(t.name)" :class="{ 'is-main': t.main }" :aria-current="name === t.name ? 'page' : null" @click.prevent="go(t.name)">
				<span><Icon :name="t.icon"/></span>{{ t.label }}
			</a>
		</nav>
	</template>`,
	setup() {
		const guest = !boot.user || boot.user === "Guest";
		if (!guest) loadToday();
		return { guest, tabs: TABS, go, name: computed(() => state.route.name), href: (n) => (n ? `${C.BASE}/${n}` : C.BASE) };
	},
};

// an old HRMS path such as /hrms/leave-application/new opened as v2: send it to the old app
if (state.route.legacy) location.replace(location.pathname + "?v1=1");
else createApp(App).mount("#app");

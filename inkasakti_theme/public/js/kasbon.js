// Kasbon screen in the HR app (/hrms). Added to the page by inject.py, after selfie_core.js.
//
// Takes over the home screen's "Request an Advance" quick link (the company uses kasbon, not advances):
// apply for a kasbon, see your own kasbon, and approve or reject your team's. Server: inkasakti_theme.kasbon.api.
// Text is Indonesian: every employee account uses Indonesian.
(function () {
	const MAX = 36;
	const PAYDAY = 28; // same as PAYDAY in inkasakti_theme/kasbon/api.py
	const MONTHS = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"];

	const digits = (s) => String(s == null ? "" : s).replace(/\D/g, "");
	const parseAmount = (s) => Number(digits(s) || 0);
	const rupiah = (n) => "Rp" + Math.round(Number(n) || 0).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ".");

	// same split as inkasakti_theme/kasbon/schedule.py; the server decides, this is only for the screen
	function preview(amount, installments) {
		const n = Number(installments);
		if (!(amount > 0)) return { error: "Isi jumlah kasbon." };
		if (!Number.isInteger(n) || n < 1 || n > MAX) return { error: `Cicilan 1 sampai ${MAX} kali.` };
		const each = Math.floor(amount / n);
		if (each === 0) return { error: "Cicilan terlalu kecil." };
		const last = amount - each * (n - 1);
		const text = n === 1 ? `Dipotong sekali ${rupiah(amount)}` : each === last ? `${n} × ${rupiah(each)} per bulan` : `${n - 1} × ${rupiah(each)}, terakhir ${rupiah(last)}`;
		return { each, last, text };
	}

	function nextMonth(today) {
		const d = new Date(today.getFullYear(), today.getMonth() + 1, 1);
		return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
	}

	// "2027-01" -> "28 Jan 2027"
	function paydayLabel(month) {
		const m = /^(\d{4})-(\d{2})$/.exec(month || "");
		return m ? `${PAYDAY} ${MONTHS[Number(m[2]) - 1]} ${m[1]}` : "";
	}

	function statusLabel(row) {
		if (row.docstatus === 0) return { text: "Menunggu persetujuan", tone: "wait" };
		if (row.status === "Ditolak") return { text: "Ditolak", tone: "bad" };
		if (row.repayment_status === "Lunas") return { text: "Lunas", tone: "ok" };
		return { text: `Sisa ${rupiah(row.outstanding_amount)}`, tone: "wait" };
	}

	const shouldIntercept = (target) => !!(target && typeof target.closest === "function" && target.closest('a[href$="/employee-advances/new"]'));
	const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

	window.ik_kasbon_core = { MAX, PAYDAY, paydayLabel, parseAmount, rupiah, preview, nextMonth, statusLabel, shouldIntercept, esc };
	if (typeof document === "undefined") return; // Node tests load only the helpers above

	const API = "/api/method/inkasakti_theme.kasbon.api.";
	const messages = (data) => (window.ik_selfie_core ? window.ik_selfie_core.serverMessages(data) : []);

	async function call(method, body) {
		const response = await fetch(API + method, {
			method: body ? "POST" : "GET",
			credentials: "same-origin",
			headers: { "Content-Type": "application/json", Accept: "application/json", "X-Frappe-CSRF-Token": window.csrf_token || "" },
			body: body ? JSON.stringify(body) : undefined,
		});
		const data = await response.json().catch(() => ({}));
		if (!response.ok) throw new Error(messages(data).join(" ") || "Gagal. Periksa koneksi lalu coba lagi.");
		return data.message;
	}

	let root = null;
	let lastFocus = null;
	const $ = (sel) => root.querySelector(sel);

	function toast(text) {
		const el = Object.assign(document.createElement("div"), { className: "ik-toast", textContent: text });
		el.setAttribute("role", "status");
		document.body.appendChild(el);
		setTimeout(() => el.remove(), 3500);
	}

	function build() {
		root = document.createElement("div");
		root.className = "ik-ksb";
		root.setAttribute("role", "dialog");
		root.setAttribute("aria-modal", "true");
		root.setAttribute("aria-labelledby", "ik-ksb-title");
		const options = Array.from({ length: MAX }, (_, i) => `<option value="${i + 1}">${i + 1} kali</option>`).join("");
		root.innerHTML = `
			<header><h2 id="ik-ksb-title">Kasbon</h2><button type="button" class="ik-ksb-close" aria-label="Tutup">&times;</button></header>
			<div class="ik-ksb-body">
				<form class="ik-ksb-card ik-ksb-form" novalidate>
					<h3>Ajukan kasbon</h3>
					<label>Jumlah<input name="amount" inputmode="numeric" autocomplete="off" placeholder="Rp0" required></label>
					<div class="ik-ksb-row">
						<label>Dicicil berapa kali<select name="installments">${options}</select></label>
						<label>Mulai potong gaji<input name="month" type="month" required></label>
					</div>
					<label>Keperluan<textarea name="reason" rows="2" maxlength="500" required></textarea></label>
					<p class="ik-ksb-preview" aria-live="polite"></p>
					<button type="submit" class="ik-ksb-primary">Ajukan kasbon</button>
				</form>
				<section class="ik-ksb-team" hidden><h3>Perlu persetujuan Anda</h3><ul></ul></section>
				<section class="ik-ksb-mine"><h3>Kasbon saya</h3><ul></ul></section>
			</div>`;
		const form = $(".ik-ksb-form");
		form.month.value = nextMonth(new Date());
		form.amount.addEventListener("input", () => {
			const n = parseAmount(form.amount.value);
			form.amount.value = n ? rupiah(n) : "";
			refreshPreview();
		});
		form.installments.addEventListener("change", refreshPreview);
		form.month.addEventListener("change", refreshPreview);
		form.addEventListener("submit", submit);
		$(".ik-ksb-close").addEventListener("click", close);
		root.addEventListener("click", (e) => {
			const btn = e.target.closest("[data-decide]");
			if (btn) decide(btn);
		});
		root.addEventListener("keydown", (e) => e.key === "Escape" && close());
		document.body.appendChild(root);
	}

	function refreshPreview() {
		const form = $(".ik-ksb-form");
		const p = preview(parseAmount(form.amount.value), form.installments.value);
		const el = $(".ik-ksb-preview");
		const start = paydayLabel(form.month.value);
		el.textContent = form.amount.value ? p.error || (start ? `${p.text}, mulai gajian ${start}` : p.text) : "";
		el.dataset.tone = p.error ? "bad" : "";
	}

	function render(data) {
		const mine = $(".ik-ksb-mine ul");
		mine.innerHTML = data.mine.length
			? data.mine.map((r) => {
				const s = statusLabel(r);
				return `<li><div><b>${rupiah(r.amount)}</b> · ${r.installments}× cicilan<small>${esc(r.reason)}</small></div><span class="ik-ksb-tag" data-tone="${s.tone}">${esc(s.text)}</span></li>`;
			}).join("")
			: `<li class="ik-ksb-empty">Belum ada kasbon.</li>`;
		$(".ik-ksb-team").hidden = !data.team.length;
		$(".ik-ksb-team ul").innerHTML = data.team.map((r) => `
			<li class="ik-ksb-ask"><div><b>${esc(r.employee_name)}</b> · ${rupiah(r.amount)} · ${r.installments}×<small>${esc(r.reason)}</small></div>
			<div class="ik-ksb-actions">
				<button type="button" data-decide="reject" data-name="${esc(r.name)}">Tolak</button>
				<button type="button" class="ik-ksb-primary" data-decide="approve" data-name="${esc(r.name)}">Setujui</button>
			</div></li>`).join("");
	}

	async function load() {
		try {
			render(await call("overview"));
		} catch (e) {
			$(".ik-ksb-mine ul").innerHTML = `<li class="ik-ksb-empty">${esc(e.message)}</li>`;
		}
	}

	async function submit(event) {
		event.preventDefault();
		const form = event.currentTarget;
		const amount = parseAmount(form.amount.value);
		const p = preview(amount, form.installments.value);
		const reason = form.reason.value.trim();
		const problem = p.error || (!form.month.value && "Pilih bulan mulai potong gaji.") || (!reason && "Tulis keperluan kasbon.");
		if (problem) {
			$(".ik-ksb-preview").textContent = problem;
			$(".ik-ksb-preview").dataset.tone = "bad";
			return;
		}
		const button = form.querySelector("button[type=submit]");
		button.disabled = true;
		try {
			await call("apply", { amount, installments: Number(form.installments.value), month: form.month.value, reason });
			form.reset();
			form.month.value = nextMonth(new Date());
			refreshPreview();
			toast("Kasbon terkirim, menunggu persetujuan atasan");
			await load();
		} catch (e) {
			$(".ik-ksb-preview").textContent = e.message;
			$(".ik-ksb-preview").dataset.tone = "bad";
		} finally {
			button.disabled = false;
		}
	}

	async function decide(button) {
		const approve = button.dataset.decide === "approve";
		if (!approve && !window.confirm("Tolak kasbon ini?")) return;
		button.closest("li").querySelectorAll("button").forEach((b) => (b.disabled = true));
		try {
			await call("review", { name: button.dataset.name, decision: button.dataset.decide });
			toast(approve ? "Kasbon disetujui" : "Kasbon ditolak");
		} catch (e) {
			toast(e.message);
		}
		await load();
	}

	function open() {
		lastFocus = document.activeElement;
		if (!root) build();
		root.hidden = false;
		document.documentElement.classList.add("ik-ksb-open");
		$(".ik-ksb-close").focus();
		load();
	}

	function close() {
		if (!root || root.hidden) return;
		root.hidden = true;
		document.documentElement.classList.remove("ik-ksb-open");
		if (lastFocus && lastFocus.focus) lastFocus.focus();
	}

	document.addEventListener(
		"click",
		(event) => {
			if (!shouldIntercept(event.target)) return;
			event.preventDefault();
			event.stopImmediatePropagation();
			open();
		},
		true,
	);
	window.ik_kasbon = { open, close };
})();

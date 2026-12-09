// Home screen: greeting, shortcuts and figures above Frappe's app tiles, plus the side menu.
// What is shown comes from config.js; this file only decides who may see it and draws it.
(function () {
	const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
	const t = (s, args) => (typeof __ === "function" ? __(s, args) : s);
	const icon = (name) => window.ik_icons.svg(name);

	// Keep items the user may see: permission on the doctype, and the app installed when one is named.
	function filter(items, ctx) {
		return items.filter((item) => {
			if (item.app && !ctx.has_app(item.app)) return false;
			if (!item.doctype) return true;
			return item.perm === "create" ? ctx.can_create(item.doctype) : ctx.can_read(item.doctype);
		});
	}

	// "today" in a filter becomes the given date (YYYY-MM-DD).
	function resolve_filters(filters, today) {
		return Object.fromEntries(Object.entries(filters).map(([k, v]) => [k, v === "today" ? today : v]));
	}

	function brand_html(brand) {
		const inner = brand.sidebar_logo
			? `<img class="ik-brand-logo" src="${esc(brand.sidebar_logo)}" alt="${esc(brand.name)}">`
			: `<img class="ik-brand-mark" src="${esc(brand.mark)}" alt=""><b>${esc(brand.name)}</b>`;
		return `<a class="ik-brand" href="/desk">${inner}</a>`;
	}

	function sidebar_html(config, ctx) {
		const groups = config.MENU.map((group) => {
			const links = filter(group.links, ctx);
			if (!links.length) return "";
			return `<details name="ik-menu"><summary>${icon(group.icon)}<span>${esc(t(group.title))}</span>${icon("chevron")}</summary>
				<div>${links.map((l) => `<a href="${esc(l.route)}">${esc(t(l.label))}</a>`).join("")}</div></details>`;
		}).join("");
		return `<aside class="ik-side" aria-label="${esc(t("Main menu"))}">
			${brand_html(config.BRAND)}
			<nav>
				<a class="ik-item ik-pillar active" href="/desk" aria-current="page">${icon("home")}<span>${esc(t("Home"))}</span></a>
				<button type="button" class="ik-item ik-to-apps">${icon("grid")}<span>${esc(t("Applications"))}</span></button>
				${groups}
				<hr>
				${ctx.has_app("helpdesk") ? `<a class="ik-item" href="/helpdesk">${icon("help")}<span>${esc(t("Help and support"))}</span></a>` : ""}
				<button type="button" class="ik-item ik-out">${icon("logout")}<span>${esc(t("Log out"))}</span></button>
			</nav>
		</aside>`;
	}

	function home_html(config, ctx, user) {
		const shortcuts = filter(config.SHORTCUTS, ctx);
		const figures = filter(config.FIGURES, ctx);
		return `<section class="ik-home">
			<header class="ik-hero">
				<a class="ik-face" href="/desk/user/${encodeURIComponent(user.id)}" aria-label="${esc(t("My profile"))}"><span>${esc(user.initials)}</span></a>
				<div class="ik-who">
					<p class="ik-date">${esc(user.date)}</p>
					<h2>${esc(user.greeting)}${user.first_name ? ", " + esc(user.first_name) : ""}</h2>
					<p class="ik-chips"><span>${esc(user.id)}</span></p>
				</div>
			</header>
			${shortcuts.length ? `<nav class="ik-actions" aria-label="${esc(t("Shortcuts"))}">${shortcuts.map((s) => `<a href="${esc(s.route)}">${icon(s.icon)}<span>${esc(t(s.label))}</span></a>`).join("")}</nav>` : ""}
			${figures.length ? `<div class="ik-figures">${figures.map((f, i) => `<a href="${esc(f.route)}" data-i="${i}" class="ik-figure ik-figure--${esc(f.tone)}"><span class="ik-figure-icon">${icon(f.icon)}</span><b>&ndash;</b><span>${esc(t(f.label))}</span></a>`).join("")}</div>` : ""}
			<h3 class="ik-apps-title">${esc(t("Applications"))}</h3>
		</section>`;
	}

	// Dark mode keeps Frappe's own look; the theme only draws in light mode.
	const should_render = (theme) => theme !== "dark";

	// ----- browser only below -----

	function frappe_ctx() {
		const can = (fn, doctype) => !frappe.model || typeof frappe.model[fn] !== "function" || frappe.model[fn](doctype);
		return {
			can_read: (d) => can("can_read", d),
			can_create: (d) => can("can_create", d),
			has_app: (app) => !!(frappe.boot && frappe.boot.versions && frappe.boot.versions[app]),
		};
	}

	function greeting() {
		const h = new Date().getHours();
		return h < 11 ? t("Good morning") : h < 15 ? t("Good afternoon") : h < 18 ? t("Good evening") : t("Good night");
	}

	function render() {
		try {
			const wrapper = $(".desktop-wrapper");
			if (!wrapper.length || !window.ik_config) return;
			if (!should_render(document.documentElement.dataset.theme)) return wrapper.find(".ik-home, .ik-side").remove();
			const config = window.ik_config;
			const ctx = frappe_ctx();
			const full = frappe.session.user_fullname || "";
			const user = {
				id: frappe.session.user,
				first_name: full.split(" ")[0],
				initials: frappe.get_abbr(full || frappe.session.user || "?"),
				greeting: greeting(),
				date: new Date().toLocaleDateString(frappe.boot.lang || undefined, { weekday: "long", day: "numeric", month: "long", year: "numeric" }),
			};

			wrapper.find(".ik-home, .ik-side").remove();
			const home = $(home_html(config, ctx, user));
			wrapper.find(".desktop-container").before(home);

			const side = $(sidebar_html(config, ctx));
			side.find(".ik-to-apps").on("click", () => home.find(".ik-apps-title")[0]?.scrollIntoView({ block: "start" }));
			side.find(".ik-out").on("click", () => frappe.app.logout());
			wrapper.append(side);

			const today = frappe.datetime.get_today();
			filter(config.FIGURES, ctx).forEach((f, i) => {
				Promise.resolve(frappe.db.count(f.doctype, { filters: resolve_filters(f.filters, today) }))
					.then((n) => home.find(`[data-i="${i}"] b`).text(Number(n || 0).toLocaleString(frappe.boot.lang || undefined)))
					.catch(() => home.find(`[data-i="${i}"]`).remove());
			});
			identity(home);
		} catch (e) {
			// the theme must never break the desk
			console.warn("inkasakti_theme home", e);
		}
	}

	// Photo from the user profile, else the linked employee; job title and department as chips.
	function identity(home) {
		const show = (url) => {
			if (!url || home.find(".ik-face img").length) return;
			const img = new Image();
			img.alt = "";
			img.onload = () => home.find(".ik-face").addClass("has-photo").prepend(img);
			img.src = encodeURI(url);
		};
		show(frappe.user_info().image);
		Promise.resolve(frappe.db.get_value("Employee", { user_id: frappe.session.user, status: "Active" }, ["name", "designation", "department", "image"]))
			.then((r) => {
				const employee = r && r.message;
				if (!employee || !employee.name) return;
				show(employee.image);
				const chips = [employee.designation, (employee.department || "").replace(/ - [^-]+$/, "")].filter(Boolean);
				if (chips.length) home.find(".ik-chips").html(chips.map((c) => `<span>${esc(c)}</span>`).join(""));
			})
			.catch(() => {});
	}

	window.ik_home = { filter, resolve_filters, sidebar_html, home_html, should_render, render };
	if (typeof $ === "function" && typeof document !== "undefined") {
		$(document).on("desktop_screen", () => setTimeout(render, 0));
	}
})();

// Header with live figures and shortcuts above each module page and dashboard. Data: ik_config.MODULES.
(function () {
	const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
	const t = (s) => (typeof __ === "function" ? __(s) : s);
	const slug = (doctype) => doctype.toLowerCase().replace(/ /g, "-");
	const href = (route) => (route.startsWith("/") ? route : "/desk/" + route.split("/").map(encodeURIComponent).join("/"));

	function list_url(doctype, filters) {
		const query = Object.entries(filters || {})
			.map(([k, v]) => `${k}=${encodeURIComponent(Array.isArray(v) ? JSON.stringify(v) : v)}`)
			.join("&");
		return `/desk/${slug(doctype)}${query ? "?" + query : ""}`;
	}

	const action_url = (a) => (a.route ? href(a.route) : a.create ? `/desk/${slug(a.doctype)}/new` : `/desk/${slug(a.doctype)}`);

	function module_for(name) {
		const config = window.ik_config;
		const key = config.ALIAS[name];
		return key ? config.MODULES[key] : null;
	}

	// HTML for one workspace, or null when the workspace has no header.
	function build(name, ctx) {
		const module = module_for(name);
		if (!module) return null;
		const filter = window.ik_home.filter;
		const figures = filter(module.figures, ctx);
		const actions = filter(module.actions.map((a) => ({ ...a, perm: a.create ? "create" : "read" })), ctx);
		const title = name === "Home" || name === "Welcome Workspace" ? t(module.title) : t(name);
		return `<section class="ik-module" data-module="${esc(name)}">
			<div class="ik-module-head">
				<span class="ik-module-icon">${window.ik_icons.svg(module.icon)}</span>
				<div><h2>${esc(title)}</h2><p>${esc(t(module.subtitle))}</p></div>
				<nav>${actions.map((a) => `<a href="${esc(action_url(a))}">${esc(t(a.label))}</a>`).join("")}</nav>
			</div>
			${figures.length ? `<div class="ik-module-figures">${figures.map((f, i) => `<a data-i="${i}" href="${esc(f.route ? href(f.route) : list_url(f.doctype, f.filters))}"><b>&ndash;</b><span>${esc(t(f.label))}</span></a>`).join("")}</div>` : ""}
		</section>`;
	}

	// ----- browser only below -----

	function current() {
		const route = (frappe.get_route && frappe.get_route()) || [];
		if (route[0] === "Workspaces") return route[1] === "private" ? route[2] : route[1];
		if (route[0] === "dashboard-view") return route[1];
		return null;
	}

	function frappe_ctx() {
		const can = (fn, doctype) => !frappe.model || typeof frappe.model[fn] !== "function" || frappe.model[fn](doctype);
		return {
			can_read: (d) => can("can_read", d),
			can_create: (d) => can("can_create", d),
			has_app: (app) => !!(frappe.boot && frappe.boot.versions && frappe.boot.versions[app]),
		};
	}

	function render() {
		try {
			const name = current();
			if (!name) return;
			const target = $(".page-container:visible .layout-main-section").first();
			if (!target.length) return;
			const existing = target.children(".ik-module");
			if (!window.ik_home.should_render(document.documentElement.dataset.theme)) return existing.remove();
			if (existing.attr("data-module") === name) return;
			existing.remove();
			const ctx = frappe_ctx();
			const html = build(name, ctx);
			if (!html) return;
			const node = $(html);
			target.prepend(node);
			const module = module_for(name);
			window.ik_home.filter(module.figures, ctx).forEach((f, i) => {
				Promise.resolve(frappe.db.count(f.doctype, { filters: f.filters }))
					.then((n) => node.find(`[data-i="${i}"] b`).text(Number(n || 0).toLocaleString(frappe.boot.lang || undefined)))
					.catch(() => node.find(`[data-i="${i}"]`).remove());
			});
		} catch (e) {
			// the theme must never break a page
			console.warn("inkasakti_theme module", e);
		}
	}

	window.ik_module = { build, render };
	if (typeof $ === "function" && typeof frappe !== "undefined") {
		// pages draw themselves after the route changes, so try a few times
		const schedule = () => [60, 400, 1200, 2500].forEach((ms) => setTimeout(render, ms));
		$(document).on("page-change", schedule);
		if (frappe.router && frappe.router.on) frappe.router.on("change", schedule);
		$(schedule);
	}
})();

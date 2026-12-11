// Home screen: greeting above Frappe's app tiles, with a link to the Inkasakti workspace.
// Figures, shortcuts and the menu are a Frappe Workspace with Number Cards, so Frappe counts and permission-checks them.
(function () {
	const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
	const t = (s, args) => (typeof __ === "function" ? __(s, args) : s);

	// The workspace with the figures, shortcuts and menu (inkasakti_theme/workspace/inkasakti).
	const WORKSPACE = { label: "Summary and menu", route: "/desk/inkasakti" };

	function home_html(user) {
		return `<section class="ik-home">
			<header class="ik-hero">
				<a class="ik-face" href="/desk/user/${encodeURIComponent(user.id)}" aria-label="${esc(t("My profile"))}"><span>${esc(user.initials)}</span></a>
				<div class="ik-who">
					<p class="ik-date">${esc(user.date)}</p>
					<h2>${esc(user.greeting)}${user.first_name ? ", " + esc(user.first_name) : ""}</h2>
					<p class="ik-chips"><span>${esc(user.id)}</span></p>
				</div>
			</header>
			<nav class="ik-actions" aria-label="${esc(t("Shortcuts"))}"><a href="${WORKSPACE.route}">${esc(t(WORKSPACE.label))}</a></nav>
			<h3 class="ik-apps-title">${esc(t("Applications"))}</h3>
		</section>`;
	}

	// Dark mode keeps Frappe's own look; the theme only draws in light mode.
	const should_render = (theme) => theme !== "dark";

	// ----- browser only below -----

	function greeting() {
		const h = new Date().getHours();
		return h < 11 ? t("Good morning") : h < 15 ? t("Good afternoon") : h < 18 ? t("Good evening") : t("Good night");
	}

	function render() {
		try {
			const wrapper = $(".desktop-wrapper");
			if (!wrapper.length) return;
			if (!should_render(document.documentElement.dataset.theme)) return wrapper.find(".ik-home").remove();
			const full = frappe.session.user_fullname || "";
			const user = {
				id: frappe.session.user,
				first_name: full.split(" ")[0],
				initials: frappe.get_abbr(full || frappe.session.user || "?"),
				greeting: greeting(),
				date: new Date().toLocaleDateString(frappe.boot.lang || undefined, { weekday: "long", day: "numeric", month: "long", year: "numeric" }),
			};

			wrapper.find(".ik-home").remove();
			const home = $(home_html(user));
			wrapper.find(".desktop-container").before(home);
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

	window.ik_home = { home_html, should_render, render };
	if (typeof $ === "function" && typeof document !== "undefined") {
		$(document).on("desktop_screen", () => setTimeout(render, 0));
	}
})();

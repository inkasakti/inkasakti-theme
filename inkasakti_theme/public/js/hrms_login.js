// Old HRMS sign-in page (/hrms/login): the field takes email, username or mobile number (System Settings allow all three),
// and a successful sign-in reloads /hrms so the server can serve the HR v2 app (inkasakti_theme/hr/shell.py).
(function () {
	const LABEL = "Email atau username";
	const send = window.fetch;
	window.fetch = async function (input, init) {
		const response = await send.apply(this, arguments);
		const url = typeof input === "string" ? input : input && input.url;
		if (response.ok && /\/api\/method\/login(\?|$)/.test(url || "")) location.replace("/hrms");
		return response;
	};

	function relabel() {
		const field = document.querySelector('input[autocomplete="username"]');
		if (!field || field.dataset.ikLabel) return;
		field.dataset.ikLabel = "1";
		field.placeholder = "nama@inkasakti.co.id atau username";
		const label = field.closest("label")?.querySelector("span"); // frappe-ui Input: <label><span>Email</span><div><input>
		if (label) label.textContent = LABEL;
		field.setAttribute("aria-label", LABEL);
	}
	new MutationObserver(relabel).observe(document.documentElement, { childList: true, subtree: true });
})();

// "Pasang aplikasi" button for the HR app (/hrms). Android and desktop Chrome can prompt; iPhone needs the Share menu.
// Loaded before the app signs in, so the user's language is not known yet: the text is Indonesian, like every employee account.
(function () {
	if (window.matchMedia("(display-mode: standalone)").matches || navigator.standalone) return;
	const asked = new URLSearchParams(location.search).has("install");
	let prompt = null;
	// also stops the browser's own pop-up from covering the sign-in form
	window.addEventListener("beforeinstallprompt", (e) => {
		e.preventDefault();
		e.stopImmediatePropagation();
		prompt = e;
	});

	function sheet() {
		const ios = /iphone|ipad|ipod/i.test(navigator.userAgent);
		const steps = ios
			? ["Buka halaman ini di Safari", "Ketuk tombol Bagikan", "Pilih Tambah ke Layar Utama, lalu Tambah"]
			: ["Buka halaman ini di Chrome", "Ketuk menu (tiga titik)", "Pilih Instal aplikasi atau Tambahkan ke layar utama"];
		const box = document.createElement("div");
		box.className = "ik-sheet";
		box.innerHTML = `<div role="dialog" aria-modal="true" aria-label="Pasang Inkasakti HR"><img src="/assets/inkasakti_theme/hrms/icon-192.png" alt=""><h2>Pasang Inkasakti HR</h2>
			<ol>${steps.map((s) => `<li>${s}</li>`).join("")}</ol><button type="button">Tutup</button></div>`;
		box.addEventListener("click", (e) => {
			if (e.target === box || e.target.tagName === "BUTTON") box.remove();
		});
		document.body.appendChild(box);
		box.querySelector("button").focus();
	}

	function install() {
		if (!prompt) return sheet();
		prompt.prompt();
		prompt = null;
	}

	document.addEventListener("DOMContentLoaded", () => {
		const button = document.createElement("button");
		button.type = "button";
		button.className = "ik-install";
		button.textContent = "Pasang aplikasi";
		button.addEventListener("click", install);
		document.body.appendChild(button);
		window.addEventListener("appinstalled", () => button.remove());
		if (asked) sheet();
	});
})();

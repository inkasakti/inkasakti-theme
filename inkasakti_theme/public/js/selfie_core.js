// Pure helpers for the selfie camera (no DOM, no camera), so they can be tested in Node.
// Text is Indonesian: every employee account uses Indonesian.
(function () {
	const TEXT = {
		loading: "Menyiapkan kamera...",
		noFace: "Posisikan wajah di dalam lingkaran. Foto diambil otomatis.",
		manyFaces: "Terlihat lebih dari satu wajah. Hanya satu orang yang boleh di depan kamera.",
		outside: "Masukkan seluruh wajah ke dalam lingkaran.",
		closer: "Dekatkan wajah ke kamera.",
		eyes: "Buka kedua mata dan pastikan terlihat.",
		straight: "Lihat lurus ke kamera, kepala tegak.",
		still: "Tahan posisi. Ada yang bergerak di depan kamera.",
		blurry: "Foto buram. Tahan posisi dan lihat ke kamera.",
		capturing: "Mengambil foto...",
		review: "Periksa foto Anda, lalu kirim.",
		sending: "Mengirim...",
		manual: "Panduan wajah tidak tersedia. Tekan tombol untuk memotret.",
		locating: "Mencari lokasi...",
		located: "Lokasi ditemukan",
		noLocation: "Lokasi tidak tersedia",
		network: "Koneksi bermasalah. Coba lagi.",
		failed: "Absen gagal. Coba lagi.",
	};

	const shouldIntercept = (target) => !!(target && typeof target.closest === "function" && target.closest("#open-checkin-modal"));
	const nextLabel = (action) => (action === "OUT" ? "Check-out" : "Check-in");
	const successMessage = (action) => `${nextLabel(action)} berhasil`;

	function messageFor(error) {
		const name = error && error.name;
		if (name === "NotAllowedError" || name === "SecurityError") return "Izinkan akses kamera untuk situs ini di pengaturan browser, lalu coba lagi.";
		if (name === "NotFoundError" || name === "OverconstrainedError") return "HP ini tidak menemukan kamera depan.";
		if (name === "NotReadableError") return "Kamera sedang dipakai aplikasi lain. Tutup aplikasi itu, lalu coba lagi.";
		return "Kamera tidak bisa dibuka. Coba lagi.";
	}

	// Frappe sends errors as _server_messages: a JSON list of JSON objects with HTML in .message
	function serverMessages(data) {
		try {
			if (data && data._server_messages) {
				return JSON.parse(data._server_messages).map((m) => String(JSON.parse(m).message || "").replace(/<[^>]*>/g, "").trim()).filter(Boolean);
			}
		} catch (e) {
			/* not a Frappe error body */
		}
		return [];
	}

	window.ik_selfie_core = { TEXT, shouldIntercept, nextLabel, successMessage, messageFor, serverMessages };
})();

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
		reasonTitle: "Anda di luar area kantor. Pilih alasannya:",
		notePlaceholder: "Keterangan singkat, misalnya tujuan atau nama pelanggan",
		lateCheckoutTitle: "Check-out melewati jam kerja ({end}). Pilih alasannya:",
		lateCheckoutPlaceholder: "Keterangan singkat (wajib jika pilih Lainnya)",
		pending: "Absen terkirim, menunggu persetujuan atasan",
	};
	const REASONS = ["Perjalanan dinas", "Kerja lapangan"];
	const LATE_CHECKOUT_REASONS = ["Lembur", "Lupa check-out", "Pekerjaan belum selesai", "Lainnya"];
	const NOTE_MAX = 140;
	const PENDING = "Menunggu persetujuan";

	const nextLabel = (action) => (action === "OUT" ? "Check-out" : "Check-in");
	const successMessage = (action, status) => (status === PENDING ? TEXT.pending : `${nextLabel(action)} berhasil`);

	// same haversine as inkasakti_theme/selfie/geo.py; the server decides, this is only for the screen
	function distance(lat1, lon1, lat2, lon2) {
		const r = (d) => (d * Math.PI) / 180;
		const a = Math.sin(r(lat2 - lat1) / 2) ** 2 + Math.cos(r(lat1)) * Math.cos(r(lat2)) * Math.sin(r(lon2 - lon1) / 2) ** 2;
		return 2 * 6371000 * Math.asin(Math.sqrt(a));
	}
	const distanceLabel = (m) => (m == null ? "lokasi tidak terbaca" : m < 1000 ? `${Math.round(m)} m` : `${(m / 1000).toFixed(1).replace(".", ",")} km`);

	function zone(office, lat, lng) {
		if (!office) return { inside: true, distance: null };
		if (lat == null || lng == null || (lat === 0 && lng === 0)) return { inside: false, distance: null };
		const d = distance(office.lat, office.lon, lat, lng);
		return { inside: d <= office.radius, distance: d };
	}

	function locationText(z) {
		if (z.distance == null) return z.inside ? "" : "Lokasi tidak terbaca";
		return `${z.inside ? "Di area kantor" : "Di luar area kantor"} · ${distanceLabel(z.distance)}`;
	}

	function canSend(s) {
		if (s.inside) return true;
		const note = String(s.note || "").trim();
		return REASONS.includes(s.reason) && note.length > 0 && note.length <= NOTE_MAX;
	}

	function canSendLateCheckout(s) {
		if (!s.lateCheckout) return true;
		const note = String(s.lateNote || "").trim();
		if (!LATE_CHECKOUT_REASONS.includes(s.lateReason)) return false;
		if (s.lateReason === "Lainnya" && !note) return false;
		return note.length <= NOTE_MAX;
	}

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

	window.ik_selfie_core = { TEXT, REASONS, LATE_CHECKOUT_REASONS, NOTE_MAX, nextLabel, successMessage, messageFor, serverMessages, distance, distanceLabel, zone, locationText, canSend, canSendLateCheckout };
})();

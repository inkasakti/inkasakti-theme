import axios from "axios";

axios.defaults.withCredentials = true;

axios.interceptors.request.use((config) => {
	if (window.csrf_token && !window.csrf_token.includes("{{")) config.headers["X-Frappe-CSRF-Token"] = window.csrf_token;
	// Frappe GET endpoints send no cache headers; force fresh data.
	if ((config.method ?? "get").toLowerCase() === "get") config.params = { ...config.params, _: Date.now() };
	return config;
});

export const method = (path) => `/api/method/${path}`;

// The precached index.html keeps the raw Jinja placeholders, so the token is fetched explicitly (self-contained endpoint).
export const refreshCsrf = async () => {
	const { data } = await axios.get(method("inkasakti_theme.delivery.pwa.get_csrf_token"));
	window.csrf_token = data.message;
};

export const messageOf = (error) => {
	const raw = error?.response?.data?._server_messages;
	if (raw) {
		try {
			const first = JSON.parse(JSON.parse(raw)[0]);
			return String(first.message).replace(/<[^>]+>/g, "");
		} catch {
			/* fall through */
		}
	}
	if (error?.response) return error.response.data?.exc_type ? "Permintaan ditolak server." : `Server menjawab ${error.response.status}.`;
	return "Tidak ada koneksi.";
};

export const isNetworkError = (error) => !error?.response;

export default axios;

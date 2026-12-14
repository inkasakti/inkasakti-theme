import axios from "./config";

// Aturan bayar Inkasakti (inkasakti_theme.pos_payment.api.get_payment_rules): biaya per metode
// dan metode yang wajib foto bukti. Disimpan di perangkat agar tetap ada saat offline;
// server tetap menghitung ulang, jadi cache yang usang hanya memengaruhi pratinjau.
const CACHE_KEY = "ik-pos-payment-rules";

const readCache = () => {
	try {
		return JSON.parse(localStorage.getItem(CACHE_KEY)) || { rules: [] };
	} catch {
		return { rules: [] };
	}
};

export const fetchPaymentRules = async () => {
	try {
		const response = await axios.get("/api/method/inkasakti_theme.pos_payment.api.get_payment_rules");
		const data = response.data?.message || { rules: [] };
		try {
			localStorage.setItem(CACHE_KEY, JSON.stringify(data));
		} catch {
			/* storage penuh/diblokir: tetap pakai data dari server */
		}
		return data;
	} catch {
		return readCache();
	}
};

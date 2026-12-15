import axios from "./config";
import { parseCachedRules } from "../utils/paymentRules";

// Aturan bayar Inkasakti (inkasakti_theme.pos_payment.api.get_payment_rules): biaya per metode
// dan metode yang wajib foto bukti. Disimpan di perangkat agar langsung tersedia dan tetap ada saat offline.
// Dimuat saat shift/profil dimuat dan diperbarui lagi setiap layar bayar dibuka.
const CACHE_KEY = "ik-pos-payment-rules";

export const cachedPaymentRules = () => {
	try {
		return parseCachedRules(localStorage.getItem(CACHE_KEY));
	} catch {
		return parseCachedRules(null);
	}
};

// Resolves {rules, cached}; cached=false only when the server can't be reached and nothing was ever stored.
export const fetchPaymentRules = async () => {
	try {
		const response = await axios.get("/api/method/inkasakti_theme.pos_payment.api.get_payment_rules");
		const data = response.data?.message || { rules: [] };
		try {
			localStorage.setItem(CACHE_KEY, JSON.stringify(data));
		} catch {
			/* storage penuh/diblokir: tetap pakai data dari server */
		}
		return { rules: data.rules ?? [], cash: data.cash, cached: true };
	} catch {
		return cachedPaymentRules();
	}
};

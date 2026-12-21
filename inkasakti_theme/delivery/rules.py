"""Aturan perjalanan, sinkronisasi, dan pelunasan pengiriman tanpa akses basis data."""

import json

from inkasakti_theme.pos_payment.fees import compute_fees

ACTIVE_TRIP_STATUSES = ("Draft", "Siap Berangkat", "Dalam Perjalanan")
FINAL_TRIP_STATUSES = ("Selesai", "Dibatalkan")
PENDING_VERIFY_STATUSES = ("Tunai di Sopir", "Menunggu Verifikasi", "Perlu Tinjau")

_TRANSITIONS = {
	"Draft": ("Siap Berangkat", "Dibatalkan"),
	"Siap Berangkat": ("Dalam Perjalanan", "Dibatalkan"),
	"Dalam Perjalanan": ("Selesai",),
}


class DeliveryRuleError(ValueError):
	pass


def can_transition_trip(current: str, target: str) -> bool:
	return target in _TRANSITIONS.get(current, ())


def validate_depart(
	trip_status: str, stops: list[dict], *, wajib_mengetahui: bool, mengetahui_user: str | None,
) -> None:
	skip_approval = trip_status == "Draft" and not wajib_mengetahui
	if not skip_approval and not can_transition_trip(trip_status, "Dalam Perjalanan"):
		raise DeliveryRuleError("Status ekspedisi belum siap berangkat.")
	if wajib_mengetahui and not (mengetahui_user or "").strip():
		raise DeliveryRuleError("Perlu persetujuan Mengetahui sebelum berangkat.")
	if not stops:
		raise DeliveryRuleError("Pilih minimal satu nota pengiriman.")
	for stop in stops:
		if stop.get("barang_cocok") != 1:
			raise DeliveryRuleError("Pastikan barang cocok dengan setiap nota.")
		if not (stop.get("alamat") or "").strip():
			raise DeliveryRuleError("Lengkapi alamat setiap tujuan pengiriman.")


def validate_complete(trip_status: str, stops: list[dict]) -> None:
	if not can_transition_trip(trip_status, "Selesai"):
		raise DeliveryRuleError("Ekspedisi tidak sedang dalam perjalanan.")
	if not stops or any(stop.get("status_kirim") not in ("Terkirim", "Gagal Kirim") for stop in stops):
		raise DeliveryRuleError("Tandai semua tujuan sebagai Terkirim atau Gagal Kirim.")


def _client_keys(synced_json: str | None) -> list[str]:
	try:
		keys = json.loads(synced_json or "[]")
	except json.JSONDecodeError as exc:
		raise DeliveryRuleError("Riwayat sinkronisasi tidak terbaca.") from exc
	if not isinstance(keys, list) or not all(isinstance(key, str) for key in keys):
		raise DeliveryRuleError("Format riwayat sinkronisasi tidak valid.")
	return keys


def has_client_key(synced_json: str | None, key: str) -> bool:
	return bool(key) and key in _client_keys(synced_json)


def append_client_key(synced_json: str | None, key: str) -> str:
	keys = _client_keys(synced_json)
	if key:
		keys.append(key)
	return json.dumps(list(dict.fromkeys(keys))[-50:])


def compute_delivery_fee(
	total_belanja: float, nominal_lapangan: float, mode_of_payment: str | None, rules: dict, precision: int = 0,
) -> tuple[float, str]:
	payment = {"mode_of_payment": mode_of_payment, "amount": nominal_lapangan}
	lines = compute_fees(total_belanja, [payment], rules, precision)
	return (lines[0].biaya, lines[0].description) if lines else (0.0, "")


def initial_payment_status(total: float, paid: float, remaining: float) -> str:
	if remaining <= 0:
		return "Lunas"
	return "DP" if paid > 0 or remaining < total else "Belum Lunas"

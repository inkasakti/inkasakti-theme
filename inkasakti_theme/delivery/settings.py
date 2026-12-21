"""Pengaturan dan hak akses pengiriman."""

from dataclasses import dataclass

import frappe
from frappe.utils import cint

DOCTYPE = "Inkasakti Delivery Settings"
DEFAULT_KEPALA_ROLES = ("Kepala Pengiriman", "System Manager")
DEFAULT_TIM_ROLES = ("Tim Pengiriman", "Kepala Pengiriman", "System Manager")
DEFAULT_VERIFIKATOR_ROLES = ("Kasir POS", "Sales Manager", "System Manager")
DEFAULT_WA_TEMPLATE = "Halo {customer}, pesanan nota {nota} sedang kami kirim ke {alamat}.{sisa_info} Mohon konfirmasi ya."


@dataclass(frozen=True)
class DeliverySettings:
	kepala_roles: tuple[str, ...]
	tim_roles: tuple[str, ...]
	verifikator_roles: tuple[str, ...]
	wajib_mengetahui: bool
	wajib_foto_kirim: bool
	default_fuel_uom: str
	tanggal_mulai_antrean: str | None
	template_pesan_wa: str


def load() -> DeliverySettings:
	doc = frappe.get_cached_doc(DOCTYPE)

	def roles(field, default):
		return tuple(row.get("role") for row in doc.get(field) or [] if row.get("role")) or default

	def required(field):
		value = doc.get(field)
		return value is None or bool(cint(value))

	start = doc.get("tanggal_mulai_antrean")
	return DeliverySettings(
		kepala_roles=roles("peran_kepala_pengiriman", DEFAULT_KEPALA_ROLES),
		tim_roles=roles("peran_tim_pengiriman", DEFAULT_TIM_ROLES),
		verifikator_roles=roles("peran_verifikator_bayar", DEFAULT_VERIFIKATOR_ROLES),
		wajib_mengetahui=required("wajib_mengetahui"),
		wajib_foto_kirim=required("wajib_foto_kirim"),
		default_fuel_uom=doc.get("default_fuel_uom") or "Litre",
		tanggal_mulai_antrean=str(start) if start else None,
		template_pesan_wa=doc.get("template_pesan_wa") or DEFAULT_WA_TEMPLATE,
	)


def user_has_any_role(roles, user=None) -> bool:
	return not set(roles).isdisjoint(frappe.get_roles(user))


def is_kepala(user=None) -> bool:
	return user_has_any_role(load().kepala_roles, user)


def is_tim(user=None) -> bool:
	return user_has_any_role(load().tim_roles, user)


def is_verifikator(user=None) -> bool:
	return user_has_any_role(load().verifikator_roles, user)

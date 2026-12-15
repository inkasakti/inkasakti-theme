"""Membaca Inkasakti POS Settings menjadi aturan per metode bayar."""

from dataclasses import dataclass, field

import frappe
from frappe.utils import cint, flt

from inkasakti_theme.pos_payment.fees import Rule

DOCTYPE = "Inkasakti POS Settings"


@dataclass(frozen=True)
class PaymentSettings:
	foto_aktif: bool
	biaya_aktif: bool
	akun_biaya: str | None
	rules: dict = field(default_factory=dict)


def _check(value):
	return True if value is None else bool(cint(value))


def load() -> PaymentSettings:
	doc = frappe.get_cached_doc(DOCTYPE)
	foto, biaya = _check(doc.get("aktifkan_foto_bukti")), _check(doc.get("aktifkan_biaya"))
	rules = {}
	for row in doc.get("metode_bayar") or []:
		mode = row.get("mode_of_payment")
		if mode:
			rules[mode] = Rule(
				mode_of_payment=mode,
				wajib_foto=foto and bool(cint(row.get("wajib_foto_bukti"))),
				biaya_persen=flt(row.get("biaya_persen")) if biaya else 0.0,
				minimal_total=flt(row.get("minimal_total")),
				keterangan=row.get("keterangan") or "",
			)
	return PaymentSettings(foto, biaya, doc.get("akun_biaya") or None, rules)


def cash_modes() -> list:
	"""Metode berjenis Cash: hanya dari sini kembalian bisa diberikan."""
	return frappe.get_all("Mode of Payment", filters={"type": "Cash"}, pluck="name")


def as_client(ps: PaymentSettings) -> dict:
	return {"rules": [
		{"mode_of_payment": r.mode_of_payment, "wajib_foto": r.wajib_foto, "biaya_persen": float(r.biaya_persen),
		 "minimal_total": float(r.minimal_total), "keterangan": r.keterangan}
		for r in ps.rules.values()
	]}

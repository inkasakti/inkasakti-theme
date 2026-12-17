"""Pemuat Inkasakti Custom Settings menjadi objek beku untuk rumus dan API custom."""

from dataclasses import dataclass

import frappe

DOCTYPE = "Inkasakti Custom Settings"


@dataclass(frozen=True)
class Settings:
	tingkat: dict  # kode template bahan -> (price list sofa, price list dipan)
	item_dudukan_tunggal: str
	item_laci: str
	item_kolam: str
	bongkar_pasang: dict  # ukuran -> kode item
	dipan_tanpa_kolam: frozenset
	price_list_tambahan: str
	price_list_modal: str
	peran_lihat_modal: tuple
	peran_dp_kurang: tuple
	dp_persen: float
	refund_pelanggan_persen: float
	refund_perusahaan_persen: float
	batas_perjanjian: float
	masa_berlaku_draft_hari: int
	estimasi_selesai_hari: int
	akun_dp: str
	akun_cancellation_fee: str


def load():
	doc = frappe.get_cached_doc(DOCTYPE)
	g = doc.get
	return Settings(
		tingkat={r.bahan: (r.price_list_sofa, r.price_list_dipan) for r in g("tingkat_bahan") or []},
		item_dudukan_tunggal=g("item_dudukan_tunggal"),
		item_laci=g("item_laci"),
		item_kolam=g("item_kolam"),
		bongkar_pasang={int(r.ukuran): r.item for r in g("bongkar_pasang") or []},
		dipan_tanpa_kolam=frozenset(k for k in (x.strip() for x in (g("dipan_tanpa_kolam") or "").splitlines()) if k),
		price_list_tambahan=g("price_list_tambahan"),
		price_list_modal=g("price_list_modal"),
		peran_lihat_modal=tuple(r.role for r in g("peran_lihat_modal") or []),
		peran_dp_kurang=tuple(r.role for r in g("peran_dp_kurang") or []),
		dp_persen=float(g("dp_persen") or 0),
		refund_pelanggan_persen=float(g("refund_pelanggan_persen") or 0),
		refund_perusahaan_persen=float(g("refund_perusahaan_persen") or 0),
		batas_perjanjian=float(g("batas_perjanjian") or 0),
		masa_berlaku_draft_hari=int(g("masa_berlaku_draft_hari") or 0),
		estimasi_selesai_hari=int(g("estimasi_selesai_hari") or 0),
		akun_dp=g("akun_dp"),
		akun_cancellation_fee=g("akun_cancellation_fee"),
	)


def user_has_any_role(roles):
	return bool(set(roles) & set(frappe.get_roles()))

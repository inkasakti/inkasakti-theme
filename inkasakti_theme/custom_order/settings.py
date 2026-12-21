"""Pemuat Inkasakti Custom Settings menjadi objek beku untuk rumus dan API custom."""

from dataclasses import dataclass

import frappe

from inkasakti_theme.custom_order import rules

DOCTYPE = "Inkasakti Custom Settings"
DEFAULT_SOFA_TANPA_TUNGGAL = frozenset({"CS-SOFA-KERANG", "CS-SOFA-PRINCESS"})
DEFAULT_GUDANG_BAHAN = "Gudang Bahan Baku - IKS"


@dataclass(frozen=True)
class Settings:
	tingkat: dict  # kode template bahan -> (price list sofa, price list dipan)
	tingkat_grup: dict  # kode template bahan -> "Kain" | "Kulit"
	gudang_bahan: str
	cek_stok_bahan: bool
	stok_minimal_bahan: float
	item_dudukan_tunggal: str
	item_laci: str
	item_kolam: str
	bongkar_pasang: dict  # ukuran -> kode item
	dipan_tanpa_kolam: frozenset
	sofa_tanpa_dudukan_tunggal: frozenset
	bahan_laci_kulit: frozenset
	produk_tambahan: tuple  # (item, kelompok) urut tabel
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
	springbed_ukuran: tuple  # (item, lebar, twin) urut tabel
	springbed_kain: dict  # nama jenis kain -> price list
	price_list_dipan_springbed: str
	item_sandaran_kayu: str
	item_kancing: str
	item_single_bed_knitting: str
	model_single_bed: str
	kasur: tuple  # (item, kelas, ukuran) urut tabel
	price_list_kasur: str


def default_produk_tambahan():
	rows = frappe.get_all(
		"Item", filters={"item_group": "Custom | Sofa Aksesori", "disabled": 0},
		fields=["item_code", "item_name", "image"], order_by="item_code",
	)
	return [
		{**row, "kelompok": "Bantal" if row["item_code"].startswith("CS-AKS-BANTAL-") else "Meja"}
		for row in rows if row["item_code"].startswith(("CS-AKS-BANTAL-", "CS-AKS-MEJA-"))
	]


def _codes(value, default=frozenset()):
	if value is None:
		return default
	return frozenset(line.strip() for line in value.splitlines() if line.strip())


def load():
	doc = frappe.get_cached_doc(DOCTYPE)
	g = doc.get
	cek_raw = g("cek_stok_bahan")
	return Settings(
		tingkat={r.bahan: (r.price_list_sofa, r.price_list_dipan) for r in g("tingkat_bahan") or []},
		tingkat_grup={r.bahan: r.grup for r in g("tingkat_bahan") or [] if r.get("grup") in ("Kain", "Kulit")},
		gudang_bahan=(g("gudang_bahan") or "").strip(),
		cek_stok_bahan=True if cek_raw is None else bool(int(cek_raw) if isinstance(cek_raw, str) and cek_raw.strip() else cek_raw),
		stok_minimal_bahan=max(0.0, float(g("stok_minimal_bahan") or 0)),
		item_dudukan_tunggal=g("item_dudukan_tunggal"),
		item_laci=g("item_laci"),
		item_kolam=g("item_kolam"),
		bongkar_pasang={int(r.ukuran): r.item for r in g("bongkar_pasang") or []},
		dipan_tanpa_kolam=_codes(g("dipan_tanpa_kolam")),
		sofa_tanpa_dudukan_tunggal=_codes(g("sofa_tanpa_dudukan_tunggal"), DEFAULT_SOFA_TANPA_TUNGGAL),
		bahan_laci_kulit=_codes(g("bahan_laci_kulit"), rules.LACI_KULIT_BAHAN),
		produk_tambahan=tuple((r.item, r.kelompok or "Lainnya") for r in g("produk_tambahan") or [] if r.get("item")),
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
		springbed_ukuran=tuple((r.item, int(r.lebar), bool(r.twin)) for r in g("springbed_ukuran") or []),
		springbed_kain={r.nama: r.price_list for r in g("springbed_kain") or []},
		price_list_dipan_springbed=g("price_list_dipan_springbed"),
		item_sandaran_kayu=g("item_sandaran_kayu"),
		item_kancing=g("item_kancing"),
		item_single_bed_knitting=g("item_single_bed_knitting"),
		model_single_bed=g("model_single_bed"),
		kasur=tuple((r.item, r.kelas, r.ukuran) for r in g("kasur") or []),
		price_list_kasur=g("price_list_kasur"),
	)


def user_has_any_role(roles):
	return bool(set(roles) & set(frappe.get_roles()))

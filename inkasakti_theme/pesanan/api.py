"""Pintu masuk API aplikasi Pesanan. Kontrak klien: contract.md."""

import frappe
from frappe import _

from inkasakti_theme.pesanan import rules, settings
from inkasakti_theme.pesanan.hasil import (  # noqa: F401
	accept_result,
	cancel_receipt,
	list_reports,
	report_issue,
	report_result,
	resolve_issue,
	return_report,
	set_stage,
)
from inkasakti_theme.pesanan.inti import catat, company, klaim, simpan
from inkasakti_theme.pesanan.produksi import (  # noqa: F401
	assign_order,
	cancel_order,
	create_order,
	delegate_order,
	get_order,
	get_photo,
	list_board,
	list_tukang,
	my_tasks,
	save_tukang,
	set_material,
	set_rates,
	withdraw_assignment,
)
from inkasakti_theme.pesanan.upah import (  # noqa: F401
	cancel_recap,
	create_recap,
	get_recap,
	list_recaps,
	my_earnings,
	pay_tukang,
	preview_recap,
	record_funds,
	request_funds,
)


# Terbuka untuk tamu seperti delivery.pwa.get_csrf_token: halaman login butuh token. Hanya token yang dikembalikan.
@frappe.whitelist(allow_guest=True, methods=["GET"])  # nosemgrep: guest-whitelisted-method
def get_csrf_token() -> str:
	return frappe.sessions.get_csrf_token()


@frappe.whitelist(methods=["GET"])
def get_boot() -> dict:
	user, tukang = frappe.session.user, settings.tukang_saya()
	roles = {
		"manajer": settings.is_manajer(), "penerima_hasil": settings.is_penerima_hasil(), "tukang": bool(tukang) or settings.is_istimewa(),
		"accounting": settings.is_accounting(), "istimewa": settings.is_istimewa(),
	}
	if user == "Guest" or not any(roles.values()):
		frappe.throw(_("Akun ini belum memiliki akses Pesanan."), frappe.PermissionError)
	today, cfg = rules.sekarang_wit().date(), settings.as_client()
	tanggal = rules.tanggal_rekap(today, cfg["hari_pembayaran"])
	return {
		"user": user, "full_name": frappe.utils.get_fullname(user), "company": company(), "roles": roles, "tukang": tukang,
		"pilihan": {
			"jenis": rules.JENIS, "kategori": rules.KATEGORI, "satuan": rules.SATUAN, "tahap": cfg["daftar_tahap_kerja"],
			"bahan_status": rules.BAHAN_STATUS, "kendala_jenis": rules.KENDALA_JENIS, "metode_bayar": cfg["daftar_metode_bayar"],
		},
		"pengaturan": cfg, "hari_pembayaran": cfg["hari_pembayaran"], "hari_ini": today, "tanggal_rekap": tanggal,
		"tanggal_rekap_terakhir": rules.tanggal_rekap_terakhir(today, cfg["hari_pembayaran"]),
		"sabtu": tanggal,  # nama lama di klien; isinya tanggal rekap pekan berjalan
		"csrf_token": frappe.sessions.get_csrf_token(),
	}


@frappe.whitelist(methods=["GET"])
def list_manajer() -> list[dict]:
	settings.require_manajer()
	return settings.manajer_aktif()


@frappe.whitelist(methods=["POST"])
def update_settings(client_key: str, **kwargs) -> dict:
	"""Ubah pengaturan operasional. Field yang tidak dikirim tidak berubah."""
	settings.require_manajer()
	log, lama = klaim("Ubah pengaturan", client_key)
	if lama:
		return settings.as_client()
	kwargs.pop("cmd", None)  # Frappe ikut mengirim nama method ke **kwargs
	baru = settings.bersihkan(kwargs)
	doc = frappe.get_doc(settings.DOCTYPE, settings.DOCTYPE, for_update=True)
	semula = settings.bersihkan({field: doc.get(field) for field in baru})
	berubah = [field for field in baru if baru[field] != semula[field]]
	if berubah:
		rincian = "; ".join(f"{field}: {semula[field]} ke {baru[field]}" for field in berubah).replace("\n", ", ")
		doc.update(baru)
		simpan(doc)
	catat(log, doc, rincian if berubah else "Tidak ada perubahan")
	return settings.as_client()

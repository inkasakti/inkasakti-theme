"""Kesiapan kirim pesanan custom dari hasil produksi yang diterima."""

from collections import defaultdict

import frappe
from frappe import _
from frappe.utils import cint, flt

from inkasakti_theme.pesanan import rules
from inkasakti_theme.pesanan.inti import KARTU
from inkasakti_theme.pesanan.sources import _infer_category, _parse_spec

FLAG = "custom_ik_siap_kirim"


def _terpenuhi(card, line) -> bool:
	"""Jumlah Sales Order dapat naik setelah kartu selesai. Dudukan dihitung dengan satuan lain, jadi tidak dibandingkan."""
	return bool(card) and card.status == rules.SELESAI and (card.satuan == "Dudukan" or flt(card.qty) >= flt(line.qty))


def _periksa(sales_orders, lock) -> dict:
	"""{sales_order: (siap, seluruh baris diperiksa di Pesanan)}, hanya untuk pesanan dengan kartu aktif."""
	if not sales_orders:
		return {}
	cards = defaultdict(dict)
	for row in frappe.db.get_values(KARTU, {"sales_order": ["in", list(sales_orders)], "status": ["!=", rules.BATAL]},
			["sales_order", "sales_order_item", "status", "qty", "satuan"], as_dict=True, for_update=lock):
		cards[row.sales_order][row.sales_order_item] = row
	if not cards:
		return {}
	rows = defaultdict(list)
	for row in frappe.db.get_values("Sales Order Item", {"parent": ["in", list(cards)], "parenttype": "Sales Order"},
			["name", "parent", "item_group", "custom_ik_spesifikasi", "qty"], as_dict=True, for_update=lock):
		rows[row.parent].append(row)
	result = {}
	for name, mine in cards.items():
		managed = [row for row in rows[name]
			if row.name in mine or _infer_category(_parse_spec(row.custom_ik_spesifikasi), row.item_group)]
		result[name] = bool(managed) and all(_terpenuhi(mine.get(row.name), row) for row in managed), len(managed) == len(rows[name])
	return result


def delivery_ready(sales_order: str, for_update: bool = False) -> bool | None:
	"""None: pesanan tanpa kartu produksi. Selain itu, True hanya bila semua baris sofa/dipan diterima penuh."""
	return _periksa([sales_order], for_update).get(sales_order, (None,))[0] if sales_order else None


def tertahan(sales_orders, for_update: bool = False) -> set:
	"""Pesanan yang `delivery_ready`-nya False, dibaca sekaligus untuk antrean pengiriman."""
	return {name for name, (ready, _whole) in _periksa(sales_orders, for_update).items() if not ready}


def sync(sales_order) -> None:
	"""Panggil setelah kartu disimpan, dengan baris Sales Order sudah terkunci (inti.kunci_kartu)."""
	if not sales_order:
		return
	ready, whole = _periksa([sales_order], True).get(sales_order, (None, False))
	if ready is None or (ready and not whole):
		return  # alur manual, atau pesanan campuran yang barang lainnya tidak diperiksa di sini
	if cint(frappe.db.get_value("Sales Order", sales_order, FLAG, for_update=True)) != int(ready):  # bukan snapshot sebelum kunci
		frappe.db.set_value("Sales Order", sales_order, FLAG, int(ready))


def validate_sales_order_cancel(doc, method=None) -> None:
	"""doc_events before_cancel. Kunci Sales Order lalu kartu, sama seperti inti.kunci_kartu."""
	if doc.get("custom_ik_jenis_pesanan") != "Custom":
		return
	frappe.db.get_value("Sales Order", doc.name, "name", for_update=True)
	if frappe.db.get_values(KARTU, {"sales_order": doc.name, "status": ["!=", rules.BATAL]}, "name", for_update=True):
		frappe.throw(_("Batalkan kartu produksi terkait sebelum membatalkan Sales Order."))

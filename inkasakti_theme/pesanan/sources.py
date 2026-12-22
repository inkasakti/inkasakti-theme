"""Sumber data ERPNext untuk aplikasi Pesanan: baris Sales Order custom, keuangan & pengiriman, stok bahan, dan model ready stock."""

import json
from collections import defaultdict

import frappe
from frappe.utils import cint, flt

from inkasakti_theme.custom_order import api as custom_api, orders, settings as custom_settings
from inkasakti_theme.delivery.rules import ACTIVE_TRIP_STATUSES
from inkasakti_theme.pesanan import rules, settings
from inkasakti_theme.pesanan.inti import KARTU
from inkasakti_theme.pos_payment.fees import round_half_even
from inkasakti_theme.pos_payment.settle import outstanding_of

TRIP = "Inkasakti Ekspedisi"
STOP = TRIP + " Stop"
SO_ITEM_FIELDS = [
	"name", "parent", "idx", "item_code", "item_name", "item_group", "qty", "delivery_date",
	"custom_ik_kain", "custom_ik_warna", "custom_ik_ukuran", "custom_ik_konfigurasi",
	"custom_ik_tambahan", "custom_ik_catatan_produksi", "custom_ik_spesifikasi",
]
SO_FINANCE_FIELDS = [
	"name", "docstatus", "rounded_total", "grand_total", "advance_paid", "per_billed", "status", "custom_ik_siap_kirim",
]
READY_STOCK_EXCLUDED = ("aksesori", "springbed", "kasur", "tambahan", "kain", "kulit")


def _flag(value) -> int:
	return int(value) if isinstance(value, bool) else int(bool(cint(value)))


def _pesanan_setting(field: str, default=""):
	try:
		doc = frappe.get_cached_doc(settings.DOCTYPE)
	except Exception:
		return default
	val = doc.get(field) if doc else None
	if isinstance(val, str):
		return val.strip() or default
	return val if val not in (None, "") else default


def _custom_cfg():
	try:
		return custom_settings.load()
	except Exception:
		return None


def _gudang_bahan() -> str:
	wh = _pesanan_setting("gudang_bahan")
	if wh:
		return wh
	cfg = _custom_cfg()
	return (cfg.gudang_bahan or "").strip() if cfg else ""


def _parse_spec(raw) -> dict:
	if isinstance(raw, dict):
		return raw
	if not raw or not isinstance(raw, str):
		return {}
	try:
		data = json.loads(raw)
	except (TypeError, ValueError):
		return {}
	return data if isinstance(data, dict) else {}


def _infer_category(spec: dict, item_group: str | None) -> str | None:
	kat = spec.get("kategori")
	if isinstance(kat, str) and kat.strip():
		kat = kat.strip()
		return kat if kat in rules.KATEGORI else None
	group = (item_group or "").strip()
	if group.startswith("Custom | Sofa"):
		return "Sofa"
	if group.startswith("Custom | Dipan"):
		return "Dipan"
	return None


def _ready_stock_category(item_group: str | None) -> str | None:
	low = (item_group or "").strip().casefold()
	if not low or any(word in low for word in READY_STOCK_EXCLUDED):
		return None
	if "sofa" in low:
		return "Sofa"
	if "dipan" in low:
		return "Dipan"
	return None


def _build_specification(row: dict, spec: dict) -> str:
	ukuran = str(row.get("custom_ik_ukuran") or "").strip()
	konfigurasi = str(row.get("custom_ik_konfigurasi") or "").strip()
	tambahan = str(row.get("custom_ik_tambahan") or "").strip()
	catatan = str(row.get("custom_ik_catatan_produksi") or "").strip()
	parts = []
	if ukuran and ukuran.casefold() not in konfigurasi.casefold():
		parts.append(ukuran)
	for text in (konfigurasi, tambahan, catatan):
		if text and text not in parts:
			parts.append(text)
	if parts:
		return " · ".join(parts)
	if spec:
		fallback = []
		for key in ("ukuran", "konfigurasi", "tambahan", "catatan"):
			val = str(spec.get(key) or "").strip()
			if val and val not in fallback:
				fallback.append(val)
		if not fallback:
			if spec.get("lebar"):
				fallback.append(f"Lebar {spec['lebar']} cm")
			if spec.get("sets"):
				sets_txt = " + ".join("-".join(str(n) for n in s) for s in spec["sets"] if isinstance(s, list))
				if sets_txt:
					fallback.append(sets_txt)
			if spec.get("tunggal"):
				fallback.append(f"{spec['tunggal']} tunggal")
			if spec.get("laci"):
				fallback.append(f"Laci × {spec['laci']}")
			if spec.get("kolam"):
				fallback.append("Kolam")
			if spec.get("bongkar_pasang"):
				fallback.append("Bongkar pasang")
		return " · ".join(fallback) if fallback else json.dumps(spec, ensure_ascii=False)
	raw = row.get("custom_ik_spesifikasi")
	return raw.strip() if isinstance(raw, str) else ""


def _item_map(item_codes) -> dict[str, dict]:
	codes = sorted({c.strip() for c in item_codes if isinstance(c, str) and c.strip()})
	if not codes:
		return {}
	rows = frappe.get_all(
		"Item",
		filters={"item_code": ["in", codes]},
		fields=["item_code", "item_name", "item_group", "stock_uom"],
	)
	return {r["item_code"]: r for r in rows}


def _fabric_code(row: dict, spec: dict) -> str:
	for val in (row.get("custom_ik_kain"), spec.get("warna_item_code"), spec.get("bahan")):
		if isinstance(val, str) and val.strip():
			return val.strip()
	return ""


def _build_line(so: dict, row: dict, items: dict[str, dict]) -> tuple[dict | None, str]:
	spec = _parse_spec(row.get("custom_ik_spesifikasi"))
	item_code = str(row.get("item_code") or "").strip()
	item_info = items.get(item_code) or {}
	category = _infer_category(spec, row.get("item_group") or item_info.get("item_group"))
	fabric_code = _fabric_code(row, spec)
	if not category:
		return None, fabric_code
	fabric_info = items.get(fabric_code) or {}
	fabric = str(fabric_info.get("item_name") or fabric_code).strip()
	color = str(row.get("custom_ik_warna") or spec.get("warna") or "").strip()
	model = str(row.get("item_name") or item_info.get("item_name") or item_code).strip()
	return {
		"item_code": item_code,
		"model": model,
		"category": category,
		"fabric": fabric,
		"color": color,
		"specification": _build_specification(row, spec),
		"qty": flt(row.get("qty")),
		"due_date": row.get("delivery_date") or so.get("delivery_date"),
		"customer": so.get("customer") or "",
		"sales_order": so["name"],
		"sales_order_item": row["name"],
	}, fabric_code


def _bin_by_warehouse(item_codes, warehouse: str = "") -> dict[str, dict[str, float]]:
	codes = sorted({c.strip() for c in item_codes if isinstance(c, str) and c.strip()})
	if not codes:
		return {}
	filters = {"item_code": ["in", codes]}
	if warehouse:
		filters["warehouse"] = warehouse
	totals: dict[str, dict[str, float]] = defaultdict(dict)
	for row in frappe.get_all("Bin", filters=filters, fields=["item_code", "warehouse", "actual_qty"]):
		wh = row.get("warehouse") or ""
		if not wh:
			continue
		code = row["item_code"]
		totals[code][wh] = totals[code].get(wh, 0.0) + flt(row.get("actual_qty"))
	return {
		code: {wh: max(0.0, round(qty, 4)) for wh, qty in sorted(whs.items())}
		for code, whs in totals.items()
	}


# --- 1. Sumber baris produksi untuk kartu custom ---


def production_line(sales_order: str, sales_order_item: str) -> dict:
	if not isinstance(sales_order, str) or not sales_order.strip() or not isinstance(sales_order_item, str) or not sales_order_item.strip():
		frappe.throw("Pilih Sales Order dan baris pesanan yang valid.")
	sales_order = sales_order.strip()
	sales_order_item = sales_order_item.strip()

	so = frappe.db.get_value(
		"Sales Order",
		sales_order,
		["name", "company", "docstatus", "status", "custom_ik_jenis_pesanan", "customer", "delivery_date"],
		as_dict=True,
	)
	if not so:
		frappe.throw(f"Sales Order {sales_order} tidak ditemukan.")
	if so.get("company") != orders._company(None):
		raise frappe.PermissionError
	if cint(so.get("docstatus")) != 1:
		frappe.throw("Hanya Sales Order yang sudah disubmit yang dapat diproduksi.")
	if so.get("custom_ik_jenis_pesanan") != "Custom":
		frappe.throw("Hanya Sales Order pesanan Custom yang dapat dibuatkan kartu produksi.")
	if so.get("status") in ("Cancelled", "Closed"):
		frappe.throw("Sales Order sudah dibatalkan atau ditutup.")

	rows = frappe.get_all(
		"Sales Order Item",
		filters={"parent": sales_order, "parenttype": "Sales Order", "name": sales_order_item},
		fields=SO_ITEM_FIELDS,
		parent_doctype="Sales Order",
		limit=1,
	)
	if not rows:
		frappe.throw("Baris Sales Order tidak ditemukan pada pesanan ini.")
	row = rows[0]
	spec = _parse_spec(row.get("custom_ik_spesifikasi"))
	items = _item_map([row.get("item_code"), _fabric_code(row, spec)])
	line, _ = _build_line(so, row, items)
	if not line:
		frappe.throw("Baris pesanan bukan kategori Sofa atau Dipan.")
	return line


# --- 2. Ringkasan keuangan & pengiriman per Sales Order ---


def _so_balance(so: dict, linked_sis: list[dict]) -> tuple[float, float, float]:
	total, dp_paid, so_remaining = orders.dp_balance(so)
	if not linked_sis:
		if cint(so.get("docstatus")) != 1 or orders.dp_closed(so):
			return total, dp_paid, 0.0
		return total, dp_paid, so_remaining
	si_total = sum(round_half_even(si.get("rounded_total") or si.get("grand_total") or 0, 0) for si in linked_sis)
	si_outstanding = sum(round_half_even(outstanding_of(si), 0) for si in linked_sis)
	if cint(so.get("docstatus")) != 1 or orders.dp_closed(so) or si_total >= total:
		return total, dp_paid, si_outstanding
	unbilled = max(total - si_total, 0.0)
	return total, dp_paid, min(unbilled + si_outstanding, so_remaining)


def _pick_delivery(candidates: list[tuple[dict, dict]], siap_kirim: int) -> tuple[str, str]:
	if not candidates:
		return ("Siap Kirim" if siap_kirim else "Belum Dijadwalkan"), "/delivery"
	ordered = sorted(
		candidates,
		key=lambda pair: (str(pair[1].get("tanggal") or ""), str(pair[1].get("name") or "")),
		reverse=True,
	)
	chosen = (
		next((p for p in ordered if p[1].get("status") in ACTIVE_TRIP_STATUSES), None)
		or next((p for p in ordered if p[0].get("status_kirim") == "Terkirim"), None)
		or ordered[0]
	)
	stop, trip = chosen
	trip_name = trip["name"]
	trip_status = trip.get("status") or ""
	stop_status = stop.get("status_kirim") or ""
	if stop_status == "Terkirim":
		status = "Terkirim"
	elif trip_status in ACTIVE_TRIP_STATUSES or trip_status == "Dibatalkan":
		status = trip_status
	else:
		status = stop_status or trip_status
	return status, f"/delivery/trip/{trip_name}"


def order_finance_map(sales_orders: list[str], company: str | None = None) -> dict:
	so_names = list(dict.fromkeys(s.strip() for s in (sales_orders or []) if isinstance(s, str) and s.strip()))
	if not so_names:
		return {}
	comp = company or orders._company(None)
	so_rows = frappe.get_all(
		"Sales Order",
		filters={"name": ["in", so_names], "company": comp},
		fields=SO_FINANCE_FIELDS,
	)
	if not so_rows:
		return {}
	so_by_name = {r["name"]: r for r in so_rows}
	valid_sos = list(so_by_name)

	dp_entries: dict[str, list[dict]] = defaultdict(list)
	for ref in frappe.get_all(
		"Payment Entry Reference",
		filters={"reference_doctype": "Sales Order", "reference_name": ["in", valid_sos], "docstatus": 1},
		fields=["parent", "reference_name", "allocated_amount"],
		parent_doctype="Payment Entry",
	):
		dp_entries[ref["reference_name"]].append({"name": ref["parent"], "amount": flt(ref.get("allocated_amount"))})

	si_links: dict[str, list[str]] = defaultdict(list)
	all_si_names: set[str] = set()
	for item in frappe.get_all(
		"Sales Invoice Item",
		filters={"sales_order": ["in", valid_sos], "docstatus": 1},
		fields=["parent", "sales_order"],
		parent_doctype="Sales Invoice",
	):
		si_name = item.get("parent")
		so_name = item.get("sales_order")
		if si_name and so_name and si_name not in si_links[so_name]:
			si_links[so_name].append(si_name)
			all_si_names.add(si_name)

	si_by_name: dict[str, dict] = {}
	if all_si_names:
		for si in frappe.get_all(
			"Sales Invoice",
			filters={"name": ["in", sorted(all_si_names)], "company": comp, "docstatus": 1, "is_return": 0},
			fields=["name", "docstatus", "is_return", "rounded_total", "grand_total", "outstanding_amount"],
		):
			si_by_name[si["name"]] = si

	ref_to_sos: dict[tuple[str, str], set[str]] = defaultdict(set)
	for so_name in valid_sos:
		ref_to_sos["Sales Order", so_name].add(so_name)
		for si_name in si_links.get(so_name, []):
			if si_name in si_by_name:
				ref_to_sos["Sales Invoice", si_name].add(so_name)

	ref_names = sorted({name for _, name in ref_to_sos})
	stops_by_so: dict[str, list[tuple[dict, dict]]] = defaultdict(list)
	if ref_names:
		stops = frappe.get_all(
			STOP,
			filters={"parenttype": TRIP, "reference_name": ["in", ref_names]},
			fields=["parent", "reference_doctype", "reference_name", "status_kirim"],
			parent_doctype=TRIP,
		)
		trip_names = sorted({s["parent"] for s in stops if s.get("parent")})
		trips = {
			t["name"]: t
			for t in frappe.get_all(TRIP, filters={"name": ["in", trip_names]}, fields=["name", "status", "tanggal"])
		} if trip_names else {}
		for stop in stops:
			trip = trips.get(stop.get("parent"))
			if not trip:
				continue
			for so_name in ref_to_sos.get((stop.get("reference_doctype"), stop.get("reference_name")), ()):
				stops_by_so[so_name].append((stop, trip))

	out = {}
	for so_name, so in so_by_name.items():
		linked_sis = [si_by_name[n] for n in si_links.get(so_name, []) if n in si_by_name]
		total, dp_paid, customer_balance = _so_balance(so, linked_sis)
		paid_total = max(total - customer_balance, dp_paid, 0.0)
		if customer_balance <= 0:
			status_bayar = "Lunas"
		elif dp_paid > 0 or paid_total > 0:
			status_bayar = "DP"
		else:
			status_bayar = "Belum Lunas"
		siap_kirim = _flag(so.get("custom_ik_siap_kirim"))
		delivery_status, delivery_url = _pick_delivery(stops_by_so.get(so_name, []), siap_kirim)
		out[so_name] = {
			"total": total,
			"dp_paid": dp_paid,
			"customer_balance": customer_balance,
			"status_bayar": status_bayar,
			"dp_entries": dp_entries.get(so_name, []),
			"siap_kirim": siap_kirim,
			"delivery_status": delivery_status,
			"delivery_url": delivery_url,
			"linked_invoices": [si["name"] for si in linked_sis],
		}
	return out


# --- 3. Daftar baris Sales Order custom yang perlu/sudah masuk produksi ---


@frappe.whitelist(methods=["GET"])
def custom_lines(search: str = "", include_linked: int = 0) -> list[dict]:
	settings.require_manajer()
	comp = orders._company(None)
	filters = {
		"company": comp,
		"docstatus": 1,
		"custom_ik_jenis_pesanan": "Custom",
		"status": ["not in", ["Cancelled", "Closed", "Completed"]],
	}
	start = _pesanan_setting("tanggal_mulai_antrean", None)
	if start:
		filters["transaction_date"] = [">=", str(start)[:10]]

	so_rows = frappe.get_all(
		"Sales Order",
		filters=filters,
		fields=[
			"name", "customer", "customer_name", "transaction_date", "delivery_date",
			"custom_ik_perjanjian_tertulis", "custom_ik_siap_kirim",
		],
		order_by="delivery_date asc, transaction_date asc, name asc",
	)
	if not so_rows:
		return []
	so_by_name = {r["name"]: r for r in so_rows}
	so_order = {r["name"]: i for i, r in enumerate(so_rows)}

	item_rows = frappe.get_all(
		"Sales Order Item",
		filters={"parent": ["in", list(so_by_name)], "parenttype": "Sales Order"},
		fields=SO_ITEM_FIELDS,
		order_by="idx asc",
		parent_doctype="Sales Order",
	)
	if not item_rows:
		return []

	specs = {r["name"]: _parse_spec(r.get("custom_ik_spesifikasi")) for r in item_rows}
	all_codes = []
	for r in item_rows:
		all_codes.append(r.get("item_code"))
		all_codes.append(_fabric_code(r, specs[r["name"]]))
	items = _item_map(all_codes)

	built = []
	for r in item_rows:
		so = so_by_name.get(r.get("parent"))
		if not so:
			continue
		line, fabric_code = _build_line(so, r, items)
		if line:
			built.append((so, r, line, fabric_code))
	if not built:
		return []

	row_names = [line["sales_order_item"] for _, _, line, _ in built]
	linked_cards = {
		c["sales_order_item"]: c["name"]
		for c in frappe.get_all(
			KARTU,
			filters={"company": comp, "status": ["!=", rules.BATAL], "sales_order_item": ["in", row_names]},
			fields=["name", "sales_order_item"],
		)
		if c.get("sales_order_item")
	}

	show_linked = bool(_flag(include_linked))
	filtered = [
		(so, r, line, fabric_code, linked_cards.get(line["sales_order_item"]))
		for so, r, line, fabric_code in built
		if show_linked or line["sales_order_item"] not in linked_cards
	]
	if not filtered:
		return []

	finance = order_finance_map([so["name"] for so, _, _, _, _ in filtered], company=comp)
	gudang_bahan = _gudang_bahan()
	bin_map = _bin_by_warehouse([fc for _, _, _, fc, _ in filtered if fc], warehouse=gudang_bahan)

	needle = (search or "").strip().casefold()
	result = []
	for so, r, line, fabric_code, card_name in sorted(
		filtered, key=lambda x: (so_order.get(x[0]["name"], 0), cint(x[1].get("idx")))
	):
		fin = finance.get(so["name"], {})
		wh_stock = bin_map.get(fabric_code, {})
		qty_stock = wh_stock.get(gudang_bahan, 0.0) if gudang_bahan else round(sum(wh_stock.values()), 4)
		fabric_uom = (items.get(fabric_code) or {}).get("stock_uom") or ""
		row_out = {
			**line,
			"customer_name": so.get("customer_name") or so.get("customer") or "",
			"perjanjian_tertulis": _flag(so.get("custom_ik_perjanjian_tertulis")),
			"has_card": bool(card_name),
			"card_name": card_name,
			"total": fin.get("total", 0.0),
			"dp_paid": fin.get("dp_paid", 0.0),
			"customer_balance": fin.get("customer_balance", 0.0),
			"status_bayar": fin.get("status_bayar", "Belum Lunas"),
			"dp_entries": fin.get("dp_entries", []),
			"siap_kirim": fin.get("siap_kirim", 0),
			"delivery_status": fin.get("delivery_status", "Belum Dijadwalkan"),
			"delivery_url": fin.get("delivery_url", "/delivery"),
			"linked_invoices": fin.get("linked_invoices", []),
			"fabric_item_code": fabric_code,
			"fabric_stock": {"actual_qty": qty_stock, "stock_uom": fabric_uom, "warehouse": gudang_bahan},
		}
		if needle and not any(
			needle in str(row_out.get(k) or "").casefold()
			for k in ("sales_order", "customer", "customer_name", "model", "fabric", "color", "specification")
		):
			continue
		result.append(row_out)
	return result


# --- 4. Daftar stok bahan (kain & kulit) ---


@frappe.whitelist(methods=["GET"])
def materials(search: str = "") -> list[dict]:
	settings.require_manajer()
	gudang_bahan = _gudang_bahan()
	cfg = _custom_cfg()

	if cfg and cfg.tingkat:
		bahan_rows = custom_api._bahan(cfg)
	else:
		rows = frappe.get_all(
			"Item",
			filters={"item_group": "Kain & Kulit", "disabled": 0},
			fields=["item_code", "item_name", "item_group", "has_variants", "variant_of", "stock_uom"],
			order_by="item_name asc",
		)
		bahan_rows = {r["item_code"]: r for r in rows if not r.get("variant_of")}

	if not bahan_rows:
		return []

	variants_by_template = custom_api._variant_items(list(bahan_rows))
	all_variants = [v for vlist in variants_by_template.values() for v in vlist]
	variant_codes = [v["item_code"] for v in all_variants]
	colour_of = custom_api._colour_map(variant_codes)
	variant_names = {
		r["item_code"]: r.get("item_name") or r["item_code"]
		for r in (
			frappe.get_all("Item", filters={"item_code": ["in", variant_codes]}, fields=["item_code", "item_name"])
			if variant_codes else []
		)
	}

	candidates = []
	for bahan_code, brow in bahan_rows.items():
		bahan_name = brow.get("item_name") or bahan_code
		base_uom = brow.get("stock_uom") or ""
		vlist = variants_by_template.get(bahan_code, [])
		if vlist:
			for v in vlist:
				vcode = v["item_code"]
				color = colour_of.get(vcode, "")
				vname = variant_names.get(vcode) or (f"{bahan_name} - {color}" if color else vcode)
				candidates.append((vcode, vname, bahan_code, bahan_name, color, v.get("stock_uom") or base_uom))
		elif not brow.get("has_variants"):
			candidates.append((bahan_code, bahan_name, bahan_code, bahan_name, "", base_uom))

	if not candidates:
		return []

	bins = _bin_by_warehouse([c[0] for c in candidates])
	needle = (search or "").strip().casefold()
	out = []
	for item_code, item_name, bahan_code, bahan_name, color, uom in candidates:
		by_wh = bins.get(item_code, {})
		actual_qty = by_wh.get(gudang_bahan, 0.0) if gudang_bahan else round(sum(by_wh.values()), 4)
		row = {
			"item_code": item_code,
			"item_name": item_name,
			"bahan_code": bahan_code,
			"bahan_name": bahan_name,
			"color": color,
			"warehouse": gudang_bahan,
			"actual_qty": actual_qty,
			"stock_uom": uom,
			"by_warehouse": by_wh,
		}
		if needle and not any(
			needle in str(row.get(k) or "").casefold()
			for k in ("item_code", "item_name", "bahan_code", "bahan_name", "color", "warehouse")
		) and not any(needle in wh.casefold() for wh in by_wh):
			continue
		out.append(row)

	out.sort(key=lambda r: (r["bahan_name"].casefold(), r["color"].casefold(), r["item_code"].casefold()))
	return out


# --- 5. Daftar model ready stock Sofa & Dipan ---


@frappe.whitelist(methods=["GET"])
def ready_stock_models(search: str = "") -> list[dict]:
	settings.require_manajer()
	gudang_jadi = _pesanan_setting("gudang_barang_jadi")

	seen = set()
	models = []
	for keyword in ("Sofa", "Dipan"):
		for row in frappe.get_all(
			"Item",
			filters={"disabled": 0, "item_group": ["like", f"%{keyword}%"]},
			fields=["item_code", "item_name", "item_group", "variant_of", "stock_uom", "image"],
			order_by="item_name asc",
		):
			code = row.get("item_code")
			if not code or code in seen or row.get("variant_of"):
				continue
			category = _ready_stock_category(row.get("item_group"))
			if not category:
				continue
			seen.add(code)
			models.append((row, category))

	if not models:
		return []

	bins = _bin_by_warehouse([row["item_code"] for row, _ in models])
	needle = (search or "").strip().casefold()
	out = []
	for row, category in models:
		code = row["item_code"]
		by_wh = bins.get(code, {})
		actual_qty = by_wh.get(gudang_jadi, 0.0) if gudang_jadi else round(sum(by_wh.values()), 4)
		item = {
			"item_code": code,
			"item_name": row.get("item_name") or code,
			"category": category,
			"item_group": row.get("item_group") or "",
			"stock_uom": row.get("stock_uom") or "",
			"image": row.get("image") or "",
			"warehouse": gudang_jadi,
			"actual_qty": actual_qty,
			"by_warehouse": by_wh,
		}
		if needle and not any(
			needle in str(item.get(k) or "").casefold()
			for k in ("item_code", "item_name", "category", "item_group")
		):
			continue
		out.append(item)

	out.sort(key=lambda r: (r["category"], r["item_name"].casefold(), r["item_code"].casefold()))
	return out

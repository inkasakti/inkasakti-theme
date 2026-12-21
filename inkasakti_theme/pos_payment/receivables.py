"""Piutang invoice POS dan sisa DP pesanan custom untuk perusahaan aktif."""

import frappe
from frappe import _
from frappe.utils import flt, nowdate

from inkasakti_theme.custom_order import orders
from inkasakti_theme.delivery import settings as delivery_settings
from inkasakti_theme.delivery.rules import PENDING_VERIFY_STATUSES
from inkasakti_theme.pos_payment import settle


def _check_access():
	if frappe.session.user == "Guest":
		raise frappe.PermissionError
	shift = settle.find_open_shift()
	if not (shift or frappe.has_permission("Sales Invoice", "read") or frappe.has_permission("Sales Order", "read")):
		frappe.throw(_("Anda tidak berhak melihat piutang."), frappe.PermissionError)
	return shift


def _date(value):
	return str(value)[:10] if value else ""


def _invoice_rows(company, unpaid_only=False):
	filters = {"docstatus": 1, "is_pos": 1, "is_return": 0, "company": company}
	if unpaid_only:
		filters["outstanding_amount"] = [">", 0]
	for r in frappe.get_all(
		"Sales Invoice",
		filters=filters,
		fields=["name", "customer", "customer_name", "posting_date", "due_date", "grand_total", "paid_amount",
			"outstanding_amount", "status", "currency", "pos_profile"],
	):
		outstanding = max(flt(r.get("outstanding_amount")), 0.0)
		yield {
			"name": r["name"], "customer": r.get("customer"), "customer_name": r.get("customer_name") or r.get("customer"),
			"posting_date": r.get("posting_date"), "due_date": r.get("due_date"),
			"grand_total": flt(r.get("grand_total")), "paid_amount": flt(r.get("paid_amount")),
			"outstanding_amount": outstanding, "remaining": outstanding, "status": r.get("status"),
			"currency": r.get("currency"), "pos_profile": r.get("pos_profile"), "can_settle": outstanding > 0,
		}


def _custom_rows(company, unpaid_only=False):
	filters = {"docstatus": 1, "custom_ik_jenis_pesanan": "Custom", "company": company}
	if unpaid_only:
		filters["status"] = ["not in", ["Closed", "Completed", "Cancelled"]]
	for r in frappe.get_all(
		"Sales Order",
		filters=filters,
		fields=["name", "customer", "customer_name", "transaction_date", "delivery_date", "rounded_total", "grand_total",
			"advance_paid", "per_billed", "status", "currency", "custom_ik_perjanjian_tertulis"],
	):
		total, dp_paid, remaining = orders.dp_balance(r)
		if orders.dp_closed(r):
			remaining = 0.0
		yield {
			"name": r["name"], "customer": r.get("customer"), "customer_name": r.get("customer_name") or r.get("customer"),
			"transaction_date": r.get("transaction_date"), "due_date": r.get("delivery_date"),
			"grand_total": total, "dp_paid": dp_paid, "remaining": remaining, "per_billed": flt(r.get("per_billed")),
			"status": r.get("status"), "currency": r.get("currency"),
			"perjanjian": bool(r.get("custom_ik_perjanjian_tertulis")), "can_pay_dp": remaining > 0,
		}


def _load(tab=None, unpaid_only=True):
	# Kasir tanpa izin baca Sales Order: batasi kedua get_all ke perusahaan dari shift.
	company = orders._company(_check_access())
	currency = frappe.get_cached_value("Company", company, "default_currency") or "IDR"
	today = _date(nowdate())
	rows = []
	summary = {
		"invoice_outstanding": 0.0, "invoice_count": 0, "invoice_overdue_count": 0,
		"custom_remaining": 0.0, "custom_dp_paid": 0.0, "custom_count": 0, "custom_overdue_count": 0,
	}
	pending = {}
	if frappe.db.exists("DocType", "Inkasakti Ekspedisi Stop"):
		from inkasakti_theme.delivery.settlement import _company_stops

		stops = _company_stops(company, PENDING_VERIFY_STATUSES, [])
		summary["delivery_pending_count"] = len(stops)
		pending = {(s["reference_doctype"], s["reference_name"]): s["status_verifikasi_bayar"] for s, _ in stops}
	sources = (
		("invoice", _invoice_rows(company, unpaid_only=(tab != "invoice") or unpaid_only)),
		("custom", _custom_rows(company, unpaid_only=(tab != "custom") or unpaid_only)),
	)
	for source, records in sources:
		doctype, action = ("Sales Invoice", "can_settle") if source == "invoice" else ("Sales Order", "can_pay_dp")
		for row in records:
			row["delivery_pending_status"] = pending.get((doctype, row["name"]), "")
			if row["delivery_pending_status"]:
				row[action] = False
			unpaid = row["remaining"] > 0
			row["is_overdue"] = bool(unpaid and row["due_date"] and _date(row["due_date"]) < today)
			if unpaid:
				summary[f"{source}_count"] += 1
				summary[f"{source}_overdue_count"] += int(row["is_overdue"])
				if source == "invoice":
					summary["invoice_outstanding"] += row["remaining"]
				else:
					summary["custom_remaining"] += row["remaining"]
					summary["custom_dp_paid"] += row["dp_paid"]
			if source == tab:
				rows.append(row)
	summary["total_remaining"] = summary["invoice_outstanding"] + summary["custom_remaining"]
	summary["total_count"] = summary["invoice_count"] + summary["custom_count"]
	return currency, summary, rows


def _attach_items(rows):
	if not rows:
		return
	by_name = {row["name"]: [] for row in rows}
	for item in frappe.get_all(
		"Sales Order Item",
		filters={"parent": ["in", list(by_name)]},
		fields=["parent", "item_code", "item_name", "qty", "custom_ik_konfigurasi", "custom_ik_warna", "custom_ik_ukuran"],
		parent_doctype="Sales Order",
		order_by="idx asc",
	):
		by_name[item["parent"]].append({
			"item_code": item.get("item_code"), "item_name": item.get("item_name"), "qty": item.get("qty"),
			"konfigurasi": item.get("custom_ik_konfigurasi") or "", "warna": item.get("custom_ik_warna") or "",
			"ukuran": item.get("custom_ik_ukuran") or "",
		})
	for row in rows:
		row["items_summary"] = by_name[row["name"]]


def _sort(rows, sort):
	if sort == "date_desc":
		rows.sort(key=lambda r: (_date(r.get("posting_date") or r.get("transaction_date")), r["name"]), reverse=True)
	elif sort in ("amount_asc", "amount_desc"):
		sign = 1 if sort == "amount_asc" else -1
		rows.sort(key=lambda r: (sign * r["remaining"], r["name"]))
	elif sort == "due_asc":
		rows.sort(key=lambda r: (not r["due_date"], _date(r["due_date"]), r["name"]))
	else:
		# Urutan nama tetap naik untuk tanggal sama, termasuk saat tanggal diurutkan turun.
		rows.sort(key=lambda r: r["name"])
		rows.sort(key=lambda r: _date(r["due_date"]), reverse=True)


@frappe.whitelist()
def list_receivables(
	tab: str = "invoice", status: str = "unpaid", search: str = "", due_from: str = "", due_to: str = "",
	overdue_only: int | str | bool = 0, sort: str = "due_asc", limit_start: int = 0, limit_page_length: int = 20,
) -> dict:
	if tab not in ("invoice", "custom"):
		frappe.throw(_("Tab piutang tidak valid."))
	if status not in ("unpaid", "paid", "all"):
		frappe.throw(_("Status piutang tidak valid."))
	if sort not in ("due_asc", "due_desc", "amount_desc", "amount_asc", "date_desc"):
		frappe.throw(_("Urutan piutang tidak valid."))
	currency, summary, rows = _load(tab, unpaid_only=(status == "unpaid"))
	search = (search or "").strip().casefold()
	due_from, due_to = _date(due_from), _date(due_to)
	overdue_only = overdue_only in (1, "1", True, "true")
	filtered = []
	for row in rows:
		unpaid = row["remaining"] > 0
		if status == "unpaid" and not unpaid:
			continue
		if status == "paid" and (unpaid or (tab == "custom" and row["status"] in ("Closed", "Cancelled"))):
			continue
		if overdue_only and not row["is_overdue"]:
			continue
		if search and not any(search in (row[key] or "").casefold() for key in ("customer_name", "customer", "name")):
			continue
		due = _date(row["due_date"])
		if (due_from or due_to) and (not due or due < due_from or (due_to and due > due_to)):
			continue
		filtered.append(row)
	_sort(filtered, sort)
	start = max(int(limit_start or 0), 0)
	length = min(max(int(limit_page_length or 20), 1), 100)
	page = filtered[start:start + length]
	if tab == "custom":
		_attach_items(page)
	return {
		"currency": currency, "summary": summary, "rows": page, "total_count": len(filtered),
		"can_verify_delivery": "delivery_pending_count" in summary and delivery_settings.is_verifikator(),
	}


@frappe.whitelist()
def get_summary() -> dict:
	currency, summary, _rows = _load()
	return {"currency": currency, **summary}

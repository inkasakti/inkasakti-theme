"""Struk POS: satu susunan untuk halaman STRUK di /posapp, cetak, dan PDF (Print Format "Struk POS Inkasakti").
Isi yang tampil diatur di Inkasakti POS Settings, dari /posapp > Settings > Printer dan Struk."""

from html import escape

import frappe
from frappe.utils import cint, flt

from inkasakti_theme.pos_payment.settle import outstanding_of

DOCTYPE = "Inkasakti POS Settings"
# (field, nilai awal)
CHECKS = {
	"struk_logo": 1,
	"struk_catatan_tebal": 1,
	"struk_no_struk": 1,
	"struk_kasir": 1,
	"struk_alamat": 1,
	"struk_no_urut": 1,
	"struk_satuan": 0,
	"struk_total_qty": 1,
	"struk_persen_pajak": 1,
	"struk_tanda_tangan": 1,
}
DEFAULTS = {
	**CHECKS,
	"struk_lebar_logo": 28,
	"struk_header": "",
	"struk_footer": 'Terima kasih\ntelah berbelanja di tempat kami.\n"Kepuasan Anda\nadalah Prioritas Kami"',
}

CSS = """
@page { margin: 0; }
.ik-struk { box-sizing: border-box; width: var(--ik-lebar, 80mm); margin: 0 auto; padding: 3mm 4mm; background: #fff; color: #000; font: var(--ik-huruf, 9pt)/1.35 "Courier New", Courier, monospace; }
.ik-struk table { width: 100%; margin: 0; border-collapse: collapse; table-layout: auto; }
.ik-struk td { padding: 0.3mm 0 !important; border: 0 !important; vertical-align: top; overflow-wrap: anywhere; }
.ik-struk td.r { padding-left: 2mm !important; text-align: right; }
.ik-struk td.n { white-space: nowrap; overflow-wrap: normal; }
.ik-struk hr { margin: 1.8mm 0; border: 0; border-top: 1px dashed #000; }
.ik-struk .c { text-align: center; }
.ik-struk .catatan-tebal { font-weight: 700; }
.ik-struk .kanan { text-align: right; }
.ik-struk .item { margin-bottom: 1.2mm; break-inside: avoid; }
.ik-struk .total td { font-size: 1.12em; font-weight: 700; }
.ik-struk .nama { font-size: 1.2em; font-weight: 700; }
.ik-struk .kaki > div + div { margin-top: 2mm; }
.ik-struk img { display: block; max-width: 100%; margin: 0 auto 1.5mm; filter: grayscale(1) brightness(0.65) contrast(3.6); } /* kuning merek jadi cukup gelap untuk kertas thermal, putih tetap putih */
.ik-struk .ttd td { width: 50%; padding-top: 12mm !important; text-align: center; }
"""


def load_settings() -> dict:
	doc = frappe.get_cached_doc(DOCTYPE)
	return {key: default if doc.get(key) is None else doc.get(key) for key, default in DEFAULTS.items()}


def clean_settings(values: dict) -> dict:
	"""Only the receipt fields, in the type each one is stored as."""
	out = {}
	for key, value in values.items():
		if key in CHECKS:
			out[key] = 1 if cint(value) else 0
		elif key == "struk_lebar_logo":
			out[key] = min(max(cint(value), 10), 60)
		elif key in DEFAULTS:
			out[key] = str(value or "")[:1000]
	return out


def number(value) -> str:
	"""1234567.5 -> 1.234.567,5 (desimal hanya bila ada)."""
	text = f"{flt(value):,.2f}".rstrip("0").rstrip(".")
	return text.translate(str.maketrans(",.", ".,"))


def lines(text) -> str:
	"""Alamat ERPNext (<br>) atau teks biasa menjadi baris HTML yang aman."""
	parts = str(text or "").replace("<br>", "\n").splitlines()
	return "<br>".join(escape(part.strip()) for part in parts if part.strip())


def row(left, right="", cls="") -> str:
	"""`left` dan `right` sudah berupa HTML aman."""
	return f'<tr class="{cls}"><td>{left}</td><td class="r n">{right}</td></tr>'


def table(*rows) -> str:
	return f"<table>{''.join(rows)}</table>" if rows else ""


def status_of(doc) -> str:
	if cint(doc.get("docstatus")) == 0:
		return "DRAF"
	if cint(doc.get("docstatus")) == 2:
		return "DIBATALKAN"
	if cint(doc.get("is_return")):
		return "RETUR"
	return "BELUM LUNAS" if outstanding_of(doc) > 0 else "LUNAS"


def render(doc, settings, company=None, kasir="", later_payments=()) -> str:
	"""HTML struk satu Sales Invoice. Semua isi dokumen di-escape di sini."""
	s, company = settings, company or {}
	symbol = "Rp" if doc.get("currency") in (None, "", "IDR") else doc.get("currency")

	def money(value):
		value = flt(value)
		return f"{'-' if value < 0 else ''}{escape(symbol)} {number(abs(value))}"

	brand = escape((doc.get("company") or "").upper())
	waktu = f"{doc.get('posting_date')} {str(doc.get('posting_time') or '').split('.')[0].zfill(8)}"
	items = doc.get("items") or []
	taxes = doc.get("taxes") or []

	def tax_label(tax):
		rate = flt(tax.get("rate"))
		label = escape(tax.get("description") or "")
		return f"{label} {number(rate)}%" if rate and s["struk_persen_pajak"] and "%" not in label else label

	# Kepala
	head = []
	if s["struk_logo"] and company.get("company_logo"):
		head.append(f'<img src="{escape(company["company_logo"])}" alt="" style="width:{cint(s["struk_lebar_logo"])}mm">')
	head.append(f'<div class="nama">{brand}</div>')
	if doc.get("company_address_display"):
		head.append(f"<div>{lines(doc.get('company_address_display')).replace('<br>', ', ')}</div>")
	header = s["struk_header"] or "\n".join(filter(None, [
		company.get("phone_no"), f"NPWP: {company['tax_id']}" if company.get("tax_id") else "",
	]))
	if header:
		head.append(f"<div>{lines(header)}</div>")
	blocks = [f'<div class="c">{"".join(head)}</div>']

	# Nota dan pelanggan
	info = []
	if s["struk_no_struk"] or s["struk_kasir"]:
		info.append(row(
			f"No. {escape(doc.get('name') or '')}" if s["struk_no_struk"] else "",
			f"Kasir: {escape(kasir)}" if s["struk_kasir"] and kasir else "",
		).replace('class="r n"', 'class="r"'))
	info.append(f'<tr><td class="n">{escape(waktu)}</td><td class="r">{escape(doc.get("customer_name") or "")}</td></tr>')
	buyer = []
	if s["struk_alamat"]:
		buyer = [lines(doc.get("contact_mobile")), lines(doc.get("shipping_address") or doc.get("address_display")).replace("<br>", ", ")]
	buyer.append(escape(doc.get("custom_ik_pos_fulfillment") or ""))
	blocks.append(table(*info) + f'<div class="c">{"<br>".join(filter(None, buyer))}</div>')

	# Barang: harga daftar, lalu jumlah setelah diskon baris
	body, saved, total_qty = [], flt(doc.get("discount_amount")), 0
	for index, item in enumerate(items, 1):
		qty, rate, amount = flt(item.get("qty")), flt(item.get("rate")), flt(item.get("amount"))
		price = max(flt(item.get("price_list_rate")), rate)
		total_qty += qty
		cut = price * qty - amount
		saved += cut
		unit = f" {escape(item.get('uom') or '')}" if s["struk_satuan"] else ""
		title = f"{index}. " if s["struk_no_urut"] else ""
		detail = f"{number(qty)}{unit} x {money(price)}"
		if abs(cut) >= 0.01:
			percent = round(cut / (price * qty) * 100, 2)
			detail = f'<div>{detail}</div><div class="kanan">Diskon ({number(percent)}%) &nbsp;{money(amount)}</div>'
		else:
			detail = table(row(detail, money(amount)))
		body.append(f'<div class="item"><b>{title}{escape(item.get("item_name") or item.get("item_code") or "")}</b>{detail}</div>')
	blocks.append("".join(body))

	# Jumlah
	sums = []
	if s["struk_total_qty"]:
		sums.append(row(f"Total QTY : {number(total_qty)}"))
	sums.append(row("Sub Total", money(doc.get("total"))))
	if flt(doc.get("discount_amount")):
		label = f"Diskon: {escape(doc.get('coupon_code'))}" if doc.get("coupon_code") else "Diskon"
		percent = flt(doc.get("additional_discount_percentage"))
		sums.append(row(f"{label} ({number(percent)}%)" if percent else label, money(doc.get("discount_amount"))))
	sums += [row(tax_label(tax), money(tax.get("tax_amount"))) for tax in taxes if not cint(tax.get("included_in_print_rate"))]
	sums.append(row("Total", money(doc.get("rounded_total") or doc.get("grand_total")), "total"))
	if saved >= 0.01:
		sums.append(row("Anda Hemat", money(saved)))
	if flt(doc.get("change_amount")):
		sums.append(row("Kembali", money(doc.get("change_amount"))))
	blocks.append(table(*sums))

	# Status
	status = status_of(doc)
	unpaid = status == "BELUM LUNAS"
	state = ""
	if unpaid:
		state = table(row("Tipe: kredit", f"Jatuh Tempo: {escape(str(doc.get('due_date') or ''))}"))
	state += f"<div><b>STATUS: {status}</b></div>"
	if unpaid:
		state += f"<div><b>SISA KREDIT: {money(doc.get('outstanding_amount'))}</b></div>"
	blocks.append(state)

	# Riwayat pembayaran: saat checkout, lalu pelunasan lewat Payment Entry
	paid = [(waktu, p.get("mode_of_payment"), p.get("amount")) for p in doc.get("payments") or [] if flt(p.get("amount"))]
	for p in later_payments:
		fee = f" (+ biaya {number(p['fee'])})" if flt(p.get("fee")) else ""
		paid.append((str(p["date"]), f"{p['mode']}{fee}", p["amount"]))
	if paid:
		rows = "".join(
			row(f"<b>{escape(when)}</b>", f"<b>{brand}</b>") + row(escape(mode or ""), money(amount)) for when, mode, amount in paid
		)
		blocks.append(f"<div>Riwayat Pembayaran :</div>{table(rows)}")

	# Catatan dari kasir, sebelum ucapan di kaki struk.
	note = str(doc.get("remarks") or "").strip()
	note_html = "<br>".join(escape(line) for line in note.splitlines()) if note else "-"
	note_class = "c catatan catatan-tebal" if s["struk_catatan_tebal"] else "c catatan"
	blocks.append(f'<div class="{note_class}"><b>Catatan</b><br>{note_html}</div>')

	# Kaki
	foot = [f"<div>{lines(part)}</div>" for part in str(s["struk_footer"] or "").replace("\r", "").split("\n\n") if part.strip()]
	foot += [f"<div>Harga Sudah Termasuk {tax_label(tax)}</div>" for tax in taxes if cint(tax.get("included_in_print_rate"))]
	if foot:
		blocks.append(f'<div class="c kaki">{"".join(foot)}</div>')
	if s["struk_tanda_tangan"] and unpaid:
		blocks.append(f'<table class="ttd"><tr><td>( {brand} )</td><td>( {escape(doc.get("customer_name") or "")} )</td></tr></table>')

	return f'<style>{CSS}</style><div class="ik-struk">{"<hr>".join(blocks)}</div>'


def ik_struk(doc) -> str:
	"""Dipakai Print Format "Struk POS Inkasakti" (hooks.py > jinja) dan get_receipt."""
	company = frappe.db.get_value("Company", doc.get("company"), ["company_logo", "tax_id", "phone_no"], as_dict=True)
	kasir = doc.get("custom_kasir_bertugas") or frappe.db.get_value("User", doc.get("owner"), "full_name") or doc.get("owner")
	later = []
	for ref in frappe.db.get_all(
		"Payment Entry Reference",
		filters={"reference_doctype": "Sales Invoice", "reference_name": doc.get("name"), "docstatus": 1},
		fields=["parent", "allocated_amount"],
		order_by="creation asc",
	):
		entry = frappe.db.get_value("Payment Entry", ref.get("parent"), ["posting_date", "mode_of_payment", "custom_ik_biaya"], as_dict=True)
		later.append({
			"date": entry.get("posting_date"), "mode": entry.get("mode_of_payment") or ref.get("parent"),
			"amount": ref.get("allocated_amount"), "fee": entry.get("custom_ik_biaya"),
		})
	return render(doc, load_settings(), company, kasir, later)


def _require_pos_user():
	if frappe.session.user == "Guest" or not frappe.has_permission("POS Profile", "read"):
		raise frappe.PermissionError


@frappe.whitelist(methods=["GET"])
def get_receipt(name: str) -> dict:
	doc = frappe.get_doc("Sales Invoice", name)
	doc.check_permission("print")
	return {"html": ik_struk(doc), "customer_name": doc.get("customer_name"), "outstanding": outstanding_of(doc)}


@frappe.whitelist(methods=["GET"])
def get_receipt_settings() -> dict:
	_require_pos_user()
	return {"settings": load_settings(), "can_write": bool(frappe.has_permission(DOCTYPE, "write"))}


@frappe.whitelist(methods=["POST"])
def save_receipt_settings(settings: dict) -> dict:
	doc = frappe.get_doc(DOCTYPE, DOCTYPE)
	doc.check_permission("write")
	doc.update(clean_settings(settings))
	doc.save()
	return load_settings()


@frappe.whitelist(methods=["POST"])
def preview_receipt(settings: dict) -> str:
	"""Contoh struk memakai setelan yang belum disimpan."""
	_require_pos_user()
	company = frappe.defaults.get_user_default("Company") or frappe.db.get_single_value("Global Defaults", "default_company")
	info = frappe.db.get_value("Company", company, ["company_logo", "tax_id", "phone_no"], as_dict=True)
	return render({**SAMPLE, "company": company}, {**DEFAULTS, **clean_settings(settings)}, info, "Nama Kasir")


SAMPLE = {
	"docstatus": 1, "name": "ACC-SINV-CONTOH", "posting_date": "2026-01-31", "posting_time": "12:18:27", "due_date": "2026-02-28",
	"remarks": "Hubungi penerima sebelum pengiriman.",
	"currency": "IDR", "customer_name": "Nama Pelanggan", "contact_mobile": "0800-0000-0000", "address_display": "Alamat pelanggan",
	"custom_ik_pos_fulfillment": "Dikirim", "total": 3132580, "discount_amount": 156629, "coupon_code": "PROMO",
	"additional_discount_percentage": 5, "grand_total": 2975951, "outstanding_amount": 1975951,
	"items": [
		{"item_name": "Dipan datar standar 200x120", "qty": 1, "uom": "Pcs", "price_list_rate": 2714000, "rate": 2632580, "amount": 2632580},
		{"item_name": "Bantal", "qty": 2, "uom": "Pcs", "price_list_rate": 250000, "rate": 250000, "amount": 500000},
	],
	"payments": [{"mode_of_payment": "Transfer BRI", "amount": 1000000}],
	"taxes": [{"description": "PPN", "rate": 11, "tax_amount": 0, "included_in_print_rate": 1}],
}


def seed_settings():
	"""Nilai awal untuk field struk yang belum pernah disimpan; tanpa ini form desk menampilkan semuanya mati."""
	stored = frappe.db.get_singles_dict(DOCTYPE)
	for key, default in DEFAULTS.items():
		if stored.get(key) is None:
			frappe.db.set_single_value(DOCTYPE, key, default)

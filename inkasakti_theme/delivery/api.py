"""Antrean, ekspedisi, dan pencatatan lapangan tanpa hak akuntansi bagi sopir."""

import math
from collections import defaultdict

import frappe
from frappe.utils import cint, flt, now_datetime, today

from inkasakti_theme.custom_order import orders
from inkasakti_theme.delivery import fleet, rules, settings, wa
from inkasakti_theme.delivery.fleet import list_fleet, save_driver, save_vehicle  # noqa: F401
from inkasakti_theme.delivery.pwa import STOP, TRIP
from inkasakti_theme.pesanan import kesiapan
from inkasakti_theme.pos_payment import settings as payment_settings
from inkasakti_theme.pos_payment.proof import store_proof
from inkasakti_theme.pos_payment.settle import outstanding_of, total_belanja_of

SI, SO = "Sales Invoice", "Sales Order"
SOURCE_FIELDS = ["name", "customer", "customer_name", "shipping_address_name", "customer_address",
	"contact_mobile", "grand_total", "rounded_total", "docstatus"]
SUMMARY_FIELDS = ["name", "tanggal", "status", "driver", "driver_nama", "helper", "helper_nama", "vehicle",
	"plat_nomor", "mengetahui_nama", "mengetahui_pada"]


@frappe.whitelist()
def get_boot() -> dict:
	user = frappe.session.user
	if user == "Guest":
		raise frappe.PermissionError
	cfg = settings.load()
	return {
		"user": user, "full_name": frappe.utils.get_fullname(user), "company": orders._company(None),
		"roles": {"kepala": settings.is_kepala(), "tim": settings.is_tim(), "verifikator": settings.is_verifikator()},
		"settings": {key: getattr(cfg, key) for key in (
			"wajib_mengetahui", "wajib_foto_kirim", "template_pesan_wa", "tanggal_mulai_antrean")},
		"payment_rules": payment_settings.as_client(payment_settings.load())["rules"],
		"modes_of_payment": frappe.get_all("Mode of Payment", filters={"enabled": 1}, fields=["name", "type"],
			order_by="name asc"),
	}


def _balance(dt, row):
	if dt == SO:
		total, paid, remaining = orders.dp_balance(row)
		if row.get("docstatus") != 1 or orders.dp_closed(row) or flt(row.get("per_billed")):
			remaining = 0
		return total, paid, remaining
	total = flt(row.get("rounded_total") or row.get("grand_total"))
	remaining = outstanding_of(row)
	return total, max(total - remaining, 0), remaining


def _addresses(customers):
	addresses = defaultdict(list)
	mobiles = {}
	if not customers:
		return addresses, mobiles
	links = frappe.get_all("Dynamic Link", filters={"parenttype": "Address", "link_doctype": "Customer",
		"link_name": ["in", list(customers)]}, fields=["parent", "link_name"])
	owners = defaultdict(list)
	for link in links:
		owners[link["parent"]].append(link["link_name"])
	if owners:
		parts = ["address_line1", "address_line2", "city", "state", "pincode"]
		for row in frappe.get_all("Address", filters={"name": ["in", list(owners)], "disabled": 0},
				fields=["name", *parts], order_by="is_shipping_address desc, is_primary_address desc, name asc"):
			display = ", ".join(str(row[k]) for k in parts if row.get(k))
			for customer in owners[row["name"]]:
				addresses[customer].append({"name": row["name"], "display": display})
	for row in frappe.get_all("Customer", filters={"name": ["in", list(customers)]}, fields=["name", "mobile_no"]):
		mobiles[row["name"]] = row.get("mobile_no")
	return addresses, mobiles


def _blocked(names, lock):
	if not names:
		return set()
	stops = frappe.db.get_values(STOP, {"parenttype": TRIP, "reference_name": ["in", list(names)]},
		["parent", "reference_doctype", "reference_name", "status_kirim"], as_dict=True, for_update=lock)
	if not stops:
		return set()
	active = frappe.db.get_values(TRIP, {"name": ["in", list({r["parent"] for r in stops})],
		"status": ["in", list(rules.ACTIVE_TRIP_STATUSES)]}, "name", pluck=True, for_update=lock)
	return {(r["reference_doctype"], r["reference_name"]) for r in stops
		if r["parent"] in active or r["status_kirim"] == "Terkirim"}


def _candidates(company, selected=None):
	# Kunci nota sebelum memeriksa ulang tujuan agar dua permintaan tidak membuat ekspedisi ganda.
	lock = selected is not None
	start = settings.load().tanggal_mulai_antrean
	sources, items, converted = {}, defaultdict(list), defaultdict(set)
	for dt, date, extra in (
		(SI, "posting_date", ["is_pos", "is_return", "custom_ik_pos_fulfillment", "outstanding_amount"]),
		(SO, "transaction_date", ["advance_paid", "custom_ik_siap_kirim", "per_billed", "status"]),
	):
		filters = {"company": company, "docstatus": 1}
		if start:
			filters[date] = [">=", start]
		if lock:
			names = [name for kind, name in selected if kind == dt]
			if not names:
				continue
			filters["name"] = ["in", names]
		if dt == SI:
			filters["is_return"] = 0
		else:
			filters.update(custom_ik_jenis_pesanan="Custom", per_billed=0,
				status=["not in", ["Closed", "Completed", "Cancelled"]])
		rows = frappe.db.get_values(dt, filters, SOURCE_FIELDS + [date, *extra], as_dict=True,
			order_by="name asc", for_update=lock)
		if not rows:
			continue
		for row in rows:
			sources[dt, row["name"]] = row
		fields = ["parent", "item_name", "item_code", "qty"]
		if dt == SI:
			fields.append("sales_order")
		for item in frappe.get_all(dt + " Item", filters={"parent": ["in", [r["name"] for r in rows]]},
				fields=fields, order_by="idx asc"):
			items[dt, item["parent"]].append(f"{flt(item.get('qty')):g}x {item.get('item_name') or item.get('item_code')}")
			if item.get("sales_order"):
				converted[item["parent"]].add(item["sales_order"])

	linked = {so for orders_set in converted.values() for so in orders_set}
	# Ikut kunci Sales Order asal nota: status QC di Pesanan berubah di bawah kunci yang sama.
	custom = set(frappe.db.get_values(SO, {"name": ["in", list(linked)], "company": company,
		"custom_ik_jenis_pesanan": "Custom", "docstatus": 1}, "name", pluck=True, order_by="name asc", for_update=lock)) if linked else set()
	blocked = _blocked({name for _, name in sources} | custom, lock)
	for key, row in list(sources.items()):
		dt, name = key
		origins = converted[name] & custom
		if key in blocked or (dt == SI and (
			any((SO, so) in blocked for so in origins)
			or not (origins or (row.get("is_pos") and row.get("custom_ik_pos_fulfillment") == "Dikirim"))
		)):
			del sources[key]
	held = kesiapan.tertahan({name for dt, name in sources if dt == SO} | custom, for_update=lock)
	addresses, mobiles = _addresses({row["customer"] for row in sources.values()})
	for (dt, name), row in sources.items():
		customer = row["customer"]
		options = addresses[customer]
		preferred = row.get("shipping_address_name") or row.get("customer_address")
		address = next((a for a in options if a["name"] == preferred), options[0] if options else {})
		total, paid, remaining = _balance(dt, row)
		yield {
			"reference_doctype": dt, "reference_name": name, "tanggal": row.get("posting_date") or row.get("transaction_date"),
			"customer": customer, "customer_name": row.get("customer_name") or customer,
			"no_hp": mobiles.get(customer) or row.get("contact_mobile") or "",
			"alamat": address.get("display", ""), "addresses": options,
			"ringkasan_barang": ", ".join(items[dt, name]), "total_nota": total, "dp_terbayar": paid,
			"sisa_tagihan": remaining, "status_bayar_awal": rules.initial_payment_status(total, paid, remaining),
			# Produksi yang belum diterima penuh menahan pesanan dan nota yang menautnya.
			"siap_kirim": 0 if held & ({name} | converted[name]) else 1 if dt == SI else cint(row.get("custom_ik_siap_kirim")),
		}


@frappe.whitelist()
def list_queue(search: str = "", include_unready_custom: int = 0) -> dict:
	fleet.require_kepala()
	result = {"ready_invoices": [], "ready_custom": [], "unready_custom": []}
	search = search.strip().casefold()
	for row in _candidates(orders._company(None)):
		if search and not any(search in (row[k] or "").casefold() for k in (
				"reference_name", "customer", "customer_name", "no_hp", "alamat", "ringkasan_barang")):
			continue
		# Pemilih nota dan alamat di QueuePage juga memakai name dan alamat.
		row["name"] = row["reference_name"]
		row["addresses"] = [{**address, "alamat": address["display"]} for address in row["addresses"]]
		if row["reference_doctype"] == SI:
			if row["siap_kirim"]:
				result["ready_invoices"].append(row)
		elif row["siap_kirim"]:
			result["ready_custom"].append(row)
		elif cint(include_unready_custom):
			result["unready_custom"].append(row)
	return result


@frappe.whitelist(methods=["POST"])
def set_custom_ready(sales_order: str, ready: int = 1) -> dict:
	fleet.require_kepala()
	row = next(_candidates(orders._company(None), [(SO, sales_order)]), None)
	if not row:
		frappe.throw("Pesanan custom tidak tersedia dalam antrean.")
	if cint(ready) and kesiapan.delivery_ready(sales_order, for_update=True) is False:
		frappe.throw(frappe._("Hasil produksi pesanan ini belum diterima penuh di aplikasi Pesanan."))
	row["siap_kirim"] = int(bool(cint(ready)))
	frappe.db.set_value(SO, sales_order, "custom_ik_siap_kirim", row["siap_kirim"])
	return row


def _snapshot_stops(company, requested):
	if not isinstance(requested, list) or not requested:
		frappe.throw("Pilih minimal satu nota pengiriman.")
	refs = {}
	for item in requested:
		if not isinstance(item, dict):
			frappe.throw("Tujuan tidak valid.")
		dt, name = item.get("reference_doctype"), item.get("reference_name")
		if dt not in (SI, SO) or not isinstance(name, str) or not name.strip() or (dt, name) in refs:
			frappe.throw("Nota tidak valid atau dipilih dua kali.")
		refs[dt, name] = item
	available = {(r["reference_doctype"], r["reference_name"]): r for r in _candidates(company, refs)}
	stops = []
	for key, item in refs.items():
		row = available.get(key)
		if not row or not row["siap_kirim"]:
			frappe.throw(f"Nota {key[1]} belum siap, sedang dikirim, atau sudah terkirim.")
		for field in ("no_hp", "alamat"):
			if item.get(field):
				if not isinstance(item[field], str):
					frappe.throw("Alamat atau nomor HP tidak valid.")
				row[field] = item[field].strip()
		for field in ("tanggal", "addresses", "siap_kirim"):
			del row[field]
		stops.append({
			**row, "urutan": len(stops) + 1, "status_kirim": "Menunggu", "barang_cocok": 0, "barang_dimuat": 0,
			"status_verifikasi_bayar": "Belum Ditagih" if row["sisa_tagihan"] else "Tidak Perlu",
		})
	return stops


@frappe.whitelist(methods=["POST"])
def create_trip(payload: dict | str | None = None, **kwargs) -> dict:
	fleet.require_kepala()
	data = fleet.parse_payload(payload, kwargs)
	company = orders._company(None)
	if not all(isinstance(data.get(k), str) and data[k].strip() for k in ("helper", "driver", "vehicle")):
		frappe.throw("Pilih helper, sopir, dan kendaraan.")
	driver = frappe.get_doc("Driver", data["driver"])
	vehicle = frappe.get_doc("Vehicle", data["vehicle"])
	if driver.status != "Active" or vehicle.company != company:
		frappe.throw("Pilih sopir aktif dan kendaraan perusahaan ini.")
	driver_user = driver.get("user")
	if driver.get("employee"):
		employee = fleet.active_employee(driver.employee, company)
		driver_user = driver_user or employee.user_id
	helper = fleet.active_employee(data["helper"], company)
	# Helper = PIC pengiriman (kontak pelanggan, foto, pelunasan). Tanpa akun tim, hanya kepala yang lolos pemeriksaan akses.
	doc = frappe.get_doc({
		"doctype": TRIP, "company": company, "tanggal": data.get("tanggal") or today(), "status": "Draft",
		"driver": driver.name, "driver_nama": driver.full_name, "driver_user": driver_user,
		"helper": helper.name if helper else None, "helper_nama": helper.employee_name if helper else None,
		"helper_user": helper.user_id if helper else None, "vehicle": vehicle.name, "plat_nomor": vehicle.license_plate,
		"catatan": data.get("catatan"), "stops": _snapshot_stops(company, data.get("stops")),
	}).insert(ignore_permissions=True)
	return get_trip(doc.name)


def _load_trip(name, *, write=False):
	fleet.require_team()
	doc = frappe.get_doc(TRIP, name, for_update=write)
	if doc.company != orders._company(None) or (
		not settings.is_kepala() and frappe.session.user not in (doc.get("driver_user"), doc.get("helper_user"))
	):
		raise frappe.PermissionError
	return doc


def _totals(stops):
	return {
		"total_stops": len(stops),
		"delivered_stops": sum(s.get("status_kirim") == "Terkirim" for s in stops),
		"cash_held_total": sum(flt(s.get("nominal_lapangan")) + flt(s.get("biaya_metode")) for s in stops
			if s.get("status_verifikasi_bayar") == "Tunai di Sopir"),
	}


@frappe.whitelist()
def list_trips(status: str = "active", mine_only: int = 0) -> list[dict]:
	fleet.require_team()
	company = orders._company(None)
	filters = {"company": company}
	if status == "active":
		filters["status"] = ["in", list(rules.ACTIVE_TRIP_STATUSES)]
	elif status in rules.ACTIVE_TRIP_STATUSES + rules.FINAL_TRIP_STATUSES:
		filters["status"] = status
	elif status != "all":
		frappe.throw("Status ekspedisi tidak valid.")
	mine = None
	if cint(mine_only) or not settings.is_kepala():
		mine = {"driver_user": frappe.session.user, "helper_user": frappe.session.user}
	trips = frappe.get_all(TRIP, filters=filters, or_filters=mine, fields=SUMMARY_FIELDS, order_by="tanggal desc, name desc")
	if not trips:
		return []
	vehicles = {v["name"]: v for v in fleet.vehicles(company, {t["vehicle"] for t in trips})}
	stops = defaultdict(list)
	for row in frappe.get_all(STOP, filters={"parent": ["in", [t["name"] for t in trips]], "parenttype": TRIP},
			fields=["parent", "status_kirim", "status_verifikasi_bayar", "nominal_lapangan", "biaya_metode"]):
		stops[row["parent"]].append(row)
	return [{**trip, **_totals(stops[trip["name"]]),
		"bbm_barcode_api_url": vehicles.get(trip["vehicle"], {}).get("bbm_barcode_api_url", "")} for trip in trips]


def _detail(doc):
	result = doc.as_dict()
	vehicles = fleet.vehicles(doc.company, [doc.vehicle])
	result["vehicle_info"] = vehicles[0] if vehicles else {}
	result["bbm_barcode_api_url"] = result["vehicle_info"].get("bbm_barcode_api_url", "")
	result.update(_totals(doc.stops))
	template = settings.load().template_pesan_wa
	live = {}
	for dt, fields in ((SI, ["outstanding_amount", "is_return"]), (SO, ["advance_paid", "per_billed", "status"])):
		names = [s.reference_name for s in doc.stops if s.reference_doctype == dt
			and s.get("status_verifikasi_bayar") != "Terverifikasi"]
		if names:
			for row in frappe.get_all(dt, filters={"name": ["in", names], "company": doc.company},
					fields=["name", "docstatus", "rounded_total", "grand_total", *fields]):
				live[dt, row["name"]] = _balance(dt, row)[2]
	result["stops"] = []
	for row in doc.stops:
		stop = row.as_dict()
		key = row.reference_doctype, row.reference_name
		stop["sisa_tagihan"] = live.get(key, row.sisa_tagihan)
		number = wa.normalize_id_phone(row.no_hp)
		stop["tel_url"] = f"tel:+{number}" if number else ""
		stop["wa_url"] = wa.build_wa_url(row.no_hp, template, customer=row.customer_name,
			nota=row.reference_name, alamat=row.alamat, sisa=stop["sisa_tagihan"])
		result["stops"].append(stop)
	return result


@frappe.whitelist()
def get_trip(name: str) -> dict:
	return _detail(_load_trip(name))


def _save(doc, stop=None, key=""):
	if stop and key:
		stop.synced_client_keys = rules.append_client_key(stop.get("synced_client_keys"), key)
	doc.save(ignore_permissions=True)
	return _detail(doc)


def _stop(doc, name, key):
	for row in doc.stops:
		if row.name == name:
			return None if rules.has_client_key(row.get("synced_client_keys"), key) else row
	frappe.throw("Tujuan tidak ada dalam ekspedisi.")


@frappe.whitelist(methods=["POST"])
def update_checklist(trip: str, stop_name: str, barang_cocok: int = 0, barang_dimuat: int = 0, client_key: str = "") -> dict:
	doc = _load_trip(trip, write=True)
	stop = _stop(doc, stop_name, client_key)
	if stop is None:
		return _detail(doc)
	if doc.status not in ("Draft", "Siap Berangkat"):
		frappe.throw("Checklist hanya dapat diubah sebelum berangkat.")
	stop.barang_cocok = int(bool(cint(barang_cocok)))
	stop.barang_dimuat = int(bool(cint(barang_dimuat)))
	return _save(doc, stop, client_key)


@frappe.whitelist(methods=["POST"])
def approve_trip(trip: str) -> dict:
	fleet.require_kepala()
	doc = _load_trip(trip, write=True)
	if not rules.can_transition_trip(doc.status, "Siap Berangkat"):
		frappe.throw("Hanya ekspedisi Draft yang dapat disetujui.")
	doc.mengetahui_user = frappe.session.user
	doc.mengetahui_nama = frappe.utils.get_fullname(doc.mengetahui_user)
	doc.mengetahui_pada = now_datetime()
	doc.status = "Siap Berangkat"
	return _save(doc)


@frappe.whitelist(methods=["POST"])
def depart_trip(trip: str) -> dict:
	doc = _load_trip(trip, write=True)
	try:
		rules.validate_depart(doc.status, doc.stops, wajib_mengetahui=settings.load().wajib_mengetahui,
			mengetahui_user=doc.get("mengetahui_user"))
	except rules.DeliveryRuleError as exc:
		frappe.throw(str(exc))
	doc.waktu_berangkat = now_datetime()
	doc.status = "Dalam Perjalanan"
	for stop in doc.stops:
		stop.status_kirim = "Diantar"
	return _save(doc)


@frappe.whitelist(methods=["POST"])
def complete_trip(trip: str, client_key: str = "") -> dict:
	doc = _load_trip(trip, write=True)
	if doc.status == "Selesai" and client_key:
		return _detail(doc)
	try:
		rules.validate_complete(doc.status, doc.stops)
	except rules.DeliveryRuleError as exc:
		frappe.throw(str(exc))
	doc.status = "Selesai"
	doc.waktu_pulang = now_datetime()
	return _save(doc)


@frappe.whitelist(methods=["POST"])
def cancel_trip(trip: str, alasan: str = "") -> dict:
	fleet.require_kepala()
	doc = _load_trip(trip, write=True)
	if not rules.can_transition_trip(doc.status, "Dibatalkan"):
		frappe.throw("Ekspedisi sudah berangkat atau dibatalkan.")
	doc.status = "Dibatalkan"
	if alasan.strip():
		doc.catatan = ((doc.get("catatan") or "") + "\nDibatalkan: " + alasan.strip()).strip()
	return _save(doc)


def _note(stop, message):
	stop.catatan_verifikasi = "\n".join(filter(None, [stop.get("catatan_verifikasi"), message]))


def _review(stop, message, *, escalate=True):
	if escalate and not stop.get("payment_entry") and stop.get("status_verifikasi_bayar") != "Terverifikasi":
		stop.status_verifikasi_bayar = "Perlu Tinjau"
	_note(stop, f"{now_datetime()} · {frappe.session.user} · {message}")


@frappe.whitelist(methods=["POST"])
def deliver_stop(
	trip: str, stop_name: str, status_kirim: str, nama_penerima: str = "", catatan_kirim: str = "",
	foto_data_url: str | None = None, client_key: str = "",
) -> dict:
	doc = _load_trip(trip, write=True)
	stop = _stop(doc, stop_name, client_key)
	if stop is None:
		return _detail(doc)
	if status_kirim not in ("Terkirim", "Gagal Kirim"):
		frappe.throw("Status pengiriman tidak valid.")
	conflict = doc.status in rules.FINAL_TRIP_STATUSES or stop.status_kirim in ("Terkirim", "Gagal Kirim")
	if not conflict:
		if doc.status != "Dalam Perjalanan":
			frappe.throw("Ekspedisi belum berangkat.")
		if status_kirim == "Gagal Kirim" and not catatan_kirim.strip():
			frappe.throw("Isi alasan gagal kirim.")
		if status_kirim == "Terkirim" and settings.load().wajib_foto_kirim and not foto_data_url:
			frappe.throw("Foto pengiriman wajib diunggah.")
	photo = store_proof(foto_data_url, "pengiriman", TRIP, doc.name) if foto_data_url else None
	if conflict:
		# Pertahankan hasil pertama dan tautkan bukti kedua pada catatan pemeriksaan.
		_review(stop, f"Ekspedisi {doc.status}, tujuan {stop.status_kirim}. Laporan lain: "
			f"{status_kirim}, {nama_penerima}, {catatan_kirim} {photo or ''}".strip(),
			escalate=stop.get("status_verifikasi_bayar") != "Tidak Perlu")
		if photo and not stop.get("foto_pengiriman") and doc.status == "Dibatalkan":
			stop.foto_pengiriman = photo
	else:
		stop.status_kirim = status_kirim
		stop.nama_penerima = nama_penerima
		stop.catatan_kirim = catatan_kirim
		stop.waktu_terkirim = now_datetime()
		stop.foto_pengiriman = photo
		if status_kirim == "Gagal Kirim":
			if stop.status_verifikasi_bayar == "Belum Ditagih":
				stop.status_verifikasi_bayar = "Tidak Perlu"
			elif stop.get("nominal_lapangan"):
				_review(stop, "Pengiriman gagal setelah pelunasan dicatat.")
	return _save(doc, stop, client_key)


def _payment_inputs(metode, nominal, mode, photo):
	if metode not in ("Cash", "Transfer", "Tidak Ada") or not math.isfinite(nominal):
		frappe.throw("Metode atau nominal tidak valid.")
	if metode == "Tidak Ada":
		if nominal or mode:
			frappe.throw("Kosongkan nominal dan metode pembayaran.")
		return
	if nominal <= 0:
		frappe.throw("Nominal harus lebih dari nol.")
	if metode == "Transfer" and not (mode and photo):
		frappe.throw("Pilih metode dan unggah foto bukti transfer.")
	if mode:
		kind = frappe.db.get_value("Mode of Payment", {"name": mode, "enabled": 1}, "type")
		if not kind or (kind == "Cash") != (metode == "Cash"):
			frappe.throw("Metode pembayaran tidak sesuai.")


@frappe.whitelist(methods=["POST"])
def record_field_payment(
	trip: str, stop_name: str, metode: str, nominal: float = 0, mode_of_payment: str | None = None,
	foto_data_url: str | None = None, catatan: str = "", client_key: str = "",
) -> dict:
	doc = _load_trip(trip, write=True)
	stop = _stop(doc, stop_name, client_key)
	if stop is None:
		return _detail(doc)
	if doc.status in ("Draft", "Siap Berangkat"):
		frappe.throw("Ekspedisi belum berangkat.")
	_payment_inputs(metode, nominal, mode_of_payment, foto_data_url)
	if stop.reference_doctype not in (SI, SO):
		frappe.throw("Jenis nota tidak valid.")
	source = frappe.get_doc(stop.reference_doctype, stop.reference_name, for_update=True)
	if source.company != doc.company:
		raise frappe.PermissionError
	total, _, remaining = _balance(stop.reference_doctype, source)
	if stop.reference_doctype == SI:
		total = total_belanja_of(source)
	fee, _ = rules.compute_delivery_fee(total, nominal, mode_of_payment, payment_settings.load().rules)
	photo = store_proof(foto_data_url, mode_of_payment or metode, TRIP, doc.name) if foto_data_url else None

	reasons = []
	if doc.status == "Dibatalkan" or stop.status_kirim == "Gagal Kirim":
		reasons.append(f"Ekspedisi {doc.status}, tujuan {stop.status_kirim}")
	if remaining <= 0 and nominal:
		reasons.append("Nota sudah lunas, dibatalkan, atau sudah difakturkan")
	elif nominal > remaining:
		reasons.append(f"Nominal melebihi sisa tagihan {remaining}")
	previous = stop.status_verifikasi_bayar
	if previous not in ("Ditolak", "Belum Ditagih") or stop.get("payment_entry"):
		reasons.append(f"Status sebelumnya {previous}")
	if reasons:
		_review(stop, ". ".join(reasons) + f". Laporan: {metode} {mode_of_payment or ''} "
			f"{nominal} (biaya {fee}) {catatan} {photo or ''}".strip())
		# Jangan ganti setoran pertama atau bukti yang sudah terhubung ke Payment Entry.
		if stop.get("payment_entry") or (previous in (*rules.PENDING_VERIFY_STATUSES, "Terverifikasi")
				and (stop.get("nominal_lapangan") or stop.get("foto_bukti_bayar"))):
			return _save(doc, stop, client_key)
	else:
		stop.status_verifikasi_bayar = {
			"Cash": "Tunai di Sopir", "Transfer": "Menunggu Verifikasi", "Tidak Ada": "Belum Ditagih",
		}[metode]
		if catatan.strip():
			_note(stop, catatan.strip())
	stop.nominal_lapangan = nominal
	stop.metode_bayar_lapangan = metode
	stop.mode_of_payment = mode_of_payment or None
	stop.biaya_metode = fee
	stop.foto_bukti_bayar = photo
	return _save(doc, stop, client_key)

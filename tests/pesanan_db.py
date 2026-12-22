"""Frappe palsu untuk modul Pesanan: skema dibaca dari JSON DocType, transaksi mengikuti REPEATABLE READ.

Baca biasa melihat snapshot awal permintaan. Baca `for_update` melihat data yang sudah commit. `race()` menjalankan
permintaan lain sampai commit tepat sebelum kunci pertama pada satu DocType, seperti menunggu kunci baris MariaDB.
"""

import copy
import datetime as dt
import importlib
import json
import sys
import types

from tests import frappe_stub
from tests.helpers import APP, load_app_module

D = frappe_stub._dict
COMPANY = "PT. Inkasakti"
SCHEMA = {}
for path in (APP / "inkasakti_theme" / "doctype").glob("*/*.json"):
	meta = json.loads(path.read_text(encoding="utf8"))
	SCHEMA[meta["name"]] = meta
SYSTEM = {"doctype", "name", "parent", "parenttype", "parentfield", "idx", "owner", "creation", "modified"}


class DuplicateEntryError(Exception):
	pass


class UniqueValidationError(frappe_stub.ValidationError):
	pass


def _match(row, filters):
	for key, cond in (filters or {}).items():
		value = row.get(key)
		op, target = cond if isinstance(cond, (list, tuple)) else ("=", cond)
		if not {
			"=": lambda: value == target, "!=": lambda: value != target, "in": lambda: value in target,
			"not in": lambda: value not in target, ">=": lambda: value is not None and str(value) >= str(target), "<": lambda: value is not None and value < target,
			"like": lambda: target.strip("%").lower() in str(value or "").lower(),
		}[op]():
			return False
	return True


def _sort(rows, order_by):
	for part in reversed([p.split() for p in (order_by or "").split(",") if p.strip()]):
		rows.sort(key=lambda r, k=part[0]: (r.get(k) is not None, r.get(k)), reverse=part[-1].lower() == "desc")
	return rows


class Doc(D):
	def _rows(self, value, field):
		child = next(f["options"] for f in SCHEMA[self.doctype]["fields"] if f["fieldname"] == field)
		return [D({"doctype": child, "parenttype": self.doctype, "parentfield": field, **row}) for row in value]

	def __init__(self, data):
		super().__init__(data)
		for f in SCHEMA.get(self.doctype, {}).get("fields", []):
			if f["fieldtype"] in ("Table", "Table MultiSelect"):
				self[f["fieldname"]] = self._rows(self.get(f["fieldname"]) or [], f["fieldname"])

	def set(self, field, value):
		self[field] = self._rows(value, field)

	def append(self, field, row):
		self[field] += self._rows([row], field)

	def get_content(self):
		return self.content

	def insert(self, ignore_permissions=False):
		DB.insert(self)
		return self

	def save(self, ignore_permissions=False):
		DB.write(self)
		return self


class Database:
	def __init__(self):
		self.committed, self.counter, self.pending_race, self.locks = {}, 0, None, []
		self.begin()

	def begin(self):
		self.snapshot, self.writes = dict(self.committed), {}

	rollback = begin

	def view(self, lock):
		return {**(self.committed if lock else self.snapshot), **self.writes}

	def commit(self):
		self.committed = {**self.committed, **self.writes}
		self.begin()

	def request(self, fn, *args, **kwargs):
		self.begin()
		try:
			result = fn(*args, **kwargs)
		except Exception:
			self.begin()
			raise
		self.commit()
		return copy.deepcopy(result)

	def race(self, doctype, fn):
		self.pending_race = (doctype, fn)

	def _lock(self, doctype):
		self.locks.append(doctype)
		if self.pending_race and self.pending_race[0] == doctype:
			fn, self.pending_race = self.pending_race[1], None
			mine = self.snapshot, self.writes
			user = frappe_stub.FRAPPE.session.user
			self.request(fn)
			frappe_stub.FRAPPE.session.user = user
			self.snapshot, self.writes = mine

	def rows(self, doctype, lock=False):
		if lock:
			self._lock(doctype)
		found = []
		for (kind, _), doc in self.view(lock).items():
			if kind == doctype:
				found.append(doc)
			elif SCHEMA.get(doctype, {}).get("istable"):
				for value in doc.values():
					if isinstance(value, list):
						found += [r for r in value if isinstance(r, dict) and r.get("doctype") == doctype]
		return found

	# --- tulis, dengan pemeriksaan skema ---

	def _check(self, row, name):
		meta = SCHEMA.get(row["doctype"])
		if not meta or row["doctype"].startswith("Inkasakti Custom"):
			return
		fields = {f["fieldname"]: f for f in meta["fields"]}
		unknown = set(row) - set(fields) - SYSTEM
		assert not unknown, f"{row['doctype']}: field tidak ada di JSON {unknown}"
		for key, f in fields.items():
			value = row.get(key)
			if value in (None, "") and f.get("default") and f["fieldtype"] in ("Select", "Check"):
				value = row[key] = int(f["default"]) if f["fieldtype"] == "Check" else f["default"]
			if f.get("reqd"):
				assert value not in (None, ""), f"{row['doctype']}.{key} wajib"
			if value in (None, ""):
				if f.get("unique"):
					row[key] = None
				continue
			kind = f["fieldtype"]
			if kind == "Select":
				assert value in f["options"].split("\n"), f"{row['doctype']}.{key}: {value!r}"
			elif kind in ("Int", "Check"):
				assert type(value) is int, f"{row['doctype']}.{key}: {value!r}"
			elif kind == "Data":
				assert isinstance(value, str) and len(value) <= 140, f"{row['doctype']}.{key}: {value!r}"
			elif kind == "Link" and f["options"].startswith("Inkasakti "):
				assert (f["options"], value) in self.view(True), f"{row['doctype']}.{key}: {value} tidak ada"
			if f.get("unique"):
				for other in self._current(row["doctype"]):
					if other.get(key) == value and (other.get("parent") or other["name"]) != name:
						raise UniqueValidationError(f"{row['doctype']}.{key} {value} harus unik")

	def _current(self, doctype):
		saved, self.pending_race = self.pending_race, None
		try:
			return self.rows(doctype, lock=True)
		finally:
			self.pending_race = saved
			self.locks.pop()

	def insert(self, doc):
		self.counter += 1
		auto = SCHEMA.get(doc.doctype, {}).get("autoname", "")
		if auto.startswith("field:"):
			doc.name = doc[auto[6:]]
		if not doc.name:
			prefix = auto.split(":")[-1].split("-")[0] or doc.doctype[:3].upper()
			doc.name = f"{prefix}-{self.counter:04d}"
		if auto.startswith("field:"):
			self._lock(doc.doctype)
		if (doc.doctype, doc.name) in self.view(True):
			raise DuplicateEntryError(doc.name)
		doc.creation = self.counter
		if doc.doctype == "File" and not doc.file_url:
			doc.file_url = "/private/files/" + doc.file_name
		self.write(doc)

	def write(self, doc):
		for key, value in doc.items():
			if isinstance(value, list) and value and isinstance(value[0], dict) and "parentfield" in value[0]:
				for i, row in enumerate(value, 1):
					row.update(parent=doc.name, idx=i)
					self._check(row, doc.name)
		self._check(doc, doc.name)
		self.counter += 1
		doc.modified = self.counter
		self.writes[doc.doctype, doc.name] = copy.deepcopy(doc)

	# --- frappe.db ---

	def get_values(self, doctype, filters=None, fieldname="name", as_dict=False, order_by=None, for_update=False, pluck=False):
		filters = filters if isinstance(filters, dict) else {"name": filters}
		fields = [fieldname] if isinstance(fieldname, str) else fieldname
		rows = _sort([r for r in self.rows(doctype, for_update) if _match(r, filters)], order_by)
		self._known(doctype, [*fields, *filters])
		if pluck:
			return [r.get(fieldname) for r in rows]
		return copy.deepcopy([D({k: r.get(k) for k in fields}) if as_dict else tuple(r.get(k) for k in fields) for r in rows])

	def _known(self, doctype, keys):
		if doctype in SCHEMA:
			unknown = set(keys) - {f["fieldname"] for f in SCHEMA[doctype]["fields"]} - SYSTEM
			assert not unknown, f"{doctype}: kolom tidak ada {unknown}"

	def get_value(self, doctype, filters=None, fieldname="name", as_dict=False, for_update=False):
		rows = self.get_values(doctype, filters, fieldname, as_dict=as_dict, for_update=for_update)
		if not rows:
			return None
		return rows[0] if as_dict or not isinstance(fieldname, str) else rows[0][0]

	def exists(self, doctype, filters):
		return self.get_value(doctype, filters, "name")

	def set_value(self, doctype, filters, field, value=None):
		values = field if isinstance(field, dict) else {field: value}
		self._known(doctype, values)
		for row in self.get_values(doctype, filters, ["name"], as_dict=True, for_update=True):
			doc = copy.deepcopy(self.view(True)[doctype, row.name])
			doc.update(values)
			self.write(doc)

	def get_singles_dict(self, doctype, **kw):
		return {k: v for k, v in self.view(False).get((doctype, doctype), {}).items() if k not in SYSTEM and not isinstance(v, list)}

	def get_all(self, doctype, filters=None, fields=None, or_filters=None, pluck=None, order_by=None, limit=None, parent_doctype=None,
			limit_start=0, limit_page_length=0):
		if SCHEMA.get(doctype, {}).get("istable"):
			assert parent_doctype, doctype
		self._known(doctype, [*(fields or []), *(filters or {}), *(or_filters or {}), *([pluck] if pluck else [])])
		rows = [r for r in self.rows(doctype) if _match(r, filters) and (not or_filters or any(_match(r, {k: v}) for k, v in or_filters.items()))]
		rows = _sort(rows, order_by)[limit_start:]
		size = limit or limit_page_length
		rows = rows[:size] if size else rows
		return [r.get(pluck) for r in rows] if pluck else copy.deepcopy([D({k: r.get(k) for k in fields or ["name"]}) for r in rows])


DB = None


def setup():
	"""(frappe, db, api) dengan PIC, penerima hasil, dua tukang, Accounting, tester, dan satu Sales Order custom."""
	global DB
	frappe = frappe_stub.install()
	load_app_module("brand")
	DB = db = Database()
	frappe.db = db
	frappe.DuplicateEntryError = DuplicateEntryError
	frappe.get_all = db.get_all
	frappe.clear_messages = lambda: None
	hashes = iter(range(1, 10**6))
	frappe.generate_hash = lambda length=10, txt=None: f"{next(hashes):0{length}d}"
	frappe.sessions = types.SimpleNamespace(get_csrf_token=lambda: "csrf")

	def get_doc(data, name=None, for_update=False):
		if isinstance(data, dict):
			return Doc(data)
		if for_update:
			db._lock(data)
		doc = db.view(for_update).get((data, name))
		if doc is None:
			raise frappe_stub.DoesNotExistError(name)
		return copy.deepcopy(doc)

	frappe.get_doc = get_doc
	frappe.get_single = lambda dt: get_doc(dt, dt)
	frappe.get_cached_doc = lambda dt, name=None: db.view(False).get((dt, dt), D())
	frappe.get_roles = lambda user=None: (
		sorted({r["role"] for r in db.rows("Has Role")}) if (user or frappe.session.user) == "Administrator"
		else [r["role"] for r in db.rows("Has Role") if r["parent"] == (user or frappe.session.user)])
	frappe.utils.get_fullname = lambda user: (user or "").split("@")[0].title()
	frappe.utils.convert_utc_to_system_timezone = lambda t: t.astimezone(dt.timezone(dt.timedelta(hours=frappe.tz)))
	frappe.tz = 9
	erpnext = types.ModuleType("erpnext")
	erpnext.get_default_company = lambda: COMPANY
	sys.modules["erpnext"] = erpnext
	for name in [m for m in sys.modules if m.startswith(("inkasakti_theme.pesanan", "inkasakti_theme.pos_payment", "inkasakti_theme.custom_order", "inkasakti_theme.delivery"))]:
		del sys.modules[name]
	api = importlib.import_module("inkasakti_theme.pesanan.api")
	rules = importlib.import_module("inkasakti_theme.pesanan.rules")
	frappe.clock.now = dt.datetime(2027, 1, 9, 16, 0)  # Sabtu sore WIT
	rules.sekarang_wit = lambda: (frappe.clock.now - dt.timedelta(hours=frappe.tz - 9)).replace(tzinfo=rules.WIT)

	def raw(doctype, name, **values):
		db.committed[doctype, name] = Doc({"doctype": doctype, "name": name, **values})

	frappe.raw = raw
	for user, role in (("likfaida@x", "Manajer Pesanan"), ("pic@x", "Manajer Pesanan"), ("andi@x", "Tukang Borongan"), ("beni@x", "Tukang Borongan"),
			("akun@x", "Accounting Pesanan"), ("tester@x", "Tester Pesanan"), ("lain@x", "Employee"), ("keluar@x", "Manajer Pesanan")):
		raw("User", user, enabled=int(user != "keluar@x"), full_name=user.split("@")[0].title())
		raw("Has Role", "HR-" + user, parent=user, parenttype="User", role=role)
	raw("Inkasakti Pesanan Settings", "Inkasakti Pesanan Settings", penerima_hasil="likfaida@x")
	raw("Sales Order", "SO-1", company=COMPANY, docstatus=1, status="To Deliver and Bill", custom_ik_jenis_pesanan="Custom", customer="Budi",
		delivery_date=dt.date(2027, 1, 20), custom_ik_siap_kirim=0)
	for name, kat, qty in (("I-SOFA1", "Sofa", 1.0), ("I-SOFA2", "Sofa", 1.0), ("I-DIPAN", "Dipan", 3.0)):
		raw("Sales Order Item", name, parent="SO-1", parenttype="Sales Order", qty=qty, item_code="CUSTOM", item_group=f"Custom | {kat}",
			item_name="Sofa Retro" if kat == "Sofa" else "Dipan Box", custom_ik_kain="Rivoli", custom_ik_catatan_produksi="Kaki kayu",
			custom_ik_spesifikasi=json.dumps({"kategori": kat}))
	return frappe, db, api

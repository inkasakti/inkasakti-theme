"""A small in-memory stand-in for the parts of Frappe the selfie module uses. No database, no Redis."""
import html as _html
import datetime as _dt
import sys
import types


class _dict(dict):
	def __getattr__(self, key):
		return self.get(key)

	def __setattr__(self, key, value):
		self[key] = value


class ValidationError(Exception):
	pass


class PermissionError(Exception):  # noqa: A001 - mirrors frappe.PermissionError
	pass


class DoesNotExistError(Exception):
	pass


class Clock:
	def __init__(self):
		self.now = _dt.datetime(2026, 12, 9, 8, 30, 0)


class Cache:
	def __init__(self, clock):
		self.clock, self.data = clock, {}

	def set_value(self, key, value, expires_in_sec=None):
		until = self.clock.now + _dt.timedelta(seconds=expires_in_sec) if expires_in_sec else None
		self.data[key] = (value, until)

	def get_value(self, key):
		value, until = self.data.get(key, (None, None))
		if until and self.clock.now >= until:
			self.data.pop(key, None)
			return None
		return value

	def delete_value(self, key):
		self.data.pop(key, None)

	# raw redis commands, as frappe.cache (a redis client) has them
	def make_key(self, key):
		return key

	def incr(self, key):
		value = (self.get_value(key) or 0) + 1
		self.data[key] = (value, self.data.get(key, (None, None))[1])
		return value

	def expire(self, key, seconds):
		if key in self.data:
			self.data[key] = (self.data[key][0], self.clock.now + _dt.timedelta(seconds=seconds))

	def delete(self, key):
		return int(self.data.pop(key, None) is not None)


class FakeDoc(_dict):
	"""Enough of a Document for insert(), is_new() and attribute access."""

	inserted = []
	fail_insert = None  # set to an exception to make the next insert fail

	def is_new(self):
		return not self.get("__saved")

	def insert(self, ignore_permissions=False):
		if FakeDoc.fail_insert:
			exc, FakeDoc.fail_insert = FakeDoc.fail_insert, None
			raise exc
		hooks = FRAPPE.doc_validators.get(self.get("doctype"), [])
		for hook in hooks:
			hook(self)
		self.setdefault("name", f"{self.get('doctype', 'DOC').replace(' ', '-').upper()}-{len(FakeDoc.inserted) + 1:04d}")
		if self.get("doctype") == "File" and not self.get("file_url"):
			folder = "/private/files/" if self.get("is_private") else "/files/"
			self["file_url"] = folder + self.get("file_name", self["name"])
		self["__saved"] = True
		FakeDoc.inserted.append(self)
		return self


FRAPPE = None


def install(user="emp@inkasakti.co.id", roles=("Employee",), settings=None):
	"""Install a fresh fake `frappe` into sys.modules and return it."""
	global FRAPPE
	clock = Clock()
	frappe = types.ModuleType("frappe")
	frappe._dict = _dict
	frappe.ValidationError = ValidationError
	frappe.PermissionError = PermissionError
	frappe.DoesNotExistError = DoesNotExistError
	frappe.clock = clock
	frappe.flags = _dict()
	frappe.session = _dict(user=user)
	frappe.roles = list(roles)
	frappe.get_roles = lambda user=None: list(frappe.roles)
	frappe._ = lambda s, *a, **k: s
	frappe.cache = Cache(clock)
	frappe.settings_doc = _dict(settings or {})
	frappe.get_cached_doc = lambda doctype, name=None: frappe.settings_doc
	frappe.doc_validators = {}
	frappe.deleted = []
	frappe.errors = []
	frappe.log_error = lambda *a, **k: frappe.errors.append((a, k))
	frappe.commits = 0

	def throw(msg, exc=ValidationError, title=None):
		raise exc(msg)

	frappe.throw = throw
	frappe.whitelist = lambda *a, **k: (a[0] if a and callable(a[0]) else (lambda fn: fn))
	frappe.generate_hash = lambda length=10, txt=None: "a1b2c3d4e5f6a7b8"[:length]
	frappe.get_doc = lambda data, name=None: FakeDoc(data) if isinstance(data, dict) else frappe.docs[(data, name)]
	frappe.docs = {}

	def delete_doc(doctype, name, ignore_permissions=False, force=False, **kw):
		frappe.deleted.append((doctype, name))

	frappe.delete_doc = delete_doc

	db = types.SimpleNamespace()
	db.values = {}  # (doctype, frozen filters or name) -> value
	db.rows = {}  # doctype -> list of dict rows for get_all
	db.set_calls = []

	def get_value(doctype, filters=None, fieldname="name", as_dict=False, order_by=None):
		return db.lookup(doctype, filters, fieldname, as_dict, order_by)

	db.lookup = lambda *a: None
	db.get_value = get_value
	db.get_all = lambda doctype, filters=None, fields=None, limit=None, order_by=None, pluck=None, **kw: db.rows.get(doctype, [])
	db.exists = lambda doctype, name=None: (doctype, name) in frappe.docs or name in [r.get("name") for r in db.rows.get(doctype, [])]

	def set_value(doctype, name, field, value=None, update_modified=True):
		db.set_calls.append((doctype, name, field, value, update_modified))

	db.set_value = set_value

	def commit():
		frappe.commits += 1

	db.commit = commit
	frappe.db = db

	utils = types.ModuleType("frappe.utils")
	utils.now_datetime = lambda: clock.now
	utils.nowdate = lambda: clock.now.date().isoformat()
	utils.today = utils.nowdate
	utils.getdate = lambda d=None: (_dt.date.fromisoformat(str(d)[:10]) if d else clock.now.date())
	utils.get_datetime = lambda d: d if isinstance(d, _dt.datetime) else _dt.datetime.fromisoformat(str(d))
	utils.add_days = lambda d, n: (d if isinstance(d, (_dt.date, _dt.datetime)) else _dt.date.fromisoformat(str(d))) + _dt.timedelta(days=n)
	utils.cint = lambda v, default=0: int(v) if str(v or "").strip().lstrip("-").isdigit() else default
	utils.flt = lambda v, precision=None: float(v or 0)
	utils.escape_html = lambda s: _html.escape(str(s or ""))
	frappe.utils = utils

	model = types.ModuleType("frappe.model")
	document = types.ModuleType("frappe.model.document")

	class Document(_dict):
		pass

	document.Document = Document
	model.document = document

	sys.modules["frappe"] = frappe
	sys.modules["frappe.utils"] = utils
	sys.modules["frappe.model"] = model
	sys.modules["frappe.model.document"] = document
	FakeDoc.inserted = []
	FakeDoc.fail_insert = None
	FRAPPE = frappe
	for name in [m for m in sys.modules if m.startswith("inkasakti_theme.selfie")]:
		del sys.modules[name]
	return frappe

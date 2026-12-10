"""Payslips in the HR v2 app behind a PIN: the employee's birth date as DDMMYY.

A correct PIN opens payslips for UNLOCK_SECONDS. FAIL_LIMIT wrong PINs lock the screen for LOCK_SECONDS: a 6-digit
date is easy to guess by trying, so the lock is the protection.
"""

import frappe
from frappe.utils import flt, getdate

from inkasakti_theme.selfie.api import _employee

UNLOCK_SECONDS = 10 * 60
FAIL_LIMIT = 5
LOCK_SECONDS = 15 * 60
SLIP = ["name", "start_date", "end_date", "posting_date", "gross_pay", "total_deduction", "net_pay", "currency"]


def pin_of(birth_date):
	return getdate(birth_date).strftime("%d%m%y") if birth_date else None


def _key(kind):
	return f"ik-slip-{kind}:{frappe.session.user}"


def _unlocked():
	return bool(frappe.cache.get_value(_key("ok")))


def _require_unlocked():
	if not _unlocked():
		frappe.throw(frappe._("Masukkan PIN slip gaji dulu."), frappe.PermissionError)


def _slips(employee):
	rows = frappe.get_all("Salary Slip", filters={"employee": employee, "docstatus": 1}, fields=SLIP, order_by="start_date desc", limit=36)
	for r in rows:
		for k in ("start_date", "end_date", "posting_date"):
			r[k] = str(r[k] or "")
	return rows


@frappe.whitelist()
def slips():
	"""The payslip list, or {locked: true} when the PIN is needed."""
	if not _unlocked():
		return {"locked": True}
	return {"locked": False, "slips": _slips(_employee().name)}


@frappe.whitelist(methods=["POST"])
def unlock(pin):
	_ = frappe._
	me = _employee()
	expected = pin_of(frappe.db.get_value("Employee", me.name, "date_of_birth"))
	if not expected:
		frappe.throw(_("Tanggal lahir Anda belum diisi. Hubungi HR."))
	# Count the try before checking it, in one atomic Redis step: guesses sent in parallel each get their own number,
	# so none of them can slip past the limit.
	key = frappe.cache.make_key(_key("fail"))
	tries = frappe.cache.incr(key)
	frappe.cache.expire(key, LOCK_SECONDS)
	if tries > FAIL_LIMIT:
		frappe.throw(_("PIN salah 5 kali. Coba lagi 15 menit lagi."))
	if str(pin or "").strip() != expected:
		left = FAIL_LIMIT - tries
		frappe.throw(_("PIN salah. Sisa {0} kali coba.").format(left) if left else _("PIN salah 5 kali. Coba lagi 15 menit lagi."))
	frappe.cache.delete(key)
	frappe.cache.set_value(_key("ok"), 1, expires_in_sec=UNLOCK_SECONDS)
	return {"locked": False, "slips": _slips(me.name)}


def _own(name):
	_require_unlocked()
	doc = frappe.get_doc("Salary Slip", name)
	if doc.employee != _employee().name or doc.docstatus != 1:
		frappe.throw(frappe._("Slip gaji tidak ditemukan."), frappe.PermissionError)
	return doc


@frappe.whitelist()
def slip(name):
	doc = _own(name)
	rows = lambda table: [{"component": r.salary_component, "amount": flt(r.amount)} for r in table if flt(r.amount)]  # noqa: E731
	return {
		"name": doc.name, "start_date": str(doc.start_date), "end_date": str(doc.end_date), "currency": doc.currency,
		"earnings": rows(doc.earnings), "deductions": rows(doc.deductions),
		"gross_pay": flt(doc.gross_pay), "total_deduction": flt(doc.total_deduction), "net_pay": flt(doc.net_pay),
		"payment_days": flt(doc.payment_days), "working_days": flt(doc.total_working_days),
	}


@frappe.whitelist()
def pdf(name):
	doc = _own(name)
	frappe.local.response.filename = f"Slip gaji {doc.start_date:%Y-%m}.pdf"
	frappe.local.response.filecontent = frappe.get_print("Salary Slip", doc.name, doc=doc, as_pdf=True)
	frappe.local.response.type = "pdf"

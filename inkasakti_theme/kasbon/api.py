"""Kasbon API for the HR app screen (public/js/kasbon.js): my kasbon, apply, and decide team kasbon."""

import frappe
from frappe.utils import cint, flt, getdate

from inkasakti_theme.kasbon.schedule import MAX_INSTALLMENTS
from inkasakti_theme.selfie.api import _employee

PENDING, APPROVED, REJECTED = "Menunggu persetujuan", "Disetujui", "Ditolak"
DECISIONS = {"approve": APPROVED, "reject": REJECTED}
HR_ROLES = {"HR Manager", "HR User", "System Manager"}
MINE = ["name", "amount", "installments", "status", "docstatus", "repayment_status", "outstanding_amount", "posting_date", "reason"]
TEAM = ["name", "employee", "employee_name", "amount", "installments", "first_deduction_date", "reason", "posting_date"]


@frappe.whitelist()
def overview():
	me = _employee()
	mine = frappe.get_all("Kasbon", filters={"employee": me.name, "docstatus": ["<", 2]}, fields=MINE, order_by="creation desc", limit=20)
	filters = {"docstatus": 0, "status": PENDING, "employee": ["!=", me.name]}
	if not HR_ROLES & set(frappe.get_roles()):
		filters["approver"] = frappe.session.user
	team = frappe.get_all("Kasbon", filters=filters, fields=TEAM, order_by="creation asc", limit=50)
	return {"employee_name": me.employee_name, "mine": mine, "team": team, "max_installments": MAX_INSTALLMENTS}


@frappe.whitelist(methods=["POST"])
def apply(amount, installments, month, reason):
	"""month is YYYY-MM: deductions start on its 1st (calendar-month payroll)."""
	# shortcut: day 1 of the month assumes payroll periods follow calendar months; add a day picker if payroll runs e.g. 26th-25th
	me = _employee()
	reason = (reason or "").strip()
	if not reason:
		frappe.throw(frappe._("Tulis keperluan kasbon."))
	doc = frappe.get_doc({
		"doctype": "Kasbon",
		"employee": me.name,
		"amount": flt(amount),
		"installments": cint(installments),
		"first_deduction_date": getdate(f"{month}-01"),
		"reason": reason[:500],
	}).insert()  # normal permissions: the Employee role may create its own kasbon
	return {"name": doc.name}


@frappe.whitelist(methods=["POST"])
def review(name, decision):
	_ = frappe._
	if decision not in DECISIONS:
		frappe.throw(_("Keputusan tidak dikenal."))
	doc = frappe.get_doc("Kasbon", name)
	if not doc.can_review():
		frappe.throw(_("Anda tidak berwenang memutuskan kasbon ini."), frappe.PermissionError)
	if doc.docstatus != 0:
		frappe.throw(_("Kasbon ini sudah diputuskan."))
	doc.status = DECISIONS[decision]
	doc.flags.ignore_permissions = True  # can_review() above is the permission check
	doc.submit()
	return {"name": doc.name, "status": doc.status}

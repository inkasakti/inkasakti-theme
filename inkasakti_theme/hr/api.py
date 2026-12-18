"""API for the HR v2 app (public/hr). Reads only the signed-in employee's own data."""

import re

import frappe
from frappe.utils import getdate, nowdate

from inkasakti_theme.hr import month, requests
from inkasakti_theme.selfie.api import _employee, _next_action

PROFILE = ["name", "employee_name", "designation", "department", "company", "date_of_joining", "cell_number", "company_email", "image", "reports_to"]


def _plain(html):
	return re.sub(r"<[^>]+>", "", html or "").strip()


@frappe.whitelist()
def today():
	me = _employee()
	emp = frappe.db.get_value("Employee", me.name, ["designation", "image"], as_dict=True) or {}
	logs = frappe.get_all(
		"Employee Checkin",
		filters={"employee": me.name, "time": [">=", f"{nowdate()} 00:00:00"]},
		fields=["log_type", "time", "ik_location_status"],
		order_by="time asc",
	)
	first_in = next((r for r in logs if r.log_type == "IN"), None)
	last_out = next((r for r in reversed(logs) if r.log_type == "OUT"), None)
	pick = lambda r: {"time": str(r.time), "status": r.ik_location_status} if r else None  # noqa: E731
	return {
		"date": str(getdate()),
		"employee_name": me.employee_name,
		"designation": emp.get("designation"),
		"image": emp.get("image"),
		"check_in": pick(first_in),
		"check_out": pick(last_out),
		"next_action": _next_action(me.name),
		"unread": frappe.db.count("Notification Log", {"for_user": frappe.session.user, "read": 0}),
		"approvals": _count_pending(),
		"is_manager": month.can_see_team(),
	}


def _count_pending():
	try:
		return len(requests.pending_rows())
	except Exception:  # the home screen must open even if one request type is misconfigured
		frappe.log_error(title="Inkasakti HR v2: hitung persetujuan gagal")
		return 0


@frappe.whitelist()
def notifications():
	rows = frappe.get_all(
		"Notification Log",
		filters={"for_user": frappe.session.user},
		fields=["name", "subject", "document_type", "document_name", "read", "creation"],
		order_by="creation desc",
		limit=30,
	)
	for r in rows:
		r.subject = _plain(r.subject)
		r.creation = str(r.creation)
	return rows


@frappe.whitelist(methods=["POST"])
def mark_notifications_read():
	user = frappe.session.user
	frappe.db.set_value("Notification Log", {"for_user": user, "read": 0}, "read", 1)
	if frappe.db.exists("DocType", "PWA Notification"):
		frappe.db.set_value("PWA Notification", {"to_user": user, "read": 0}, "read", 1)
	return {"ok": True}


@frappe.whitelist(methods=["POST"])
def clear_notifications():
	user = frappe.session.user
	frappe.db.delete("Notification Log", {"for_user": user})
	if frappe.db.exists("DocType", "PWA Notification"):
		frappe.db.delete("PWA Notification", {"to_user": user})
	return {"ok": True}


@frappe.whitelist()
def profile():
	me = _employee()
	emp = frappe.db.get_value("Employee", me.name, PROFILE, as_dict=True)
	if emp.reports_to:
		emp.reports_to = frappe.db.get_value("Employee", emp.reports_to, "employee_name")
	emp.date_of_joining = str(emp.date_of_joining or "")
	emp.user = frappe.session.user
	return emp

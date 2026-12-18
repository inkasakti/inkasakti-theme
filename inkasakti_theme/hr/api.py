"""API for the HR v2 app (public/hr). Reads only the signed-in employee's own data."""

import re

import frappe
from frappe.utils import getdate, nowdate

from inkasakti_theme.hr import month, requests
from inkasakti_theme.selfie.api import _employee, _next_action, _shift_end, break_slots, late_checkout_info

PROFILE = ["name", "employee_name", "designation", "department", "company", "date_of_joining", "cell_number", "company_email", "image", "reports_to"]


def _plain(html):
	return re.sub(r"<[^>]+>", "", html or "").strip()


@frappe.whitelist()
def today():
	me = _employee()
	day = nowdate()
	emp = frappe.db.get_value("Employee", me.name, ["designation", "image"], as_dict=True) or {}
	logs = frappe.get_all(
		"Employee Checkin",
		filters={"employee": me.name, "ik_break_event": ["is", "not set"], "time": ["between", [f"{day} 00:00:00", f"{day} 23:59:59"]]},
		fields=["log_type", "time", "shift", "shift_start", "shift_end", "ik_location_status", "ik_late_checkout_reason"],
		order_by="time asc",
	)
	first_in = next((r for r in logs if r.log_type == "IN"), None)
	last_out = next((r for r in reversed(logs) if r.log_type == "OUT"), None)
	shift_start = month._shift_start(me.name)
	shift_end_td = _shift_end(me.name)
	cache = {}
	in_tag = None
	if first_in and (first_in.get("shift_start") or shift_start):
		in_tag = "Terlambat" if month.checkin_late(first_in, shift_start, cache) else "Tepat waktu"
	out_tag = month.checkin_out_tag(last_out, shift_end_td, cache) if last_out else None
	pick = lambda r, tag: {"time": str(r.time), "status": r.ik_location_status, "tag": tag} if r else None  # noqa: E731
	next_action = _next_action(me.name)
	late_out, shift_end_label = late_checkout_info(me.name) if next_action == "OUT" else (False, None)
	prev = frappe.db.get_value(
		"Employee Checkin",
		{"employee": me.name, "ik_break_event": ["is", "not set"], "time": ["<", f"{day} 00:00:00"]},
		["log_type", "time"],
		as_dict=True,
		order_by="time desc",
	)
	missed_checkout = str(getdate(prev.time)) if prev and prev.log_type == "IN" else None
	leave = None
	if not first_in:
		leave = frappe.db.get_value(
			"Leave Application",
			{"employee": me.name, "docstatus": 1, "status": "Approved", "from_date": ["<=", day], "to_date": [">=", day]},
			"leave_type",
		)
	return {
		"date": str(getdate()),
		"employee_name": me.employee_name,
		"designation": emp.get("designation"),
		"image": emp.get("image"),
		"breaks": break_slots(me.name, frappe.utils.now_datetime()),
		"check_in": pick(first_in, in_tag),
		"check_out": pick(last_out, out_tag),
		"leave": leave,
		"missed_checkout": missed_checkout,
		"next_action": next_action,
		"late_checkout": late_out,
		"shift_end": shift_end_label if late_out else None,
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


@frappe.whitelist(methods=["POST"])
def change_password(old_password, new_password):
	if frappe.session.user in (None, "", "Guest"):
		frappe.throw(frappe._("Silakan masuk terlebih dahulu."), frappe.PermissionError)
	if not str(old_password or "") or not str(new_password or ""):
		frappe.throw(frappe._("Isi password lama dan password baru."))
	from frappe.core.doctype.user.user import update_password

	update_password(new_password=new_password, old_password=old_password)
	return {"ok": True, "csrf_token": frappe.sessions.get_csrf_token()}

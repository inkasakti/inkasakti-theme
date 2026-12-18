"""Approval of camera check-ins taken outside the office radius."""

import re

import frappe
from frappe.utils import escape_html, now_datetime

from inkasakti_theme.selfie import geo, settings

HR_ROLES = {"HR Manager", "HR User", "System Manager"}  # may decide every request, kasbon and check-in
DECISIONS = {"approve": geo.APPROVED, "reject": geo.REJECTED}


def approver_for(employee):
	"""The person in charge: the user of `reports_to`, else the leave approver, else None."""
	row = frappe.db.get_value("Employee", employee, ["reports_to", "leave_approver"], as_dict=True) or {}
	if row.get("reports_to"):
		user = frappe.db.get_value("Employee", row.get("reports_to"), "user_id")
		if user:
			return user
	return row.get("leave_approver") or None


def recipients(doc):
	out = []
	for user in [doc.get("ik_approver"), *settings.get().notify_users]:
		if user and user not in out:
			out.append(user)
	return out


def may_decide(employee, approvers, user=None):
	"""The one approval rule of the HR app: never your own request; else Administrator, a named approver or an HR role."""
	user = user or frappe.session.user
	if user == frappe.db.get_value("Employee", employee, "user_id"):
		return False
	return user == "Administrator" or user in approvers or bool(HR_ROLES & set(frappe.get_roles(user)))


def _plain(html):
	return re.sub(r"<[^>]+>", "", html or "").strip()


def _send_push(user, subject, body=None, link=None):
	try:
		from frappe.push_notification import PushNotification

		push = PushNotification("hrms")
		if not user or not push.is_enabled():
			return
		title = _plain(subject) or "Notifikasi"
		text = _plain(body) or title
		target = link or ("/hrms/persetujuan" if "menunggu persetujuan" in title.lower() else "/hrms/notifikasi")
		base = frappe.utils.get_url() if hasattr(frappe, "utils") and hasattr(frappe.utils, "get_url") else ""
		push.send_notification_to_user(
			user,
			title,
			text,
			link=target,
			icon=f"{base}/assets/inkasakti_theme/hrms/icon-192.png" if base else None,
		)
	except ImportError:
		pass
	except Exception:
		frappe.log_error(title="Inkasakti: push notifikasi gagal")


def push_on_log(doc, method=None):
	"""Forward every Notification Log insert (except Energy Point) to FCM push after commit."""
	if doc.get("type") == "Energy Point":
		return
	args = (doc.get("for_user"), doc.get("subject"), doc.get("email_content"))
	after_commit = getattr(getattr(frappe, "db", None), "after_commit", None)
	if after_commit and hasattr(after_commit, "add"):
		after_commit.add(lambda: _send_push(*args))
	else:
		_send_push(*args)


def notify(users, doctype, name, subject, body=None):
	"""An alert in the bell (and web push via Notification Log hook) of each user. A failed alert never undoes the decision."""
	for user in users:
		if not user:
			continue
		try:
			frappe.get_doc({
				"doctype": "Notification Log",
				"for_user": user,
				"type": "Alert",
				"document_type": doctype,
				"document_name": name,
				"subject": subject,
				"email_content": body,
			}).insert(ignore_permissions=True)
		except Exception:
			frappe.log_error(title="Inkasakti: notifikasi gagal")


def _details(doc):
	note = escape_html(doc.get("ik_reason_note") or "-")  # typed by the employee
	return f"Alasan: {doc.get('ik_reason') or '-'}<br>Keterangan: {note}<br>Jarak dari kantor: {geo.label(doc.get('ik_distance_m'))}"


def notify_pending(doc):
	subject = f"Absen {doc.get('log_type') or ''} {doc.get('employee_name') or doc.get('employee')} di luar area kantor menunggu persetujuan"
	notify(recipients(doc), "Employee Checkin", doc.get("name"), " ".join(subject.split()), _details(doc))


def _employee_user(doc):
	return frappe.db.get_value("Employee", doc.get("employee"), "user_id")


def can_review(doc, user=None):
	return may_decide(doc.get("employee"), recipients(doc), user)


@frappe.whitelist(methods=["POST"])
def review(name, decision):
	_ = frappe._
	if decision not in DECISIONS:
		frappe.throw(_("Keputusan tidak dikenal."))
	doc = frappe.get_doc("Employee Checkin", name)
	if not can_review(doc):
		frappe.throw(_("Anda tidak berwenang memutuskan absen ini."), frappe.PermissionError)
	if doc.get("ik_location_status") != geo.PENDING:
		frappe.throw(_("Absen ini sudah diputuskan."))
	status = DECISIONS[decision]
	frappe.db.set_value("Employee Checkin", name, {
		"ik_location_status": status,
		"skip_auto_attendance": 0 if status == geo.APPROVED and not doc.get("ik_break_event") else 1,
		**({"ik_break_slot_key": None} if status == geo.REJECTED and doc.get("ik_break_event") else {}),
		"ik_reviewed_by": frappe.session.user,
		"ik_reviewed_on": now_datetime(),
	})
	user = _employee_user(doc)
	if user:
		word = "disetujui" if status == geo.APPROVED else "ditolak"
		notify([user], "Employee Checkin", name, f"Absen {doc.get('log_type') or ''} Anda di luar area kantor {word}".replace("  ", " "), _details(doc))
	return {"name": name, "status": status}

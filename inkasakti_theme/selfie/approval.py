"""Approval of camera check-ins taken outside the office radius."""

import frappe
from frappe.utils import now_datetime

from inkasakti_theme.selfie import geo, settings

REVIEWER_ROLES = {"HR Manager", "System Manager"}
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


def _notify(users, doc, subject, body):
	for user in users:
		try:
			frappe.get_doc({
				"doctype": "Notification Log",
				"for_user": user,
				"type": "Alert",
				"document_type": "Employee Checkin",
				"document_name": doc.get("name"),
				"subject": subject,
				"email_content": body,
			}).insert(ignore_permissions=True)
		except Exception:
			frappe.log_error(title="Inkasakti: notifikasi absen gagal")


def _details(doc):
	note = doc.get("ik_reason_note") or "-"
	return f"Alasan: {doc.get('ik_reason') or '-'}<br>Keterangan: {note}<br>Jarak dari kantor: {geo.label(doc.get('ik_distance_m'))}"


def notify_pending(doc):
	subject = f"Absen {doc.get('log_type') or ''} {doc.get('employee_name') or doc.get('employee')} di luar area kantor menunggu persetujuan"
	_notify(recipients(doc), doc, " ".join(subject.split()), _details(doc))


def _employee_user(doc):
	return frappe.db.get_value("Employee", doc.get("employee"), "user_id")


def can_review(doc, user=None):
	user = user or frappe.session.user
	if user == _employee_user(doc):
		return False
	if user == "Administrator" or user in recipients(doc):
		return True
	return bool(REVIEWER_ROLES & set(frappe.get_roles(user)))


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
		"skip_auto_attendance": 0 if status == geo.APPROVED else 1,
		"ik_reviewed_by": frappe.session.user,
		"ik_reviewed_on": now_datetime(),
	})
	user = _employee_user(doc)
	if user:
		word = "disetujui" if status == geo.APPROVED else "ditolak"
		_notify([user], doc, f"Absen {doc.get('log_type') or ''} Anda di luar area kantor {word}".replace("  ", " "), _details(doc))
	return {"name": name, "status": status}

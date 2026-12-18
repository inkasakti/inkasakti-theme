"""Requests of the HR v2 app and their approval: leave (cuti), reimburse, attendance correction (koreksi absen),
shift change (tukar shift), compensatory leave (cuti pengganti). Kasbon and outside-office check-ins keep their own
modules (kasbon.api, selfie.approval) and only show up here in the approval list.

The documents are the HRMS ones; HRMS validation still runs. Approvers: the employee's HRMS approver field when set,
else the person in charge (selfie.approval.approver_for). HR roles can decide every request.
"""

from contextlib import contextmanager

import frappe
from frappe.utils import cint, flt, getdate, nowdate

from inkasakti_theme.kasbon import api as kasbon_api
from inkasakti_theme.selfie import approval, geo
from inkasakti_theme.selfie.api import _employee

HR_ROLES = approval.HR_ROLES
DECISIONS = ("approve", "reject")
WAIT, OK, BAD, IDLE = "wait", "ok", "bad", "idle"
ATTENDANCE_REASONS = {"Dinas luar": "On Duty", "Kerja dari rumah": "Work From Home"}

# kind -> doctype, its approver field (None: approver_for), date field, list fields
KINDS = {
	"cuti": ("Leave Application", "leave_approver", "from_date", ["leave_type", "from_date", "to_date", "total_leave_days", "status", "description"]),
	"reimburse": ("Expense Claim", "expense_approver", "posting_date", ["total_claimed_amount", "approval_status", "status", "remark"]),
	"koreksi": ("Attendance Request", None, "from_date", ["from_date", "to_date", "reason", "explanation"]),
	"shift": ("Shift Request", "approver", "from_date", ["shift_type", "from_date", "to_date", "status"]),
	"pengganti": ("Compensatory Leave Request", None, "work_from_date", ["work_from_date", "work_end_date", "reason"]),
}
LABEL = {"cuti": "Cuti", "reimburse": "Reimburse", "koreksi": "Koreksi absen", "shift": "Tukar shift", "pengganti": "Cuti pengganti", "kasbon": "Kasbon", "absen": "Absen luar area"}


def _t(msg):
	return frappe._(msg)


def status_of(kind, r):
	"""(label, tone) of a request row, in Indonesian."""
	if kind == "cuti":
		return {"Open": ("Menunggu persetujuan", WAIT), "Approved": ("Disetujui", OK), "Rejected": ("Ditolak", BAD)}.get(r.get("status"), ("Dibatalkan", IDLE))
	if kind == "reimburse":
		if r.get("approval_status") == "Rejected":
			return ("Ditolak", BAD)
		if r.get("approval_status") == "Approved":
			return ("Dibayar", OK) if r.get("status") == "Paid" else ("Disetujui", OK)
		return ("Menunggu persetujuan", WAIT)
	if kind == "shift":
		return {"Approved": ("Disetujui", OK), "Rejected": ("Ditolak", BAD)}.get(r.get("status"), ("Menunggu persetujuan", WAIT))
	return {0: ("Menunggu persetujuan", WAIT), 1: ("Disetujui", OK)}.get(cint(r.get("docstatus")), ("Ditolak", BAD))


def _day(value):
	return str(getdate(value)) if value else ""


def title_of(kind, r):
	if kind == "cuti":
		return r.get("leave_type"), f"{_day(r.get('from_date'))}|{_day(r.get('to_date'))}", flt(r.get("total_leave_days"))
	if kind == "reimburse":
		return "Reimburse", r.get("remark") or "", flt(r.get("total_claimed_amount"))
	if kind == "koreksi":
		reason = {v: k for k, v in ATTENDANCE_REASONS.items()}.get(r.get("reason"), r.get("reason"))
		return reason, f"{_day(r.get('from_date'))}|{_day(r.get('to_date'))}", None
	if kind == "shift":
		return f"Shift {r.get('shift_type')}", f"{_day(r.get('from_date'))}|{_day(r.get('to_date') or r.get('from_date'))}", None
	return "Cuti pengganti", f"{_day(r.get('work_from_date'))}|{_day(r.get('work_end_date'))}", None


def _row(kind, r, date_field):
	label, tone = status_of(kind, r)
	title, sub, value = title_of(kind, r)
	return {"kind": kind, "kind_label": LABEL[kind], "name": r.name, "title": title, "sub": sub, "value": value,
		"date": _day(r.get(date_field) or r.get("creation")), "status": label, "tone": tone,
		"employee": r.get("employee"), "employee_name": r.get("employee_name"), "note": r.get("description") or r.get("explanation") or r.get("reason") or ""}


def _list(kind, filters, limit=50):
	doctype, _, date_field, fields = KINDS[kind]
	rows = frappe.get_all(doctype, filters=filters, fields=["name", "docstatus", "employee", "employee_name", "creation", *fields], order_by="creation desc", limit=limit)
	return [_row(kind, r, date_field) for r in rows]


def mine_rows(employee, kinds=None, limit=50):
	out = []
	for kind in kinds or KINDS:
		out += _list(kind, {"employee": employee, "docstatus": ["<", 2] if kind in ("cuti", "reimburse", "shift") else ["<=", 2]}, limit)
	return out


@frappe.whitelist()
def mine(kind):
	if kind not in KINDS:
		frappe.throw(_t("Jenis pengajuan tidak dikenal."))
	return mine_rows(_employee().name, [kind])


@frappe.whitelist()
def options():
	"""What the request forms need: leave balance, expense and shift types, the approver's name."""
	from hrms.hr.doctype.leave_application.leave_application import get_leave_details

	me = _employee()
	details = get_leave_details(me.name, getdate())
	balance = [{"leave_type": k, "total": flt(v.get("total_leaves")), "taken": flt(v.get("leaves_taken")), "pending": flt(v.get("leaves_pending_approval")), "left": flt(v.get("remaining_leaves"))} for k, v in details["leave_allocation"].items()]
	approver = _approver(me.name, "leave_approver")
	return {
		"balance": balance,
		"leave_types": [b["leave_type"] for b in balance] + list(details.get("lwps") or []),
		"expense_types": frappe.get_all("Expense Claim Type", pluck="name", order_by="name"),
		"shift_types": frappe.get_all("Shift Type", pluck="name", order_by="name"),
		"attendance_reasons": list(ATTENDANCE_REASONS),
		"approver": frappe.db.get_value("User", approver, "full_name") if approver else None,
	}


def _approver(employee, field):
	if field:
		value = frappe.db.get_value("Employee", employee, field)
		if value:
			return value
	return approval.approver_for(employee)


def _require(data, *keys):
	for k in keys:
		if not str(data.get(k) or "").strip():
			frappe.throw(_t("Lengkapi semua isian yang wajib."))


def _check_dates(data):
	if data.get("from_date") and data.get("to_date") and getdate(data["to_date"]) < getdate(data["from_date"]):
		frappe.throw(_t("Tanggal sampai tidak boleh sebelum tanggal mulai."))


def _reimburse_defaults(company):
	if not company:
		return None, None
	row = frappe.db.get_value("Company", company, ["cost_center", "default_expense_claim_payable_account"], as_dict=True) or {}
	return row.get("cost_center"), row.get("default_expense_claim_payable_account")


@contextmanager
def _defer_push():
	"""Hold PushNotification sends inside the block until it exits cleanly (and after DB commit when available)."""
	try:
		from frappe.push_notification import PushNotification
	except ImportError:
		yield
		return
	orig = PushNotification.send_notification_to_user
	queued = []
	PushNotification.send_notification_to_user = lambda self, *a, **kw: queued.append((self, a, kw))
	try:
		yield
	except Exception:
		queued.clear()
		raise
	finally:
		PushNotification.send_notification_to_user = orig

	def flush():
		for self, a, kw in queued:
			try:
				orig(self, *a, **kw)
			except Exception:
				frappe.log_error(title="Inkasakti: push notifikasi gagal")

	after_commit = getattr(getattr(frappe, "db", None), "after_commit", None)
	if after_commit and hasattr(after_commit, "add"):
		after_commit.add(flush)
	else:
		flush()


@frappe.whitelist(methods=["POST"])
def submit(kind, data):
	"""Create a request as the signed-in employee, with normal permissions. Returns its name."""
	data = frappe.parse_json(data) or {}
	me = _employee()
	company = frappe.db.get_value("Employee", me.name, "company")
	base = {"employee": me.name, "company": company}
	if kind == "cuti":
		_require(data, "leave_type", "from_date", "to_date")
		_check_dates(data)
		doc = {"doctype": "Leave Application", **base, "leave_type": data["leave_type"], "from_date": data["from_date"], "to_date": data["to_date"],
			"half_day": cint(data.get("half_day")), "half_day_date": data["from_date"] if cint(data.get("half_day")) else None,
			"description": (data.get("note") or "").strip()[:500], "status": "Open", "posting_date": nowdate(), "leave_approver": _approver(me.name, "leave_approver")}
	elif kind == "reimburse":
		_require(data, "expense_type", "expense_date", "amount")
		amount = flt(data["amount"])
		if amount <= 0:
			frappe.throw(_t("Jumlah harus lebih dari 0."))
		cost_center, payable_account = _reimburse_defaults(company)
		row = {"expense_date": data["expense_date"], "expense_type": data["expense_type"], "description": (data.get("note") or data["expense_type"]).strip()[:500], "amount": amount, "sanctioned_amount": amount}
		if cost_center:
			row["cost_center"] = cost_center
		doc = {"doctype": "Expense Claim", **base, "posting_date": nowdate(), "approval_status": "Draft", "expense_approver": _approver(me.name, "expense_approver"),
			"remark": (data.get("note") or "").strip()[:500], "expenses": [row]}
		if cost_center:
			doc["cost_center"] = cost_center
		if payable_account:
			doc["payable_account"] = payable_account
	elif kind == "koreksi":
		_require(data, "reason", "from_date", "to_date", "note")
		_check_dates(data)
		if data["reason"] not in ATTENDANCE_REASONS:
			frappe.throw(_t("Pilih alasan koreksi."))
		doc = {"doctype": "Attendance Request", **base, "from_date": data["from_date"], "to_date": data["to_date"], "reason": ATTENDANCE_REASONS[data["reason"]], "explanation": data["note"].strip()[:500]}
	elif kind == "shift":
		_require(data, "shift_type", "from_date", "to_date")
		_check_dates(data)
		approver = frappe.db.get_value("Employee", me.name, "shift_request_approver")
		if not approver:
			frappe.throw(_t("Penyetuju tukar shift Anda belum diatur. Minta HR mengisinya di data karyawan."))
		doc = {"doctype": "Shift Request", **base, "shift_type": data["shift_type"], "from_date": data["from_date"], "to_date": data["to_date"], "status": "Draft", "approver": approver}
	elif kind == "pengganti":
		_require(data, "from_date", "to_date", "note")
		_check_dates(data)
		leave_type = frappe.db.get_value("Leave Type", {"is_compensatory": 1}, "name")
		if not leave_type:
			frappe.throw(_t("Jenis cuti pengganti belum dibuat. Minta HR membuat Leave Type dengan Is Compensatory."))
		doc = {"doctype": "Compensatory Leave Request", "employee": me.name, "leave_type": leave_type, "work_from_date": data["from_date"], "work_end_date": data["to_date"], "reason": data["note"].strip()[:500]}
	else:
		frappe.throw(_t("Jenis pengajuan tidak dikenal."))
	saved = frappe.get_doc(doc).insert()
	approver = _approver_of(kind, saved)
	if approver and approver != frappe.session.user:
		frappe.share.add_docshare(saved.doctype, saved.name, approver, read=1, write=1, submit=1, flags={"ignore_share_permission": True})
		approval.notify([approver], saved.doctype, saved.name, f"{LABEL[kind]} {me.employee_name} menunggu persetujuan Anda")
	return {"name": saved.name}


def _approver_of(kind, doc):
	field = KINDS[kind][1]
	return doc.get(field) if field else approval.approver_for(doc.employee)


def _is_hr(user):
	return bool(HR_ROLES & set(frappe.get_roles(user)))


def can_decide(kind, doc, user=None):
	return approval.may_decide(doc.employee, [_approver_of(kind, doc)], user)


# open requests per kind: (filters, field holding the approver or None)
OPEN = {
	"cuti": {"status": "Open", "docstatus": 0},
	"reimburse": {"approval_status": "Draft", "docstatus": 0},
	"koreksi": {"docstatus": 0},
	"shift": {"status": "Draft", "docstatus": 0},
	"pengganti": {"docstatus": 0},
}


def _team(user, me):
	"""Employees whose approver_for() is this user: the few who name them, checked with the same rule."""
	names = set(frappe.get_all("Employee", filters={"leave_approver": user}, pluck="name"))
	if me:
		names |= set(frappe.get_all("Employee", filters={"reports_to": me}, pluck="name"))
	return [e for e in names - {me} if approval.approver_for(e) == user]


def pending_rows(user=None):
	user = user or frappe.session.user
	hr = _is_hr(user)
	me = frappe.db.get_value("Employee", {"user_id": user}, "name")
	out = []
	team = None if hr else _team(user, me)
	for kind, filters in OPEN.items():
		field = KINDS[kind][1]
		f = dict(filters, employee=["!=", me or ""])
		if field and not hr:
			f[field] = user
		elif not hr:
			if not team:
				continue
			f["employee"] = ["in", team]  # in the query, so the 100-row limit never hides a team member's request
		out += _list(kind, f, 100)
	f = {"docstatus": 0, "status": kasbon_api.PENDING, "employee": ["!=", me or ""]}
	if not hr:
		f["approver"] = user
	for r in frappe.get_all("Kasbon", filters=f, fields=["name", "employee", "employee_name", "amount", "installments", "reason", "posting_date"], order_by="creation asc", limit=100):
		out.append({"kind": "kasbon", "kind_label": LABEL["kasbon"], "name": r.name, "title": f"{r.installments} kali cicilan", "sub": "", "value": flt(r.amount),
			"date": _day(r.posting_date), "status": "Menunggu persetujuan", "tone": WAIT, "employee": r.employee, "employee_name": r.employee_name, "note": r.reason or ""})
	f = {"ik_location_status": geo.PENDING}
	if not hr:
		f["ik_approver"] = user
	for r in frappe.get_all("Employee Checkin", filters=f, fields=["name", "employee", "employee_name", "log_type", "time", "ik_reason", "ik_reason_note", "ik_distance_m"], order_by="time asc", limit=100):
		if r.employee == me:
			continue
		out.append({"kind": "absen", "kind_label": LABEL["absen"], "name": r.name, "title": "Check-in" if r.log_type == "IN" else "Check-out", "sub": str(r.time), "value": None,
			"date": _day(r.time), "status": "Menunggu persetujuan", "tone": WAIT, "employee": r.employee, "employee_name": r.employee_name,
			"note": " · ".join(x for x in (r.ik_reason, r.ik_reason_note, geo.label(r.ik_distance_m)) if x)})
	return out


@frappe.whitelist()
def pending():
	return pending_rows()


@frappe.whitelist(methods=["POST"])
def decide(kind, name, decision):
	if decision not in DECISIONS:
		frappe.throw(_t("Keputusan tidak dikenal."))
	if kind == "kasbon":
		return kasbon_api.review(name, decision)
	if kind == "absen":
		return approval.review(name, decision)
	if kind not in KINDS:
		frappe.throw(_t("Jenis pengajuan tidak dikenal."))
	doc = frappe.get_doc(KINDS[kind][0], name)
	if not can_decide(kind, doc):
		frappe.throw(_t("Anda tidak berwenang memutuskan pengajuan ini."), frappe.PermissionError)
	if doc.docstatus != 0:
		frappe.throw(_t("Pengajuan ini sudah diputuskan."))
	approve = decision == "approve"
	doc.flags.ignore_permissions = True  # can_decide() above is the permission check
	if kind == "reimburse" and approve:
		cost_center, payable_account = _reimburse_defaults(doc.get("company"))
		if not doc.get("cost_center") and cost_center:
			doc.cost_center = cost_center
		for row in doc.get("expenses") or []:
			if not row.get("cost_center") and doc.get("cost_center"):
				row.cost_center = doc.get("cost_center")
		if not doc.get("payable_account") and not cint(doc.get("is_paid")) and payable_account:
			doc.payable_account = payable_account
		if not doc.get("cost_center") or any(not r.get("cost_center") for r in doc.get("expenses") or []):
			frappe.throw(_t("Cost Center belum diatur. Minta HR/Finance mengisinya di data Company."))
		if not doc.get("payable_account") and not cint(doc.get("is_paid")):
			frappe.throw(_t("Akun hutang klaim biaya (Default Expense Claim Payable Account) belum diatur di data Company. Minta HR/Finance mengisinya dulu."))
	with _defer_push():
		if kind == "cuti":
			doc.status = "Approved" if approve else "Rejected"
			doc.submit()
		elif kind == "reimburse":
			doc.approval_status = "Approved" if approve else "Rejected"
			doc.submit()
		elif kind == "shift":
			doc.status = "Approved" if approve else "Rejected"
			doc.submit()
		elif approve:
			doc.submit()
		else:
			# Attendance Request and Compensatory Leave Request have no Rejected status: a refused draft is set to
			# cancelled (docstatus 2) so it leaves the approval list and creates no attendance or leave.
			doc.add_comment("Comment", f"Ditolak oleh {frappe.session.user}")
			frappe.db.set_value(doc.doctype, doc.name, "docstatus", 2)
	user = frappe.db.get_value("Employee", doc.employee, "user_id")
	approval.notify([user], doc.doctype, doc.name, f"{LABEL[kind]} Anda {'disetujui' if approve else 'ditolak'}")
	return {"name": doc.name, "status": "Disetujui" if approve else "Ditolak"}

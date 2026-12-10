"""Month view of the HR v2 app (rekap + kalender), activity timeline, and today's team attendance for the Manager role."""

import calendar
from collections import defaultdict

import frappe
from frappe.utils import add_days, flt, get_datetime, getdate, nowdate

from inkasakti_theme.hr import requests
from inkasakti_theme.selfie import geo
from inkasakti_theme.selfie.api import _employee

MANAGER_ROLE = "Manager"


def month_range(ym):
	year, month = (int(x) for x in str(ym).split("-")[:2])
	return getdate(f"{year}-{month:02d}-01"), getdate(f"{year}-{month:02d}-{calendar.monthrange(year, month)[1]}")


def _shift_start(employee):
	shift = frappe.db.get_value("Employee", employee, "default_shift")
	if not shift:
		names = frappe.get_all("Shift Type", pluck="name", limit=2)
		shift = names[0] if len(names) == 1 else None
	return frappe.db.get_value("Shift Type", shift, "start_time") if shift else None


def is_late(time, start):
	"""start is a timedelta from the Shift Type; late = checked in after it."""
	if not start:
		return False
	t = get_datetime(time)
	return (t - t.replace(hour=0, minute=0, second=0, microsecond=0)) > start


def _holidays(employee, start, end):
	from erpnext.setup.doctype.employee.employee import get_holiday_list_for_employee

	holiday_list = get_holiday_list_for_employee(employee, raise_exception=False)
	if not holiday_list:
		return {}
	rows = frappe.get_all("Holiday", filters={"parent": holiday_list, "holiday_date": ["between", [start, end]]}, fields=["holiday_date", "description", "weekly_off"])
	return {str(r.holiday_date): ("Libur mingguan" if r.weekly_off else frappe.utils.strip_html(r.description or "Libur").strip()) for r in rows}


@frappe.whitelist()
def month(ym=None):
	me = _employee()
	start, end = month_range(ym or nowdate()[:7])
	shift_start = _shift_start(me.name)
	days = {}
	for r in frappe.get_all("Employee Checkin", filters={"employee": me.name, "time": ["between", [f"{start} 00:00:00", f"{end} 23:59:59"]]},
			fields=["log_type", "time", "ik_location_status"], order_by="time asc"):
		d = days.setdefault(str(getdate(r.time)), {})
		if r.log_type == "IN" and "in" not in d:
			d["in"] = str(r.time)
			d["late"] = is_late(r.time, shift_start)
			d["wait"] = r.ik_location_status == geo.PENDING
		if r.log_type == "OUT":
			d["out"] = str(r.time)
	leave_days = 0
	for r in frappe.get_all("Leave Application", filters={"employee": me.name, "docstatus": ["<", 2], "status": ["in", ["Open", "Approved"]], "from_date": ["<=", end], "to_date": [">=", start]},
			fields=["from_date", "to_date", "leave_type", "status"]):
		day = max(getdate(r.from_date), start)
		while day <= min(getdate(r.to_date), end):
			days.setdefault(str(day), {})["leave"] = r.leave_type + ("" if r.status == "Approved" else " (menunggu)")
			leave_days += r.status == "Approved"
			day = add_days(day, 1)
	for day, name in _holidays(me.name, start, end).items():
		days.setdefault(day, {})["holiday"] = name
	present = [d for d in days.values() if d.get("in")]
	claims = frappe.get_all("Expense Claim", filters={"employee": me.name, "docstatus": 1, "approval_status": "Approved", "posting_date": ["between", [start, end]]}, pluck="total_sanctioned_amount")
	return {
		"month": f"{start:%Y-%m}",
		"days": days,
		"stats": {
			"present": len(present),
			"late": sum(1 for d in present if d.get("late")),
			"waiting": sum(1 for d in present if d.get("wait")),
			"leave": leave_days,
			"reimburse": sum(flt(x) for x in claims),
		},
	}


@frappe.whitelist()
def activity():
	"""Everything the employee asked for, newest first: requests, kasbon, and check-ins of the last 30 days."""
	me = _employee()
	rows = requests.mine_rows(me.name, limit=30)
	for r in frappe.get_all("Kasbon", filters={"employee": me.name, "docstatus": ["<", 2]}, fields=["name", "amount", "installments", "status", "repayment_status", "posting_date"], order_by="creation desc", limit=30):
		tone = {"Disetujui": "ok", "Ditolak": "bad"}.get(r.status, "wait")
		rows.append({"kind": "kasbon", "kind_label": "Kasbon", "name": r.name, "title": f"{r.installments} kali cicilan", "sub": r.repayment_status or "", "value": flt(r.amount),
			"date": str(r.posting_date), "status": r.status, "tone": tone, "note": ""})
	since = f"{add_days(nowdate(), -30)} 00:00:00"
	for r in frappe.get_all("Employee Checkin", filters={"employee": me.name, "time": [">=", since]}, fields=["name", "log_type", "time", "ik_location_status"], order_by="time desc", limit=60):
		tone = {geo.PENDING: "wait", geo.REJECTED: "bad"}.get(r.ik_location_status, "ok")
		rows.append({"kind": "absen", "kind_label": "Absen", "name": r.name, "title": "Check-in" if r.log_type == "IN" else "Check-out", "sub": str(r.time), "value": None,
			"date": str(getdate(r.time)), "status": r.ik_location_status or "Tercatat", "tone": tone, "note": ""})
	rows.sort(key=lambda r: (r["date"], r.get("sub") or ""), reverse=True)
	return rows


def can_see_team(user=None):
	roles = set(frappe.get_roles(user or frappe.session.user))
	return MANAGER_ROLE in roles or bool(requests.HR_ROLES & roles)


@frappe.whitelist()
def team():
	if not can_see_team():
		frappe.throw(frappe._("Hanya pemegang peran Manager yang bisa melihat absen tim."), frappe.PermissionError)
	today = nowdate()
	people = frappe.get_all("Employee", filters={"status": "Active"}, fields=["name", "employee_name", "designation", "department", "image", "default_shift"], order_by="employee_name asc")
	logs = frappe.get_all("Employee Checkin", filters={"time": ["between", [f"{today} 00:00:00", f"{today} 23:59:59"]]}, fields=["employee", "log_type", "time", "ik_location_status"], order_by="time asc")
	logs_by_employee = defaultdict(list)
	for log in logs:
		logs_by_employee[log.employee].append(log)
	leave = {r.employee: r.leave_type for r in frappe.get_all("Leave Application", filters={"docstatus": 1, "status": "Approved", "from_date": ["<=", today], "to_date": [">=", today]}, fields=["employee", "leave_type"])}
	starts = {}
	out = []
	for p in people:
		mine = logs_by_employee[p.name]
		first_in = next((r for r in mine if r.log_type == "IN"), None)
		last_out = next((r for r in reversed(mine) if r.log_type == "OUT"), None)
		if p.default_shift not in starts:
			starts[p.default_shift] = _shift_start(p.name)
		if first_in:
			state = "wait" if first_in.ik_location_status == geo.PENDING else ("late" if is_late(first_in.time, starts[p.default_shift]) else "in")
		else:
			state = "leave" if p.name in leave else "absent"
		out.append({"employee": p.name, "employee_name": p.employee_name, "designation": p.designation, "department": p.department, "image": p.image,
			"in": str(first_in.time) if first_in else None, "out": str(last_out.time) if last_out else None, "state": state, "leave": leave.get(p.name)})
	return {"date": today, "people": out}

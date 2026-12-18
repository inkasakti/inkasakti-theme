"""Camera check-in API used by public/js/selfie_camera.js.

start() hands the camera screen a one-time token; submit() needs it, so a photo can only be sent through the
camera screen, not uploaded from the gallery with a hand-made API call.
"""

import datetime as dt

import frappe
from frappe.utils import add_days, flt, get_datetime, now_datetime, nowdate

from inkasakti_theme.selfie import approval, geo, images, settings
from inkasakti_theme.selfie.rules import FLAG

TOKEN_TTL = 120  # seconds between opening the camera and sending the photo
NOTE_MAX = 140
DEFAULT_SHIFT_END = dt.timedelta(hours=16, minutes=30)
LATE_CHECKOUT_REASONS = ("Lembur", "Lupa check-out", "Pekerjaan belum selesai", "Lainnya")


def _key(token):
	return f"ik_selfie_token:{token}"


def _employee():
	_ = frappe._
	if frappe.session.user in (None, "", "Guest"):
		frappe.throw(_("Silakan masuk terlebih dahulu."), frappe.PermissionError)
	employee = frappe.db.get_value("Employee", {"user_id": frappe.session.user, "status": "Active"}, ["name", "employee_name"], as_dict=True)
	if not employee:
		frappe.throw(_("Akun Anda belum terhubung ke data karyawan yang aktif."))
	return employee


def _next_action(employee):
	day = nowdate()
	last = frappe.db.get_value(
		"Employee Checkin",
		{"employee": employee, "ik_break_event": ["is", "not set"], "time": ["between", [f"{day} 00:00:00", f"{day} 23:59:59"]]},
		"log_type",
		order_by="time desc",
	)
	return "OUT" if last == "IN" else "IN"


BREAK_START = "Mulai istirahat"
BREAK_END = "Kembali bekerja"


def _covers_break(permit, hour, session):
	if permit.kind == "Lupa Absen":
		return permit.get("missed_session") == (BREAK_START if hour == 12 else BREAK_END)
	if permit.kind == "Izin":
		return True
	if permit.kind == "Izin Setengah Hari":
		return permit.session_part == session
	if permit.kind == "Izin di Tengah Jam Kerja" and permit.start_time and permit.end_time:
		# MariaDB returns timedeltas, other drivers can return time objects or strings.
		def at(value):
			return dt.datetime.strptime(str(value).split(".")[0], "%H:%M:%S").time()
		return at(permit.start_time) <= dt.time(hour) < at(permit.end_time)
	return False


def break_slots(employee, now):
	day = now.date()
	permits = frappe.get_all("Pengajuan Izin Inkasa", filters={"employee": employee, "work_date": day,
		"docstatus": 1, "workflow_state": "Approved"}, fields=["kind", "session_part", "start_time", "end_time", "missed_session"]) if frappe.db.exists("DocType", "Pengajuan Izin Inkasa") else []
	records = frappe.get_all("Employee Checkin", filters={"employee": employee, "ik_break_event": ["is", "set"],
		"time": ["between", [f"{day} 00:00:00", f"{day} 23:59:59"]]}, fields=["ik_break_event", "time", "ik_location_status"], order_by="time desc")
	on_duty = _next_action(employee) == "OUT"
	slots = []
	for event, hour, session in [(BREAK_START, 12, "Pagi"), (BREAK_END, 13, "Sore")]:
		covered = next((r.kind for r in permits if _covers_break(r, hour, session)), None)
		record = next((r for r in records if r.ik_break_event == event and r.ik_location_status != geo.REJECTED), None)
		in_window = now.hour == 12 if event == BREAK_START else now.hour >= 13
		slots.append({"event": event, "schedule": f"{hour}:00", "permit": covered,
			"time": str(record.time) if record else None, "status": record.ik_location_status if record else None,
			"available": on_duty and not covered and not record and in_window})
	return slots


def _shift_end(employee):
	shift = frappe.db.get_value("Employee", employee, "default_shift")
	if not isinstance(shift, str) or not shift:
		rows = frappe.db.get_all("Shift Type", pluck="name", limit=2)
		names = [r if isinstance(r, str) else r.get("name") for r in rows]
		names = [n for n in names if n]
		shift = names[0] if len(names) == 1 else None
	end = frappe.db.get_value("Shift Type", shift, "end_time") if shift else None
	return end if isinstance(end, dt.timedelta) else DEFAULT_SHIFT_END


def late_checkout_info(employee, now=None):
	"""Return (is_late, 'HH.MM') when now is past the employee's shift end time."""
	t = get_datetime(now) if now else now_datetime()
	end = _shift_end(employee)
	total_min = int(end.total_seconds() // 60)
	label = f"{total_min // 60:02d}.{total_min % 60:02d}"
	elapsed = t - t.replace(hour=0, minute=0, second=0, microsecond=0)
	return elapsed > end, label


@frappe.whitelist(methods=["POST"])
def start():
	employee = _employee()
	token = frappe.generate_hash(length=32)
	frappe.cache.set_value(_key(token), frappe.session.user, expires_in_sec=TOKEN_TTL)
	s = settings.get()
	office = {"lat": s.office_lat, "lon": s.office_lon, "radius": s.office_radius_m} if geo.office_active(s) else None
	next_action = _next_action(employee.name)
	late, shift_end = late_checkout_info(employee.name) if next_action == "OUT" else (False, None)
	return {
		"employee": employee.name,
		"employee_name": employee.employee_name,
		"next_action": next_action,
		"late_checkout": late,
		"shift_end": shift_end if late else None,
		"token": token,
		"office": office,
	}


def _location(latitude, longitude, reason, note):
	"""Classify on the server and check the reason before anything is saved or the token is spent."""
	_ = frappe._
	status, distance = geo.classify(settings.get(), latitude, longitude)
	if status == geo.INSIDE:
		return status, distance, None, None
	note = (note or "").strip()
	if reason not in geo.REASONS or not note:
		frappe.throw(_("Anda di luar area kantor. Pilih alasan dan isi keterangan."))
	if len(note) > NOTE_MAX:
		frappe.throw(_("Keterangan maksimal {0} karakter.").format(NOTE_MAX))
	return status, distance, reason, note


def _late_checkout(employee, log_type, now, late_reason, late_note):
	"""Require a reason when checking out past shift end time, before spending the camera token."""
	if log_type != "OUT":
		return None, None
	late, shift_end = late_checkout_info(employee, now)
	if not late:
		return None, None
	_ = frappe._
	note = (late_note or "").strip()
	if late_reason not in LATE_CHECKOUT_REASONS:
		frappe.throw(_("Check-out melewati jam kerja ({0}). Pilih alasan terlebih dahulu.").format(shift_end))
	if late_reason == "Lainnya" and not note:
		frappe.throw(_("Isi keterangan singkat untuk alasan Lainnya."))
	if len(note) > NOTE_MAX:
		frappe.throw(_("Keterangan maksimal {0} karakter.").format(NOTE_MAX))
	return late_reason, note or None


@frappe.whitelist(methods=["POST"])
def submit(token, image, latitude=None, longitude=None, reason=None, note=None, late_reason=None, late_note=None, break_event=None):
	_ = frappe._
	status, distance, reason, note = _location(latitude, longitude, reason, note)
	employee = _employee()
	now = now_datetime()
	log_type = _next_action(employee.name)
	if break_event:
		if not any(s["event"] == break_event and s["available"] for s in break_slots(employee.name, now)):
			frappe.throw(_("Sesi istirahat tidak tersedia. Periksa jadwal, izin, dan riwayat absen."))
		log_type = "OUT" if break_event == BREAK_START else "IN"
		late_reason, late_note = None, None
	else:
		late_reason, late_note = _late_checkout(employee.name, log_type, now, late_reason, late_note)
	owner = frappe.cache.get_value(_key(token)) if token else None
	if not owner:
		frappe.throw(_("Sesi kamera sudah habis. Silakan buka kamera lagi."))
	if owner != frappe.session.user:
		frappe.throw(_("Sesi kamera ini bukan milik Anda."), frappe.PermissionError)
	# Redis DEL answers how many keys it removed: of two sends with one token, only the first gets 1.
	if not frappe.cache.delete(frappe.cache.make_key(_key(token))):
		frappe.throw(_("Sesi kamera sudah habis. Silakan buka kamera lagi."))

	content, ext = images.decode(image)
	digest = images.sha256(content)[:16]
	since = add_days(now_datetime(), -settings.get().retention_days)
	if frappe.db.get_all("File", filters={"file_name": ["like", f"ik-selfie-{digest}-%"], "creation": [">=", since]}, limit=1):
		frappe.throw(_("Foto ini sudah pernah dipakai. Ambil swafoto baru."))

	file_doc = frappe.get_doc({
		"doctype": "File",
		"file_name": f"ik-selfie-{digest}-{frappe.generate_hash(length=6)}.{ext}",
		"content": content,
		"is_private": 1,
	}).insert(ignore_permissions=True)

	frappe.flags[FLAG] = True
	try:
		checkin = frappe.get_doc({
			"doctype": "Employee Checkin",
			"employee": employee.name,
			"log_type": log_type,
			"time": now,  # server time, not the phone's
			"latitude": flt(latitude),
			"longitude": flt(longitude),
			"ik_selfie": file_doc.file_url,
			"ik_location_status": status,
			"ik_distance_m": distance,
			"ik_reason": reason,
			"ik_reason_note": note,
			"ik_late_checkout_reason": late_reason,
			"ik_late_checkout_note": late_note,
			"ik_approver": approval.approver_for(employee.name) if status == geo.PENDING else None,
			"ik_break_event": break_event or None,
			"ik_break_slot_key": f"{employee.name}:{now.date()}:{break_event}" if break_event else None,
			"skip_auto_attendance": 0 if status == geo.INSIDE and not break_event else 1,
		}).insert()
	except Exception:
		frappe.delete_doc("File", file_doc.name, ignore_permissions=True, force=True)
		raise
	finally:
		frappe.flags.pop(FLAG, None)

	frappe.db.set_value(
		"File",
		file_doc.name,
		{"attached_to_doctype": "Employee Checkin", "attached_to_name": checkin.name, "attached_to_field": "ik_selfie"},
		update_modified=False,
	)
	if status == geo.PENDING:
		checkin.employee_name = employee.employee_name
		approval.notify_pending(checkin)
	return {"name": checkin.name, "break_event": break_event, "log_type": log_type, "time": str(checkin.time), "status": status}

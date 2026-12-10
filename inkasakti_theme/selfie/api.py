"""Camera check-in API used by public/js/selfie_camera.js.

start() hands the camera screen a one-time token; submit() needs it, so a photo can only be sent through the
camera screen, not uploaded from the gallery with a hand-made API call.
"""

import frappe
from frappe.utils import add_days, flt, now_datetime

from inkasakti_theme.selfie import approval, geo, images, settings
from inkasakti_theme.selfie.rules import FLAG

TOKEN_TTL = 120  # seconds between opening the camera and sending the photo
NOTE_MAX = 140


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
	last = frappe.db.get_value("Employee Checkin", {"employee": employee}, "log_type", order_by="time desc")
	return "OUT" if last == "IN" else "IN"


@frappe.whitelist(methods=["POST"])
def start():
	employee = _employee()
	token = frappe.generate_hash(length=32)
	frappe.cache.set_value(_key(token), frappe.session.user, expires_in_sec=TOKEN_TTL)
	s = settings.get()
	office = {"lat": s.office_lat, "lon": s.office_lon, "radius": s.office_radius_m} if geo.office_active(s) else None
	return {"employee": employee.name, "employee_name": employee.employee_name, "next_action": _next_action(employee.name), "token": token, "office": office}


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


@frappe.whitelist(methods=["POST"])
def submit(token, image, latitude=None, longitude=None, reason=None, note=None):
	_ = frappe._
	status, distance, reason, note = _location(latitude, longitude, reason, note)
	owner = frappe.cache.get_value(_key(token)) if token else None
	if not owner:
		frappe.throw(_("Sesi kamera sudah habis. Silakan buka kamera lagi."))
	if owner != frappe.session.user:
		frappe.throw(_("Sesi kamera ini bukan milik Anda."), frappe.PermissionError)
	# Redis DEL answers how many keys it removed: of two sends with one token, only the first gets 1.
	if not frappe.cache.delete(frappe.cache.make_key(_key(token))):
		frappe.throw(_("Sesi kamera sudah habis. Silakan buka kamera lagi."))

	employee = _employee()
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

	log_type = _next_action(employee.name)
	frappe.flags[FLAG] = True
	try:
		checkin = frappe.get_doc({
			"doctype": "Employee Checkin",
			"employee": employee.name,
			"log_type": log_type,
			"time": now_datetime(),  # server time, not the phone's
			"latitude": flt(latitude),
			"longitude": flt(longitude),
			"ik_selfie": file_doc.file_url,
			"ik_location_status": status,
			"ik_distance_m": distance,
			"ik_reason": reason,
			"ik_reason_note": note,
			"ik_approver": approval.approver_for(employee.name) if status == geo.PENDING else None,
			"skip_auto_attendance": 0 if status == geo.INSIDE else 1,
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
	return {"name": checkin.name, "log_type": log_type, "time": str(checkin.time), "status": status}

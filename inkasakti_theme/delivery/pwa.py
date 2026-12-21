"""Service worker publik dan akses terbatas ke foto pengiriman privat."""

import re

import frappe

from inkasakti_theme.custom_order.orders import _company
from inkasakti_theme.delivery import settings

TRIP = "Inkasakti Ekspedisi"
STOP = TRIP + " Stop"


# Guest-accessible like easy_pos.api.auth.get_csrf_token: the precached shell keeps raw Jinja placeholders,
# so the SPA fetches a token before login. Returns only the token, never session data.
@frappe.whitelist(allow_guest=True)  # nosemgrep: guest-whitelisted-method
def get_csrf_token() -> str:
	return frappe.sessions.get_csrf_token()


@frappe.whitelist(allow_guest=True)
def service_worker():
	from werkzeug.wrappers import Response

	path = frappe.get_app_path("inkasakti_theme", "public", "delivery", "sw.js")
	try:
		with open(path, "rb") as worker:
			response = Response(worker.read(), mimetype="text/javascript")
	except FileNotFoundError:
		frappe.throw("Service worker belum tersedia. Jalankan yarn build di delivery_app/.", frappe.NotFound)
	response.headers["Service-Worker-Allowed"] = "/delivery/"
	response.headers["Cache-Control"] = "no-cache"
	return response


def _allowed(file, verifier):
	dt, name = file.get("attached_to_doctype"), file.get("attached_to_name")
	if not name:
		return False
	company = _company(None)
	if dt == "Vehicle":
		return bool(frappe.db.get_value(dt, {
			"name": name, "company": company, "custom_ik_bbm_barcode": file["file_url"],
		}))
	if dt == "Payment Entry":
		return verifier and bool(frappe.db.get_value(dt, {"name": name, "company": company},
			"custom_ik_ekspedisi_stop"))
	if dt == STOP:
		name = frappe.db.get_value(STOP, name, "parent")
	elif dt != TRIP:
		return False
	trip = frappe.db.get_value(TRIP, name, ["company", "driver_user", "helper_user"], as_dict=True) if name else None
	return trip and trip.company == company and (
		verifier or settings.is_kepala() or frappe.session.user in (trip.driver_user, trip.helper_user)
	)


@frappe.whitelist()
def get_private_image(file_url: str):
	if frappe.session.user == "Guest":
		raise frappe.PermissionError
	verifier = settings.is_verifikator()
	if not (settings.is_tim() or verifier):
		raise frappe.PermissionError
	if not re.fullmatch(r"/private/files/[^/\\%:\x00]+[.](?:jpe?g|png)", file_url, re.I):
		raise frappe.PermissionError
	# Frappe dapat menyimpan beberapa lampiran dengan URL sama untuk isi yang identik.
	files = frappe.get_all("File", filters={"file_url": file_url, "is_private": 1},
		fields=["name", "file_url", "attached_to_doctype", "attached_to_name"])
	for file in files:
		if file["file_url"] == file_url and _allowed(file, verifier):
			from werkzeug.wrappers import Response

			content = frappe.get_doc("File", file["name"]).get_content()
			if not isinstance(content, bytes):
				raise frappe.PermissionError
			if content.startswith(b"\xff\xd8\xff"):
				mime = "image/jpeg"
			elif content.startswith(b"\x89PNG\r\n\x1a\n"):
				mime = "image/png"
			else:
				raise frappe.PermissionError
			response = Response(content, mimetype=mime)
			response.headers["Cache-Control"] = "private, no-store"
			response.headers["X-Content-Type-Options"] = "nosniff"
			return response
	raise frappe.PermissionError

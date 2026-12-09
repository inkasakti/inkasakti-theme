"""Employee Checkin validation: a new check-in needs a live selfie, unless it comes from a fingerprint
machine or is entered/uploaded by HR, and the matching exemption is switched on in Inkasakti HR Settings.

The selfie API sets frappe.flags[FLAG] while it inserts; filling ik_selfie by hand is not enough, so an old
photo uploaded through the REST API cannot pass. Exemptions need an HR role, so an employee cannot pose as a
machine (by sending a device_id) or as a manual HR entry.
"""

import frappe

from inkasakti_theme.selfie import settings

FLAG = "ik_selfie_checkin"
REJECT_MESSAGE = "Absen harus dilakukan lewat kamera di app Inkasakti HR."


def validate(doc, method=None):
	if not doc.is_new():
		return
	s = settings.get()
	if not s.require_selfie:
		return
	if frappe.flags.get(FLAG):
		doc.ik_source = "Kamera"
		return
	is_hr = bool(s.exempt_roles.intersection(frappe.get_roles()))
	if is_hr and doc.get("device_id") and s.exempt_device_logs:
		doc.ik_source = "Mesin"
		return
	if is_hr and s.exempt_manual_entry:
		doc.ik_source = "Manual"
		return
	frappe.throw(frappe._(REJECT_MESSAGE))

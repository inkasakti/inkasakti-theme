"""Inkasakti HR Settings now links to master data instead of storing copies (3.1.0).

- Office latitude/longitude/radius -> an HRMS Shift Location, linked in office_location.
- Exempt roles and extra notify users (one per line) -> Table MultiSelect rows linked to Role and User.
- The HR v2 switch is gone: the HR v2 app is the only HR app.
The old single values are moved, then removed from tabSingles.
"""

import frappe

DOCTYPE = "Inkasakti HR Settings"
OFFICE = "Kantor Inkasakti"
OLD = ("office_latitude", "office_longitude", "office_radius_m", "exempt_roles", "approval_notify_users", "hr_v2_for")


def _lines(value):
	return [v.strip() for v in str(value or "").splitlines() if v.strip()]


def execute():
	old = dict(frappe.db.sql("select field, value from `tabSingles` where doctype=%s and field in %s", (DOCTYPE, OLD)))
	doc = frappe.get_single(DOCTYPE)

	if not doc.office_location and old.get("office_latitude") and old.get("office_longitude"):
		if not frappe.db.exists("Shift Location", OFFICE):
			frappe.get_doc({
				"doctype": "Shift Location",
				"location_name": OFFICE,
				"latitude": frappe.utils.flt(old["office_latitude"]),
				"longitude": frappe.utils.flt(old["office_longitude"]),
				"checkin_radius": frappe.utils.cint(old.get("office_radius_m")) or 350,
			}).insert(ignore_permissions=True)
		doc.office_location = OFFICE

	if not doc.hr_roles:
		for role in _lines(old.get("exempt_roles")):
			if frappe.db.exists("Role", role):
				doc.append("hr_roles", {"role": role})
	if not doc.notify_users:
		for user in _lines(old.get("approval_notify_users")):
			if frappe.db.exists("User", user):
				doc.append("notify_users", {"user": user})

	doc.flags.ignore_permissions = True
	doc.save()
	frappe.db.sql("delete from `tabSingles` where doctype=%s and field in %s", (DOCTYPE, OLD))

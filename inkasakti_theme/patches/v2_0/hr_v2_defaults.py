"""HR v2 defaults, run once on migrate.

- Role Manager (fixture) to Claudya: she sees today's team attendance. When the manager changes, move the role in User.
- Shift Request Approver = Leave Approver where empty: HRMS accepts a shift request only from that approver.
"""

import frappe

MANAGER_ROLE = "Manager"
FIRST_MANAGER = "claudya@inkasakti.co.id"


def execute():
	if frappe.db.exists("Role", MANAGER_ROLE) and frappe.db.exists("User", FIRST_MANAGER):
		user = frappe.get_doc("User", FIRST_MANAGER)
		if MANAGER_ROLE not in [r.role for r in user.roles]:
			user.add_roles(MANAGER_ROLE)
	for row in frappe.get_all("Employee", filters={"status": "Active", "shift_request_approver": ["is", "not set"], "leave_approver": ["is", "set"]}, fields=["name", "leave_approver"]):
		frappe.db.set_value("Employee", row.name, "shift_request_approver", row.leave_approver, update_modified=False)

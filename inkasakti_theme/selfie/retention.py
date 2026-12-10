"""Daily job: remove selfies older than Inkasakti HR Settings > Simpan foto (hari). The check-in itself stays."""

import frappe
from frappe.utils import add_days, now_datetime, nowdate

from inkasakti_theme.selfie import settings


def purge(batch_size: int = 500) -> int:
	cutoff = add_days(now_datetime(), -settings.get().retention_days)
	removed = 0
	while True:
		rows = frappe.db.get_all(
			"Employee Checkin",
			filters={"ik_selfie": ["is", "set"], "time": ["<", cutoff]},
			fields=["name", "ik_selfie"],
			limit=batch_size,
			order_by="time asc",
		)
		if not rows:
			break
		for row in rows:
			files = frappe.db.get_all("File", filters={
				"attached_to_doctype": "Employee Checkin",
				"attached_to_name": row.name,
				"attached_to_field": "ik_selfie",
				"file_url": row.ik_selfie,
			}, fields=["name"])
			for f in files:
				frappe.delete_doc("File", f["name"], ignore_permissions=True, force=True)
			frappe.db.set_value("Employee Checkin", row.name, {"ik_selfie": None, "ik_selfie_removed_on": nowdate()}, update_modified=False)
			removed += 1
		frappe.db.commit()
	return removed

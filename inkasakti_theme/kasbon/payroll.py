"""Ticks kasbon installments as paid when the salary slip that deducts them is submitted, and back on cancel."""

import frappe


def _mark(slip, paid):
	names = {d.additional_salary for d in slip.get("deductions") or [] if d.get("additional_salary")}
	if not names:
		return
	rows = frappe.get_all("Kasbon Cicilan", filters={"additional_salary": ["in", list(names)], "parenttype": "Kasbon"}, pluck="parent")
	for parent in set(rows):
		doc = frappe.get_doc("Kasbon", parent)
		for row in doc.schedule:
			if row.additional_salary in names:
				row.paid = paid
		doc.flags.ignore_permissions = True
		doc.save()


def on_submit(doc, method=None):
	_mark(doc, 1)


def on_cancel(doc, method=None):
	_mark(doc, 0)

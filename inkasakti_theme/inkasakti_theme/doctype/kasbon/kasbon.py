"""Kasbon: employee loan repaid in monthly salary deductions (Additional Salary). See README, section Kasbon."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate

from inkasakti_theme.kasbon import schedule
from inkasakti_theme.selfie.approval import approver_for, may_decide, notify

PENDING, APPROVED, REJECTED = "Menunggu persetujuan", "Disetujui", "Ditolak"
COMPONENT = "Kasbon"


class Kasbon(Document):
	def validate(self):
		if self.docstatus == 0:
			# always from Employee, never from the request: the expense approver (as on Expense Claim), else the person in charge
			self.approver = frappe.db.get_value("Employee", self.employee, "expense_approver") or approver_for(self.employee)
			try:
				rows = schedule.build(flt(self.amount), self.installments, getdate(self.first_deduction_date))
			except ValueError as e:
				frappe.throw(_(str(e)))
			self.amount = sum(r["amount"] for r in rows)
			self.set("schedule", rows)
		self.update_totals()

	def after_insert(self):
		# the approver sees subordinates' kasbon through this share, like HRMS does for leave approvers
		if self.approver and self.approver != frappe.session.user:
			frappe.share.add_docshare(self.doctype, self.name, self.approver, write=1, submit=1, notify=1, flags={"ignore_share_permission": True})
			emp_name = frappe.db.get_value("Employee", self.employee, "employee_name") or self.employee
			notify([self.approver], self.doctype, self.name, f"Kasbon {emp_name} Rp{flt(self.amount):,.0f} menunggu persetujuan Anda".replace(",", "."))

	def before_submit(self):
		if self.status not in (APPROVED, REJECTED):
			frappe.throw(_("Pilih Disetujui atau Ditolak sebelum submit."))
		if not self.can_review():
			frappe.throw(_("Hanya atasan atau HR yang boleh memutuskan kasbon ini."), frappe.PermissionError)
		self.update_totals()

	def on_submit(self):
		if self.status == APPROVED:
			self.create_deductions()
		self.notify_employee()

	def before_cancel(self):
		if any(r.paid for r in self.schedule):
			frappe.throw(_("Kasbon yang sudah mulai dipotong tidak bisa dibatalkan."))
		self.ignore_linked_doctypes = ("Additional Salary",)

	def on_cancel(self):
		for row in self.schedule:
			if row.additional_salary and frappe.db.get_value("Additional Salary", row.additional_salary, "docstatus") == 1:
				doc = frappe.get_doc("Additional Salary", row.additional_salary)
				doc.flags.ignore_permissions = True
				doc.cancel()

	def before_update_after_submit(self):
		self.update_totals()

	def can_review(self, user=None):
		return may_decide(self.employee, [self.approver], user)

	def update_totals(self):
		approved = self.status == APPROVED
		self.paid_amount = sum(flt(r.amount) for r in self.schedule if r.paid)
		self.outstanding_amount = flt(self.amount) - self.paid_amount if approved else 0
		self.repayment_status = ("Lunas" if self.outstanding_amount <= 0 else "Belum lunas") if approved else ""

	def create_deductions(self):
		if not frappe.db.exists("Salary Structure Assignment", {"employee": self.employee, "docstatus": 1, "from_date": ["<=", self.first_deduction_date]}):
			frappe.msgprint(_("Karyawan belum punya struktur gaji di ERPNext, jadi potongan tidak dibuat otomatis. Centang <b>Sudah dipotong</b> di tiap cicilan setelah gaji dipotong."))
			return
		ensure_component()
		for row in self.schedule:
			doc = frappe.get_doc({
				"doctype": "Additional Salary",
				"employee": self.employee,
				"company": self.company,
				"salary_component": COMPONENT,
				"amount": row.amount,
				"payroll_date": row.due_date,
				"overwrite_salary_structure_amount": 0,  # two kasbon in one month add up
				"ref_doctype": self.doctype,
				"ref_docname": self.name,
			})
			doc.flags.ignore_permissions = True
			doc.insert()
			doc.submit()
			row.db_set("additional_salary", doc.name)

	def notify_employee(self):
		user = frappe.db.get_value("Employee", self.employee, "user_id")
		if not user:
			return
		word = "disetujui" if self.status == APPROVED else "ditolak"
		notify([user], self.doctype, self.name, f"Kasbon Anda Rp{flt(self.amount):,.0f} {word}".replace(",", "."))


def ensure_component():
	if not frappe.db.exists("Salary Component", COMPONENT):
		frappe.get_doc({
			"doctype": "Salary Component",
			"salary_component": COMPONENT,
			"salary_component_abbr": "KSB",
			"type": "Deduction",
			"depends_on_payment_days": 0,
			"description": "Cicilan kasbon karyawan (dibuat oleh Inkasakti Theme)",
		}).insert(ignore_permissions=True)

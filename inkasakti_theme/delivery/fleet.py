"""Armada pengiriman pada master Driver, Employee, dan Vehicle ERPNext."""

import json
from urllib.parse import urlencode

import frappe

from inkasakti_theme.custom_order.orders import _company
from inkasakti_theme.delivery import settings
from inkasakti_theme.pos_payment.proof import store_proof

VEHICLE_FIELDS = ["name", "license_plate", "make", "model", "fuel_type"]
DRIVER_FIELDS = ["name", "full_name", "employee", "user", "cell_number", "status", "license_number"]
EMPLOYEE_FIELDS = ["name", "employee_name", "department", "designation", "user_id", "cell_number"]


def require_kepala():
	if frappe.session.user == "Guest" or not settings.is_kepala():
		raise frappe.PermissionError


def require_team():
	if frappe.session.user == "Guest" or not (settings.is_tim() or settings.is_kepala()):
		raise frappe.PermissionError


def parse_payload(payload, kwargs):
	if isinstance(payload, str):
		try:
			payload = json.loads(payload)
		except ValueError:
			frappe.throw("Data pengiriman tidak valid.")
	if payload is None:
		payload = kwargs
	if not isinstance(payload, dict):
		frappe.throw("Data pengiriman tidak valid.")
	return payload


def vehicle_info(row):
	url = row.get("custom_ik_bbm_barcode") or ""
	return {
		**{key: row.get(key) for key in VEHICLE_FIELDS},
		"bbm_barcode": url, "bbm_catatan": row.get("custom_ik_bbm_catatan") or "",
		"bbm_barcode_api_url": "/api/method/inkasakti_theme.delivery.pwa.get_private_image?"
		+ urlencode({"file_url": url}) if url else "",
	}


def vehicles(company, names=None):
	filters = {"company": company}
	if names is not None:
		if not names:
			return []
		filters["name"] = ["in", list(names)]
	return [vehicle_info(row) for row in frappe.get_all(
		"Vehicle", filters=filters, fields=VEHICLE_FIELDS + ["custom_ik_bbm_barcode", "custom_ik_bbm_catatan"],
		order_by="license_plate asc",
	)]


def active_employee(name, company):
	if not isinstance(name, str) or not name.strip():
		frappe.throw("Pilih karyawan aktif.")
	employee = frappe.get_doc("Employee", name)
	if employee.status != "Active" or employee.company != company:
		frappe.throw("Pilih karyawan aktif perusahaan ini.")
	return employee


@frappe.whitelist()
def list_fleet() -> dict:
	require_team()
	company = _company(None)
	return {
		"vehicles": vehicles(company),
		"drivers": frappe.get_all("Driver", fields=DRIVER_FIELDS, order_by="full_name asc"),
		"employees": frappe.get_all("Employee", filters={"status": "Active", "company": company},
			fields=EMPLOYEE_FIELDS, order_by="employee_name asc") if settings.is_kepala() else [],
	}


def _master(doctype, data):
	name = data.get("name")
	if not name:
		return frappe.get_doc({"doctype": doctype})
	if not isinstance(name, str):
		frappe.throw("Nama dokumen tidak valid.")
	return frappe.get_doc(doctype, name, for_update=True)


@frappe.whitelist(methods=["POST"])
def save_vehicle(payload: dict | str | None = None, **kwargs) -> dict:
	require_kepala()
	data = parse_payload(payload, kwargs)
	company = _company(None)
	car = _master("Vehicle", data)
	if car.get("company") and car.company != company:
		raise frappe.PermissionError
	car.company = company
	if not data.get("name"):
		car.last_odometer = 0
	car.uom = car.get("uom") or settings.load().default_fuel_uom
	for key in VEHICLE_FIELDS[1:]:
		value = data.get(key, car.get(key))
		if not isinstance(value, str) or not value.strip():
			frappe.throw("Lengkapi plat nomor, merk, model, dan jenis BBM.")
		setattr(car, key, value.strip())
	if "bbm_catatan" in data:
		car.custom_ik_bbm_catatan = data["bbm_catatan"]
	if not data.get("name"):
		car.insert(ignore_permissions=True)
	if data.get("bbm_barcode_data_url"):
		car.custom_ik_bbm_barcode = store_proof(data["bbm_barcode_data_url"], "BBM", "Vehicle", car.name)
	if data.get("name") or data.get("bbm_barcode_data_url"):
		car.save(ignore_permissions=True)
	return vehicle_info(car)


@frappe.whitelist(methods=["POST"])
def save_driver(payload: dict | str | None = None, **kwargs) -> dict:
	require_kepala()
	data = parse_payload(payload, kwargs)
	driver = _master("Driver", data)
	employee = data.get("employee", driver.get("employee"))
	if employee:
		emp = active_employee(employee, _company(None))
		driver.employee, driver.user = emp.name, emp.user_id
		driver.full_name, driver.cell_number = emp.employee_name, emp.cell_number or data.get("cell_number")
	else:
		driver.employee = None
		if "employee" in data or not data.get("name"):
			driver.user = None
		driver.full_name = data.get("full_name", driver.get("full_name"))
		driver.cell_number = data.get("cell_number", driver.get("cell_number"))
		if not (driver.full_name or "").strip() or not (driver.cell_number or "").strip():
			frappe.throw("Lengkapi nama dan nomor HP sopir.")
	driver.license_number = data.get("license_number", driver.get("license_number"))
	driver.status = data.get("status") or driver.get("status") or "Active"
	if data.get("name"):
		driver.save(ignore_permissions=True)
	else:
		driver.insert(ignore_permissions=True)
	return {key: driver.get(key) for key in DRIVER_FIELDS}

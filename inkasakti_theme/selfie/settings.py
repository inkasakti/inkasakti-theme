"""Reads Inkasakti HR Settings. Falls back to the spec defaults while the settings were never saved.

The office is an HRMS Shift Location, roles and users are links, so nothing is typed twice."""

from dataclasses import dataclass

import frappe
from frappe.utils import cint, flt

DOCTYPE = "Inkasakti HR Settings"
DEFAULT_ROLES = ("System Manager", "HR Manager")
DEFAULT_RETENTION_DAYS = 30
DEFAULT_OFFICE = (-2.559865, 140.714109)  # PT Inkasa Foam Plastik Industri, Hamadi, Jayapura
DEFAULT_RADIUS_M = 350
DEFAULT_NOTIFY = "Administrator"


@dataclass(frozen=True)
class Settings:
	require_selfie: bool
	exempt_device_logs: bool
	exempt_manual_entry: bool
	exempt_roles: frozenset
	retention_days: int
	office_lat: float = DEFAULT_OFFICE[0]
	office_lon: float = DEFAULT_OFFICE[1]
	office_radius_m: int = DEFAULT_RADIUS_M
	require_office_radius: bool = True
	notify_users: tuple = (DEFAULT_NOTIFY,)


def _check(value, default=True):
	return default if value is None else bool(cint(value))


def _office(name):
	"""(lat, lon, radius) of the HRMS Shift Location named in the settings, or the default office."""
	row = frappe.db.get_value("Shift Location", name, ["latitude", "longitude", "checkin_radius"], as_dict=True) if name else None
	if not row:
		return (*DEFAULT_OFFICE, DEFAULT_RADIUS_M)
	return flt(row.latitude), flt(row.longitude), cint(row.checkin_radius) or DEFAULT_RADIUS_M


def get() -> Settings:
	doc = frappe.get_cached_doc(DOCTYPE)
	roles = [r.role for r in doc.get("hr_roles") or [] if r.get("role")] or DEFAULT_ROLES
	users = [r.user for r in doc.get("notify_users") or [] if r.get("user")] or [DEFAULT_NOTIFY]
	lat, lon, radius = _office(doc.get("office_location"))
	days = cint(doc.get("selfie_retention_days"))
	return Settings(
		require_selfie=_check(doc.get("require_selfie")),
		exempt_device_logs=_check(doc.get("exempt_device_logs")),
		exempt_manual_entry=_check(doc.get("exempt_manual_entry")),
		exempt_roles=frozenset(roles),
		retention_days=DEFAULT_RETENTION_DAYS if days == 0 else max(1, days),
		office_lat=lat,
		office_lon=lon,
		office_radius_m=radius,
		require_office_radius=_check(doc.get("require_office_radius")),
		notify_users=tuple(dict.fromkeys(users)),
	)

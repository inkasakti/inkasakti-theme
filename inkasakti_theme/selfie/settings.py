"""Reads Inkasakti HR Settings. Falls back to the spec defaults while the settings were never saved."""

from dataclasses import dataclass

import frappe
from frappe.utils import cint, flt

DOCTYPE = "Inkasakti HR Settings"
DEFAULT_ROLES = "System Manager\nHR Manager"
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


def _num(value, default):
	return default if value is None else flt(value)


def _lines(value, default):
	value = default if value is None else value
	return tuple(v.strip() for v in str(value).splitlines() if v.strip())


def get() -> Settings:
	doc = frappe.get_cached_doc(DOCTYPE)
	roles = doc.get("exempt_roles")
	roles = DEFAULT_ROLES if roles is None else roles
	days = cint(doc.get("selfie_retention_days"))
	return Settings(
		require_selfie=_check(doc.get("require_selfie")),
		exempt_device_logs=_check(doc.get("exempt_device_logs")),
		exempt_manual_entry=_check(doc.get("exempt_manual_entry")),
		exempt_roles=frozenset(r.strip() for r in str(roles).splitlines() if r.strip()),
		retention_days=DEFAULT_RETENTION_DAYS if days == 0 else max(1, days),
		office_lat=_num(doc.get("office_latitude"), DEFAULT_OFFICE[0]),
		office_lon=_num(doc.get("office_longitude"), DEFAULT_OFFICE[1]),
		office_radius_m=cint(doc.get("office_radius_m")) or DEFAULT_RADIUS_M,
		require_office_radius=_check(doc.get("require_office_radius")),
		notify_users=_lines(doc.get("approval_notify_users"), DEFAULT_NOTIFY),
	)

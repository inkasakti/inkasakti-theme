"""Reads Inkasakti HR Settings. Falls back to the spec defaults while the settings were never saved."""

from dataclasses import dataclass

import frappe
from frappe.utils import cint

DOCTYPE = "Inkasakti HR Settings"
DEFAULT_ROLES = "System Manager\nHR Manager"
DEFAULT_RETENTION_DAYS = 30


@dataclass(frozen=True)
class Settings:
	require_selfie: bool
	exempt_device_logs: bool
	exempt_manual_entry: bool
	exempt_roles: frozenset
	retention_days: int


def _check(value, default=True):
	return default if value is None else bool(cint(value))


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
	)

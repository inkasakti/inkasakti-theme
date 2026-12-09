"""Shared paths and loaders for the theme tests. No Frappe needed."""
import importlib.util
import re
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "inkasakti_theme"
PUBLIC = APP / "public"


def read(rel):
	return (ROOT / rel).read_text(encoding="utf-8")


def css_files():
	return sorted(PUBLIC.rglob("*.css"))


def strip_comments(text):
	return re.sub(r"/\*.*?\*/", "", text, flags=re.S)


def load_app_module(name):
	"""Import inkasakti_theme.<name> from source without installing the app."""
	if "inkasakti_theme" not in sys.modules:
		spec = importlib.util.spec_from_file_location("inkasakti_theme", APP / "__init__.py", submodule_search_locations=[str(APP)])
		pkg = importlib.util.module_from_spec(spec)
		sys.modules["inkasakti_theme"] = pkg
		spec.loader.exec_module(pkg)
	full = f"inkasakti_theme.{name}"
	if full in sys.modules:
		return sys.modules[full]
	spec = importlib.util.spec_from_file_location(full, APP / f"{name}.py")
	mod = importlib.util.module_from_spec(spec)
	sys.modules[full] = mod
	spec.loader.exec_module(mod)
	return mod


def load_hooks():
	return load_app_module("hooks")


def stub_frappe(installed=("frappe", "erpnext", "hrms")):
	frappe = types.ModuleType("frappe")
	frappe.get_installed_apps = lambda: list(installed)
	sys.modules["frappe"] = frappe
	return frappe

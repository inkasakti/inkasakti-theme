"""Serves the Inkasakti HR v2 app at /hrms instead of the HRMS app, for the users the switch in Inkasakti HR Settings names.

Called from inject.after_request. Returns None to leave the HRMS page as it is: switch off, signed out (HRMS shows its
sign-in page), or user not a tester.
"""

import json

import frappe

from inkasakti_theme.brand import HR_NAME, THEME_COLOR
from inkasakti_theme.hooks import A, V

OFF, TESTERS, EVERYONE = "Tidak ada", "Penguji", "Semua karyawan"
TESTER_ROLE = "HR v2 Tester"
VUE = f"{A}/vendor/vue/vue.esm-browser.prod.js"


def wants_v2(mode, user, roles):
	# guests get the HRMS sign-in page; public/js/hrms_login.js reloads into v2 after sign-in
	if mode not in (TESTERS, EVERYONE) or user in (None, "", "Guest"):
		return False
	return mode == EVERYONE or TESTER_ROLE in roles


# app.js imports these as ./core.js and ./icons.js; /assets is cached for a year, so the import map pins each to the
# release. Without it a phone keeps the old helpers next to a new app.js and shows a blank screen.
MODULES = ("core", "icons")


def imports():
	out = {"vue": VUE}
	for name in MODULES:
		out[f"{A}/hr/{name}.js"] = f"{A}/hr/{name}.js?v={V}"
	return out


def render(boot):
	css = "".join(f'<link rel="stylesheet" href="{A}/css/{n}.css?v={V}">' for n in ("tokens", "spa/selfie", "spa/kasbon", "hr/app"))
	data = json.dumps(boot).replace("</", "<\\/")
	return f"""<!DOCTYPE html>
<html lang="id"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{HR_NAME}</title>
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="{HR_NAME}">
<meta name="theme-color" content="{THEME_COLOR}">
<link rel="icon" href="{A}/hrms/favicon-196.png?v={V}">
<link rel="apple-touch-icon" href="{A}/hrms/apple-180.png?v={V}">
<link rel="manifest" href="{A}/hrms/manifest.webmanifest?v={V}">
{css}
<script>window.ik_boot = {data}; window.csrf_token = window.ik_boot.csrf_token;</script>
<script type="importmap">{json.dumps({"imports": imports()})}</script>
<script src="{A}/js/selfie_core.js?v={V}"></script>
<script type="module" src="{A}/js/selfie_camera.js?v={V}"></script>
<script src="{A}/js/kasbon.js?v={V}"></script>
<script type="module" src="{A}/hr/app.js?v={V}"></script>
</head><body><div id="app"></div></body></html>"""


def page_for(request):
	mode = frappe.db.get_single_value("Inkasakti HR Settings", "hr_v2_for")
	user = frappe.session.user
	roles = frappe.get_roles(user) if user != "Guest" else []
	if not wants_v2(mode, user, roles):
		return None
	return render({"user": user, "csrf_token": frappe.sessions.get_csrf_token(), "version": V})

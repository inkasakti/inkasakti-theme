"""Adds the theme to the single-page apps, which do not read the desk CSS hooks, and brands the HR app.

Runs as an after_request hook, so HRMS, POS, CRM and Helpdesk updates keep the theme without any file of theirs changing.
"""

import re

from inkasakti_theme.brand import HR_NAME, THEME_COLOR
from inkasakti_theme.hooks import A, V

APPS = {"pos", "crm", "helpdesk", "hrms", "hr"}
EXTRA = {"pos": ("pos",), "hrms": ("hrms",)}


def links(app):
	names = ("tokens", "spa/spa", *(f"spa/{name}" for name in EXTRA.get(app, ())))
	tags = "".join(f'<link rel="stylesheet" href="{A}/css/{name}.css?v={V}">' for name in names)
	if app == "hrms":
		# HRMS only shows its sign-in page now: signed-in users get the HR app from hr/shell.py
		tags += f'<script src="{A}/js/hrms_install.js?v={V}"></script>'
		tags += f'<script src="{A}/js/hrms_login.js?v={V}"></script>'  # username label, reload into the HR app
	return tags


def brand_hr(html):
	"""Name, icons, splash screens and manifest of the installable HR app. Missing tags are simply skipped."""
	own = f"{A}/hrms"
	html = re.sub(r"<title>[^<]*</title>", f"<title>{HR_NAME}</title>", html, count=1)
	html = re.sub(r'(name="apple-mobile-web-app-title" content=")[^"]*', rf"\g<1>{HR_NAME}", html)
	html = re.sub(r'(name="theme-color" content=")[^"]*', rf"\g<1>{THEME_COLOR}", html)
	html = html.replace("/assets/hrms/manifest/favicon-196.png", f"{own}/favicon-196.png?v={V}")
	html = html.replace("/assets/hrms/manifest/apple-icon-180.png", f"{own}/apple-180.png?v={V}")
	html = re.sub(r"/assets/hrms/manifest/(apple-splash-[0-9-]+\.jpg)", rf"{own}/\1?v={V}", html)
	return re.sub(r'(rel="manifest" href=")[^"]*', rf"\g<1>{own}/manifest.webmanifest?v={V}", html)


def _serve_push_sw(response):
	from pathlib import Path

	path = Path(__file__).resolve().parent / "public" / "hr" / "push-sw.js"
	response.status_code = 200
	response.mimetype = "application/javascript"
	response.set_data(path.read_bytes())
	response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
	response.headers["Service-Worker-Allowed"] = "/hrms"


def _serve_v2(response, request):
	"""Swap in the HR app (inkasakti_theme/hr) for a signed-in user. Never breaks /hrms."""
	try:
		from inkasakti_theme.hr import shell

		page = shell.page_for(request)
	except Exception:
		return False
	if page:
		response.set_data(page)
	return bool(page)


def after_request(response=None, request=None):
	try:
		if request.path == "/hrms/push-sw.js":
			_serve_push_sw(response)
			return
		app = request.path.strip("/").split("/")[0]
		if app not in APPS:
			return
		if response.status_code != 200 or response.mimetype != "text/html":
			return
		if app == "hrms" and _serve_v2(response, request):
			return
		html = response.get_data(as_text=True)
		tags = links(app)
		if tags in html or "</head>" not in html:
			return
		if app == "hrms":
			html = brand_hr(html)
		response.set_data(html.replace("</head>", tags + "</head>", 1))
	except Exception:
		# a theme must never break a page
		pass

import frappe
from frappe import _
from frappe.auth import LoginManager


# Deliberately guest-accessible: this only hands back a CSRF token (needed
# before a session exists, e.g. served via the Vite dev server rather than
# Frappe's own Jinja templates), never any authenticated data.
@frappe.whitelist(allow_guest=True)  # nosemgrep: guest-whitelisted-method
def get_csrf_token() -> str:
	"""GET endpoint (CSRF-exempt) so the SPA can pick up a valid token when it
	isn't served through Frappe's own Jinja templates, e.g. via the Vite dev server."""
	return frappe.sessions.get_csrf_token()


# Deliberately guest-accessible: this *is* the login endpoint — a session
# can't exist yet when a cashier is authenticating. Credentials are verified
# via Frappe's own LoginManager before any session/user data is returned.
@frappe.whitelist(allow_guest=True)  # nosemgrep: guest-whitelisted-method
def pos_login(usr: str, pwd: str) -> dict:
	# login(), not authenticate() + post_login(): it also runs two-factor login, a forced password reset and the
	# "no password login" setting. It reads usr and pwd from the request.
	frappe.form_dict.update(usr=usr, pwd=pwd)
	login_manager = LoginManager()
	if login_manager.login() is False:
		frappe.throw(
			_("Finish signing in at /login first (verification code or new password), then open the POS again."),
			frappe.AuthenticationError,
		)

	from frappe.translate import get_user_lang

	return {
		"user": frappe.session.user,
		"full_name": frappe.utils.get_fullname(frappe.session.user),
		# The cashier's User.language (else the System Settings language) — the
		# POS UI's default language until a cashier picks one on this device
		# (posapp/src/store/languageStore.js).
		"language": get_user_lang(frappe.session.user),
	}

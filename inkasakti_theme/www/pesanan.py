import frappe

from inkasakti_theme import __version__

no_cache = 1


def get_context(context):
	token = frappe.sessions.get_csrf_token()
	frappe.db.commit()
	context.update({
		"csrf_token": token,
		"app_name": "Pesanan Inkasakti",
		"version": __version__,
		"boot": {
			"site_name": frappe.local.site,
			"system_timezone": frappe.utils.get_system_timezone(),
			"version": __version__,
			"user": frappe.session.user,
		},
	})
	return context

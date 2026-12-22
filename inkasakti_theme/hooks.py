from inkasakti_theme import __version__

app_name = "inkasakti_theme"
app_title = "Inkasakti Theme"
app_publisher = "PT Inkasakti"
app_description = "Inkasakti design system for ERPNext v16: desk, login and HR app"
app_email = "it@inkasakti.co.id"
app_license = "mit"
required_apps = ["erpnext", "hrms"]

# cache key: raise __version__ in __init__.py after changing any file in public/
V = __version__
A = "/assets/inkasakti_theme"

app_include_css = [f"{A}/css/{name}.css?v={V}" for name in ("tokens", "frappe-map", "desk/base", "desk/sidebar", "desk/controls", "desk/list-form", "desk/home")]
app_include_js = [f"{A}/js/home.js?v={V}"]  # greeting on the home screen; figures, shortcuts and menu are the Inkasakti workspace
web_include_css = [f"{A}/css/tokens.css?v={V}", f"{A}/css/web/login.css?v={V}"]

app_logo_url = f"{A}/brand/mark.svg"  # square spots (navbar, splash); login swaps in the horizontal logo
website_context = {"favicon": f"{A}/brand/mark.svg", "splash_image": f"{A}/brand/logo.png"}

after_request = ["inkasakti_theme.inject.after_request"]

# Selfie check-in (inkasakti_theme/selfie): see docs/superpowers/specs/2026-12-09-selfie-checkin-design.md
# Office radius + approval: docs/superpowers/specs/2026-12-10-geofence-approval-design.md
doc_events = {
	"Sales Invoice": {
		# POS biaya metode bayar + foto bukti transfer: docs/superpowers/specs/2026-12-14-pos-bukti-transfer-biaya-design.md
		"before_validate": "inkasakti_theme.pos_payment.invoice.before_validate",
		"before_submit": ["inkasakti_theme.pos_delivery.validate_before_submit", "inkasakti_theme.pos_payment.invoice.before_submit"],
	},
	# Pesanan custom: spesifikasi di docs/superpowers/specs/2026-12-17-produk-custom-design.md
	"Sales Order": {"before_submit": "inkasakti_theme.custom_order.orders.validate_perjanjian", "before_cancel": "inkasakti_theme.pesanan.kesiapan.validate_sales_order_cancel"},
	"Employee Checkin": {"validate": "inkasakti_theme.selfie.rules.validate"},
	"Notification Log": {"after_insert": "inkasakti_theme.selfie.approval.push_on_log"},
	# Kasbon (doctype Kasbon): installments paid when the salary slip deducting them is submitted
	"Salary Slip": {"on_submit": "inkasakti_theme.kasbon.payroll.on_submit", "on_cancel": "inkasakti_theme.kasbon.payroll.on_cancel"},
	# PWA pengiriman: pembatalan setoran mengembalikan stop ekspedisi (docs/superpowers/specs/2026-12-21-delivery-pwa-design.md)
	"Payment Entry": {"on_cancel": "inkasakti_theme.delivery.settlement.on_payment_entry_cancel"},
}
website_route_rules = [{"from_route": "/delivery/<path:app_path>", "to_route": "delivery"}, {"from_route": "/pesanan/<path:app_path>", "to_route": "pesanan"}]
scheduler_events = {"daily": ["inkasakti_theme.selfie.retention.purge"]}
doctype_js = {"Employee Checkin": "public/js/employee_checkin.js", "Sales Order": "public/js/sales_order_custom.js"}
page_js = {"point-of-sale": "public/js/pos_delivery.js"}
# POS: field pengambilan/pengiriman, lalu Inkasakti POS Settings (docs/superpowers/specs/2026-12-14-pos-bukti-transfer-biaya-design.md)
after_install = ["inkasakti_theme.pos_delivery.install_fields", "inkasakti_theme.pos_payment.install.run", "inkasakti_theme.pos_receipt.seed_settings", "inkasakti_theme.custom_order.install.run", "inkasakti_theme.delivery.install.run", "inkasakti_theme.pesanan.install.run"]
after_migrate = ["inkasakti_theme.pos_delivery.install_fields", "inkasakti_theme.pos_payment.install.run", "inkasakti_theme.pos_receipt.seed_settings", "inkasakti_theme.custom_order.install.run", "inkasakti_theme.delivery.install.run", "inkasakti_theme.pesanan.install.run", "inkasakti_theme.desk.apply"]  # desk: figures on module workspaces
jinja = {"methods": ["inkasakti_theme.pos_receipt.ik_struk"]}  # Print Format "Struk POS Inkasakti"
fixtures = [
	{"dt": "Custom Field", "filters": [["dt", "=", "Employee Checkin"], ["fieldname", "like", "ik_%"]]},
]
